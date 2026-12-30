# -*- coding: utf-8 -*-
"""Bitable write-back: real Feishu adapter + a JSON-backed local simulation with the same interface."""
from __future__ import annotations

import copy
import json
import time
from pathlib import Path
from urllib.parse import quote as url_quote

from . import taxonomy


BITABLE_FIELD_NAMES = [
    "feedback_uid", "channel", "collected_at", "raw_text",
    "ai_problem_type", "ai_refund_risk", "ai_owner_team", "ai_group_id",
    "final_problem_type", "final_refund_risk", "final_owner_team", "final_group_id",
    "group_title", "ai_confidence", "ai_evidence_quote", "ai_evidence_verified",
    "ai_needs_human_review", "ai_review_reasons", "review_status", "reviewer",
    "reviewed_at", "correction_reason", "assignee", "process_status", "run_id",
    "created_at", "updated_at", "last_reminded_at",
]


def _text(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "是" if v else "否"
    if isinstance(v, float):
        return str(round(v, 2))
    if isinstance(v, list):
        parts = []
        for it in v:
            if isinstance(it, dict):
                parts.append(str(it.get("text") or it.get("name") or it.get("value") or ""))
            else:
                parts.append(str(it))
        return "".join(parts)
    return str(v)


def bitable_fields(row: dict) -> dict:
    """Flatten a feedback row to text fields so all can live in Feishu text cells."""
    out = {}
    for name in BITABLE_FIELD_NAMES:
        if name == "group_title":
            g = taxonomy.GROUPS.get(row.get("final_group_id") or "")
            out[name] = g["title"] if g else ""
        elif name in ("ai_evidence_verified", "ai_needs_human_review"):
            out[name] = "是" if row.get(name) else "否"
        elif name == "ai_confidence":
            v = row.get(name)
            out[name] = "" if v is None else str(round(float(v), 2))
        else:
            out[name] = _text(row.get(name))
    return out


def fields_match(existing: dict, desired: dict) -> bool:
    for k, v in desired.items():
        ev = _text(existing.get(k))
        if str(ev) != str(v):
            return False
    return True


class BitableError(RuntimeError):
    pass


class RetryableBitableError(BitableError):
    pass


class SimulatedBitable:
    """JSON stand-in for one Feishu Bitable table: {seq, records: {feedback_uid: {record_id, fields}}}."""
    name = "simulated-bitable"

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> dict:
        if not self.path.exists():
            return {"seq": 0, "records": {}}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self, data: dict):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def load_index(self) -> dict:
        data = self._load()
        return {uid: {"record_id": rec["record_id"], "fields": dict(rec["fields"])}
                for uid, rec in data["records"].items()}

    def create(self, fields: dict) -> str:
        uid = str(fields.get("feedback_uid", "")).strip()
        if not uid:
            raise BitableError("create 需要 feedback_uid")
        data = self._load()
        if uid in data["records"]:
            raise BitableError("模拟表已有该 feedback_uid: " + uid)
        data["seq"] = int(data.get("seq", 0)) + 1
        rec_id = "rec%06d" % data["seq"]
        data["records"][uid] = {"record_id": rec_id, "fields": dict(fields)}
        self._save(data)
        return rec_id

    def update(self, record_id: str, fields: dict) -> str:
        data = self._load()
        for uid, rec in data["records"].items():
            if rec["record_id"] == record_id:
                rec["fields"] = dict(fields)
                self._save(data)
                return record_id
        raise BitableError("模拟表找不到记录: " + str(record_id))


class FeishuBitableBackend:
    """Minimal real Feishu Bitable records adapter (tenant token + list/create/update).
    Credentials come only from environment / local .env. See w3/README.md for setup.
    """
    name = "feishu-bitable"

    def __init__(self, api_base: str, app_id: str, app_secret: str, app_token: str,
                 table_id: str, timeout: float = 20, session=None):
        missing = [name for name, v in [("FEISHU_APP_ID", app_id), ("FEISHU_APP_SECRET", app_secret),
                                         ("FEISHU_BITABLE_APP_TOKEN", app_token),
                                         ("FEISHU_BITABLE_TABLE_ID", table_id)] if not v]
        if missing:
            raise BitableError("未配置飞书参数: " + ", ".join(missing))
        self.api_base = api_base.rstrip("/")
        self.app_id = app_id
        self.app_secret = app_secret
        self.app_token = app_token
        self.table_id = table_id
        self.timeout = timeout
        if session is None:
            import requests
            session = requests.Session()
        self.session = session
        self._token = None
        self._token_deadline = 0.0
        self.records_url = (self.api_base + "/bitable/v1/apps/" + self.app_token +
                            "/tables/" + self.table_id + "/records")
        self.token_url = self.api_base + "/auth/v3/tenant_access_token/internal"

    def _request(self, method: str, url: str, *, auth: bool = True, body: dict | None = None,
                 params: dict | None = None) -> dict:
        for token_try in range(2):
            headers = {"Content-Type": "application/json; charset=utf-8"}
            if auth:
                headers["Authorization"] = "Bearer " + self._tenant_token()
            try:
                resp = self.session.request(method, url, headers=headers, params=params,
                                            json=body, timeout=self.timeout)
            except Exception as e:
                raise RetryableBitableError("飞书请求异常: %s: %s" % (type(e).__name__, e)) from e
            if resp.status_code == 429 or resp.status_code >= 500:
                raise RetryableBitableError("飞书暂时不可用 HTTP %s" % resp.status_code)
            try:
                data = resp.json()
            except Exception as e:
                raise BitableError("飞书返回非 JSON: %s" % e) from e
            code = data.get("code", 0) if isinstance(data, dict) else 0
            if auth and (resp.status_code == 401 or code in (99991661, 99991663, 99991664)) and token_try == 0:
                self._token = None
                self._token_deadline = 0.0
                continue
            if resp.status_code >= 400 or (code not in (0, None)):
                raise BitableError("飞书错误 HTTP %s code=%s msg=%s" % (resp.status_code, code, data.get("msg")))
            return data
        raise BitableError("飞书 token 重试后仍失败")

    def _tenant_token(self) -> str:
        if self._token and time.time() < self._token_deadline - 60:
            return self._token
        data = self._request("POST", self.token_url, auth=False,
                             body={"app_id": self.app_id, "app_secret": self.app_secret})
        token = data.get("tenant_access_token") or (data.get("data") or {}).get("tenant_access_token")
        if not token:
            raise BitableError("飞书 token 响应无 tenant_access_token")
        self._token = token
        self._token_deadline = time.time() + int(data.get("expire") or 7200)
        return token

    def load_index(self) -> dict:
        out = {}
        page_token = None
        while True:
            params = {"page_size": 500}
            if page_token:
                params["page_token"] = page_token
            data = self._request("GET", self.records_url, params=params)
            inner = data.get("data") or {}
            for item in inner.get("items") or []:
                fields = item.get("fields") or {}
                uid = _text(fields.get("feedback_uid")).strip()
                if not uid:
                    continue
                out[uid] = {"record_id": item.get("record_id") or item.get("id"),
                            "fields": {k: _text(v) for k, v in fields.items()}}
            if not inner.get("has_more"):
                break
            page_token = inner.get("page_token")
            if not page_token:
                break
        return out

    def create(self, fields: dict) -> str:
        data = self._request("POST", self.records_url, body={"fields": fields})
        rec = (data.get("data") or {}).get("record") or {}
        rid = rec.get("record_id") or rec.get("id")
        if not rid:
            raise BitableError("飞书 create 响应缺 record_id")
        return rid

    def update(self, record_id: str, fields: dict) -> str:
        url = self.records_url + "/" + url_quote(str(record_id), safe="")
        data = self._request("PUT", url, body={"fields": fields})
        rec = (data.get("data") or {}).get("record") or {}
        return rec.get("record_id") or rec.get("id") or record_id
