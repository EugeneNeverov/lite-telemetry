import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

from .adapters import ingest_web_mobile_batch
from .core import LiveOpsAggregator


def make_handler(aggregator: LiveOpsAggregator):
    class TelemetryHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/health":
                self._send_json(200, {"status": "ok", "users": len(aggregator.first_seen_day)})
                return
            if parsed.path == "/report":
                qs = parse_qs(parsed.query)
                funnel = qs.get("funnel", [])
                days_raw = qs.get("days", ["1", "3", "7"])
                days = [int(d) for d in days_raw if d.isdigit()] or [1, 3, 7]
                self._send_json(200, aggregator.build_report(funnel_steps=funnel, retention_days=days))
                return
            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path != "/telemetry":
                self._send_json(404, {"error": "Not found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            try:
                raw_body = self.rfile.read(length).decode("utf-8")
                payload = json.loads(raw_body)
                receipt = ingest_web_mobile_batch(aggregator, payload)
                self._send_json(200, receipt)
            except Exception as exc:
                self._send_json(400, {"status": "error", "message": str(exc)})

        def log_message(self, format: str, *args) -> None:
            pass

    return TelemetryHandler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lite-telemetry-server",
        description="Zero-dependency HTTP ingestion server for Web, Mobile, Unity, Godot, and Unreal.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="Bind port (default: 8080)")
    args = parser.parse_args(argv)

    agg = LiveOpsAggregator()
    server = HTTPServer((args.host, args.port), make_handler(agg))
    print(f"lite-telemetry server listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
