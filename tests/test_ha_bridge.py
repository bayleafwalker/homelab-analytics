"""Tests for HaBridgeWorker — WebSocket bridge event handling and status.

These tests exercise the synchronous parts of the bridge (event handler,
status reporting, WS URL construction) without requiring a live HA instance
or a real WebSocket connection.
"""
from __future__ import annotations

import asyncio
import json
import time
import unittest

import httpx
import pytest
import websockets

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

        asyncio.run(run())
        assert "HA bridge event dropped" in [r.message for r in caplog.records]

    def test_an_event_that_cannot_be_stored_does_not_hold_up_the_next(self, caplog) -> None:
        stored = []

        def ingest(states, **_):
            if states[0]["state"] == "1":
                raise ValueError("no such column")
            stored.append(states[0]["state"])

        bridge = _bridge(ingest)
        bridge._handle_event(_make_state_changed_msg(state="1"))
        bridge._handle_event(_make_state_changed_msg(state="2"))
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
