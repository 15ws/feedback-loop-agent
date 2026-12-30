# -*- coding: utf-8 -*-
"""Build six static, pre-rendered HTML screens for the Figma html.to.design plugin.

The live prototype is a hash-routed SPA with a single index.html. The plugin's
auto-linking works on ordinary page-to-page links, so we render each route in
Chrome first, inline the stylesheet, drop the scripts, and rewrite the links.
The original prototype is left untouched.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

from preview_w2_prototype import CDP

ROOT = Path(__file__).resolve().parents[1]
PROTO = ROOT / "w2" / "prototype"
OUT = PROTO / "figma_import"
ZIP = PROTO / "FeedbackLoop_HTMLtoDesign_import.zip"
CHROME = Path(os.environ.get("CHROME_PATH") or r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PROFILE = ROOT / "tools" / "_chrome_figma_import_profile"
PORT = 9341

SCREENS = [
    ("01_dashboard", "dashboard", "把零散反馈", "01 工作台总览"),
    ("02_inbox", "inbox", "反馈列表", "02 反馈列表"),
    ("03_detail_APP-003", "detail/APP-003", "反馈复核", "03 反馈复核 · APP-003"),
    ("04_groups_G02", "groups/G02", "问题组工作台", "04 问题组工作台 · G02"),
    ("05_exceptions", "exceptions", "异常队列", "05 异常队列"),
    ("06_settings", "settings", "自动更新设置", "06 自动更新设置"),
]


def page_target():
    for _ in range(100):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1) as r:
                data = json.loads(r.read().decode("utf-8"))
            for t in data:
                if t.get("type") == "page":
                    return t
        except Exception:
            pass
        time.sleep(0.25)
    raise RuntimeError("Chrome CDP endpoint did not come up")


def link_for(raw: str):
    path = raw.split("?", 1)[0]
    if path in ("#view-root", "#"):
        return raw
    if path == "#/dashboard":
        return "01_dashboard.html"
    if path == "#/inbox":
        return "02_inbox.html"
    if path.startswith("#/detail/"):
        return "03_detail_APP-003.html"
    if path == "#/groups" or path.startswith("#/groups/"):
        return "04_groups_G02.html"
    if path == "#/exceptions":
        return "05_exceptions.html"
    if path == "#/settings":
        return "06_settings.html"
    return None


def inline_page(html: str, css: str, title: str):
    html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.I | re.S)
    html = re.sub(r"<noscript\b[^>]*>.*?</noscript>", "", html, flags=re.I | re.S)
    html = re.sub(
        r"<link\b[^>]*rel=[\"']stylesheet[\"'][^>]*>",
        lambda _m: "<style>\n" + css + "\n</style>",
        html,
        count=1,
        flags=re.I,
    )
    html = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", html, count=1, flags=re.S)
    # The SPA skip-link is not meaningful in the static import.
    html = re.sub(r'<a class="skip-link"[^>]*>.*?</a>', "", html, count=1, flags=re.S)

    unresolved = []

    def remap(m):
        raw = m.group(1)
        new = link_for(raw)
        if new is None:
            unresolved.append(raw)
            return m.group(0)
        return 'href="' + new + '"'

    html = re.sub(r'href="(#[^"]*)"', remap, html)
    return html, sorted(set(unresolved))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    css = (PROTO / "styles.css").read_text(encoding="utf-8")
    args = [
        str(CHROME), "--headless=new", "--no-sandbox", "--disable-gpu",
        "--no-first-run", "--no-default-browser-check", "--disable-crash-reporter",
        "--hide-scrollbars", "--force-device-scale-factor=1",
        "--remote-allow-origins=*", "--remote-debugging-port=" + str(PORT),
        "--user-data-dir=" + str(PROFILE), "--window-size=1440,1050",
        "about:blank",
    ]
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        target = page_target()
        c = CDP(target["webSocketDebuggerUrl"])
        c.call("Page.enable")
        c.call("Runtime.enable")
        c.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1050, "deviceScaleFactor": 1, "mobile": False})
        base = "file:///" + str(PROTO / "index.html").replace("\\", "/") + "#/"
        for name, route, expect, title in SCREENS:
            c.call("Page.navigate", {"url": base + route})
            ready = False
            for _ in range(80):
                try:
                    val = c.eval("document.body ? document.body.innerText : ''")
                    if val and expect in val:
                        ready = True
                        break
                except Exception:
                    pass
                time.sleep(0.15)
            if not ready:
                raise RuntimeError("screen did not become ready: " + name)
            c.eval("document.fonts.ready.then(()=>true)", await_promise=True)
            time.sleep(0.25)
            c.eval("window.scrollTo(0,0)")
            html = c.eval("document.documentElement.outerHTML")
            html, unresolved = inline_page(html, css, title)
            if unresolved:
                raise RuntimeError(f"unresolved links in {name}: {unresolved}")
            out = OUT / (name + ".html")
            out.write_text(html, encoding="utf-8")
            hrefs = re.findall(r'href="([^"]+)"', html)
            links = sorted(set(h for h in hrefs if h.startswith("0")))
            print(name, "| bytes:", out.stat().st_size, "| links:", links)
            missing = [h for h in links if not (OUT / h).exists() and h != name + ".html"]
            # Target pages are written in later iterations; verify existence after loop.
            if missing:
                print("  note: targets not yet written:", missing)
            if re.search(r"<script\b", html, flags=re.I):
                raise RuntimeError("script left in " + name)
        # Verify the rewritten internal links all point at files that exist.
        for name, *_ in SCREENS:
            html = (OUT / (name + ".html")).read_text(encoding="utf-8")
            for href in re.findall(r'href="([^"]+)"', html):
                if href.startswith("0"):
                    if not (OUT / href).exists():
                        raise RuntimeError(f"missing linked file {href} referenced from {name}")
                elif not href.startswith("#"):
                    raise RuntimeError(f"unexpected href {href} in {name}")
        with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
            for name, *_ in SCREENS:
                z.write(OUT / (name + ".html"), arcname=name + ".html")
        print("ZIP:", ZIP, "| bytes:", ZIP.stat().st_size)
        try:
            c.call("Browser.close", timeout=5)
        except Exception:
            pass
    finally:
        try:
            proc.wait(timeout=8)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()
