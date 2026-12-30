# -*- coding: utf-8 -*-
"""SQLite canonical state for W3 (AI suggestion, human final, audit trail, exceptions, reminders)."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional

from . import taxonomy


SCHEMA = """
CREATE TABLE IF NOT EXISTS groups (
    group_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    problem_type TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    description TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS feedback (
    feedback_uid TEXT PRIMARY KEY,
    channel TEXT NOT NULL,
    collected_at TEXT NOT NULL DEFAULT '',
    raw_text TEXT NOT NULL,
    ai_problem_type TEXT, ai_refund_risk TEXT, ai_owner_team TEXT, ai_group_id TEXT,
    ai_confidence REAL, ai_evidence_quote TEXT, ai_evidence_verified INTEGER,
    ai_needs_human_review INTEGER, ai_review_reasons TEXT,
    final_problem_type TEXT, final_refund_risk TEXT, final_owner_team TEXT, final_group_id TEXT,
    review_status TEXT NOT NULL DEFAULT '待复核',
    reviewer TEXT, reviewed_at TEXT, correction_reason TEXT,
    assignee TEXT NOT NULL DEFAULT '',
    process_status TEXT NOT NULL DEFAULT '待处理',
    run_id TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    last_reminded_at TEXT, bitable_record_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_feedback_process ON feedback(process_status);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feedback_uid TEXT NOT NULL,
    at TEXT NOT NULL,
    operator TEXT NOT NULL,
    action TEXT NOT NULL,
    field_name TEXT,
    old_value TEXT,
    new_value TEXT,
    reason TEXT
);
CREATE TABLE IF NOT EXISTS group_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feedback_uid TEXT NOT NULL,
    at TEXT NOT NULL,
    action TEXT NOT NULL,
    from_group_id TEXT,
    to_group_id TEXT,
    operator TEXT NOT NULL,
    reason TEXT
);
CREATE TABLE IF NOT EXISTS exceptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feedback_uid TEXT,
    kind TEXT NOT NULL,
    stage TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    payload_json TEXT,
    attempts INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'open',
    run_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    resolved_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_exceptions_open ON exceptions(status, feedback_uid);
CREATE TABLE IF NOT EXISTS reminders (
    slot_key TEXT NOT NULL,
    feedback_uid TEXT NOT NULL,
    sent_at TEXT NOT NULL,
    channel TEXT NOT NULL,
    PRIMARY KEY (slot_key, feedback_uid)
);
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT,
    finished_at TEXT,
    predictor TEXT,
    report_json TEXT
);
"""


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.seed_groups()

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass

    # ---------- groups ----------
    def seed_groups(self):
        with self.conn:
            for gid, g in taxonomy.GROUPS.items():
                self.conn.execute(
                    """INSERT INTO groups(group_id,title,problem_type,owner_team,description,active)
                       VALUES(?,?,?,?,?,1)
                       ON CONFLICT(group_id) DO UPDATE SET
                         title=excluded.title, problem_type=excluded.problem_type,
                         owner_team=excluded.owner_team, description=excluded.description""",
                    (gid, g["title"], g["problem_type"], g["owner_team"], g["description"]),
                )

    def list_groups(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM groups ORDER BY group_id").fetchall()]

    def get_group(self, gid: str) -> Optional[dict]:
        row = self.conn.execute("SELECT * FROM groups WHERE group_id=?", (gid,)).fetchone()
        return dict(row) if row else None

    def set_group_active(self, gid: str, active: bool):
        with self.conn:
            self.conn.execute("UPDATE groups SET active=? WHERE group_id=?", (1 if active else 0, gid))

    # ---------- feedback queries ----------
    def list_feedback(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM feedback ORDER BY feedback_uid").fetchall()]

    def get_feedback(self, uid: str) -> Optional[dict]:
        row = self.conn.execute("SELECT * FROM feedback WHERE feedback_uid=?", (uid,)).fetchone()
        return dict(row) if row else None

    def set_bitable_record_id(self, uid: str, record_id: str):
        with self.conn:
            self.conn.execute("UPDATE feedback SET bitable_record_id=? WHERE feedback_uid=?", (record_id, uid))

    # ---------- audit helpers ----------
    def _audit(self, uid, at, operator, action, field_name=None, old_value=None, new_value=None, reason=None):
        self.conn.execute(
            "INSERT INTO audit_log(feedback_uid,at,operator,action,field_name,old_value,new_value,reason) VALUES(?,?,?,?,?,?,?,?)",
            (uid, at, operator, action, field_name, None if old_value is None else str(old_value),
             None if new_value is None else str(new_value), reason),
        )

    def list_audit(self, uid: str) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM audit_log WHERE feedback_uid=? ORDER BY id", (uid,)).fetchall()]

    def list_group_history(self, uid: str) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM group_history WHERE feedback_uid=? ORDER BY id", (uid,)).fetchall()]

    # ---------- AI upsert ----------
    @staticmethod
    def _ai_state(ai: dict):
        return (
            ai["problem_type"], ai["refund_risk"], ai["owner_team"], ai["group_id"],
            float(ai["confidence"]), ai["evidence_quote"], int(bool(ai["evidence_verified"])),
            int(bool(ai["needs_human_review"])), "；".join(ai.get("review_reasons") or []),
        )

    def upsert_ai_result(self, item: dict, ai: dict, *, now_iso: str, run_id: str) -> dict:
        """Insert or update by feedback_uid. Keeps AI raw, human final, and audit history separate."""
        uid = item["feedback_uid"]
        new_ai = self._ai_state(ai)
        new_four = (ai["problem_type"], ai["refund_risk"], ai["owner_team"], ai["group_id"])
        with self.conn:
            row = self.conn.execute("SELECT * FROM feedback WHERE feedback_uid=?", (uid,)).fetchone()
            if row is None:
                self.conn.execute(
                    """INSERT INTO feedback(
                        feedback_uid,channel,collected_at,raw_text,
                        ai_problem_type,ai_refund_risk,ai_owner_team,ai_group_id,ai_confidence,
                        ai_evidence_quote,ai_evidence_verified,ai_needs_human_review,ai_review_reasons,
                        final_problem_type,final_refund_risk,final_owner_team,final_group_id,
                        review_status,assignee,process_status,run_id,created_at,updated_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (uid, item["channel"], item.get("collected_at", ""), item["raw_text"],
                     new_ai[0], new_ai[1], new_ai[2], new_ai[3], new_ai[4], new_ai[5], new_ai[6], new_ai[7], new_ai[8],
                     new_four[0], new_four[1], new_four[2], new_four[3],
                     "待复核" if ai["needs_human_review"] else "已确认", "", "待处理", run_id, now_iso, now_iso),
                )
                return {"action": "inserted", "changed_fields": [], "review_status": "待复核" if ai["needs_human_review"] else "已确认"}
            old_ai = (
                row["ai_problem_type"], row["ai_refund_risk"], row["ai_owner_team"], row["ai_group_id"],
                row["ai_confidence"], row["ai_evidence_quote"], int(row["ai_evidence_verified"] or 0),
                int(row["ai_needs_human_review"] or 0), row["ai_review_reasons"] or "",
            )
            old_four = (row["final_problem_type"], row["final_refund_risk"], row["final_owner_team"], row["final_group_id"])
            old_ai_four = old_ai[:4]
            changed_ai = [name for name, a, b in zip(
                ["ai_problem_type", "ai_refund_risk", "ai_owner_team", "ai_group_id", "ai_confidence",
                 "ai_evidence_quote", "ai_evidence_verified", "ai_needs_human_review", "ai_review_reasons"],
                old_ai, new_ai) if a != b]
            if not changed_ai:
                # A pure replay must be a true no-op: no run_id/updated_at churn, otherwise every
                # rerun would look "changed" to the Bitable sync and rewrite all 120 rows.
                source_changed = (
                    row["channel"] != item["channel"]
                    or (row["collected_at"] or "") != (item.get("collected_at") or "")
                    or row["raw_text"] != item["raw_text"]
                )
                if source_changed:
                    self.conn.execute(
                        """UPDATE feedback SET channel=?,collected_at=?,raw_text=?,run_id=?,updated_at=? WHERE feedback_uid=?""",
                        (item["channel"], item.get("collected_at", ""), item["raw_text"], run_id, now_iso, uid),
                    )
                return {"action": "unchanged", "changed_fields": [], "review_status": row["review_status"]}
            for name, a, b in zip(
                ["ai_problem_type", "ai_refund_risk", "ai_owner_team", "ai_group_id", "ai_confidence",
                 "ai_evidence_quote", "ai_evidence_verified", "ai_needs_human_review", "ai_review_reasons"],
                old_ai, new_ai):
                if a != b:
                    self._audit(uid, now_iso, "system", "ai_refreshed", name, a, b, None)
            human_modified = (row["review_status"] == "已修改") or (old_four != old_ai_four)
            if human_modified:
                final = old_four
                status = "待复核"
            else:
                final = new_four
                status = "待复核" if ai["needs_human_review"] else "已确认"
            self.conn.execute(
                """UPDATE feedback SET channel=?,collected_at=?,raw_text=?,
                    ai_problem_type=?,ai_refund_risk=?,ai_owner_team=?,ai_group_id=?,ai_confidence=?,
                    ai_evidence_quote=?,ai_evidence_verified=?,ai_needs_human_review=?,ai_review_reasons=?,
                    final_problem_type=?,final_refund_risk=?,final_owner_team=?,final_group_id=?,
                    review_status=?,run_id=?,updated_at=? WHERE feedback_uid=?""",
                (item["channel"], item.get("collected_at", ""), item["raw_text"], *new_ai,
                 final[0], final[1], final[2], final[3], status, run_id, now_iso, uid),
            )
            return {"action": "ai_refreshed", "changed_fields": changed_ai, "review_status": status}

    # ---------- manual review / process ----------
    def save_manual_review(self, uid: str, changed_final: dict, *, reviewer: str, reason: str, now_iso: str) -> dict:
        with self.conn:
            row = self.conn.execute("SELECT * FROM feedback WHERE feedback_uid=?", (uid,)).fetchone()
            if row is None:
                raise KeyError(uid)
            row = dict(row)
            actual = {k: v for k, v in changed_final.items() if v != row[k]}
            ai_four = (row["ai_problem_type"], row["ai_refund_risk"], row["ai_owner_team"], row["ai_group_id"])
            final_four = (row["final_problem_type"], row["final_refund_risk"], row["final_owner_team"], row["final_group_id"])
            if actual:
                for field, new in actual.items():
                    self._audit(uid, now_iso, reviewer, "manual_edit", field, row[field], new, reason)
                    if field == "final_group_id":
                        self.conn.execute(
                            "INSERT INTO group_history(feedback_uid,at,action,from_group_id,to_group_id,operator,reason) VALUES(?,?,?,?,?,?,?)",
                            (uid, now_iso, "move", row["final_group_id"], new, reviewer, reason),
                        )
                sets = ", ".join(f"{k}=?" for k in actual)
                self.conn.execute(
                    f"UPDATE feedback SET {sets}, review_status=?, reviewer=?, reviewed_at=?, correction_reason=?, updated_at=? WHERE feedback_uid=?",
                    (*actual.values(), "已修改", reviewer, now_iso, reason, now_iso, uid),
                )
                return {"action": "modified", "changed_fields": sorted(actual), "review_status": "已修改"}
            already_modified = final_four != ai_four
            new_status = "已修改" if already_modified or row["review_status"] == "已修改" else "已确认"
            self._audit(uid, now_iso, reviewer, "review_confirmed", "review_status", row["review_status"], new_status, reason)
            self.conn.execute(
                "UPDATE feedback SET review_status=?, reviewer=?, reviewed_at=?, correction_reason=?, updated_at=? WHERE feedback_uid=?",
                (new_status, reviewer, now_iso, reason, now_iso, uid),
            )
            return {"action": "confirmed", "changed_fields": [], "review_status": new_status}

    def update_process_fields(self, uid: str, changes: dict, *, operator: str, now_iso: str) -> dict:
        with self.conn:
            row = self.conn.execute("SELECT * FROM feedback WHERE feedback_uid=?", (uid,)).fetchone()
            if row is None:
                raise KeyError(uid)
            row = dict(row)
            actual = {k: v for k, v in changes.items() if v != row[k]}
            if not actual:
                return {"action": "noop", "changed_fields": []}
            for field, new in actual.items():
                self._audit(uid, now_iso, operator, "process_update", field, row[field], new, None)
            sets = ", ".join(f"{k}=?" for k in actual)
            self.conn.execute(
                f"UPDATE feedback SET {sets}, updated_at=? WHERE feedback_uid=?",
                (*actual.values(), now_iso, uid),
            )
            return {"action": "updated", "changed_fields": sorted(actual)}

    # ---------- exceptions ----------
    def record_exception(self, *, feedback_uid, kind, stage, detail="", payload=None, attempts=1,
                         run_id=None, now_iso):
        import json
        payload_json = json.dumps(payload, ensure_ascii=False, default=str) if payload is not None else None
        with self.conn:
            existing = self.conn.execute(
                "SELECT id FROM exceptions WHERE feedback_uid IS ? AND kind=? AND status='open' ORDER BY id DESC LIMIT 1",
                (feedback_uid, kind),
            ).fetchone()
            if existing:
                self.conn.execute(
                    "UPDATE exceptions SET stage=?, detail=?, payload_json=?, attempts=?, run_id=?, updated_at=? WHERE id=?",
                    (stage, detail, payload_json, attempts, run_id, now_iso, existing["id"]),
                )
                return existing["id"]
            cur = self.conn.execute(
                """INSERT INTO exceptions(feedback_uid,kind,stage,detail,payload_json,attempts,status,run_id,created_at,updated_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (feedback_uid, kind, stage, detail, payload_json, attempts, "open", run_id, now_iso, now_iso),
            )
            return cur.lastrowid

    def resolve_exceptions(self, feedback_uid: str, kinds=None, *, now_iso: str) -> int:
        with self.conn:
            if kinds:
                ph = ",".join("?" for _ in kinds)
                cur = self.conn.execute(
                    f"UPDATE exceptions SET status='resolved', resolved_at=?, updated_at=? WHERE feedback_uid=? AND status='open' AND kind IN ({ph})",
                    (now_iso, now_iso, feedback_uid, *kinds),
                )
            else:
                cur = self.conn.execute(
                    "UPDATE exceptions SET status='resolved', resolved_at=?, updated_at=? WHERE feedback_uid=? AND status='open'",
                    (now_iso, now_iso, feedback_uid),
                )
            return cur.rowcount

    def list_exceptions(self, status: str | None = None) -> list[dict]:
        if status:
            rows = self.conn.execute("SELECT * FROM exceptions WHERE status=? ORDER BY id", (status,)).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM exceptions ORDER BY id").fetchall()
        return [dict(r) for r in rows]

    # ---------- reminders ----------
    def reminder_candidates(self, slot_start_utc_iso: str) -> list[dict]:
        rows = self.conn.execute(
            """SELECT * FROM feedback WHERE process_status IN ('待处理','处理中')
               AND (last_reminded_at IS NULL OR last_reminded_at < ?)""",
            (slot_start_utc_iso,),
        ).fetchall()
        rank = {"高": 0, "中": 1, "低": 2}
        return sorted([dict(r) for r in rows],
                      key=lambda r: (rank.get(r["final_refund_risk"], 9), r["collected_at"] or "", r["feedback_uid"]))

    def mark_reminded(self, uids: list[str], *, slot_key: str, now_iso: str, channel: str):
        with self.conn:
            for uid in uids:
                self.conn.execute(
                    "INSERT OR IGNORE INTO reminders(slot_key,feedback_uid,sent_at,channel) VALUES(?,?,?,?)",
                    (slot_key, uid, now_iso, channel),
                )
                self.conn.execute("UPDATE feedback SET last_reminded_at=? WHERE feedback_uid=?", (now_iso, uid))

    # ---------- runs ----------
    def save_run(self, run_id: str, started_at: str, finished_at: str, predictor: str, report: dict):
        import json
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO runs(run_id,started_at,finished_at,predictor,report_json) VALUES(?,?,?,?,?)",
                (run_id, started_at, finished_at, predictor, json.dumps(report, ensure_ascii=False, default=str)),
            )
