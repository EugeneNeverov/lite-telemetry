import argparse
import json
import sys
from .adapters import build_engine_event_contract, ingest_web_mobile_batch
from .core import LiveOpsAggregator, read_jsonl


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lite-telemetry",
        description="Aggregate game/app retention, funnel drop-off, and economy balance.",
    )
    parser.add_argument("input", nargs="?", help="Path to JSONL file or JSON batch payload")
    parser.add_argument(
        "--mode",
        choices=["jsonl", "batch", "engine-contract"],
        default="jsonl",
        help="Input mode: jsonl log, web/mobile batch JSON, or dump engine integration contract",
    )
    parser.add_argument(
        "--funnel",
        nargs="*",
        default=[],
        help="Ordered funnel steps, e.g. level_start:1 level_complete:1",
    )
    parser.add_argument(
        "--days",
        nargs="*",
        type=int,
        default=[1, 3, 7],
        help="Retention day horizons (default: 1 3 7)",
    )
    parser.add_argument("-o", "--output", help="Optional output JSON file path")

    args = parser.parse_args(argv)

    if args.mode == "engine-contract":
        out = json.dumps(build_engine_event_contract(), indent=2, ensure_ascii=False)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(out + "\n")
        else:
            print(out)
        return 0

    if not args.input:
        print("Input file path is required unless --mode engine-contract is used.", file=sys.stderr)
        return 1

    agg = LiveOpsAggregator()
    try:
        if args.mode == "batch":
            with open(args.input, "r", encoding="utf-8") as f:
                batch_data = json.load(f)
            ingest_web_mobile_batch(agg, batch_data)
        else:
            agg.ingest(read_jsonl(args.input))
    except Exception as exc:
        print(f"Error reading events: {exc}", file=sys.stderr)
        return 1

    report_json = agg.export_json(funnel_steps=args.funnel, retention_days=args.days)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(report_json + "\n")
    else:
        print(report_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
