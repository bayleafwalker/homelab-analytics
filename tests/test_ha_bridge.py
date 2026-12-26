"""Tests for HaBridgeWorker — WebSocket bridge event handling and status.

No live HA instance is needed: events are handed to the bridge directly, or come
from a WebSocket server in the test.
"""
from __future__ import annotations

import asyncio
import json
import threading
import time
import unittest

import httpx
import pytest
import websockets

import packages.domains.homelab.pipelines.ha_bridge as ha_bridge
from packages.domains.homelab.pipelines.ha_bridge import HaBridgeWorker, _ws_url_from_ha_url
from packages.pipelines.warehouse_session import (
    WarehouseSessionManager,
    WarehouseSessionTransformationService,
    build_read_only_aware_service_factory,
)
from packages.storage.duckdb_store import WarehouseBusyError, WarehouseInUseError


def _make_state_changed_msg(entity_id="sensor.temp", state="21.5", attrs=None) -> dict:
    """Build a minimal HA state_changed WS event message."""
    return {
        "type": "event",
        "event": {
            "event_type": "state_changed",
            "data": {
                "entity_id": entity_id,
                "new_state": {
                    "entity_id": entity_id,
                    "state": state,
                    "attributes": attrs or {"unit_of_measurement": "°C"},
                    "last_changed": "2026-03-21T10:00:00+00:00",
                },
                "old_state": None,
            },
        },
    }


def _bridge(ingest_fn=None) -> HaBridgeWorker:
    return HaBridgeWorker(
        ingest_fn or (lambda states, **kw: len(states)),
        ha_url="http://homeassistant.local:8123",
        ha_token="test-token",
    )


def _handle(bridge: HaBridgeWorker, *messages: dict) -> None:
    """Hand the messages to the bridge and wait until they are stored."""

    async def run() -> None:
        for message in messages:
            bridge._handle_event(message)
        if bridge._storing is not None:
            await bridge._storing

    asyncio.run(run())


class WsUrlConstructionTests(unittest.TestCase):
    def test_http_becomes_ws(self) -> None:
        self.assertEqual(
            "ws://homeassistant.local:8123/api/websocket",
            _ws_url_from_ha_url("http://homeassistant.local:8123"),
        )

    def test_https_becomes_wss(self) -> None:
        self.assertEqual(
            "wss://ha.example.com/api/websocket",
            _ws_url_from_ha_url("https://ha.example.com"),
        )

    def test_trailing_slash_stripped(self) -> None:
        self.assertEqual(
            "ws://ha.local:8123/api/websocket",
            _ws_url_from_ha_url("http://ha.local:8123/"),
        )

    def test_ws_url_stored_on_worker(self) -> None:
        bridge = _bridge()
        self.assertEqual("ws://homeassistant.local:8123/api/websocket", bridge._ws_url)


class BridgeStatusTests(unittest.TestCase):
    def test_initial_status_not_connected(self) -> None:
        bridge = _bridge()
        status = bridge.get_status()
        self.assertFalse(status["connected"])
        self.assertIsNone(status["last_sync_at"])
        self.assertEqual(0, status["reconnect_count"])

    def test_status_keys_present(self) -> None:
        bridge = _bridge()
        status = bridge.get_status()
        self.assertIn("connected", status)
        self.assertIn("last_sync_at", status)
        self.assertIn("reconnect_count", status)


class HandleEventTests(unittest.TestCase):
    def test_state_changed_event_calls_ingest(self) -> None:
        ingested: list = []

        def fake_ingest(states, *, run_id=None, source_system="home_assistant"):
            ingested.extend(states)
            return len(states)

        bridge = _bridge(fake_ingest)
        _handle(bridge, _make_state_changed_msg("sensor.temp", "21.5"))

        self.assertEqual(1, len(ingested))
        self.assertEqual("sensor.temp", ingested[0]["entity_id"])
        self.assertEqual("21.5", ingested[0]["state"])

    def test_source_system_set_to_ha_websocket(self) -> None:
        captured: list[str] = []

        def fake_ingest(states, *, run_id=None, source_system="home_assistant"):
            captured.append(source_system)
            return len(states)

        bridge = _bridge(fake_ingest)
        _handle(bridge, _make_state_changed_msg())
        self.assertEqual(["ha_websocket"], captured)

    def test_last_sync_at_updated_on_event(self) -> None:
        bridge = _bridge()
        self.assertIsNone(bridge.last_sync_at)
        _handle(bridge, _make_state_changed_msg())
        self.assertIsNotNone(bridge.last_sync_at)

    def test_non_event_message_ignored(self) -> None:
        ingested: list = []

        def fake_ingest(states, **kw):
            ingested.extend(states)
            return len(states)

        bridge = _bridge(fake_ingest)
        _handle(bridge, {"type": "result", "success": True})
        self.assertEqual([], ingested)

    def test_non_state_changed_event_type_ignored(self) -> None:
        ingested: list = []

        def fake_ingest(states, **kw):
            ingested.extend(states)
            return len(states)

        bridge = _bridge(fake_ingest)
        _handle(bridge, {
            "type": "event",
            "event": {"event_type": "call_service", "data": {}},
        })
        self.assertEqual([], ingested)

    def test_event_without_new_state_ignored(self) -> None:
        ingested: list = []

        def fake_ingest(states, **kw):
            ingested.extend(states)
            return len(states)

        bridge = _bridge(fake_ingest)
        _handle(bridge, {
            "type": "event",
            "event": {
                "event_type": "state_changed",
                "data": {"entity_id": "sensor.temp", "new_state": None},
            },
        })
        self.assertEqual([], ingested)

    def test_run_id_is_unique_per_event(self) -> None:
        run_ids: list[str] = []

        def fake_ingest(states, *, run_id=None, source_system="home_assistant"):
            if run_id:
                run_ids.append(run_id)
            return len(states)

        bridge = _bridge(fake_ingest)
        _handle(
            bridge,
            _make_state_changed_msg("sensor.a", "1"),
            _make_state_changed_msg("sensor.b", "2"),
        )

        self.assertEqual(2, len(run_ids))
        self.assertNotEqual(run_ids[0], run_ids[1])

    def test_attributes_passed_through(self) -> None:
        ingested: list = []

        def fake_ingest(states, **kw):
            ingested.extend(states)
            return len(states)

        bridge = _bridge(fake_ingest)
        _handle(
            bridge, _make_state_changed_msg("sensor.temp", "22", attrs={"unit_of_measurement": "°C"})
        )
        self.assertEqual({"unit_of_measurement": "°C"}, ingested[0]["attributes"])


class TestBusyWarehouse:
    """The worker or a long update holds the warehouse for seconds."""

    @pytest.fixture(autouse=True)
    def _short_waits(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(ha_bridge, "_BACKOFF_BASE", 0.02)

    def test_the_socket_is_read_meanwhile_and_every_event_stored_in_order(self) -> None:
        """More events than the socket queues, and a ping that must be answered."""
        busy, stored = [True], []

        def ingest(states, **_):
            if busy:
                raise WarehouseInUseError(15)
            stored.extend(int(state["state"]) for state in states)

        async def home_assistant(ws) -> None:
            await ws.send(json.dumps({"type": "auth_required"}))
            await ws.recv()
            await ws.send(json.dumps({"type": "auth_ok"}))
            await ws.recv()
            await ws.send(json.dumps({"type": "result", "success": True}))
            for number in range(100):
                message = _make_state_changed_msg(state=str(number), attrs={"text": "x" * 20_000})
                await ws.send(json.dumps(message))
            await asyncio.wait_for(await ws.ping(), 5)
            busy.clear()
            await ws.send(json.dumps(_make_state_changed_msg(state="100")))
            await ws.wait_closed()

        async def run() -> None:
            async with websockets.serve(home_assistant, "127.0.0.1", 0) as server:
                port = server.sockets[0].getsockname()[1]
                bridge = HaBridgeWorker(ingest, ha_url=f"http://127.0.0.1:{port}", ha_token="t")
                bridge.start()
                async with asyncio.timeout(20):
                    while len(stored) < 101:
                        await asyncio.sleep(0.01)
                assert bridge.reconnect_count == 0
                await bridge.stop()

        asyncio.run(run())
        assert stored == list(range(101))

    def test_a_stop_stores_what_waits_or_says_what_is_lost(self, caplog) -> None:
        for free_at_stop in (True, False):
            busy, stored = [True], []

            def ingest(states, busy=busy, stored=stored, **_):
                if busy:
                    raise WarehouseBusyError("w", 4, OSError("locked"))
                stored.extend(state["state"] for state in states)

            async def run(ingest=ingest, busy=busy, free_at_stop=free_at_stop) -> None:
                bridge = _bridge(ingest)
                bridge._handle_event(_make_state_changed_msg(state="1"))
                bridge._handle_event(_make_state_changed_msg(state="2"))
                if free_at_stop:
                    busy.clear()
                await bridge.stop()

            caplog.clear()
            asyncio.run(run())
            assert stored == (["1", "2"] if free_at_stop else [])
            lost = [r.count for r in caplog.records if r.message == "HA bridge events dropped"]
            assert lost == ([] if free_at_stop else [2])

    def test_a_stop_ends_soon_and_the_bridge_can_start_again(self, monkeypatch, caplog) -> None:
        monkeypatch.setattr(ha_bridge, "_STOP_SECONDS", 0.05)
        busy, stored = [True], []

        def ingest(states, **_):
            if busy:
                raise WarehouseInUseError(15)
            time.sleep(0.02)
            stored.append(states[0]["state"])

        async def run() -> None:
            bridge = _bridge(ingest)
            for number in range(50):
                bridge._handle_event(_make_state_changed_msg(state=str(number)))
            busy.clear()
            await bridge.stop()
            assert 0 < len(stored) < 10
            assert [r.count for r in caplog.records if r.message == "HA bridge events dropped"] == [
                50 - len(stored)
            ]
            bridge._handle_event(_make_state_changed_msg(state="after"))
            await bridge._storing
            assert stored[-1] == "after"

        asyncio.run(run())

    def test_the_oldest_go_when_too_many_wait(self, monkeypatch, caplog) -> None:
        monkeypatch.setattr(ha_bridge, "_MAX_WAITING", 2)

        def ingest(states, **_):
            raise WarehouseInUseError(15)

        async def run() -> None:
            bridge = _bridge(ingest)
            for state in "123":
                bridge._handle_event(_make_state_changed_msg(state=state))
            assert [states[0]["state"] for _, _, states in bridge._waiting] == ["2", "3"]
            await bridge.stop()
            assert not bridge._waiting

        asyncio.run(run())
        assert "HA bridge event dropped" in [r.message for r in caplog.records]

    def test_an_event_that_cannot_be_stored_does_not_hold_up_the_next(self, caplog) -> None:
        stored = []

        def ingest(states, **_):
            if states[0]["state"] == "1":
                raise ValueError("no such column")
            stored.append(states[0]["state"])

        _handle(
            _bridge(ingest), _make_state_changed_msg(state="1"), _make_state_changed_msg(state="2")
        )
        assert stored == ["2"]
        assert [r.message for r in caplog.records] == ["HA bridge event error"]

    @pytest.mark.parametrize("replay", ["_history_replay", "_full_state_resync"])
    def test_a_replay_waits_without_holding_up_the_subscription(
        self, monkeypatch, replay: str
    ) -> None:
        state = {"entity_id": "sensor.a", "state": "1"}
        answer = [[state]] if replay == "_history_replay" else [state]

        class Client:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *_):
                return None

            async def get(self, *_, **__):
                return httpx.Response(200, json=answer)

        busy, stored = [True], []

        def ingest(states, **_):
            if busy:
                raise WarehouseInUseError(15)
            stored.extend(states)

        monkeypatch.setattr(ha_bridge.httpx, "AsyncClient", lambda **_: Client())
        since = ["2026-01-01T00:00:00+00:00"] if replay == "_history_replay" else []

        async def run() -> None:
            bridge = _bridge(ingest)
            await getattr(bridge, replay)(*since)
            assert stored == []
            busy.clear()
            async with asyncio.timeout(5):
                while not stored:
                    await asyncio.sleep(0.01)

        asyncio.run(run())
        assert stored == [state]


class TestSlowDisk:
    """Storing one event takes seconds: health checks are answered all the same."""

    def test_the_event_loop_is_free_while_an_event_is_stored(self) -> None:
        release, started, stored = threading.Event(), threading.Event(), []

        def ingest(states, **_):
            started.set()
            assert release.wait(10)
            stored.append(states[0]["state"])

        async def run() -> None:
            bridge = _bridge(ingest)
            for state in "123":
                bridge._handle_event(_make_state_changed_msg(state=state))
            async with asyncio.timeout(5):
                while not started.is_set():
                    await asyncio.sleep(0.01)
            assert stored == []  # The loop runs, and the first event is still being stored.
            release.set()
            await bridge._storing
            assert stored == ["1", "2", "3"]

        asyncio.run(run())

    def test_requests_come_and_go_while_the_warehouse_is_written(self, tmp_path) -> None:
        manager = WarehouseSessionManager(
            tmp_path / "warehouse.duckdb", build_read_only_aware_service_factory()
        )
        service = WarehouseSessionTransformationService(manager)
        release, started = threading.Event(), threading.Event()

        def ingest(states, **kwargs):
            def slowly(warehouse) -> int:
                started.set()
                assert release.wait(10)
                return warehouse.ingest_ha_states(states, **kwargs)

            return manager.call("ingest_ha_states", slowly, write=True)

        async def run() -> None:
            bridge = _bridge(ingest)
            bridge._handle_event(_make_state_changed_msg())
            async with asyncio.timeout(10):
                while not started.is_set():
                    await asyncio.sleep(0.01)
            begun = time.monotonic()
            manager.begin_request()
            manager.end_request()
            assert time.monotonic() - begun < 1
            release.set()
            await bridge._storing

        asyncio.run(run())
        assert manager.mode is None  # Closed after the event: the worker gets its turn.
        assert service.store.fetchall("SELECT state FROM fact_ha_state_change") == [("21.5",)]
        manager.close()

    def test_events_are_stored_once_when_no_thread_can_be_started(
        self, monkeypatch, caplog
    ) -> None:
        start, refused, stored = threading.Thread.start, [], []

        def refuse_twice(thread) -> None:
            if len(refused) < 2:
                refused.append(True)
                raise RuntimeError("can't start new thread")
            start(thread)

        monkeypatch.setattr(threading.Thread, "start", refuse_twice)
        _handle(
            _bridge(lambda states, **_: stored.append(states[0]["state"])),
            *(_make_state_changed_msg(state=state) for state in "1234"),
        )
        assert stored == ["1", "2", "3", "4"]
        assert [r.message for r in caplog.records] == ["HA bridge event delayed"] * 2

    @pytest.mark.parametrize("ends_in_time", [True, False])
    def test_a_stop_waits_for_the_event_being_stored_but_not_for_long(
        self, monkeypatch, caplog, ends_in_time: bool
    ) -> None:
        monkeypatch.setattr(ha_bridge, "_STOP_SECONDS", 5 if ends_in_time else 0.05)
        release, started, stored = threading.Event(), threading.Event(), []

        def ingest(states, **_):
            started.set()
            release.wait(0.2 if ends_in_time else 10)
            stored.append(states[0]["state"])

        async def run() -> None:
            bridge = _bridge(ingest)
            for state in "12":
                bridge._handle_event(_make_state_changed_msg(state=state))
            async with asyncio.timeout(5):
                while not started.is_set():
                    await asyncio.sleep(0.01)
            begun = time.monotonic()
            await bridge.stop()
            assert time.monotonic() - begun < 2
            release.set()

        asyncio.run(run())
        lost = [r.count for r in caplog.records if r.message == "HA bridge events dropped"]
        # Each event once at most, and in order; what is not known to be stored is named.
        assert (stored, lost) == ((["1", "2"], []) if ends_in_time else (["1"], [2]))
