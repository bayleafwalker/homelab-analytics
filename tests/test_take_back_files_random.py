"""Random loads and take-backs of all five kinds equal only what counts.

All data is synthetic.
"""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from tests.take_back_files_support import KINDS, source, upload
from tests.take_back_support import Household, assert_same_figures, csv


def _file(rng: random.Random) -> tuple[str, bytes]:
    """A file of one of the five kinds; files of a kind share rows."""
    kind = rng.choice([*KINDS, "account"])
    if kind == "account":
        start = rng.randrange(6)
        return kind, csv(
            *(
                (
                    f"2026-{1 + number % 12:02d}-{1 + number:02d}",
                    "Joint",
                    f"food{number}",
                    f"-{20 + number}.00",
                )
                for number in range(start, start + rng.randrange(1, 4))
            )
        )
    start = rng.randrange(5)
    numbers = range(start, start + rng.randrange(1, 4))
    return kind, source(kind, *((number, int(rng.random() < 0.4)) for number in numbers))


def _upload(home: Household, kind: str, content: bytes, name: str):
    return (
        home.upload(content, name)
        if kind == "account"
        else upload(home, kind, content, name)
    )


@pytest.mark.parametrize("chunk", [0, *(pytest.param(n, marks=pytest.mark.slow) for n in (1, 2, 3))])
def test_random_sequences_of_all_kinds(tmp_path: Path, chunk: int) -> None:
    for seed in range(chunk * 25, (chunk + 1) * 25):
        rng = random.Random(seed)
        home = Household(tmp_path / f"home-{seed}")
        imports: dict[str, tuple[str, bytes, str]] = {}
        out: set[str] = set()
        for step in range(rng.randrange(3, 8)):
            action = rng.choice(["import", "import", "take", "back", "repeat"])
            if action == "import" or not imports:
                kind, content = _file(rng)
                name = f"file-{step}.csv"
                response = _upload(home, kind, content, name)
                assert response.status_code in {201, 400, 409}, (seed, response.text)
                if response.status_code == 201:
                    imports[response.json()["run"]["run_id"]] = (kind, content, name)
                continue
            run = rng.choice(list(imports))
            if action == "back":
                response = home.bring_back(run)
                assert response.status_code in {200, 400, 409}, (seed, response.text)
                if response.status_code == 200:
                    assert response.json()["figures_updated"], seed
                    out.discard(run)
            else:
                for _ in range(2 if action == "repeat" else 1):
                    response = home.take_back(run, request_id=f"step-{step}")
                    assert response.status_code in {200, 409}, (seed, response.text)
                    if response.status_code == 200:
                        assert response.json()["figures_updated"], seed
                        out.add(run)

        only = Household(tmp_path / f"only-{seed}")
        for run, (kind, content, name) in imports.items():
            if run not in out:
                response = _upload(only, kind, content, name)
                assert response.status_code == 201, (seed, response.text)
        try:
            if imports.keys() - out:
                assert_same_figures(home, only)
            else:
                # An install that never published has no tables to compare with.
                assert not any(home.warehouse()[name] for name in home.warehouse()
                               if name.startswith(("fact_", "dim_")))
        except (AssertionError, KeyError) as exc:
            kinds = [(kind, run in out) for run, (kind, _, _) in imports.items()]
            raise AssertionError((seed, kinds, str(exc)[:1500])) from exc
