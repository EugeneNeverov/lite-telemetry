from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, Dict, List, Any, Iterator
import json


@dataclass(frozen=True)
class TelemetryEvent:
    user_id: str
    event_name: str
    timestamp: int  # Unix timestamp in seconds
    props: Dict[str, Any]

    @property
    def day_str(self) -> str:
        return datetime.fromtimestamp(self.timestamp, tz=timezone.utc).strftime("%Y-%m-%d")

    @property
    def day_index(self) -> int:
        return self.timestamp // 86400

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TelemetryEvent":
        return cls(
            user_id=str(data["user_id"]),
            event_name=str(data["event_name"]),
            timestamp=int(data["timestamp"]),
            props=dict(data.get("props") or {}),
        )


def read_jsonl(filepath: str) -> Iterator[TelemetryEvent]:
    with open(filepath, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                raw = json.loads(stripped)
                yield TelemetryEvent.from_dict(raw)
            except (json.JSONDecodeError, KeyError, ValueError) as exc:
                raise ValueError(f"Invalid event at line {line_num}: {exc}") from exc


class LiveOpsAggregator:
    def __init__(self) -> None:
        self.first_seen_day: Dict[str, int] = {}
        self.active_days: Dict[str, set[int]] = defaultdict(set)
        self.funnel_users: Dict[str, set[str]] = defaultdict(set)
        self.economy_sources: Dict[str, float] = defaultdict(float)
        self.economy_sinks: Dict[str, float] = defaultdict(float)
        self.event_counts: Dict[str, int] = defaultdict(int)

    def ingest(self, events: Iterable[TelemetryEvent]) -> int:
        processed = 0
        for ev in events:
            processed += 1
            self.event_counts[ev.event_name] += 1
            day = ev.day_index
            if ev.user_id not in self.first_seen_day or day < self.first_seen_day[ev.user_id]:
                self.first_seen_day[ev.user_id] = day
            self.active_days[ev.user_id].add(day)

            if ev.event_name in ("level_start", "level_complete", "tutorial_step", "funnel_step"):
                step_id = ev.props.get("step_id", ev.props.get("level", "unknown"))
                step = f"{ev.event_name}:{step_id}"
                self.funnel_users[step].add(ev.user_id)

            if ev.event_name == "currency_flow":
                currency = str(ev.props.get("currency", "soft"))
                amount = float(ev.props.get("amount", 0.0))
                if amount >= 0:
                    self.economy_sources[currency] += amount
                else:
                    self.economy_sinks[currency] += abs(amount)
        return processed

    def compute_retention(self, target_days: Iterable[int] = (1, 3, 7)) -> Dict[str, float]:
        days_tuple = tuple(target_days)
        if not self.first_seen_day:
            return {f"D{d}": 0.0 for d in days_tuple}

        max_observed_day = max(max(days) for days in self.active_days.values())
        results: Dict[str, float] = {}

        for d in days_tuple:
            eligible_users = [
                uid for uid, first_day in self.first_seen_day.items()
                if (first_day + d) <= max_observed_day
            ]
            if not eligible_users:
                results[f"D{d}"] = 0.0
                continue

            retained = sum(
                1 for uid in eligible_users
                if (self.first_seen_day[uid] + d) in self.active_days[uid]
            )
            results[f"D{d}"] = round((retained / len(eligible_users)) * 100, 2)

        return results

    def compute_funnel(self, ordered_steps: List[str]) -> List[Dict[str, Any]]:
        report = []
        prev_count = None
        for step in ordered_steps:
            count = len(self.funnel_users.get(step, set()))
            if prev_count is None:
                conv_from_prev = 100.0 if count > 0 else 0.0
                dropoff = 0.0
            elif prev_count == 0:
                conv_from_prev = 0.0
                dropoff = 0.0
            else:
                conv_from_prev = round((count / prev_count) * 100, 2)
                dropoff = round(100.0 - conv_from_prev, 2)

            report.append({
                "step": step,
                "unique_users": count,
                "step_conversion_pct": conv_from_prev,
                "dropoff_pct": dropoff,
            })
            prev_count = count
        return report

    def economy_health(self) -> Dict[str, Dict[str, Any]]:
        currencies = sorted(set(self.economy_sources.keys()) | set(self.economy_sinks.keys()))
        summary = {}
        for cur in currencies:
            src = round(self.economy_sources[cur], 2)
            snk = round(self.economy_sinks[cur], 2)
            ratio = round(src / snk, 2) if snk > 0 else None
            summary[cur] = {
                "total_sourced": src,
                "total_sunk": snk,
                "net_inflation": round(src - snk, 2),
                "source_to_sink_ratio": ratio,
            }
        return summary

    def build_report(
        self,
        funnel_steps: List[str] | None = None,
        retention_days: Iterable[int] = (1, 3, 7),
    ) -> Dict[str, Any]:
        return {
            "total_users": len(self.first_seen_day),
            "total_events": sum(self.event_counts.values()),
            "retention": self.compute_retention(retention_days),
            "funnel": self.compute_funnel(funnel_steps or []),
            "economy": self.economy_health(),
        }

    def export_json(
        self,
        funnel_steps: List[str] | None = None,
        retention_days: Iterable[int] = (1, 3, 7),
    ) -> str:
        return json.dumps(
            self.build_report(funnel_steps=funnel_steps, retention_days=retention_days),
            indent=2,
            ensure_ascii=False,
        )
