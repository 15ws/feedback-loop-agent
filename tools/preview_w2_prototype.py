# -*- coding: utf-8 -*-
"""W2 原型截图与渲染检查：启动本地 Chrome headless（需较宽沙箱权限）。"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request

import websocket

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTO = os.path.join(ROOT, "w2", "prototype")
PREVIEWS = os.path.join(PROTO, "previews")
CHROME = os.environ.get("CHROME_PATH") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROFILE = os.path.join(ROOT, "tools", "_chrome_cdp_profile")
PORT = 9337


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30, suppress_origin=True)
        self.seq = 0
        self.events = []

    def call(self, method, params=None, timeout=30):
        self.seq += 1
        mid = self.seq
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while time.time() < deadline:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(method + ": " + json.dumps(msg["error"], ensure_ascii=False))
                return msg.get("result", {})
            if "method" in msg:
                self.events.append(msg)
        raise TimeoutError(method)

    def eval(self, expr, await_promise=False):
        r = self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": await_promise})
        if "exceptionDetails" in r:
            raise RuntimeError(json.dumps(r["exceptionDetails"], ensure_ascii=False)[:1200])
        return r.get("result", {}).get("value")

    def drain_events(self):
        try:
            self.ws.settimeout(0.2)
            while True:
                msg = json.loads(self.ws.recv())
                if "method" in msg and "id" not in msg:
                    self.events.append(msg)
        except Exception:
            pass
        finally:
            self.ws.settimeout(30)
        evs = self.events
        self.events = []
        return evs


def err_summary(events):
    out = []
    for e in events:
        m = e.get("method")
        p = e.get("params", {})
        if m == "Runtime.exceptionThrown":
            out.append(("exception", p.get("exceptionDetails", {}).get("text", ""), p.get("exceptionDetails", {}).get("exception", {}).get("description", "")[:500]))
        elif m == "Runtime.consoleAPICalled" and p.get("type") in ("error", "warning"):
            out.append(("console-" + p.get("type"), " ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", []))[:500]))
        elif m == "Log.entryAdded" and p.get("entry", {}).get("level") == "error":
            out.append(("log", p["entry"].get("text", "")[:500]))
    return out


def main():
    os.makedirs(PREVIEWS, exist_ok=True)
    if os.path.exists(PROFILE):
        # no cleanup of old profile needed; Chrome handles an existing profile
        pass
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
        base = "file:///" + os.path.join(PROTO, "index.html").replace("\\", "/") + "#/"
        screens = [
            ("01_dashboard", "dashboard", "把零散反馈"),
            ("02_inbox", "inbox", "反馈列表"),
            ("03_detail_APP-003", "detail/APP-003", "反馈复核"),
            ("04_groups_G02", "groups/G02", "问题组工作台"),
            ("05_exceptions", "exceptions", "异常队列"),
            ("06_settings", "settings", "自动更新设置"),
        ]
        for name, route, expect in screens:
            c.call("Page.navigate", {"url": base + route})
            # wait for marker text in the document title/content
            ok = False
            for _ in range(80):
                try:
                    val = c.eval("document.body ? document.body.innerText : ''")
                    if val and expect in val:
                        ok = True
                        break
                except Exception:
                    pass
                time.sleep(0.15)
            if not ok:
                print("WARN not ready:", name)
            c.eval("document.fonts.ready.then(()=>true)", await_promise=True)
            time.sleep(0.35)
            evs = c.drain_events()
            errs = err_summary(evs)
            if errs:
                print("ERRORS", name, errs[:4])
            h1 = c.eval("(document.querySelector('h1')||{}).innerText || ''")
            title = c.eval("document.title")
            dims = c.eval("({w: document.documentElement.scrollWidth, h: document.documentElement.scrollHeight, vw: innerWidth, vh: innerHeight})")
            # Make the viewport as tall as the document so the fixed sidebar
            # (position: fixed; top: 0; bottom: 0) covers the whole preview.
            for _ in range(4):
                scroll_h = c.eval("Math.max(document.documentElement.scrollHeight, document.body.scrollHeight, window.innerHeight)")
                if int(scroll_h) <= 1050:
                    break
                c.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": int(scroll_h), "deviceScaleFactor": 1, "mobile": False})
                time.sleep(0.25)
                new_h = c.eval("Math.max(document.documentElement.scrollHeight, document.body.scrollHeight, window.innerHeight)")
                if abs(int(new_h) - int(scroll_h)) <= 1:
                    scroll_h = new_h
                    break
                scroll_h = new_h
            c.eval("window.scrollTo(0, 0)")
            time.sleep(0.1)
            shot = c.call("Page.captureScreenshot", {"format": "png", "fromSurface": True, "captureBeyondViewport": True, "clip": {"x": 0, "y": 0, "width": 1440, "height": int(scroll_h), "scale": 1}}, timeout=60)
            out = os.path.join(PREVIEWS, name + ".png")
            with open(out, "wb") as f:
                f.write(base64.b64decode(shot["data"]))
            print(name, "| h1:", h1, "| title:", title, "| dims:", dims, "| scrollH:", scroll_h, "| shot:", os.path.getsize(out))
            # restore the normal viewport for the next navigation
            c.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1050, "deviceScaleFactor": 1, "mobile": False})
        print("PREVIEW DONE")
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
