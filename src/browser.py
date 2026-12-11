from __future__ import annotations

import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

from .config import ROOT, Settings


def investigate_with_browser(settings: Settings) -> dict:
    """Open the public page and capture a screenshot plus sanitized request metadata."""
    events: list[dict] = []
    with sync_playwright() as playwright:
        # Some managed Windows environments block the smaller headless-shell
        # executable but permit the full Playwright Chromium binary.
        candidates = list((Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright").glob(
            "chromium-*/chrome-win64/chrome.exe"))
        windows_chrome = candidates[-1] if candidates else Path("__missing__")
        launch_options = {"headless": True}
        if windows_chrome.exists():
            launch_options["executable_path"] = str(windows_chrome)
        browser = playwright.chromium.launch(**launch_options)
        page = browser.new_page(locale="zh-CN")
        page.on("request", lambda request: events.append({"type": "request", "method": request.method,
                                                           "url": request.url}))
        response = page.goto(settings.base_url, wait_until="networkidle", timeout=60_000)
        screenshot = ROOT / "reports/screenshots/regulations_homepage.png"
        screenshot.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(screenshot), full_page=True)
        title = page.title()
        browser.close()
    log = ROOT / "reports/investigation/browser_network_sanitized.json"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": response.status if response else None, "title": title,
            "screenshot": str(screenshot.relative_to(ROOT)), "network_log": str(log.relative_to(ROOT))}

