from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import json
import time
from .core import LiveOpsAggregator, TelemetryEvent


@dataclass
class BatchPayload:
    """Standardized payload received from Web (fetch/sendBeacon) or Mobile (offline queue flush)."""
    platform: str  # "web" | "ios" | "android" | "unity" | "godot" | "unreal"
    app_version: str = "0.1.0"
    device_id: Optional[str] = None
    sent_at: int = field(default_factory=lambda: int(time.time()))
    events: List[Dict[str, Any]] = field(default_factory=list)


def _parse_props_json(value: Any) -> Dict[str, Any]:
    """Decodes props sent as a JSON string: Unity's JsonUtility cannot serialize dictionaries.

    A malformed string is kept under "_invalid_props_json" so one bad event does not reject the batch.
    """
    if not value:
        return {}
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        parsed = None
    return parsed if isinstance(parsed, dict) else {"_invalid_props_json": value}


def normalize_client_event(
    raw: Dict[str, Any],
    platform: str,
    app_version: str,
    fallback_ts: int,
) -> TelemetryEvent:
    """Normalizes events from Web/Mobile SDKs or Unreal/Godot/Unity clients."""
    user_id = str(
        raw.get("user_id")
        or raw.get("player_id")
        or raw.get("anon_id")
        or raw.get("device_id")
        or "anonymous"
    )
    event_name = str(raw.get("event_name") or raw.get("name") or "custom_event")
    ts_raw = raw.get("timestamp", raw.get("ts", fallback_ts))
    # Support millisecond timestamps common in JS/Web/Mobile clients
    ts = int(ts_raw)
    if ts > 10_000_000_000:
        ts = ts // 1000

    props = dict(
        raw.get("props")
        or raw.get("properties")
        or raw.get("payload")
        or _parse_props_json(raw.get("props_json"))
    )
    props.setdefault("_platform", platform)
    props.setdefault("_app_version", app_version)
    return TelemetryEvent(user_id=user_id, event_name=event_name, timestamp=ts, props=props)


def ingest_web_mobile_batch(
    aggregator: LiveOpsAggregator,
    payload_dict: Dict[str, Any],
) -> Dict[str, Any]:
    """Ingests a JSON batch from a Web or Mobile endpoint and returns sync receipt."""
    batch = BatchPayload(
        platform=str(payload_dict.get("platform", "web")),
        app_version=str(payload_dict.get("app_version", "0.1.0")),
        device_id=payload_dict.get("device_id"),
        sent_at=int(payload_dict.get("sent_at", int(time.time()))),
        events=list(payload_dict.get("events") or []),
    )
    normalized = [
        normalize_client_event(ev, batch.platform, batch.app_version, batch.sent_at)
        for ev in batch.events
    ]
    ingested_count = aggregator.ingest(normalized)
    return {
        "status": "ok",
        "platform": batch.platform,
        "accepted": ingested_count,
        "server_ts": int(time.time()),
    }


def build_engine_event_contract() -> Dict[str, Any]:
    """Returns canonical telemetry schema shared across Unity, Godot, Unreal, Web, and Mobile."""
    return {
        "schema_version": "1.0",
        "required_fields": ["user_id", "event_name", "timestamp", "props"],
        "standard_events": {
            "session_start": {"props": ["session_id", "is_first_session"]},
            "level_start": {"props": ["step_id", "mode", "difficulty"]},
            "level_complete": {"props": ["step_id", "duration_sec", "stars"]},
            "currency_flow": {"props": ["currency", "amount", "reason"]},
        },
        "engines": {
            "unity": {
                "transport": "UnityWebRequest.Post (application/json)",
                "batch_interval_sec": 15,
                "offline_storage": "Application.persistentDataPath + '/telemetry_queue.jsonl'",
            },
            "godot": {
                "transport": "HTTPRequest node (GDScript 4.x)",
                "batch_interval_sec": 15,
                "offline_storage": "user://telemetry_queue.jsonl",
            },
            "unreal": {
                "transport": "FHttpModule::Get().CreateRequest() (C++)",
                "batch_interval_sec": 15,
                "offline_storage": "FPaths::ProjectSavedDir() / TEXT('Telemetry/queue.jsonl')",
            },
            "web": {
                "transport": "navigator.sendBeacon / fetch(keepalive=true)",
                "batch_interval_sec": 10,
                "offline_storage": "localStorage / IndexedDB",
            },
            "mobile": {
                "transport": "URLSession / OkHttp batched POST",
                "batch_interval_sec": 30,
                "offline_storage": "SQLite / App Documents queue",
            },
        },
    }


def export_engine_manifest(filepath: str) -> None:
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(build_engine_event_contract(), f, indent=2, ensure_ascii=False)
