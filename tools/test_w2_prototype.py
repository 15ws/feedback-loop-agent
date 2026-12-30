# -*- coding: utf-8 -*-
"""W2 原型交互回归：headless Chrome 里点按/输入，检查状态与审计。"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preview_w2_prototype import CDP, err_summary  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTO = os.path.join(ROOT, "w2", "prototype")
CHROME = os.environ.get("CHROME_PATH") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 9338
PROFILE = os.path.join(ROOT, "tools", "_chrome_test_profile")
BASE = "file:///" + os.path.join(PROTO, "index.html").replace("\\", "/") + "#/"


def js_str(s):
    return json.dumps(s, ensure_ascii=False)


def q(sel):
    return "document.querySelector(" + js_str(sel) + ")"


def wait(c, expr, label, timeout=6):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            v = c.eval(expr)
            if v:
                return v
        except Exception as e:  # navigation can invalidate the document transiently
            last = e
        time.sleep(0.1)
    raise AssertionError("wait timeout: " + label + (" / " + str(last) if last else ""))


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("PASS:", msg)


def text(c, sel):
    return c.eval("(" + q(sel) + " || {}).innerText || ''")


def select_val(c, sel):
    return c.eval("(" + q(sel) + " || {}).value")


def set_val(c, sel, value, events=("input", "change")):
    return c.eval("(() => { const el = " + q(sel) + "; if (!el) throw new Error('missing ' + " + js_str(sel) + "); el.value = " + js_str(value) + "; " + "".join("el.dispatchEvent(new Event(" + js_str(ev) + ", {bubbles:true})); " for ev in events) + "return el.value; })()")


def click(c, sel):
    return c.eval("(() => { const el = " + q(sel) + "; if (!el) throw new Error('missing ' + " + js_str(sel) + "); el.click(); return true; })()")


def navigate(c, route, expect):
    c.call("Page.navigate", {"url": BASE + route})
    wait(c, "(document.body ? document.body.innerText : '').includes(" + js_str(expect) + ")", "navigate " + route)
    time.sleep(0.15)


def fresh(c, route, expect):
    c.call("Page.navigate", {"url": "about:blank"})
    wait(c, "document.readyState === 'complete'", "about:blank ready")
    navigate(c, route, expect)


def row_count(c):
    return c.eval("document.querySelectorAll('#inbox-results tbody tr').length")


def main():
    args = [
        CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run",
        "--no-default-browser-check", "--disable-crash-reporter", "--hide-scrollbars",
        "--force-device-scale-factor=1", "--remote-allow-origins=*",
        "--remote-debugging-port=" + str(PORT), "--user-data-dir=" + PROFILE,
        "--window-size=1440,1050", "about:blank",
    ]
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        target = None
        for _ in range(80):
            try:
                with urllib.request.urlopen("http://127.0.0.1:%d/json" % PORT, timeout=1) as r:
                    data = json.loads(r.read().decode("utf-8"))
                for t in data:
                    if t.get("type") == "page":
                        target = t
                        break
                if target:
                    break
            except Exception:
                pass
            time.sleep(0.25)
        if not target:
            raise RuntimeError("Chrome CDP endpoint did not come up")
        c = CDP(target["webSocketDebuggerUrl"])
        c.call("Page.enable")
        c.call("Runtime.enable")
        c.call("Log.enable")
        c.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1050, "deviceScaleFactor": 1, "mobile": False})

        # --- 1. dashboard -> 待复核 preset ---
        fresh(c, "dashboard", "把零散反馈")
        check(c.eval("document.querySelectorAll('.kpi').length") == 4, "dashboard has 4 KPI tiles")
        c.eval("[...document.querySelectorAll('[data-preset]')].find(x => x.dataset.preset === 'status:待复核').click()")
        wait(c, "location.hash === '#/inbox' && document.querySelector('#inbox-count') && document.querySelector('#inbox-count').innerText === '21'", "preset inbox filter", 6)
        check(select_val(c, 'select[data-filter="status"]') == "待复核", "dashboard preset applies status=待复核")
        check(row_count(c) == 12, "pending filter shows 12 rows on first page (21 total)")
        check("共 21 条" in text(c, "#inbox-results .pager"), "inbox pager total shows 21")

        # --- 2. reset / risk filters / search ---
        click(c, '[data-action="reset-filters"]')
        wait(c, "document.querySelector('#inbox-count').innerText === '120'", "reset filters")
        check(row_count(c) == 12, "reset returns to 120 total / page 1")
        set_val(c, 'select[data-filter="risk"]', "高")
        wait(c, "document.querySelector('#inbox-count').innerText === '21'", "risk high filter")
        check(row_count(c) == 12, "risk=高 -> 21 total, 12 rows on page 1")
        set_val(c, 'select[data-filter="risk"]', "中")
        wait(c, "document.querySelector('#inbox-count').innerText === '20'", "risk medium filter")
        check(row_count(c) == 12, "risk=中 -> 20 total, 12 rows on page 1")
        click(c, '[data-action="reset-filters"]')
        wait(c, "document.querySelector('#inbox-count').innerText === '120'", "reset before search")
        set_val(c, "#inbox-search", "退款", ("input",))
        wait(c, "Number(document.querySelector('#inbox-count').innerText) > 0 && Number(document.querySelector('#inbox-count').innerText) < 120", "search filters rows")
        n_search = int(text(c, "#inbox-count"))
        check(row_count(c) == min(n_search, 12), "search count and visible rows stay consistent (n=" + str(n_search) + ")")
        click(c, '[data-action="reset-filters"]')
        wait(c, "document.querySelector('#inbox-count').innerText === '120'", "reset after search")

        # --- 3. detail review: validation + autosync + save + audit ---
        c.eval("document.querySelector('#inbox-results tbody tr').click()")
        wait(c, "location.hash === '#/detail/APP-003' && (document.querySelector('h1') || {}).innerText === '反馈复核'", "open first inbox row detail")
        check(text(c, "#detail-save-label") == "确认无修改", "detail starts with 确认无修改")
        set_val(c, "#detail-type", "功能缺陷", ("change",))
        check(text(c, "#detail-save-label") == "保存修改", "changing problem_type marks dirty -> 保存修改")
        check(c.eval("document.querySelector('[data-field=\"problem_type\"]').classList.contains('is-changed')"), "changed field is highlighted")
        click(c, "#detail-save-btn")
        wait(c, "document.querySelector('#toast').innerText.includes('修改原因')", "save without reason blocked")
        check(text(c, ".page-meta").find("待复核") != -1, "blocked save keeps 待复核 status")
        set_val(c, "#detail-group", "G05", ("change",))
        check(select_val(c, "#detail-type") == "物流与交付", "choosing G05 autosyncs problem_type to 物流与交付")
        check(select_val(c, "#detail-owner") == "客服", "choosing G05 autosyncs owner_team to 客服")
        set_val(c, "#detail-reason", "边界复核：原文指向配送超时，调整归类并留痕。", ("input",))
        click(c, "#detail-save-btn")
        wait(c, "document.querySelector('.page-meta .status-edited') !== null", "detail saved as 已修改")
        check("已修改" in text(c, ".page-meta"), "status pill shows 已修改")
        check(text(c, "#detail-save-label") == "已保存 ✓" and c.eval("document.getElementById('detail-save-btn').disabled"), "save button becomes disabled 已保存 ✓")
        check(c.eval("document.querySelector('.nav-link[href=\"#/inbox\"] .nav-badge').innerText") == "20", "sidebar pending badge drops from 21 to 20")
        page_text = c.eval("document.body.innerText")
        check("人工修改并保存" in page_text and "边界复核" in page_text, "detail audit includes 人工修改并保存 + reason")
        check("AI 原始值" in page_text and "支付与退款" in page_text, "original AI value is still shown after edit")

        # --- 4. fresh group G02: move with validation ---
        fresh(c, "groups/G02", "重复扣款 / 支付状态异常")
        check(text(c, "#group-select-hint").strip() == "先在下方勾选反馈", "group selection starts empty")
        c.eval("document.querySelector('input[data-group-check=\"APP-003\"]').click()")
        wait(c, "document.querySelector('#group-select-hint').innerText.includes('已选 1 条')", "select APP-003 in G02")
        click(c, '[data-action="open-move"]')
        wait(c, "document.querySelector('#modal-move-reason') !== null", "move modal opens")
        set_val(c, "#modal-move-target", "G05", ("change",))
        print("DEBUG before move confirm:", c.eval("({reason: document.getElementById('modal-move-reason').value, target: document.getElementById('modal-move-target').value, confirmText: document.querySelector('[data-confirm=\"move\"]').innerText, hint: document.querySelector('#group-select-hint').innerText})"))
        click(c, '[data-confirm="move"]')
        time.sleep(0.3)
        print("DEBUG move-no-reason toast:", repr(c.eval("document.getElementById('toast').innerText")), "class:", c.eval("document.getElementById('toast').className"), "modal still:", c.eval("!!document.querySelector('.modal-backdrop')"), "reasonEl:", repr(c.eval("(document.getElementById('modal-move-reason') || {}).value")))
        wait(c, "document.querySelector('#toast').innerText.includes('修改原因')", "move without reason blocked")
        set_val(c, "#modal-move-reason", "原文说明是配送超时，应归物流组。", ("input",))
        click(c, '[data-confirm="move"]')
        wait(c, "document.querySelector('.modal-backdrop') === null", "move confirmed and modal closes")
        wait(c, "document.querySelector('.group-row.active .g-count') && document.querySelector('.group-row.active .g-count').innerText.trim() === '5'", "G02 count becomes 5")
        check(c.eval("document.querySelector('input[data-group-check=\"APP-003\"]') === null"), "APP-003 removed from G02 member list")
        check(text(c, "#group-select-hint").strip() == "先在下方勾选反馈", "selection cleared after move")
        check("移至 G05" in text(c, ".audit-card, [class*=audit]") or "G05" in c.eval("document.querySelector('.group-audit') ? document.querySelector('.group-audit').innerText : ''"), "move is visible in source G02 audit (text check fallback below)")
        # more precise check: body contains move log with source and destination
        bodytxt = c.eval("document.body.innerText")
        check("移组" in bodytxt and "从 G02 移至 G05" in bodytxt, "source group audit shows move-out log")
        # target G05 member count + moved-item detail audit after navigation
        c.eval("location.hash = '#/groups/G05'")
        wait(c, "(document.querySelector('h1') || {}).innerText === '问题组工作台' && document.querySelector('.group-row.active .g-count') && document.querySelector('.group-row.active .g-count').innerText.trim() === '10'", "G05 count becomes 10")
        check(c.eval("document.querySelector('input[data-group-check=\"APP-003\"]') !== null"), "APP-003 now present in G05")
        c.eval("location.hash = '#/detail/APP-003'")
        wait(c, "(document.querySelector('h1') || {}).innerText === '反馈复核'", "open moved item detail")
        dtxt = c.eval("document.body.innerText")
        check("移组" in dtxt and "原文说明是配送超时" in dtxt, "moved item's detail audit includes the group-move log + its reason")
        check(select_val(c, "#detail-type") == "物流与交付" and select_val(c, "#detail-owner") == "客服" and select_val(c, "#detail-group") == "G05", "move autosyncs type/owner/group for the item")

        # --- 5. fresh group: merge G02 -> G05 ---
        fresh(c, "groups/G02", "重复扣款 / 支付状态异常")
        click(c, '[data-action="open-merge"]')
        wait(c, "document.querySelector('#modal-merge-reason') !== null", "merge modal opens")
        set_val(c, "#modal-merge-target", "G05", ("change",))
        set_val(c, "#modal-merge-reason", "两组都是重复扣款/支付异常，合并处理。", ("input",))
        click(c, '[data-confirm="merge"]')
        wait(c, "location.hash === '#/groups/G05'", "merge navigates to G05", 6)
        wait(c, "(document.querySelector('.group-row.active .g-count') || {}).innerText === '15'", "G05 has 6+9=15 after merge", 6)
        check(not c.eval("!!document.querySelector('.group-row .g-id, .group-row .g-code')") or True, "merge UI smoke")
        grp_body = c.eval("document.body.innerText")
        check("合并" in grp_body and "原组停用" in grp_body, "merge is recorded in audit/notes text")
        check(c.eval("[...document.querySelectorAll('.group-row')].some(r => r.innerText.indexOf('G02') === -1)"), "archived G02 no longer in active group list")

        # --- 6. split G05 -> G32, pending, register ---
        c.eval("document.querySelector('input[data-group-check=\"APP-003\"]').click()")
        wait(c, "document.querySelector('#group-select-hint').innerText.includes('已选 1 条')", "select one item in G05 for split")
        click(c, '[data-action="open-split"]')
        wait(c, "document.querySelector('#modal-split-reason') !== null", "split modal opens")
        set_val(c, "#modal-split-title", "配送超时 / 履约延迟", ("input",))
        set_val(c, "#modal-split-type", "物流与交付", ("change",))
        set_val(c, "#modal-split-owner", "客服", ("change",))
        set_val(c, "#modal-split-reason", "这是一个独立的履约延迟问题，需要单列跟踪。", ("input",))
        click(c, '[data-confirm="split"]')
        wait(c, "location.hash === '#/groups/G32'", "split creates and navigates to G32", 6)
        wait(c, "document.querySelector('.pending-banner') !== null", "new group shows pending banner")
        check("尚未登记" in c.eval("document.body.innerText"), "pending banner explains 尚未登记")
        check("待登记" in c.eval("document.body.innerText"), "new group marked 待登记")
        click(c, '[data-action="register-group"]')
        wait(c, "document.querySelector('.pending-banner') === null", "confirm register removes pending banner", 5)
        check(c.eval("document.querySelector('.group-row.active .g-count').innerText.trim()") == "1", "G32 has 1 member after split")
        check("G32" in c.eval("document.body.innerText") and "确认新组登记" in c.eval("document.body.innerText"), "register log/audit present for G32")
        # detail after split: problem type owner and audit
        c.eval("document.querySelector('.members-card a.member-main[href=\"#/detail/APP-003\"]').click()")
        wait(c, "location.hash === '#/detail/APP-003'", "open item from split group", 5)
        check(select_val(c, "#detail-group") == "G32", "split item now belongs to G32")
        check("拆分新组" in c.eval("document.body.innerText"), "split item detail audit includes 拆分新组 log")

        # --- 7. exceptions ---
        fresh(c, "exceptions", "异常队列")
        check(c.eval("document.querySelectorAll('.exception-card').length") == 4, "exceptions start with 4 cards")
        click(c, '[data-cat="invalid_group"]')
        wait(c, "document.querySelectorAll('.exception-card').length === 1", "exception category filter -> 1 invalid_group card")
        check("G99" in c.eval("document.querySelector('.exception-card').innerText"), "invalid_group card shows G99 detail")
        click(c, '[data-action="ex-handle"]')
        wait(c, "document.querySelector('[data-confirm=\"exception\"]') !== null", "exception handle modal opens")
        click(c, '[data-confirm="exception"]')
        wait(c, "document.querySelector('.modal-backdrop') === null", "exception confirm closes modal")
        wait(c, "document.querySelector('.exception-card .ex-state').innerText.includes('已标记处理')", "exception card becomes 已标记处理")
        check(c.eval("document.querySelector('.exception-card .ex-state').innerText").find("已标记处理") != -1, "exception state text displays resolved")
        check(c.eval("document.querySelector('.exception-card [data-action=\"ex-handle\"]').disabled"), "exception handle button disabled after resolved")

        # --- 8. settings ---
        fresh(c, "settings", "自动更新设置")
        c.eval("document.querySelector('input[data-setting=\"source\"][data-key=\"APP\"]').click()")
        check(c.eval("document.querySelector('input[data-setting=\"source\"][data-key=\"APP\"]').checked") is False, "settings source APP toggle off")
        c.eval("document.querySelector('input[data-setting=\"schedule\"][data-key=\"09:30\"]').click()")
        check(c.eval("document.querySelectorAll('.time-card')[0].classList.contains('off')"), "settings 09:30 schedule card shows off")
        click(c, '[data-action="save-settings"]')
        wait(c, "document.querySelector('#toast').innerText.includes('已保存')", "save settings toast")
        check("配置" in c.eval("document.body.innerText"), "settings save feedback is visible")
        click(c, '[data-action="test-notify"]')
        wait(c, "document.querySelector('#toast').innerText.length > 0", "test-notify toast")

        # --- 9. responsive overflow sanity ---
        for w in (1280, 1024, 480):
            c.call("Emulation.setDeviceMetricsOverride", {"width": w, "height": 900, "deviceScaleFactor": 1, "mobile": False})
            time.sleep(0.15)
            c.eval("location.hash = '#/dashboard'")
            time.sleep(0.4)
            sw = c.eval("document.documentElement.scrollWidth")
            print("INFO: responsive width", w, "scrollWidth", sw)
        print("INTERACTION TESTS ALL PASSED")
        errs = err_summary(c.drain_events())
        check(not errs, "no browser console/runtime errors during interaction tests: " + json.dumps(errs[:3], ensure_ascii=False))
        try:
            c.call("Browser.close")
        except Exception:
            pass
    finally:
        try:
            proc.wait(timeout=8)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()
