# lite-telemetry (v0.2.0)

Zero-dependency **Live-Ops, Retention, Funnel, and Economy Telemetry Aggregator** with adapters for **Web & Mobile** and integration schemas/snippets for **Unreal, Godot, and Unity**.

## What's New in v0.2.0
- **Web & Mobile Batch Ingestion (`ingest_web_mobile_batch`):** Normalizes millisecond/second timestamps, anonymous/device IDs, and offline queue flushes (`integrations/web_mobile_snippet.ts`).
- **Game Engine Contracts & Starter Clients (`integrations/`):** Ready-to-adapt templates for **Unity** (`unity_telemetry.cs`), **Godot** (`godot_telemetry.gd`), and **Unreal Engine** (`unreal_telemetry.h`), plus `lite-telemetry --mode engine-contract`.

## Quickstart

```bash
pip install -e .
lite-telemetry examples/sample_events.jsonl --funnel level_start:1 level_complete:1 --days 1 3 7
lite-telemetry examples/web_mobile_batch.json --mode batch --days 1
lite-telemetry --mode engine-contract
```
