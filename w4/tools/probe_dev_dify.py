"""Run the real, unchanged Dify v1.0 workflow on the 20 DEV feedback items.

This is a W4 *rule retest probe*, not a replacement for the official 120-item
EVAL score and not a prompt-v1.1 model rerun.  The outputs are saved verbatim
to ``w4/results/dev20_dify_v1.0.json`` for a separate before/after rule check.

Usage (from the project root, with w3/.env configured for Dify API):
    python -X utf8 w4/tools/probe_dev_dify.py
    python -X utf8 w4/tools/probe_dev_dify.py --limit 3
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from w1_data import CHANNELS, DEV  # noqa: E402
from w3.feedback_ops.config import load_settings  # noqa: E402
from w3.feedback_ops.dify_client import DifyAPIClient, DifyError  # noqa: E402

DEFAULT_OUT = ROOT / "w4" / "results" / "dev20_dify_v1.0.json"


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--limit", type=int, default=0, help="0 means all 20")
    parser.add_argument("--max-retries", type=int, default=2)
    args = parser.parse_args()
    out_path = Path(args.out)
    items = DEV[: args.limit] if args.limit else list(DEV)
    settings = load_settings()
    client = DifyAPIClient(
        settings.dify_api_base,
        settings.dify_api_key,
        settings.dify_user,
        timeout=settings.dify_timeout,
    )
    probe = {
        "probe": "dev20_dify_v1.0",
        "purpose": "out-of-sample rule check only; official score stays EVAL 120",
        "dify_base": settings.dify_api_base,
        "started_at": now_iso(),
        "finished_at": None,
        "count": 0,
        "items": [],
    }
    for idx, item in enumerate(items, 1):
        uid = item["uid"]
        channel = CHANNELS[uid.split("-")[0]]
        inputs = {"feedback_uid": uid, "channel": channel, "raw_text": item["text"]}
        attempts = []
        outputs = None
        for attempt in range(args.max_retries + 2):
            t0 = time.perf_counter()
            try:
                outputs = client.run_workflow(inputs)
                attempts.append(
                    {
                        "attempt": attempt + 1,
                        "ok": True,
                        "latency_seconds": round(time.perf_counter() - t0, 2),
                    }
                )
                break
            except DifyError as exc:
                attempts.append(
                    {
                        "attempt": attempt + 1,
                        "ok": False,
                        "latency_seconds": round(time.perf_counter() - t0, 2),
                        "error": str(exc)[:500],
                    }
                )
                if attempt < args.max_retries + 1:
                    time.sleep(1.5)
        probe["items"].append(
            {
                "uid": uid,
                "channel": channel,
                "raw_text": item["text"],
                "attempts": attempts,
                "outputs": outputs,
                "retrieved_at": now_iso(),
            }
        )
        probe["count"] = len(probe["items"])
        print(
            "[%02d/%02d] %s %s"
            % (idx, len(items), uid, "ok" if outputs else "FAILED"),
            flush=True,
        )
    probe["finished_at"] = now_iso()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(probe, ensure_ascii=False, indent=2), encoding="utf-8")
    failed = [x["uid"] for x in probe["items"] if not x["outputs"]]
    print("wrote", out_path, "count", probe["count"], "failed", len(failed), failed, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
