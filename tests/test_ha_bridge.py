"""Tests for HaBridgeWorker — WebSocket bridge event handling and status.

These tests exercise the synchronous parts of the bridge (event handler,
status reporting, WS URL construction) without requiring a live HA instance
or a real WebSocket connection.
"""
from __future__ import annotations

import asyncio
import json
import unittest

import httpx
import pytest

import packages.domains.homelab.pipelines.ha_bridge as ha_bridge
from packages.domains.homelab.pipelines.ha_bridge import HaBridgeWorker, _ws_url_from_ha_url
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
        bridge._handle_event(_make_state_changed_msg("sensor.temp", "21.5"))

        self.assertEqual(1, len(ingested))
        self.assertEqual("sensor.temp", ingested[0]["entity_id"])
        self.assertEqual("21.5", ingested[0]["state"])

    def test_source_system_set_to_ha_websocket(self) -> None:
        captured: list[str] = []

        def fake_ingest(states, *, run_id=None, source_system="home_assistant"):
            captured.append(source_system)
            return len(states)

        bridge = _bridge(fake_ingest)
        bridge._handle_event(_make_state_changed_msg())
        self.assertEqual(["ha_websocket"], captured)

    def test_last_sync_at_updated_on_event(self) -> None:
        bridge = _bridge()
        self.assertIsNone(bridge.last_sync_at)
        bridge._handle_event(_make_state_changed_msg())
        self.assertIsNotNone(bridge.last_sync_at)

    def test_non_event_message_ignored(self) -> None:
        ingested: list = []

        def fake_ingest(states, **kw):
            ingested.extend(states)
            return len(states)

        bridge = _bridge(fake_ingest)
        bridge._handle_event({"type": "result", "success": True})
        self.assertEqual([], ingested)

    def test_non_state_changed_event_type_ignored(self) -> None:
        ingested: list = []

        def fake_ingest(states, **kw):
            ingested.extend(states)
            return len(states)

        bridge = _bridge(fake_ingest)
        bridge._handle_event({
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
        bridge._handle_event({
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
        bridge._handle_event(_make_state_changed_msg("sensor.a", "1"))
        bridge._handle_event(_make_state_changed_msg("sensor.b", "2"))

        self.assertEqual(2, len(run_ids))
        self.assertNotEqual(run_ids[0], run_ids[1])

    def test_attributes_passed_through(self) -> None:
        ingested: list = []

        def fake_ingest(states, **kw):
            ingested.extend(states)
            return len(states)

        bridge = _bridge(fake_ingest)
        bridge._handle_event(
            _make_state_changed_msg("sensor.temp", "22", attrs={"unit_of_measurement": "°C"})
        )
        self.assertEqual({"unit_of_measurement": "°C"}, ingested[0]["attributes"])


if __name__ == "__main__":
    unittest.main()


class TestBusyWarehouse:
    """The worker or a long update holds the warehouse for seconds."""

    def _receive(self, monkeypatch: pytest.MonkeyPatch, ingest, *states: str) -> list[float]:
        waited: list[float] = []

        async def sleep(seconds: float) -> None:
            waited.append(seconds)

        monkeypatch.setattr(ha_bridge.asyncio, "sleep", sleep)
        bridge = _bridge(ingest)
        bridge._running = True

        async def receive() -> None:
            for state in states:
                await bridge._receive_event(json.dumps(_make_state_changed_msg(state=state)))

        asyncio.run(receive())
        return waited

    def test_an_event_waits_and_is_stored_once_in_order(self, monkeypatch) -> None:
        stored: list[str] = []
        failures = [WarehouseInUseError(15), WarehouseBusyError("w", 4, OSError("locked"))]

        def ingest(states, **_):
            if failures:
                raise failures.pop()
            stored.append(states[0]["state"])

        waited = self._receive(monkeypatch, ingest, "1", "2")
        assert stored == ["1", "2"]
        assert waited == [1.0, 2.0]

    def test_it_gives_up_after_a_while_and_says_so(self, monkeypatch, caplog) -> None:
        def ingest(states, **_):
            if states[0]["state"] == "1":
                raise WarehouseInUseError(15)
            stored.append(states[0]["state"])

        stored: list[str] = []
        waited = self._receive(monkeypatch, ingest, "1", "2")
        assert stored == ["2"]
        assert 60 <= sum(waited) <= 300
        assert [r.message for r in caplog.records].count("HA bridge event dropped") == 1

    def test_another_error_does_not_wait(self, monkeypatch, caplog) -> None:
        def ingest(states, **_):
            raise ValueError("no such column")

        assert self._receive(monkeypatch, ingest, "1") == []
        assert [r.message for r in caplog.records] == ["HA bridge event error"]

    @pytest.mark.parametrize("replay", ["_history_replay", "_full_state_resync"])
    def test_a_replay_waits_too(self, monkeypatch, replay: str) -> None:
        state = {"entity_id": "sensor.a", "state": "1"}
        answer = [[state]] if replay == "_history_replay" else [state]

        class Client:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *_):
                return None

            async def get(self, *_, **__):
                return httpx.Response(200, json=answer)

        async def sleep(_: float) -> None:
            return None

        failures, stored = [WarehouseInUseError(15)], []

        def ingest(states, **_):
            if failures:
                raise failures.pop()
            stored.extend(states)

        monkeypatch.setattr(ha_bridge.httpx, "AsyncClient", lambda **_: Client())
        monkeypatch.setattr(ha_bridge.asyncio, "sleep", sleep)
        since = ["2026-01-01T00:00:00+00:00"] if replay == "_history_replay" else []
        asyncio.run(getattr(_bridge(ingest), replay)(*since))
        assert stored == [state]
