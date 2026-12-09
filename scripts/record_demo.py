"""시연 영상을 만든다: 휴대폰 두 대 화면 녹화(Playwright) + 한국어 내레이션(edge-tts) + 옆 설명·자막 + 배경음악
→ dist/약속잡아줘_시연영상.mp4 (1920×1080)

서버를 켠 뒤 실행: <playwright·edge-tts·imageio-ffmpeg 있는 파이썬> scripts/record_demo.py            (녹화 + 합성)
                                                                       scripts/record_demo.py --compose  (합성만 다시)
왼쪽 휴대폰은 방장 '수진', 오른쪽은 친구 '도윤'. 둘 다 실제 서버와 실제 AI로 움직인다(태호·하늘은 API로 답한다).
AI가 도윤에게 질문하지 않고 바로 정하면 영상 흐름이 맞지 않으므로 멈춘다 → 다시 실행.
"""
import asyncio
import json
import re
import subprocess
import sys
import threading
import time
from html import escape
from pathlib import Path

import edge_tts
import imageio_ffmpeg
import requests
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_bgm  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "dist" / "video_work"
FRAMES = WORK / "frames"
OUT = ROOT / "dist" / "약속잡아줘_시연영상.mp4"
FONTS = ROOT / "web" / "assets" / "fonts"
B = "http://127.0.0.1:8780"
VOICE = "ko-KR-SunHiNeural"
FF = imageio_ffmpeg.get_ffmpeg_exe()
BGM_VOL = 0.15
INTRO, XF, HOLD, OUTRO = 4.5, 0.9, 0.6, 2.5

# 휴대폰 화면: CSS 390×760 을 2배로 찍는다(780×1520) → 영상에서는 PW×PH
CAP_W, CAP_H = 780, 1520
PH = 860
PW = round(PH * CAP_W / CAP_H)          # 441
PY = 104
PAX, PBX = 760, 1290                    # 왼쪽(수진) · 오른쪽(도윤) 휴대폰 x

TEAM_REST = [("태호", "수요일은 야간 근무예요. 사당 살아요"), ("하늘", "금요일은 가족 모임이 있어요. 잠실에서 가요")]

# 장면: 내레이션 / 옆 제목 / 핵심 단어 / 주로 볼 휴대폰(a 수진, b 도윤)
SCENES = [
    ("단톡방에서 약속 잡아 보셨죠? 언제 되는지, 어디서 볼지, 뭘 먹을지. 메시지가 수십 개 오가고, 정리는 늘 한 사람 몫입니다.",
     "단톡방 약속", ["언제 · 어디서 · 뭐 먹지", "메시지 수십 개", "정리는 늘 한 사람"], "b"),
    ("약속 잡아줘는 링크 하나로 끝냅니다. 방장 수진 님이 모임 이름과 대략의 때를 고르고, 자기 조건도 편하게 한마디 남깁니다.",
     "약속 만들기", ["모임 이름 · 대략의 때", "로그인 · 설치 없음", "내 조건 한마디"], "a"),
    ("AI가 이해한 내용을 바로 카드로 보여 줍니다. 날짜마다 되는지, 어느 역에서 출발하는지까지 정리했어요.",
     "AI가 말 이해", ["날짜마다 되는지", "출발역 찾기", "틀리면 고쳐 말하기"], "a"),
    ("이제 링크를 단톡방에 올립니다. 친구 도윤 님이 링크를 누르면, 바로 말할 수 있는 화면이 열립니다.",
     "링크 공유", ["단톡방에 링크 하나", "누르면 바로 열림"], "b"),
    ("도윤 님은 목요일에 다른 회식이 있다고 대충 말합니다. AI가 알아듣고 정리하면, 방장 화면에도 바로 나타납니다.",
     "친구의 한마디", ["글 또는 음성", "AI가 바로 정리", "모두의 화면에 반영"], "b"),
    ("태호 님과 하늘 님도 각자 남겼습니다. 그런데 네 사람의 안 되는 날이 하루씩 다 달라서, 모두 되는 날이 없습니다.",
     "엇갈린 일정", ["월·화 출장 · 수 야간 근무", "금 가족 모임 · 목 다른 회식", "모두 되는 날 없음"], "a"),
    ("수진 님이 AI에게 정해 달라고 하면, AI 에이전트가 스스로 도구를 골라 씁니다. 참석자 조건을 보고, 날짜를 맞춰 보고, 모두의 지하철 시간을 계산합니다.",
     "AI 에이전트", ["도구를 스스로 선택", "조건 보기 · 날짜 맞추기", "지하철 시간 계산"], "a"),
    ("모두 되는 날이 없자, AI가 막힌 사람에게 직접 물어봅니다. 도윤 님에게는 목요일에 늦게라도 올 수 있는지 묻고, 도윤 님은 버튼 하나로 답합니다.",
     "막히면 대신 질문", ["막힌 사람에게 콕 집어", "버튼 하나로 답", "어색한 부탁은 AI가"], "b"),
    ("답을 받으면 AI가 바로 다시 정합니다. 가장 오래 걸리는 사람의 시간이 짧은 역을 고르고, 카카오맵에서 그 근처 식당을 찾습니다.",
     "다시 정하기", ["답을 받으면 자동으로", "가장 먼 사람 기준 장소", "카카오맵 식당 검색"], "a"),
    ("결과가 나왔습니다. 목요일 저녁, 모두에게 공평한 역. 사람마다 이동 시간이 막대로 보이고, 식당 후보와 정한 이유, 도윤 님이 늦게 합류한다는 양보까지 적혀 있습니다.",
     "AI가 정한 안", ["날짜 · 역 · 식당 3곳", "사람별 이동 시간", "이유 · 양보한 점"], "a"),
    ("AI가 어떤 순서로 정했는지도 펼쳐 볼 수 있습니다. 모두 좋아요를 누르면 확정되고, 달력에 넣기와 공지 보내기 버튼이 생깁니다.",
     "투표 · 확정", ["AI가 정한 과정 공개", "모두 좋아요 → 확정", "달력 파일 · 공지 문구"], "ab"),
    ("모임이 끝나면 정산도 말로 합니다. 도윤 님은 늦게 왔으니 2만 원만, 이라고 말하면 AI가 사람별 금액을 나눠 줍니다.",
     "말로 정산", ["사정이 섞인 말 그대로", "사람별 금액", "합계는 서버가 다시 확인"], "a"),
    ("약속 잡아줘. 각자 한마디만 하면, 날짜와 공평한 장소, 식당, 조율과 정산까지 AI가 이어서 해 드립니다.",
     "약속 잡아줘", ["말 이해 · 날짜 · 장소 · 식당", "막히면 대신 질문", "확정 · 정산까지"], "ab"),
]

ZOOM_JS = "document.addEventListener('DOMContentLoaded', () => { document.documentElement.style.zoom = 2; });"
TOUCH_JS = """
(() => {
  const dot = document.createElement('div');
  dot.style.cssText = 'position:fixed;left:-100px;top:-100px;width:30px;height:30px;margin:-15px 0 0 -15px;border-radius:50%;background:rgba(23,22,43,.28);border:2px solid rgba(255,255,255,.9);box-shadow:0 2px 8px rgba(0,0,0,.25);z-index:99999;pointer-events:none';
  const ring = document.createElement('div');
  ring.style.cssText = 'position:fixed;width:56px;height:56px;margin:-28px 0 0 -28px;border-radius:50%;border:3px solid rgba(91,69,240,.7);z-index:99998;pointer-events:none;opacity:0';
  const add = () => { document.documentElement.appendChild(dot); document.documentElement.appendChild(ring); };
  document.body ? add() : document.addEventListener('DOMContentLoaded', add);
  addEventListener('mousemove', e => { dot.style.left = e.clientX + 'px'; dot.style.top = e.clientY + 'px'; }, true);
  addEventListener('mousedown', e => {
    ring.style.left = e.clientX + 'px'; ring.style.top = e.clientY + 'px';
    ring.style.transition = 'none'; ring.style.opacity = '1'; ring.style.transform = 'scale(.4)';
    requestAnimationFrame(() => { ring.style.transition = 'transform .45s, opacity .45s'; ring.style.transform = 'scale(1.2)'; ring.style.opacity = '0'; });
  }, true);
  window.__hideTouch = () => { dot.style.left = '-100px'; };
})();
"""

# 친구 휴대폰의 단톡방(특정 메신저를 흉내 내지 않은 일반 대화 화면)
CHAT_HTML = """<!doctype html><html style="zoom:2"><head><meta charset="utf-8"><style>
@font-face{font-family:P;font-weight:400;src:url('@F/PretendardGOV-Regular.subset.woff2')}
@font-face{font-family:P;font-weight:700;src:url('@F/PretendardGOV-Bold.subset.woff2')}
*{box-sizing:border-box;margin:0}body{font-family:P,sans-serif;background:#eceaf3;height:760px;overflow:hidden;letter-spacing:-.02em;word-break:keep-all}
.hd{height:56px;display:flex;align-items:center;gap:10px;padding:0 16px;background:#fff;border-bottom:1px solid #e3e1ec;font-weight:700;font-size:17px;color:#17162b}
.hd small{color:#8b89a3;font-weight:400;font-size:14px}
.list{position:absolute;left:0;right:0;top:56px;bottom:62px;overflow:hidden;display:flex;flex-direction:column;justify-content:flex-end;gap:10px;padding:14px}
.m{display:flex;gap:8px;align-items:flex-start;animation:in .35s ease-out}
.av{width:34px;height:34px;border-radius:12px;display:grid;place-items:center;color:#fff;font-weight:700;font-size:14px;flex:none}
.nm{font-size:12.5px;color:#55536e;margin-bottom:3px}
.bb{background:#fff;padding:9px 13px;border-radius:4px 16px 16px 16px;font-size:15.5px;line-height:1.45;color:#17162b;max-width:250px}
.me{justify-content:flex-end}.me .bb{background:#5b45f0;color:#fff;border-radius:16px 4px 16px 16px}
.lk{display:block;margin-top:8px;padding:10px 12px;border-radius:12px;background:#f3f1ff;color:#4330d4;text-decoration:none;font-weight:700;font-size:14px}
.lk small{display:block;color:#8b89a3;font-weight:400;font-size:12px;margin-top:2px}
.in{position:absolute;left:0;right:0;bottom:0;height:62px;background:#fff;border-top:1px solid #e3e1ec;display:flex;align-items:center;padding:0 14px}
.in div{flex:1;height:40px;border-radius:20px;background:#f2f1f7;color:#a3a1b8;font-size:14.5px;display:flex;align-items:center;padding:0 16px}
@keyframes in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
</style></head><body><div class="hd">우리 팀 <small>4</small></div><div class="list" id="L"></div><div class="in"><div>메시지 보내기</div></div>
<script>
const C={수진:'#2f80ed',태호:'#2f80ed',하늘:'#5b45f0',도윤:'#5b45f0'};
function add(who,text,link){const L=document.getElementById('L');const d=document.createElement('div');
 if(who==='도윤'){d.className='m me';d.innerHTML='<div class="bb">'+text+'</div>';}
 else{d.className='m';d.innerHTML='<div class="av" style="background:'+C[who]+'">'+who[0]+'</div><div><div class="nm">'+who+'</div><div class="bb">'+text+(link?'<a class="lk" id="lk" href="'+link+'">약속 잡아줘 · 팀 회식<small>링크를 눌러 한마디 남겨 주세요</small></a>':'')+'</div></div>';}
 L.appendChild(d);}
</script></body></html>"""

CHAT_MSGS = [("수진", "다음 주 회식 언제 돼요?"), ("태호", "저는 수요일 빼고요"), ("하늘", "금요일은 가족 모임이 있어서…"),
             ("도윤", "목요일은 다른 회식이 잡혀서 ㅠ"), ("태호", "장소는요? 저 사당이에요"), ("하늘", "저는 잠실이요. 강남 쪽?"),
             ("도윤", "저 여의도라 강남은 좀 멀어요")]


async def _tts(text: str, path: Path) -> list[dict]:
    sents = []
    with open(path, "wb") as f:
        async for ch in edge_tts.Communicate(text, VOICE, rate="+5%", boundary="SentenceBoundary").stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "SentenceBoundary":
                sents.append({"t": ch["offset"] / 1e7, "text": ch["text"]})
    return sents


def duration(path: Path) -> float:
    r = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


# ---------------------------------------------------------------- 1. 녹화
def record() -> dict:
    WORK.mkdir(parents=True, exist_ok=True)
    for f in WORK.glob("*.*"):
        f.unlink()
    audio = []
    for i, sc in enumerate(SCENES):
        p = WORK / f"n{i:02d}.mp3"
        sents = asyncio.run(_tts(sc[0], p))
        audio.append({"path": str(p), "dur": duration(p), "sents": sents})
    print("내레이션", round(sum(a["dur"] for a in audio), 1), "초")

    starts, state = [], {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge")
        t0 = time.monotonic()
        pages, offs = {}, {}
        for k in ("a", "b"):
            ctx = b.new_context(viewport={"width": CAP_W, "height": CAP_H}, record_video_dir=str(WORK / k),
                                record_video_size={"width": CAP_W, "height": CAP_H})
            ctx.add_init_script(ZOOM_JS)
            ctx.add_init_script(TOUCH_JS)
            ctx.add_init_script("try { Object.defineProperty(navigator, 'share', { value: undefined }); } catch (e) {}")
            ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=B)
            pages[k] = ctx.new_page()
            offs[k] = time.monotonic() - t0
        A, Bp = pages["a"], pages["b"]

        def move(pg, sel, dx=0.5, dy=0.5):
            box = pg.locator(sel).first.bounding_box()
            pg.mouse.move(box["x"] + box["width"] * dx, box["y"] + box["height"] * dy, steps=18)
            pg.wait_for_timeout(150)

        def tap(pg, sel, **kw):
            pg.locator(sel).first.scroll_into_view_if_needed()
            move(pg, sel, **kw)
            pg.locator(sel).first.click()

        def scroll_to(pg, y, ms=1100):
            pg.evaluate(f"""(() => {{ const s = scrollY, d = {y} - s, t0 = performance.now();
                const f = t => {{ const k = Math.min(1, (t - t0) / {ms}); scrollTo(0, s + d * (1 - Math.pow(1 - k, 3))); if (k < 1) requestAnimationFrame(f); }};
                requestAnimationFrame(f); }})()""")
            pg.wait_for_timeout(ms + 100)

        def top_of(pg, sel, off=70):
            return pg.evaluate(f"Math.max(0, document.querySelector('{sel}').getBoundingClientRect().top + scrollY - {off})")

        def scene(i, actions):
            start = time.monotonic() - t0
            starts.append(start)
            actions()
            left = start + audio[i]["dur"] + 0.7 - (time.monotonic() - t0)
            if left > 0:
                A.wait_for_timeout(int(left * 1000))
            print(f"장면 {i + 1}", round(time.monotonic() - t0 - start, 1), "초 / 해설", round(audio[i]["dur"], 1))

        def doc():
            return requests.get(f"{B}/api/m/{state['mid']}").json()

        def wait_doc(ok, limit=200):
            t = time.time()
            while time.time() - t < limit:
                d = doc()
                if ok(d):
                    return d
                A.wait_for_timeout(1000)
            raise SystemExit("AI가 시간 안에 끝내지 못했어요")

        A.goto(B)
        A.wait_for_selector("#create")
        Bp.set_content(CHAT_HTML.replace("@F", FONTS.as_uri()))
        A.wait_for_timeout(1200)
        lead = time.monotonic() - t0

        def s0():
            for who, text in CHAT_MSGS:
                Bp.evaluate("([w, t]) => add(w, t)", [who, text])
                Bp.wait_for_timeout(1050)
            move(A, ".hero, h1", 0.4, 0.5)
        scene(0, s0)

        def s1():
            tap(A, "#f-title")
            A.keyboard.type("팀 회식", delay=120)
            tap(A, "#when-chips .chip >> nth=0")
            tap(A, "#f-name")
            A.keyboard.type("수진", delay=120)
            tap(A, "#f-said")
            A.keyboard.type("월화는 출장이라 안 돼요. 강남에서 출발해요", delay=55)
            A.wait_for_timeout(300)
            tap(A, "#create button[type=submit]")
            A.wait_for_selector("#share", timeout=60000)
            A.wait_for_selector("#mine", timeout=60000)
            state["mid"] = A.url.rstrip("/").split("/")[-1]
            state["auth_a"] = json.loads(A.evaluate(f"localStorage.getItem('yaksok:{state['mid']}')"))
        scene(1, s1)

        def s2():
            A.wait_for_timeout(400)
            scroll_to(A, top_of(A, "#mine"))
            move(A, "#mine", 0.5, 0.35)
            A.wait_for_timeout(1500)
            move(A, "#mine", 0.5, 0.6)
        scene(2, s2)

        def s3():
            scroll_to(A, top_of(A, "#share"), 800)
            tap(A, "#share-btn")
            A.wait_for_timeout(900)
            Bp.evaluate("([w, t, l]) => add(w, t, l)", ["수진", "팀 회식 약속 잡아요! 각자 링크 눌러서 한마디씩 남겨 주세요 🙌", f"{B}/m/{state['mid']}"])
            Bp.wait_for_timeout(1500)
            tap(Bp, "#lk")
            Bp.wait_for_selector("#say-form")
        scene(3, s3)

        def s4():
            tap(Bp, "#s-name")
            Bp.keyboard.type("도윤", delay=120)
            tap(Bp, "#s-said")
            Bp.keyboard.type("목요일은 회식이 잡혀 있어서 어려울 것 같아요. 나머지는 다 괜찮고 여의도에서 출발해요", delay=45)
            tap(Bp, "#say-form button[type=submit]")
            Bp.wait_for_selector("#mine", timeout=60000)
            Bp.wait_for_timeout(300)
            scroll_to(Bp, top_of(Bp, "#mine"), 900)
            state["auth_b"] = json.loads(Bp.evaluate(f"localStorage.getItem('yaksok:{state['mid']}')"))
            # 다음 장면 시간을 아끼려고 태호·하늘은 미리 답하게 둔다
            state["rest"] = {}

            def answer(n, s):
                r = requests.post(f"{B}/api/m/{state['mid']}/people", json={"name": n, "said": s}, timeout=90)
                state["rest"][n] = r.json()
            state["threads"] = [threading.Thread(target=answer, args=x) for x in TEAM_REST]
            for t in state["threads"]:
                t.start()
        scene(4, s4)

        def s5():
            for t in state["threads"]:
                t.join()
            A.wait_for_timeout(3800)          # 방장 화면이 새 답을 받아 올 때까지(3.5초마다 새로 읽음)
            scroll_to(A, 0, 700)
            A.wait_for_timeout(600)
            y = A.evaluate("""(() => { const h = [...document.querySelectorAll('h2')].find(e => e.textContent.includes('다른 사람들 조건'));
                return h ? h.getBoundingClientRect().top + scrollY - 20 : 0; })()""")
            scroll_to(A, y, 1500)
            A.wait_for_timeout(900)
            scroll_to(A, y + 520, 1800)
        scene(5, s5)

        def s6():
            scroll_to(A, 0, 800)
            A.wait_for_selector("#plan-btn")
            tap(A, "#plan-btn")
            A.wait_for_selector(".thinking", timeout=20000)
            scroll_to(A, top_of(A, ".thinking", 80), 700)
            d = wait_doc(lambda d: not d["planning"]["running"])
            if not [q for q in d["questions"] if not q.get("answer") and q["to"] == state["auth_b"]["person_id"]]:
                raise SystemExit("AI가 도윤에게 질문하지 않았어요. 다시 실행해 주세요.")
        scene(6, s6)

        def s7():
            Bp.wait_for_selector(".question", timeout=15000)
            scroll_to(Bp, top_of(Bp, ".question", 90), 900)
            move(Bp, ".question", 0.5, 0.3)
            Bp.wait_for_timeout(2600)
            qs = [q for q in doc()["questions"] if not q.get("answer")]
            q = next(q for q in qs if q["to"] == state["auth_b"]["person_id"])
            # 다른 사람에게 간 질문은 그 사람이 API로 먼저 답한다(마지막 보기, 보통 '어려워요')
            for o in qs:
                if o is q:
                    continue
                who = next(x for x in state["rest"].values() if x["person_id"] == o["to"]) if o["to"] != state["auth_a"]["person_id"] else state["auth_a"]
                requests.post(f"{B}/api/m/{state['mid']}/answer", json={"person_id": who["person_id"], "token": who["token"],
                                                                        "qid": o["id"], "answer": o["choices"][-1]}).raise_for_status()
            pick = next((c for c in q["choices"] if "늦" in c), q["choices"][0])
            tap(Bp, f".question [data-answer='{pick}']")
        scene(7, s7)

        def s8():
            A.wait_for_selector(".thinking", timeout=20000)
            scroll_to(A, top_of(A, ".thinking", 80), 700)
            wait_doc(lambda d: not d["planning"]["running"] and d.get("plan") and d["plan"].get("status") == "proposed")
            A.wait_for_selector(".plan .plan__hero, .plan", timeout=15000)
        scene(8, s8)

        def s9():
            A.wait_for_timeout(1500)
            scroll_to(A, top_of(A, ".plan", 80), 900)
            A.wait_for_timeout(2200)
            scroll_to(A, top_of(A, ".plan", 80) + 330, 1300)
            A.wait_for_timeout(2600)
            scroll_to(A, top_of(A, ".plan", 80) + 800, 1300)
            A.wait_for_timeout(3000)
            scroll_to(A, top_of(A, ".plan", 80) + 1250, 1300)
            Bp.evaluate("window.__hideTouch && window.__hideTouch()")
            scroll_to(Bp, top_of(Bp, ".plan", 80), 1200)
        scene(9, s9)

        def s10():
            tap(A, ".steps-log summary")
            A.wait_for_timeout(2200)
            Bp.wait_for_selector("[data-vote=yes]")
            tap(Bp, "[data-vote=yes]")
            for n, x in state["rest"].items():
                requests.post(f"{B}/api/m/{state['mid']}/vote", json={"person_id": x["person_id"], "token": x["token"], "vote": "yes"})
            A.wait_for_timeout(1200)
            tap(A, "[data-vote=yes]")
            A.wait_for_timeout(2200)
            scroll_to(A, 0, 900)
            A.wait_for_timeout(600)
            scroll_to(A, top_of(A, ".plan", 80), 900)
            Bp.reload()
            Bp.wait_for_selector(".plan")
            scroll_to(Bp, top_of(Bp, ".plan", 80), 700)
        scene(10, s10)

        def s11():
            scroll_to(A, top_of(A, "#settle", 70), 1300)
            tap(A, "#settle-form textarea")
            A.keyboard.type("총 18만 4천 원 나왔어요. 도윤 님은 늦게 와서 2만 원만 내 주세요", delay=45)
            tap(A, "#settle-form button[type=submit]")
            A.wait_for_selector("#settle .shares", timeout=60000)
            A.wait_for_timeout(500)
            scroll_to(A, top_of(A, "#settle .shares", 260), 1000)
        scene(11, s11)

        def s12():
            A.evaluate("window.__hideTouch && window.__hideTouch()")
            scroll_to(A, 0, 1600)
            A.wait_for_timeout(500)
        scene(12, s12)
        A.wait_for_timeout(1200)
        total = time.monotonic() - t0
        videos = {k: str(Path(p.video.path())) for k, p in pages.items()}
        for p in pages.values():
            p.context.close()
        b.close()

    timing = {"lead": lead, "total": total, "starts": starts, "videos": videos, "offs": offs, "audio": audio, "mid": state.get("mid")}
    (WORK / "timing.json").write_text(json.dumps(timing, ensure_ascii=False, indent=1), encoding="utf-8")
    return timing


# ---------------------------------------------------------------- 2. 옆 설명·자막 그림
def font_face() -> str:
    return "".join(f'@font-face{{font-family:P;font-weight:{w};src:url("{(FONTS / f).as_uri()}")}}'
                   for w, f in [(400, "PretendardGOV-Regular.subset.woff2"), (500, "PretendardGOV-Medium.subset.woff2"),
                                (700, "PretendardGOV-Bold.subset.woff2")])


FRAME_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:1920px;height:1080px;overflow:hidden;font-family:P,"Malgun Gothic",sans-serif;color:#fff;letter-spacing:-0.02em;word-break:keep-all;
  background:radial-gradient(1300px 1000px at 0% 0%,#4a36d8 0%,#2a1d8f 42%,#140f45 100%)}
.side{position:absolute;left:72px;top:64px;width:560px;height:952px}
.brand{display:flex;align-items:center;gap:12px;font-size:26px;font-weight:700}
.brand svg{width:44px;height:44px}
.no{margin-top:150px;font-size:22px;font-weight:700;color:#b9adff;letter-spacing:.04em}
.no b{font-size:64px;color:#fff;letter-spacing:-0.02em;margin-right:8px}
h1{margin-top:6px;font-size:56px;line-height:1.22;font-weight:700;letter-spacing:-0.04em}
ul{list-style:none;margin-top:32px;display:grid;gap:16px}
li{position:relative;padding-left:26px;font-size:28px;line-height:1.4;font-weight:500;color:#dcd6ff}
li::before{content:"";position:absolute;left:0;top:15px;width:10px;height:10px;border-radius:50%;background:#ffc94d}
.prog{position:absolute;left:0;bottom:0;width:480px;display:flex;gap:6px}
.prog i{flex:1;height:6px;border-radius:3px;background:rgba(255,255,255,.16)}
.prog i.d{background:#8a76ff}.prog i.c{background:#ffc94d}
.ph{position:absolute;top:@PYpx;width:@PWpx;height:@PHpx;border-radius:34px;background:#fff;
  box-shadow:0 0 0 10px #0d0a2e,0 0 0 11px rgba(255,255,255,.12),0 40px 90px rgba(0,0,0,.5)}
.lab{position:absolute;top:44px;width:@PWpx;text-align:center;font-size:24px;font-weight:700;color:#bdb3f5;transition:none}
.lab span{display:inline-flex;align-items:center;gap:10px;padding:8px 18px;border-radius:999px;background:rgba(255,255,255,.08)}
.lab i{width:28px;height:28px;border-radius:50%;display:inline-grid;place-items:center;font-style:normal;font-size:15px;color:#fff}
.lab.on{color:#17162b}.lab.on span{background:#ffc94d}
.sub{position:absolute;left:@SXpx;right:40px;top:@SUBpx;bottom:18px;display:flex;align-items:center;justify-content:center;text-align:center;
  font-size:31px;line-height:1.4;font-weight:500;color:#fff;text-shadow:0 2px 10px rgba(0,0,0,.4);padding:0 20px}
""".replace("@PY", str(PY)).replace("@PW", str(PW)).replace("@PH", str(PH)).replace("@SUB", str(PY + PH + 22)).replace("@SX", str(PAX - 60))

LOGO = ('<svg viewBox="0 0 32 32"><rect width="32" height="32" rx="10" fill="#5b45f0"/><rect x="7.5" y="9" width="17" height="15.5" rx="3.5" fill="#fff"/>'
        '<rect x="7.5" y="9" width="17" height="4.6" rx="2.3" fill="#ffc94d"/><rect x="11" y="6.6" width="2.4" height="5" rx="1.2" fill="#fff"/>'
        '<rect x="18.6" y="6.6" width="2.4" height="5" rx="1.2" fill="#fff"/><path d="M11.8 18.6l2.8 2.8 5.6-5.6" fill="none" stroke="#5b45f0" '
        'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def frame_html(i: int, sub: str) -> str:
    _, title, keys, focus = SCENES[i]
    n = len(SCENES)
    prog = "".join(f'<i class="{"d" if k < i else "c" if k == i else ""}"></i>' for k in range(n))
    lis = "".join(f"<li>{escape(k)}</li>" for k in keys)
    labs = (f"<div class='lab{' on' if 'a' in focus else ''}' style='left:{PAX}px'><span><i style='background:#2f80ed'>수</i>수진 · 방장</span></div>"
            f"<div class='lab{' on' if 'b' in focus else ''}' style='left:{PBX}px'><span><i style='background:#5b45f0'>도</i>도윤 · 친구</span></div>")
    return (f"<div class='side'><div class='brand'>{LOGO}약속 잡아줘</div>"
            f"<p class='no'><b>{i + 1:02d}</b>/ {n:02d}</p><h1>{escape(title)}</h1><ul>{lis}</ul><div class='prog'>{prog}</div></div>"
            f"{labs}<div class='ph' style='left:{PAX}px'></div><div class='ph' style='left:{PBX}px'></div>"
            f"<div class='sub'>{escape(sub)}</div>")


TITLE_CSS = """
.t-wrap{position:absolute;left:160px;top:0;bottom:0;width:860px;display:flex;flex-direction:column;justify-content:center}
.t-logo svg{width:116px;height:116px;filter:drop-shadow(0 18px 40px rgba(20,10,120,.55))}
.t-name{margin-top:40px;font-size:118px;font-weight:700;letter-spacing:-0.06em;line-height:1.02}
.t-name i{font-style:normal;color:#ffc94d}
.t-line{margin-top:30px;font-size:42px;line-height:1.42;font-weight:500;color:#dcd6ff;letter-spacing:-0.03em}
.t-line em{font-style:normal;color:#ffc94d;font-weight:700}
.t-keys{margin-top:44px;display:flex;gap:12px}
.t-keys span{padding:12px 22px;border-radius:999px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.16);font-size:24px;font-weight:500;color:#eeeaff}
.t-foot{position:absolute;left:160px;bottom:80px;font-size:22px;color:#a99ee8;letter-spacing:0}
.t-chat{position:absolute;right:160px;top:50%;transform:translateY(-50%);width:560px;display:grid;gap:16px}
.t-b{justify-self:start;background:#fff;color:#17162b;border-radius:8px 26px 26px 26px;padding:18px 24px;font-size:27px;box-shadow:0 24px 60px rgba(0,0,0,.35)}
.t-b b{color:#5b45f0;margin-right:10px}
.t-b:nth-child(2){margin-left:40px}.t-b:nth-child(3){margin-left:12px}
.t-ai{justify-self:end;background:linear-gradient(135deg,#6a55ff,#4330d4);color:#fff;border-radius:26px 26px 8px 26px;padding:20px 26px;font-size:28px;font-weight:700;line-height:1.4;box-shadow:0 24px 60px rgba(0,0,0,.4);max-width:520px}
.t-ai b{color:#ffc94d;margin-right:10px}
"""


def title_html() -> str:
    return ("<div class='t-wrap'><div class='t-logo'>" + LOGO + "</div><div class='t-name'>약속 잡아줘<i>.</i></div>"
            "<p class='t-line'>단톡방 약속, <em>링크 하나</em><br>각자 한마디 → AI가 날짜 · 장소 · 식당까지</p>"
            "<div class='t-keys'><span>말 이해</span><span>공평한 중간 지점</span><span>막히면 대신 질문</span><span>정산</span></div></div>"
            "<div class='t-chat'><div class='t-b'><b>태호</b>수요일은 야간 근무예요</div><div class='t-b'><b>하늘</b>금요일은 가족 모임!</div>"
            "<div class='t-b'><b>도윤</b>목요일은 회식이 있어요</div>"
            "<div class='t-ai'><b>AI</b>도윤 님, 목요일만 세 분이 되는데 늦게라도 오실 수 있을까요?</div></div>"
            "<p class='t-foot'>일상을 바꿀 생성형 AI · AI 에이전트 활용 공모전 · 시연 영상</p>")


def compose(timing: dict) -> None:
    FRAMES.mkdir(parents=True, exist_ok=True)
    for f in FRAMES.glob("*"):
        f.unlink()
    lead, total, starts, audio = timing["lead"], timing["total"], timing["starts"], timing["audio"]
    end = total - lead

    segs = []
    for i, (st, a) in enumerate(zip(starts, audio)):
        base = st - lead
        sents = a["sents"] or [{"t": 0, "text": SCENES[i][0]}]
        for j, s in enumerate(sents):
            segs.append((base if j == 0 else base + s["t"], i, s["text"]))
    segs[0] = (0.0, *segs[0][1:])

    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge")
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        base = FRAMES / "base.html"
        base.write_text(f"<!doctype html><html><head><meta charset='utf-8'><style>{font_face()}{FRAME_CSS}{TITLE_CSS}</style></head><body>"
                        f"{frame_html(0, '가')}</body></html>", encoding="utf-8")
        pg.goto(base.as_uri())
        pg.evaluate("document.fonts.ready")
        pg.evaluate("h => { document.body.innerHTML = h; }", title_html())
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(150)
        pg.screenshot(path=str(FRAMES / "title.png"))
        for k, (_, i, text) in enumerate(segs):
            pg.evaluate("h => { document.body.innerHTML = h; }", frame_html(i, text))
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(60)
            pg.screenshot(path=str(FRAMES / f"f{k:03d}.png"))
        b.close()

    lines = []
    for k, (t, _, _) in enumerate(segs):
        nxt = segs[k + 1][0] if k + 1 < len(segs) else end
        d = max(0.04, nxt - t) + (HOLD if k == 0 else 0) + (OUTRO if k == len(segs) - 1 else 0)
        lines += [f"file '{(FRAMES / f'f{k:03d}.png').as_posix()}'", f"duration {d:.3f}"]
    lines.append(f"file '{(FRAMES / f'f{len(segs) - 1:03d}.png').as_posix()}'")
    (WORK / "frames.txt").write_text("\n".join(lines), encoding="utf-8")

    mask = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, PW - 1, PH - 1], radius=34, fill=255)
    mask.save(WORK / "mask.png")

    va, vb = timing["videos"]["a"], timing["videos"]["b"]
    sa, sb = lead - timing["offs"]["a"], lead - timing["offs"]["b"]
    inputs = ["-f", "concat", "-safe", "0", "-i", str(WORK / "frames.txt"),
              "-ss", f"{sa:.2f}", "-i", va, "-ss", f"{sb:.2f}", "-i", vb, "-loop", "1", "-i", str(WORK / "mask.png")]
    t0 = INTRO - XF
    total_out = t0 + HOLD + end + OUTRO
    inputs += ["-loop", "1", "-framerate", "30", "-t", f"{INTRO:.2f}", "-i", str(FRAMES / "title.png")]
    pad = f"tpad=start_mode=clone:start_duration={HOLD}:stop_mode=clone:stop_duration={OUTRO + 1}"
    filters = [f"[1:v]fps=30,scale={PW}:{PH}:flags=lanczos,{pad},format=yuva420p[va]",
               f"[2:v]fps=30,scale={PW}:{PH}:flags=lanczos,{pad},format=yuva420p[vb]",
               "[3:v]format=gray,split=2[m1][m2]", "[va][m1]alphamerge[vam]", "[vb][m2]alphamerge[vbm]",
               "[0:v]fps=30,format=yuv420p[bg]",
               f"[bg][vam]overlay={PAX}:{PY}:shortest=1[bg2]",
               f"[bg2][vbm]overlay={PBX}:{PY}:shortest=1,format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[main]",
               "[4:v]fps=30,format=yuv420p,setsar=1,fade=t=in:d=1.2,settb=AVTB,setpts=PTS-STARTPTS[tt]",
               f"[tt][main]xfade=transition=fade:duration={XF}:offset={t0:.2f},"
               f"fade=t=out:st={total_out - 1.2:.2f}:d=1.2,format=yuv420p[outv]"]
    first = 5
    for k, (a, st) in enumerate(zip(audio, starts), start=first):
        inputs += ["-i", a["path"]]
        ms = max(0, int((st - lead + t0 + HOLD) * 1000))
        filters.append(f"[{k}]adelay={ms}|{ms}[a{k}]")
    mix = "".join(f"[a{k}]" for k in range(first, first + len(audio)))
    filters.append(f"{mix}amix=inputs={len(audio)}:normalize=0,apad,aresample=44100,"
                   f"aformat=channel_layouts=stereo,asplit=2[voice][key]")
    bgm = WORK / "bgm.wav"
    make_bgm.make(total_out + 1, bgm)
    k = first + len(audio)
    inputs += ["-i", str(bgm)]
    filters.append(f"[{k}]volume={BGM_VOL},afade=t=in:curve=qsin:d=2.5,afade=t=out:st={total_out - 4:.2f}:d=4[bg0]")
    filters.append("[bg0][key]sidechaincompress=threshold=0.02:ratio=4:attack=30:release=600:makeup=1[bgd]")
    filters.append("[voice][bgd]amix=inputs=2:normalize=0[a]")
    cmd = [FF, "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[outv]", "-map", "[a]",
           "-t", f"{total_out:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
           "-r", "30", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(OUT)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if r.returncode:
        print(r.stderr[-3000:])
        raise SystemExit("ffmpeg 실패")
    print(OUT, f"{duration(OUT):.1f}초 · 자막 {len(segs)}개")


def main() -> None:
    if "--compose" in sys.argv:
        timing = json.loads((WORK / "timing.json").read_text(encoding="utf-8"))
    else:
        timing = record()
    compose(timing)


if __name__ == "__main__":
    main()
