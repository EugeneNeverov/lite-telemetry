import unittest
from lite_telemetry import (
    LiveOpsAggregator,
    TelemetryEvent,
    ingest_web_mobile_batch,
    build_engine_event_contract,
)


class TestLiveOpsAggregator(unittest.TestCase):
    def test_retention_funnel_and_economy(self):
        events = [
            TelemetryEvent("u1", "session_start", 1700000000, {}),
            TelemetryEvent("u1", "level_start", 1700000010, {"step_id": "1"}),
            TelemetryEvent("u1", "level_complete", 1700000100, {"step_id": "1"}),
            TelemetryEvent("u1", "currency_flow", 1700000105, {"currency": "gold", "amount": 100}),
            TelemetryEvent("u1", "session_start", 1700086400, {}),
            TelemetryEvent("u1", "currency_flow", 1700086500, {"currency": "gold", "amount": -50}),
            TelemetryEvent("u2", "session_start", 1700000000, {}),
            TelemetryEvent("u2", "level_start", 1700000020, {"step_id": "1"}),
        ]
        agg = LiveOpsAggregator()
        agg.ingest(events)

        ret = agg.compute_retention((1, 3))
        self.assertEqual(ret["D1"], 50.0)
        self.assertEqual(ret["D3"], 0.0)

        funnel = agg.compute_funnel(["level_start:1", "level_complete:1"])
        self.assertEqual(funnel[0]["unique_users"], 2)
        self.assertEqual(funnel[1]["unique_users"], 1)
        self.assertEqual(funnel[1]["dropoff_pct"], 50.0)

        econ = agg.economy_health()
        self.assertEqual(econ["gold"]["net_inflation"], 50.0)
        self.assertEqual(econ["gold"]["source_to_sink_ratio"], 2.0)

    def test_web_mobile_batch_and_engine_contract(self):
        agg = LiveOpsAggregator()
        receipt = ingest_web_mobile_batch(
            agg,
            {
                "platform": "web",
                "app_version": "2.0.0",
                "sent_at": 1700000100,
                "events": [
                    {"user_id": "w1", "event_name": "session_start", "ts": 1700000000000},
                    {"user_id": "w1", "event_name": "session_start", "ts": 1700086400000},
                ],
            },
        )
        self.assertEqual(receipt["accepted"], 2)
        self.assertEqual(agg.compute_retention((1,))["D1"], 100.0)

        contract = build_engine_event_contract()
        self.assertIn("unity", contract["engines"])
        self.assertIn("godot", contract["engines"])
        self.assertIn("unreal", contract["engines"])

    def test_unity_props_json_reaches_funnel_and_economy(self):
        def event(name, props_json):
            return {"user_id": "u1", "event_name": name, "timestamp": 1700000000, "props_json": props_json}

        agg = LiveOpsAggregator()
        receipt = ingest_web_mobile_batch(
            agg,
            {
                "platform": "unity",
                "events": [
                    event("level_start", '{"step_id": "1"}'),
                    event("currency_flow", '{"currency": "gold", "amount": 25}'),
                    event("session_start", "{}"),
                    event("session_start", "{broken"),
                    event("session_start", "[1]"),
                ],
            },
        )
        self.assertEqual(receipt["accepted"], 5)
        self.assertEqual(agg.compute_funnel(["level_start:1"])[0]["unique_users"], 1)
        self.assertEqual(agg.economy_health()["gold"]["total_sourced"], 25.0)


if __name__ == "__main__":
    unittest.main()
