# -*- coding: utf-8 -*-
"""Shared taxonomy. Source of truth is the W1 data module; no duplicate enums."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))
import w1_data as w1  # noqa: E402


TYPES = list(w1.TYPES)                 # (code, name, definition, examples, confusions, common_team)
TYPE_NAMES = [t[1] for t in TYPES]
RISKS = list(w1.RISKS)                 # (name, rule, examples, decision)
RISK_NAMES = [r[0] for r in RISKS]
OWNER_RULES = list(w1.OWNER_RULES)     # entries used for rule documentation
OWNER_NAMES = ["产品", "运营", "客服", "销售", "待确认"]
CHANNELS = dict(w1.CHANNELS)           # APP/CS/COM/SAL -> display name
CHANNEL_NAMES = list(CHANNELS.values())
GROUPS = {g[0]: {"group_id": g[0], "title": g[1], "problem_type": g[2],
                 "owner_team": g[3], "description": g[4]} for g in w1.GROUPS}
EVAL = list(w1.EVAL)
DEV = list(w1.DEV)
GOLD_BY_UID = {row["uid"]: row for row in (EVAL + DEV)}

assert len(TYPE_NAMES) == 7 and len(GROUPS) == 31


def group_info(group_id: str) -> dict | None:
    return GROUPS.get(group_id)


def type_definition(problem_type: str) -> dict | None:
    for row in TYPES:
        if row[1] == problem_type:
            return {"code": row[0], "name": row[1], "definition": row[2],
                    "examples": row[3], "confusions": row[4], "common_team": row[5]}
    return None
