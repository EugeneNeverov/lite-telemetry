# lite-telemetry (v0.2.0)

Zero-dependency **Live-Ops, Retention, Funnel, and Economy Telemetry Aggregator** with adapters for **Web & Mobile** and integration schemas/snippets for **Unreal, Godot, and Unity**.

## Features
- **Web & Mobile Batch Ingestion (ingest_web_mobile_batch):** Normalizes millisecond/second timestamps, anonymous/device IDs, and offline queue flushes (integrations/web_mobile_snippet.ts).
- **Game Engine Contracts & Starter Clients (integrations/):** Ready-to-adapt templates for **Unity** (unity_telemetry.cs), **Godot** (godot_telemetry.gd), and **Unreal Engine** (unreal_telemetry.h), plus lite-telemetry --mode engine-contract.
- **Zero-Dependency HTTP Server (lite-telemetry-server):** Built-in ingestion server (POST /telemetry, GET /report, GET /health) powered by Python's standard library.

## Quickstart (CLI)

```bash
pip install -e .
lite-telemetry examples/sample_events.jsonl --funnel level_start:1 level_complete:1 --days 1 3 7
lite-telemetry examples/web_mobile_batch.json --mode batch --days 1
lite-telemetry --mode engine-contract
```

## HTTP Ingestion Server

Start the local server:

```bash
lite-telemetry-server --host 127.0.0.1 --port 8080
# or without installing:
# python -m lite_telemetry.server --host 127.0.0.1 --port 8080
```

Send a Web/Mobile batch event:

```bash
curl -X POST http://127.0.0.1:8080/telemetry \
  -H "Content-Type: application/json" \
  -d @examples/web_mobile_batch.json
```

Check health and fetch live aggregated metrics:

```bash
curl http://127.0.0.1:8080/health
curl "http://127.0.0.1:8080/report?days=1&days=3&days=7"
```

## Author

Built by [Yevgeniy Neverov](https://yevgeniyneverov.com/?utm_source=github&utm_medium=readme&utm_campaign=lite-telemetry), a fractional CPO and former co-founder and CPO of RedPad Games who helps product and game teams decide what to build next. Say hello on [LinkedIn](https://www.linkedin.com/in/yevgeniyvneverov/).

## License
MIT
