# -*- coding: utf-8 -*-
"""Dify workflow client plus an explicitly-labeled offline oracle stub."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from . import taxonomy

ROOT = taxonomy.ROOT
PARSE_CODE = ROOT / "w2" / "dify" / "code" / "parse_validate_v1.py"


class DifyError(RuntimeError):
    pass


class DifyAPIClient:
    name = "dify-api"

    def __init__(self, api_base: str, api_key: str, user: str = "feedback-pm-local",
                 timeout: float = 120, session=None):
        if not api_key:
            raise DifyError("DIFY_API_KEY 未配置；不能使用 W3_DIFY_MODE=api")
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self.user = user
        self.timeout = timeout
        if session is None:
            import requests
            session = requests.Session()
        self.session = session

    def _url(self):
        # Docs default base is https://api.dify.ai/v1; accept either with or without /v1.
        return self.api_base + ("/workflows/run" if self.api_base.endswith("/v1") else "/v1/workflows/run")

    def run_workflow(self, inputs: dict) -> dict:
        try:
            resp = self.session.request(
                "POST", self._url(),
                json={"inputs": inputs, "response_mode": "blocking", "user": self.user},
                headers={"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"},
                timeout=self.timeout,
            )
        except Exception as e:
            raise DifyError("Dify 请求失败: %s: %s" % (type(e).__name__, e)) from e
        if resp.status_code != 200:
            raise DifyError("Dify HTTP %s: %s" % (resp.status_code, resp.text[:500]))
        try:
            payload = resp.json()
        except Exception as e:
            raise DifyError("Dify 返回非 JSON: %s" % e) from e
        data = payload.get("data") or {}
        if data.get("status") != "succeeded":
            raise DifyError("Dify 工作流未成功: status=%r error=%r" % (data.get("status"), payload.get("error") or payload.get("message")))
        outputs = data.get("outputs")
        if not isinstance(outputs, dict) or not outputs:
            raise DifyError("Dify 返回缺少 outputs")
        return outputs


def _load_parse_module():
    spec = importlib.util.spec_from_file_location("w3_embedded_w2_parse_validate", PARSE_CODE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class StubDifyOracle:
    """Offline plumbing stub: wraps W1 gold labels as simulated AI output.

    NOT a model. Never report its metrics as model accuracy or real Dify output.
    """
    name = "stub-gold-oracle"

    def __init__(self, confidence: float = 0.93):
        self.confidence = confidence
        self.parse_mod = _load_parse_module()
        self.calls: list[dict] = []

    def run_workflow(self, inputs: dict) -> dict:
        uid = str(inputs.get("feedback_uid", "")).strip()
        channel = str(inputs.get("channel", "")).strip()
        raw = str(inputs.get("raw_text", ""))
        self.calls.append(dict(inputs))
        g = taxonomy.GOLD_BY_UID.get(uid)
        if g is None:
            raise DifyError("stub oracle 没有该 feedback_uid 的 gold: %r" % uid)
        quote = raw[:80]
        model_output = {
            "problem_type": g["typ"], "refund_risk": g["risk"], "owner_team": g["owner"],
            "group_id": g["gid"], "confidence": self.confidence,
            "evidence_quote": quote, "needs_human_review": False, "review_reasons": [],
        }
        return self.parse_mod.main(json.dumps(model_output, ensure_ascii=False), uid, channel, raw)
