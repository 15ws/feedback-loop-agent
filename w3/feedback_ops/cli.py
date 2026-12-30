# -*- coding: utf-8 -*-
"""CLI: python -m w3.feedback_ops.cli <init|run|review|update-process|remind|status>."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import traceback

from .config import load_settings
from .store import Store
from .dify_client import DifyAPIClient, StubDifyOracle
from .bitable import SimulatedBitable, FeishuBitableBackend
from .pipeline import (load_dataset_items, run_pipeline, summarize_state, review_record,
                       update_process_record, PROCESS_STATUSES)
from .reminders import CaptureNotifier, FeishuWebhookNotifier, remind_due
from .timeutil import parse_time, previous_slot, now_utc


def build_parser():
    p = argparse.ArgumentParser(prog="python -m w3.feedback_ops.cli",
                                description="FeedbackLoop W3 pipeline (offline-safe defaults; see .env.example)")
    p.add_argument("--env-file", default=None, help="default: w3/.env if exists")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create runtime DB and seed group dictionary")

    r = sub.add_parser("run", help="load feedback -> Dify/stub -> validate -> SQLite -> Bitable")
    r.add_argument("--dataset", choices=["eval", "dev", "all"], default="eval")
    r.add_argument("--limit", type=int, default=None)
    r.add_argument("--now", default=None, help="inject audit time, ISO (naive = Asia/Shanghai)")
    r.add_argument("--run-id", default=None)
    r.add_argument("--max-model-retries", type=int, default=2)
    r.add_argument("--max-write-retries", type=int, default=2)
    r.add_argument("--report", default=None, help="write JSON report to this path")

    rv = sub.add_parser("review", help="human review: confirm or change final labels with reason/audit")
    rv.add_argument("--uid", required=True)
    rv.add_argument("--reviewer", required=True)
    rv.add_argument("--reason", default="")
    rv.add_argument("--problem-type", choices=None, default=None)
    rv.add_argument("--refund-risk", default=None)
    rv.add_argument("--owner-team", default=None)
    rv.add_argument("--group-id", default=None)
    rv.add_argument("--now", default=None)
    rv.add_argument("--report", default=None)

    up = sub.add_parser("update-process", help="update process_status / assignee only")
    up.add_argument("--uid", required=True)
    up.add_argument("--process-status", choices=list(PROCESS_STATUSES), default=None)
    up.add_argument("--assignee", default=None)
    up.add_argument("--operator", default="人工（CLI）")
    up.add_argument("--now", default=None)
    up.add_argument("--report", default=None)

    rm = sub.add_parser("remind", help="send due reminder for one slot (default: most recent 09:30/17:30)")
    rm.add_argument("--slot", default=None, help="slot start ISO; default previous 09:30/17:30 boundary")
    rm.add_argument("--now", default=None)
    rm.add_argument("--dry-run", action="store_true")
    rm.add_argument("--display-limit", type=int, default=8)
    rm.add_argument("--message-out", default=None)
    rm.add_argument("--report", default=None)

    st = sub.add_parser("status", help="print DB state summary + open exception queue")
    st.add_argument("--report", default=None)
    return p


def _emit(payload, report_path=None):
    text = json.dumps(payload, ensure_ascii=False, indent=2, default=str)
    print(text)
    if report_path:
        pat = Path(report_path)
        pat.parent.mkdir(parents=True, exist_ok=True)
        pat.write_text(text + "\n", encoding="utf-8")


def _dt(value):
    return parse_time(value) if value else now_utc()


def _make_predictor(settings):
    if settings.dify_mode == "api":
        return DifyAPIClient(settings.dify_api_base, settings.dify_api_key, settings.dify_user,
                             settings.dify_timeout)
    if settings.dify_mode == "stub":
        return StubDifyOracle()
    raise ValueError("W3_DIFY_MODE 必须是 stub 或 api")


def _make_bitable(settings):
    if settings.bitable_mode == "sim":
        return SimulatedBitable(settings.sim_bitable_path)
    if settings.bitable_mode == "feishu":
        return FeishuBitableBackend(settings.feishu_api_base, settings.feishu_app_id, settings.feishu_app_secret,
                                    settings.feishu_bitable_app_token, settings.feishu_bitable_table_id,
                                    settings.feishu_timeout)
    if settings.bitable_mode == "none":
        return None
    raise ValueError("W3_BITABLE_MODE 必须是 sim、feishu 或 none")


def _make_notifier(settings, dry_run):
    if dry_run:
        return CaptureNotifier(None)  # not called, only to satisfy remind_due signature
    if settings.webhook_mode == "capture":
        return CaptureNotifier(settings.reminder_capture_path)
    if settings.webhook_mode == "feishu":
        return FeishuWebhookNotifier(settings.feishu_webhook_url, settings.feishu_webhook_secret,
                                     settings.feishu_timeout)
    raise ValueError("W3_WEBHOOK_MODE 必须是 capture 或 feishu")


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    args = build_parser().parse_args(argv)
    settings = load_settings(args.env_file)
    try:
        if args.command == "init":
            store = Store(settings.db_path)
            out = {"db_path": str(settings.db_path), "groups": len(store.list_groups()),
                   "feedback_count": len(store.list_feedback())}
            store.close()
            _emit(out)
            return 0
        if args.command == "run":
            store = Store(settings.db_path)
            try:
                names = {"eval": ["评测集_120"], "dev": ["开发集_20"], "all": ["评测集_120", "开发集_20"]}
                items = []
                for sheet in names[args.dataset]:
                    items.extend(load_dataset_items(settings.data_path, sheet))
                if args.limit is not None:
                    items = items[:args.limit]
                predictor = _make_predictor(settings)
                bitable = _make_bitable(settings)
                now_dt = _dt(args.now)
                report = run_pipeline(store, predictor, items, now_dt=now_dt, run_id=args.run_id,
                                      max_model_retries=args.max_model_retries,
                                      bitable=bitable, max_write_retries=args.max_write_retries)
                _emit(report, args.report)
                return 0
            finally:
                store.close()
        if args.command == "review":
            store = Store(settings.db_path)
            try:
                changes = {}
                if args.problem_type is not None:
                    changes["problem_type"] = args.problem_type
                if args.refund_risk is not None:
                    changes["refund_risk"] = args.refund_risk
                if args.owner_team is not None:
                    changes["owner_team"] = args.owner_team
                if args.group_id is not None:
                    changes["group_id"] = args.group_id
                result = review_record(store, _make_bitable(settings), args.uid, reviewer=args.reviewer,
                                       reason=args.reason, changes=changes, now_dt=_dt(args.now))
                _emit(result, args.report)
                return 0
            finally:
                store.close()
        if args.command == "update-process":
            store = Store(settings.db_path)
            try:
                if args.process_status is None and args.assignee is None:
                    raise ValueError("至少提供 --process-status 或 --assignee")
                result = update_process_record(store, _make_bitable(settings), args.uid,
                                               process_status=args.process_status,
                                               assignee=args.assignee, operator=args.operator,
                                               now_dt=_dt(args.now))
                _emit(result, args.report)
                return 0
            finally:
                store.close()
        if args.command == "remind":
            store = Store(settings.db_path)
            try:
                now_dt = _dt(args.now)
                slot_dt = parse_time(args.slot) if args.slot else previous_slot(now_dt)
                notifier = _make_notifier(settings, args.dry_run)
                result = remind_due(store, notifier, slot_dt, now_dt, dry_run=args.dry_run,
                                    display_limit=args.display_limit)
                if args.message_out:
                    pth = Path(args.message_out)
                    pth.parent.mkdir(parents=True, exist_ok=True)
                    pth.write_text(result.get("text") or "", encoding="utf-8")
                _emit(result, args.report)
                return 0
            finally:
                store.close()
        if args.command == "status":
            store = Store(settings.db_path)
            try:
                summary = summarize_state(store)
                _emit({"db_path": str(settings.db_path), **summary}, args.report)
                return 0
            finally:
                store.close()
        raise ValueError("未知命令")
    except Exception as e:
        print("ERROR: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        if os.environ.get("W3_DEBUG"):
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
