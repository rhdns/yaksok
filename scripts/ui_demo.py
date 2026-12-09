"""예시 약속 화면을 휴대폰·PC 크기로 찍는다(개발용)."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "docs" / "screens"
pre = sys.argv[1] if len(sys.argv) > 1 else "d"
errors = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for kind, ctx in (("m", dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)),
                      ("pc", dict(viewport={"width": 1280, "height": 860}))):
        pg = b.new_context(**ctx).new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto("http://127.0.0.1:8780/m/demo"); pg.wait_for_selector(".plan"); pg.wait_for_timeout(1200)
        pg.click(".steps-log summary"); pg.wait_for_timeout(300)
        pg.screenshot(path=OUT / f"{pre}_demo_{kind}.png", full_page=True)
    b.close()
print("errors:", errors)
