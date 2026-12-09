"""화면 흐름을 처음부터 끝까지 돌려 보고 사진을 찍는다(개발용).

서버를 켠 뒤: <playwright 있는 파이썬> scripts/ui_flow.py [접두어]
방장이 약속을 만들고 → 친구 셋이 각자 브라우저에서 답하고 → AI가 정하고 → 모두 투표해 확정되는 데까지.
"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "docs" / "screens"
OUT.mkdir(parents=True, exist_ok=True)
pre = sys.argv[1] if len(sys.argv) > 1 else "f"
BASE = "http://127.0.0.1:8780"
MOBILE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
FRIENDS = [
    ("지은", "나 회사 을지로야. 수요일 빼고 다 돼. 매운 거 못 먹어"),
    ("현우", "노원 살아. 월화는 힘들고 목요일 제일 좋아! 술 한잔하고 싶다"),
    ("서연", "아무 날이나 괜찮아요. 홍대 근처 살아요. 3만원 넘으면 좀 부담돼요"),
]
errors = []


def shot(pg, name, full=True):
    pg.wait_for_timeout(500)
    pg.screenshot(path=OUT / f"{pre}_{name}.png", full_page=full)


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    host_ctx = b.new_context(**MOBILE)
    host = host_ctx.new_page()
    host.on("pageerror", lambda e: errors.append(str(e)))
    host.on("console", lambda m: m.type == "error" and errors.append(m.text))
    host.goto(BASE)
    host.wait_for_timeout(1800)
    shot(host, "01_home")

    host.fill("#f-title", "연말 동기 모임")
    host.click("#when-chips .chip >> nth=0")
    host.fill("#f-name", "민수")
    host.fill("#f-said", "금요일은 야근이라 안 되고 나머지는 7시 이후 괜찮아. 판교에서 출발해. 고기는 별로야")
    t = time.time()
    host.click("#create button[type=submit]")
    host.wait_for_selector("#share", timeout=60000)
    host.wait_for_selector("#mine", timeout=60000)
    print("만들기", round(time.time() - t, 1), "s")
    shot(host, "02_created")
    url = host.url
    print("약속 주소", url)

    for name, said in FRIENDS:
        ctx = b.new_context(**MOBILE)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(url)
        pg.wait_for_selector("#say-form")
        if name == "지은":
            shot(pg, "03_friend_open")
        pg.fill("#s-name", name)
        pg.fill("#s-said", said)
        t = time.time()
        pg.click("#say-form button[type=submit]")
        pg.wait_for_selector("#mine", timeout=60000)
        print(name, "답", round(time.time() - t, 1), "s")
        if name == "지은":
            shot(pg, "04_friend_understood")
        ctx.close()

    host.reload()
    host.wait_for_selector("#plan-btn", timeout=20000)
    shot(host, "05_before_plan")
    t = time.time()
    host.click("#plan-btn")
    host.wait_for_selector(".thinking", timeout=20000)
    host.wait_for_timeout(9000)
    shot(host, "06_thinking", full=False)
    host.wait_for_selector(".plan", timeout=180000)
    print("AI 정하기", round(time.time() - t, 1), "s")
    host.wait_for_timeout(1200)
    host.evaluate("window.scrollTo(0,0)")
    shot(host, "07_plan")
    host.click("[data-vote=yes]")
    host.wait_for_timeout(1500)
    shot(host, "08_voted")
    b.close()
print("errors:", errors)
