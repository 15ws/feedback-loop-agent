# -*- coding: utf-8 -*-
import copy
import json
from pathlib import Path
import shutil
import uuid

import pytest

from w3.feedback_ops import taxonomy
from w3.feedback_ops.bitable import (SimulatedBitable, fields_match, bitable_fields)
from w3.feedback_ops.dify_client import DifyAPIClient, DifyError, StubDifyOracle
from w3.feedback_ops.pipeline import (load_dataset_items, validate_source_item, validate_ai_output,
                                      ValidationProblem, run_pipeline, sync_to_bitable, review_record,
                                      update_process_record, summarize_state)
from w3.feedback_ops.reminders import (CaptureNotifier, FeishuWebhookNotifier, ReminderError,
                                       build_reminder_message, remind_due)
from w3.feedback_ops.store import Store
from w3.feedback_ops.timeutil import parse_time, utc_iso

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "05_模拟反馈数据集_v1.0.xlsx"
STUB = StubDifyOracle()


@pytest.fixture
def work():
    """Workspace-local scratch dir (pytest's default work hits a host ACL issue here)."""
    base = Path(__file__).resolve().parent / "_work"
    base.mkdir(parents=True, exist_ok=True)
    d = base / uuid.uuid4().hex[:10]
    d.mkdir()
    yield d
    shutil.rmtree(d, ignore_errors=True)



def new_store(work, name="test.sqlite3"):
    return Store(work / name)


def by_uid(items, uid):
    return next(i for i in items if i["feedback_uid"] == uid)


def good_output(item):
    return STUB.run_workflow({"feedback_uid": item["feedback_uid"], "channel": item["channel"],
                              "raw_text": item["raw_text"]})


def tweaked(outputs, **changes):
    out = copy.deepcopy(outputs)
    data = json.loads(out["result_json"])
    data.update(changes)
    out["result_json"] = json.dumps(data, ensure_ascii=False)
    return out


class ScriptedPredictor:
    name = "scripted-test"

    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = []

    def run_workflow(self, inputs):
        self.calls.append(dict(inputs))
        item = self.outputs[min(len(self.calls) - 1, len(self.outputs) - 1)]
        if isinstance(item, Exception):
            raise item
        return copy.deepcopy(item)


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.text = json.dumps(self._payload, ensure_ascii=False)

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append({"method": method, "url": url, **kwargs})
        resp = self.responses.pop(0)
        if isinstance(resp, Exception):
            raise resp
        return resp


def test_dataset_contract():
    eval_items = load_dataset_items(DATA, "评测集_120")
    dev_items = load_dataset_items(DATA, "开发集_20")
    assert len(eval_items) == 120 and len(dev_items) == 20
    assert eval_items[0]["feedback_uid"] == "APP-001"
    assert set(eval_items[0]) == {"feedback_uid", "channel", "collected_at", "raw_text"}
    assert len({i["feedback_uid"] for i in eval_items}) == 120
    # No gold labels leak into the pipeline input.
    assert all("typ" not in i and "risk" not in i for i in eval_items)


def test_validate_source_contract():
    clean = validate_source_item({"feedback_uid": " APP-001 ", "channel": "应用商店评论",
                                  "collected_at": "2026-11-01 12:11", "raw_text": "  text  "})
    assert clean["feedback_uid"] == "APP-001" and clean["raw_text"] == "text"
    with pytest.raises(ValidationProblem) as ei:
        validate_source_item({"feedback_uid": "", "channel": "未知渠道", "raw_text": " "})
    assert ei.value.kind == "source_invalid"


def test_validate_ai_gate(work):
    item = by_uid(load_dataset_items(DATA), "APP-001")
    g = good_output(item)
    vstore = new_store(work, "validate.sqlite3")
    ai = validate_ai_output(g, item["raw_text"], vstore)
    assert ai["problem_type"] == "性能与稳定性" and ai["group_id"] == "G01"
    assert ai["needs_human_review"] is False and ai["evidence_verified"] is True
    # Missing field
    raw_json = json.loads(g["result_json"])
    del raw_json["refund_risk"]
    bad = dict(g); bad["result_json"] = json.dumps(raw_json, ensure_ascii=False)
    with pytest.raises(ValidationProblem) as ei:
        validate_ai_output(bad, item["raw_text"], vstore)
    assert ei.value.kind == "validation" and "refund_risk" in ei.value.detail
    # Bad enum
    with pytest.raises(ValidationProblem):
        validate_ai_output(tweaked(g, problem_type="其他"), item["raw_text"], vstore)
    # Confidence type / range
    with pytest.raises(ValidationProblem):
        validate_ai_output(tweaked(g, confidence="0.93"), item["raw_text"], vstore)
    with pytest.raises(ValidationProblem):
        validate_ai_output(tweaked(g, confidence=1.3), item["raw_text"], vstore)
    # Dify said not ok
    with pytest.raises(ValidationProblem) as ei:
        validate_ai_output({"parse_status": "schema_error", "validation_errors": ["bad schema"]},
                           item["raw_text"], vstore)
    assert ei.value.kind == "model_output"
    # Evidence quote absent → still structurally valid, but must be flagged
    ai2 = validate_ai_output(tweaked(g, evidence_quote="原文里根本没有这句话"), item["raw_text"], vstore)
    assert ai2["evidence_verified"] is False and ai2["needs_human_review"] is True


def test_stub_pipeline_120_and_idempotent(work):
    items = load_dataset_items(DATA)
    store = new_store(work)
    simul = SimulatedBitable(work / "bitable.json")
    now = parse_time("2026-12-19T09:00:00+08:00")
    rep = run_pipeline(store, StubDifyOracle(), items, now_dt=now, bitable=simul)
    assert rep["source_count"] == 120 and rep["accepted"] == 120
    assert rep["inserted"] == 120 and rep["failed"] == 0 and rep["unassigned"] == 0
    assert rep["predictor"] == "stub-gold-oracle"
    assert rep["summary"]["feedback_count"] == 120
    assert rep["summary"]["review_status"] == {"已确认": 99, "待复核": 21}
    assert rep["summary"]["refund_risk"].get("高") == 21
    assert rep["bitable"] == {"created": 120, "updated": 0, "unchanged": 0, "failed": 0}
    idx1 = simul.load_index()
    assert len(idx1) == 120
    assert idx1["APP-001"]["fields"]["final_problem_type"] == "性能与稳定性"
    ids1 = {k: v["record_id"] for k, v in idx1.items()}
    assert all(store.get_feedback(uid)["bitable_record_id"] == ids1[uid] for uid in ids1)

    rep2 = run_pipeline(store, StubDifyOracle(), items, now_dt=parse_time("2026-12-19T09:02:00+08:00"), bitable=simul)
    assert rep2["inserted"] == 0 and rep2["unchanged"] == 120
    # A replay must not churn updated_at/run_id and must not rewrite the 120 Bitable rows.
    assert rep2["bitable"] == {"created": 0, "updated": 0, "unchanged": 120, "failed": 0}
    assert store.get_feedback("APP-001")["updated_at"] == rep["finished_at"]
    idx2 = simul.load_index()
    assert len(idx2) == 120 and {k: v["record_id"] for k, v in idx2.items()} == ids1
    assert len(store.list_feedback()) == 120
    assert store.list_exceptions("open") == []
    ds = store.conn.execute("SELECT COUNT(*) n FROM runs").fetchone()["n"]
    assert ds == 2


def test_invalid_group_goes_to_queue_and_recovers(work):
    item = by_uid(load_dataset_items(DATA), "APP-001")
    store = new_store(work)
    store.set_group_active("G01", False)
    simul = SimulatedBitable(work / "bitable.json")
    ps = ScriptedPredictor([good_output(item)])
    rep = run_pipeline(store, ps, [item], now_dt=parse_time("2026-12-19T09:00:00+08:00"), bitable=simul)
    assert rep["failed"] == 1 and rep["accepted"] == 0
    assert rep["failure_kinds"] == {"invalid_group": 1}
    assert store.get_feedback("APP-001") is None
    assert len(ps.calls) == 1  # not retried as an output-format error
    open1 = store.list_exceptions("open")
    assert len(open1) == 1 and open1[0]["kind"] == "invalid_group" and "无效组号" in open1[0]["detail"]
    assert simul.load_index() == {}

    store.set_group_active("G01", True)
    rep2 = run_pipeline(store, StubDifyOracle(), [item], now_dt=parse_time("2026-12-19T09:05:00+08:00"), bitable=simul)
    assert rep2["accepted"] == 1 and store.get_feedback("APP-001")["review_status"] == "已确认"
    assert store.list_exceptions("open") == []
    assert len(simul.load_index()) == 1


def test_malformed_output_retries_then_queue_then_recover(work):
    item = by_uid(load_dataset_items(DATA), "APP-001")
    good = good_output(item)
    bad = dict(good); bad["result_json"] = "{not json"

    store = new_store(work, "a.sqlite3")
    ps = ScriptedPredictor([bad, bad, good])
    rep = run_pipeline(store, ps, [item], now_dt=parse_time("2026-12-19T09:00:00+08:00"), bitable=None)
    assert rep["accepted"] == 1 and len(ps.calls) == 3 and store.list_exceptions("open") == []

    store2 = new_store(work, "b.sqlite3")
    ps2 = ScriptedPredictor([bad])  # always fails
    rep2 = run_pipeline(store2, ps2, [item], now_dt=parse_time("2026-12-19T09:00:00+08:00"), bitable=None)
    assert rep2["failed"] == 1 and rep2["accepted"] == 0 and len(ps2.calls) == 3
    exc = store2.list_exceptions("open")
    assert len(exc) == 1 and exc[0]["kind"] == "validation" and exc[0]["attempts"] == 3
    assert store2.get_feedback("APP-001") is None

    rep3 = run_pipeline(store2, StubDifyOracle(), [item], now_dt=parse_time("2026-12-19T09:10:00+08:00"), bitable=None)
    assert rep3["accepted"] == 1 and rep3["failed"] == 0
    assert store2.list_exceptions("open") == []

    # schema_error from Dify is a retryable model_output error
    store3 = new_store(work, "c.sqlite3")
    bad_schema = {"parse_status": "schema_error", "validation_errors": ["x"]}
    ps3 = ScriptedPredictor([bad_schema])
    rep4 = run_pipeline(store3, ps3, [item], now_dt=parse_time("2026-12-19T09:00:00+08:00"), bitable=None)
    assert rep4["failed"] == 1 and len(ps3.calls) == 3
    assert store3.list_exceptions("open")[0]["kind"] == "model_output"


def test_unassigned_stays_out_of_bitable_then_review_resolves(work):
    item = by_uid(load_dataset_items(DATA), "APP-001")
    un = tweaked(good_output(item), owner_team="待确认")
    store = new_store(work)
    simul = SimulatedBitable(work / "bitable.json")
    rep = run_pipeline(store, ScriptedPredictor([un]), [item], now_dt=parse_time("2026-12-19T09:00:00+08:00"),
                        bitable=simul, max_model_retries=0)
    assert rep["accepted"] == 1 and rep["unassigned"] == 1 and rep["bitable"]["created"] == 0
    row = store.get_feedback("APP-001")
    assert row["review_status"] == "待复核" and row["final_owner_team"] == "待确认"
    assert len(simul.load_index()) == 0
    exc = store.list_exceptions("open")
    assert len(exc) == 1 and exc[0]["kind"] == "unassigned"
    assert row["ai_owner_team"] == "待确认"

    res = review_record(store, simul, "APP-001", reviewer="李敏", reason="归属产品团队",
                        changes={"owner_team": "产品"}, now_dt=parse_time("2026-12-19T09:05:00+08:00"))
    assert res["review"]["action"] == "modified"
    row2 = store.get_feedback("APP-001")
    assert row2["final_owner_team"] == "产品" and row2["ai_owner_team"] == "待确认" and row2["review_status"] == "已修改"
    assert store.list_exceptions("open") == []
    assert len(simul.load_index()) == 1


def test_manual_review_audit_and_confirm(work):
    items = load_dataset_items(DATA)
    a = by_uid(items, "APP-003")
    b = by_uid(items, "APP-005")
    if taxonomy.GOLD_BY_UID["APP-005"]["risk"] != "高":
        b = next(i for i in items if taxonomy.GOLD_BY_UID[i["feedback_uid"]]["risk"] == "高" and i["feedback_uid"] != "APP-003")
    store = new_store(work)
    simul = SimulatedBitable(work / "bitable.json")
    rep = run_pipeline(store, StubDifyOracle(), [a, b], now_dt=parse_time("2026-12-19T09:00:00+08:00"), bitable=simul)
    assert rep["accepted"] == 2
    row_a = store.get_feedback("APP-003")
    old_risk = row_a["final_refund_risk"]
    new_risk = "中" if old_risk == "高" else "高"
    with pytest.raises(ValueError) as ei:
        review_record(store, simul, "APP-003", reviewer="王敏", reason="", changes={"refund_risk": new_risk},
                      now_dt=parse_time("2026-12-19T09:05:00+08:00"))
    assert "reason" in str(ei.value)
    assert store.get_feedback("APP-003")["final_refund_risk"] == old_risk

    res = review_record(store, simul, "APP-003", reviewer="王敏", reason="人工判断为金额争议",
                        changes={"refund_risk": new_risk}, now_dt=parse_time("2026-12-19T09:06:00+08:00"))
    assert res["review"]["action"] == "modified" and res["review"]["changed_fields"] == ["final_refund_risk"]
    r = store.get_feedback("APP-003")
    assert r["ai_refund_risk"] == old_risk and r["final_refund_risk"] == new_risk
    assert r["review_status"] == "已修改" and r["reviewer"] == "王敏" and r["correction_reason"] == "人工判断为金额争议"
    aud = store.list_audit("APP-003")
    assert any(x["action"] == "manual_edit" and x["field_name"] == "final_refund_risk"
               and x["old_value"] == old_risk and x["new_value"] == new_risk for x in aud)
    fields = simul.load_index()["APP-003"]["fields"]
    assert fields["ai_refund_risk"] == old_risk and fields["final_refund_risk"] == new_risk
    assert res["bitable"]["updated"] == 1

    # confirm without changes on another flagged high-risk item
    cur_before = store.get_feedback(b["feedback_uid"])["review_status"]
    conf = review_record(store, simul, b["feedback_uid"], reviewer="王敏", reason="已核对原文与判定",
                         changes={}, now_dt=parse_time("2026-12-19T09:07:00+08:00"))
    assert conf["review"]["action"] == "confirmed"
    assert store.get_feedback(b["feedback_uid"])["review_status"] == "已确认"


def test_group_change_syncs_type_and_owner_and_history(work):
    item = by_uid(load_dataset_items(DATA), "APP-001")
    store = new_store(work)
    run_pipeline(store, StubDifyOracle(), [item], now_dt=parse_time("2026-12-19T09:00:00+08:00"), bitable=None)
    g2 = taxonomy.GROUPS["G02"]
    res = review_record(store, None, "APP-001", reviewer="王敏", reason="应归为支付退款问题",
                        changes={"group_id": "G02"}, now_dt=parse_time("2026-12-19T09:05:00+08:00"))
    r = store.get_feedback("APP-001")
    assert r["final_group_id"] == "G02" and r["final_problem_type"] == g2["problem_type"]
    assert r["final_owner_team"] == g2["owner_team"]
    assert set(res["review"]["changed_fields"]) == {"final_group_id", "final_problem_type", "final_owner_team"}
    hist = store.list_group_history("APP-001")
    assert len(hist) == 1 and hist[0]["from_group_id"] == "G01" and hist[0]["to_group_id"] == "G02"
    assert hist[0]["operator"] == "王敏" and hist[0]["reason"] == "应归为支付退款问题"
    with pytest.raises(ValueError):
        review_record(store, None, "APP-001", reviewer="王敏", reason="conflict",
                      changes={"group_id": "G01", "problem_type": taxonomy.GROUPS["G02"]["problem_type"]},
                      now_dt=parse_time("2026-12-19T09:06:00+08:00"))


def test_ai_refresh_does_not_overwrite_human_final(work):
    item = by_uid(load_dataset_items(DATA), "APP-001")
    store = new_store(work)
    now = parse_time("2026-12-19T09:00:00+08:00")
    run_pipeline(store, StubDifyOracle(), [item], now_dt=now, bitable=None, run_id="R1")
    review_record(store, None, "APP-001", reviewer="王敏", reason="人工调整风险",
                  changes={"refund_risk": "中"}, now_dt=parse_time("2026-12-19T09:05:00+08:00"))
    assert store.get_feedback("APP-001")["final_refund_risk"] == "中"
    new_ai = tweaked(good_output(item), refund_risk="高", confidence=0.61)
    rep = run_pipeline(store, ScriptedPredictor([new_ai]), [item], now_dt=parse_time("2026-12-19T09:10:00+08:00"),
                        bitable=None, run_id="R2")
    assert rep["ai_refreshed"] == 1 and rep["inserted"] == 0
    r = store.get_feedback("APP-001")
    assert r["ai_refund_risk"] == "高" and r["final_refund_risk"] == "中"
    assert r["review_status"] == "待复核"
    assert any(x["action"] == "ai_refreshed" and x["field_name"] == "ai_refund_risk"
               and x["new_value"] == "高" for x in store.list_audit("APP-001"))
    assert len(store.list_feedback()) == 1


def test_process_update_and_two_slot_reminders(work):
    items = load_dataset_items(DATA)
    chosen = [by_uid(items, "APP-001"), by_uid(items, "APP-003"), by_uid(items, "APP-005")]
    store = new_store(work)
    run_pipeline(store, StubDifyOracle(), chosen, now_dt=parse_time("2026-12-19T09:00:00+08:00"), bitable=None)
    cap = CaptureNotifier(work / "capture.jsonl")
    morning = parse_time("2026-12-19T09:30:00+08:00")
    r1 = remind_due(store, cap, morning, morning)
    assert r1["candidate_count"] == 3 and r1["sent"] is True and len(cap.messages) == 1
    assert "当前待办 3 条" in r1["text"] and "高风险" in r1["text"]
    assert len(store.reminder_candidates(utc_iso(morning))) == 0
    # simulate a process restart + duplicate scheduler firing: no second message in same slot
    store.close()
    store = Store(work / "test.sqlite3")
    cap2 = CaptureNotifier(work / "capture.jsonl")
    r2 = remind_due(store, cap2, morning, morning)
    assert r2["candidate_count"] == 0 and r2["sent"] is False and cap2.messages == []

    # mark one 已处理, another 处理中; afternoon only includes still-pending (2)
    update_process_record(store, None, "APP-005", process_status="已处理", operator="王敏",
                          now_dt=parse_time("2026-12-19T10:00:00+08:00"))
    update_process_record(store, None, "APP-001", process_status="处理中", assignee="小周", operator="王敏",
                          now_dt=parse_time("2026-12-19T10:01:00+08:00"))
    assert store.get_feedback("APP-001")["assignee"] == "小周"
    assert any(x["action"] == "process_update" and x["field_name"] == "process_status"
               for x in store.list_audit("APP-005"))
    afternoon = parse_time("2026-12-19T17:30:00+08:00")
    r3 = remind_due(store, cap2, afternoon, afternoon)
    assert r3["candidate_count"] == 2 and r3["sent"] is True
    assert "APP-005" not in r3["uids"] and "APP-001" in r3["uids"]
    assert "当前待办 2 条" in r3["text"] and "处理中 1" in r3["text"]
    # dry-run never sends/marks
    r4 = remind_due(store, CaptureNotifier(None), parse_time("2026-12-20T09:30:00+08:00"),
                    parse_time("2026-12-20T09:30:00+08:00"), dry_run=True)
    assert r4["sent"] is False and r4["candidate_count"] == 2 and r4["text"]


def test_write_retries_then_exception_then_recover(work):
    item = by_uid(load_dataset_items(DATA), "APP-001")
    store = new_store(work)
    sim = SimulatedBitable(work / "bitable.json")

    class FlakySim(SimulatedBitable):
        def __init__(self, path, failures):
            super().__init__(path)
            self.fail_left = failures
            self.create_calls = 0

        def create(self, fields):
            self.create_calls += 1
            if self.fail_left > 0:
                self.fail_left -= 1
                raise RuntimeError("simulated 飞书写入超时")
            return super().create(fields)

    flaky = FlakySim(work / "bitable.json", 3)
    rep = run_pipeline(store, StubDifyOracle(), [item], now_dt=parse_time("2026-12-19T09:00:00+08:00"),
                        bitable=flaky, max_write_retries=2)
    assert rep["accepted"] == 1 and rep["bitable"]["failed"] == 1 and rep["bitable"]["created"] == 0
    assert flaky.create_calls == 3
    assert store.get_feedback("APP-001")["bitable_record_id"] is None
    exc = store.list_exceptions("open")
    assert len(exc) == 1 and exc[0]["kind"] == "write_failed" and exc[0]["attempts"] == 3

    out = sync_to_bitable(store, flaky, now_iso=utc_iso(parse_time("2026-12-19T09:05:00+08:00")))
    assert out["created"] == 1 and out["failed"] == 0
    assert len(sim.load_index()) == 1 and store.list_exceptions("open") == []
    assert store.get_feedback("APP-001")["bitable_record_id"] is not None


def test_dify_client_request_shape_and_errors():
    good = {"data": {"status": "succeeded", "outputs": {"parse_status": "ok", "result_json": "{}"}}}
    sess = FakeSession([FakeResponse(200, good)])
    client = DifyAPIClient("https://dify.example/v1", "secret-key", user="u1", timeout=9, session=sess)
    out = client.run_workflow({"feedback_uid": "APP-001", "channel": "应用商店评论", "raw_text": "x"})
    assert out == {"parse_status": "ok", "result_json": "{}"}
    c = sess.calls[0]
    assert c["method"] == "POST" and c["url"] == "https://dify.example/v1/workflows/run"
    assert c["headers"]["Authorization"] == "Bearer secret-key"
    assert c["json"]["inputs"]["feedback_uid"] == "APP-001" and c["json"]["response_mode"] == "blocking"
    assert c["json"]["user"] == "u1" and c["timeout"] == 9
    sess2 = FakeSession([FakeResponse(200, {"data": {"status": "failed"}})])
    with pytest.raises(DifyError):
        DifyAPIClient("https://dify.example/v1", "k", session=sess2).run_workflow({})
    sess3 = FakeSession([FakeResponse(500, {"message": "boom"})])
    with pytest.raises(DifyError):
        DifyAPIClient("https://dify.example", "k", session=sess3).run_workflow({})


def test_feishu_backend_request_shape():
    token = FakeResponse(200, {"code": 0, "tenant_access_token": "t-token", "expire": 7200})
    listing = FakeResponse(200, {"code": 0, "data": {"has_more": False, "items": [
        {"record_id": "rec1", "fields": {"feedback_uid": [{"type": "text", "text": "APP-001"}],
                                         "final_refund_risk": "低", "ai_evidence_verified": "是"}},
    ]}})
    create = FakeResponse(200, {"code": 0, "data": {"record": {"record_id": "rec2"}}})
    update = FakeResponse(200, {"code": 0, "data": {"record": {"record_id": "rec1"}}})
    sess = FakeSession([token, listing, create, update])
    backend = __import__("w3.feedback_ops.bitable", fromlist=["FeishuBitableBackend"]).FeishuBitableBackend(
        "https://open.feishu.cn/open-apis", "id", "sec", "apptok", "tbl", 10, sess)
    idx = backend.load_index()
    assert idx["APP-001"]["record_id"] == "rec1" and idx["APP-001"]["fields"]["feedback_uid"] == "APP-001"
    assert backend.create({"feedback_uid": "APP-002"}) == "rec2"
    assert backend.update("rec1", {"feedback_uid": "APP-001"}) == "rec1"
    urls = [(c["method"], c["url"]) for c in sess.calls]
    assert urls[0][0] == "POST" and urls[0][1].endswith("/auth/v3/tenant_access_token/internal")
    assert urls[1][0] == "GET" and urls[1][1].endswith("/bitable/v1/apps/apptok/tables/tbl/records")
    assert urls[2][0] == "POST" and urls[3][0] == "PUT" and urls[3][1].endswith("/records/rec1")
    assert sess.calls[1]["headers"]["Authorization"] == "Bearer t-token"
    assert sess.calls[1]["params"]["page_size"] == 500
    assert len([u for u in urls if "tenant_access_token" in u[1]]) == 1  # token cached


def test_webhook_notifier_payload_and_failure():
    import base64, hashlib, hmac
    sess = FakeSession([FakeResponse(200, {"code": 0})])
    notifier = FeishuWebhookNotifier("https://open.feishu.cn/open-apis/bot/v2/hook/x", secret="sec", session=sess)
    notifier.send("hello")
    payload = sess.calls[0]["json"]
    assert sess.calls[0]["method"] == "POST" and payload["msg_type"] == "text" and payload["content"]["text"] == "hello"
    ts = payload["timestamp"]
    expected = base64.b64encode(hmac.new((ts + "\n" + "sec").encode("utf-8"), digestmod=hashlib.sha256).digest()).decode()
    assert payload["sign"] == expected
    bad = FeishuWebhookNotifier("https://open.feishu.cn/open-apis/bot/v2/hook/x",
                                session=FakeSession([FakeResponse(200, {"code": 19021, "msg": "sign fail"})]))
    with pytest.raises(ReminderError):
        bad.send("x")
    with pytest.raises(ReminderError):
        FeishuWebhookNotifier("")


def test_same_ai_with_source_change_refreshes_contact_fields(work):
    store = new_store(work)
    item = by_uid(load_dataset_items(DATA), "APP-001")
    first = run_pipeline(store, STUB, [item], now_dt=parse_time("2026-12-19T09:00:00+08:00"),
                         run_id="R1")
    assert first["inserted"] == 1
    old = store.get_feedback("APP-001")
    changed = dict(item)
    changed["channel"] = "客服工单"
    second = run_pipeline(store, STUB, [changed], now_dt=parse_time("2026-12-19T09:05:00+08:00"),
                          run_id="R2")
    new = store.get_feedback("APP-001")
    assert second["unchanged"] == 1 and second["ai_refreshed"] == 0
    assert new["channel"] == "客服工单"
    assert new["review_status"] == old["review_status"]
    assert new["updated_at"] != old["updated_at"]
    assert new["ai_problem_type"] == old["ai_problem_type"]
    assert new["final_problem_type"] == old["final_problem_type"]
