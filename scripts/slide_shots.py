"""발표자료에 넣을 화면을 실제 흐름으로 찍는다 → docs/slides/shots/*.png

서버를 켠 뒤: <playwright 있는 파이썬> scripts/slide_shots.py
1) 친구가 링크를 열어 한마디 → '이렇게 이해했어요'
2) 일정이 하루씩 엇갈린 팀 회식 → AI가 도윤에게 질문 → 도윤이 버튼으로 답 → 다시 정함 → 모두 찬성 → 정산
"""
import json
import sys
import time
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "slides" / "shots"
OUT.mkdir(parents=True, exist_ok=True)
B = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8780"
MOBILE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
TEAM = [
    ("수진", "월화는 출장이라 안 돼요. 강남에서 출발해요"),
    ("태호", "수요일은 야간 근무예요. 사당 살아요"),
    ("하늘", "금요일은 가족 모임이 있어요. 잠실에서 가요"),
    ("도윤", "목요일은 회식이 잡혀 있어서 어려울 것 같아요. 나머지는 다 괜찮고 여의도에서 출발해요"),
]
errors = []


def ctx_as(b, mid=None, ident=None):
    c = b.new_context(**MOBILE)
    if ident:
        c.add_init_script(f"localStorage.setItem('yaksok:{mid}', {json.dumps(json.dumps(ident))})")
    pg = c.new_page()
    pg.on("pageerror", lambda e: errors.append(str(e)))
    return pg


def el(pg, sel, name):
    pg.wait_for_timeout(400)
    # 긴 카드를 찍을 때 위에 붙는 머리글이 중간에 끼지 않게
    pg.add_style_tag(content=".topbar { position: static !important; }")
    pg.locator(sel).first.screenshot(path=OUT / f"{name}.png", animations="disabled")


def view(pg, name):
    pg.wait_for_timeout(400)
    pg.screenshot(path=OUT / f"{name}.png", animations="disabled")


def wait_doc(mid, ok, limit=240):
    t = time.time()
    while time.time() - t < limit:
        d = requests.get(f"{B}/api/m/{mid}").json()
        if ok(d):
            return d
        time.sleep(1.5)
    raise SystemExit("시간 초과")


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")

    # 처음 화면
    pg = ctx_as(b)
    pg.goto(B); pg.wait_for_timeout(1500)
    view(pg, "home")

    # 1) 친구가 링크를 열어 말하기
    r = requests.post(f"{B}/api/meetings", json={"title": "연말 동기 모임", "when": "다음 주 평일 저녁", "name": "민수",
                                                 "said": "금요일은 야근이라 안 되고 나머지는 7시 이후 괜찮아. 판교에서 출발해"}).json()
    pg = ctx_as(b)
    pg.goto(f"{B}/m/{r['id']}"); pg.wait_for_selector("#say-form")
    pg.fill("#s-name", "지은")
    pg.fill("#s-said", "나 회사 을지로야. 수요일은 안 되고 목요일은 8시부터 돼. 매운 거 못 먹고 1인 3만원 정도면 좋겠어")
    view(pg, "friend_open")
    el(pg, "#say-form", "say_form")
    pg.click("#say-form button[type=submit]")
    pg.wait_for_selector("#mine", timeout=60000)
    el(pg, "#mine", "understood")

    # 2) 엇갈린 팀 회식
    name, said = TEAM[0]
    r = requests.post(f"{B}/api/meetings", json={"title": "팀 회식", "when": "다음 주 평일 저녁", "name": name, "said": said}).json()
    mid = r["id"]
    auth = {name: {"person_id": r["person_id"], "token": r["token"], "name": name}}
    for name, said in TEAM[1:]:
        x = requests.post(f"{B}/api/m/{mid}/people", json={"name": name, "said": said}).json()
        auth[name] = {"person_id": x["person_id"], "token": x["token"], "name": name}

    host = ctx_as(b, mid, auth["수진"])
    host.goto(f"{B}/m/{mid}"); host.wait_for_selector("#plan-btn")
    host.click("#plan-btn")
    host.wait_for_selector(".thinking", timeout=20000)
    host.wait_for_timeout(7000)
    el(host, ".thinking", "thinking")
    d = wait_doc(mid, lambda d: not d["planning"]["running"])
    open_q = [q for q in d["questions"] if not q.get("answer")]
    if not open_q:
        raise SystemExit("AI가 질문 없이 정했어요. 다시 돌려 주세요: " + json.dumps(d.get("plan", {}).get("headline"), ensure_ascii=False))
    q = open_q[0]
    who = next(n for n, a in auth.items() if a["person_id"] == q["to"])
    asked = ctx_as(b, mid, auth[who])
    asked.goto(f"{B}/m/{mid}"); asked.wait_for_selector(".question")
    asked.evaluate("window.scrollTo(0,0)")
    view(asked, "question_view")
    el(asked, ".question", "question")
    pick = next((c for c in q["choices"] if "늦" in c), q["choices"][0])
    asked.click(f".question [data-answer='{pick}']")
    asked.wait_for_selector(".thinking", timeout=20000)
    d = wait_doc(mid, lambda d: not d["planning"]["running"] and d.get("plan") and d["plan"].get("status") == "proposed")

    host.reload(); host.wait_for_selector(".plan"); host.wait_for_timeout(1200)
    host.evaluate("window.scrollTo(0,0)")
    view(host, "plan_view")
    host.click(".steps-log summary"); host.wait_for_timeout(300)
    el(host, ".plan", "plan_card")
    el(host, ".steps-log", "steps")

    for n in auth:
        requests.post(f"{B}/api/m/{mid}/vote", json={"person_id": auth[n]["person_id"], "token": auth[n]["token"], "vote": "yes"}).raise_for_status()
    host.reload(); host.wait_for_selector(".plan"); host.wait_for_timeout(1200)
    host.evaluate("window.scrollTo(0,0)")
    view(host, "confirmed_view")
    el(host, ".plan", "confirmed_card")
    host.fill("#settle-form textarea", "총 18만 4천 원 나왔어요. 도윤 님은 늦게 와서 2만 원만 내 주세요")
    host.click("#settle-form button[type=submit]")
    host.wait_for_selector("#settle .shares", timeout=60000)
    el(host, "#settle", "settle")
    print("약속", mid, d["plan"]["headline"])
    b.close()
print("errors:", errors)
