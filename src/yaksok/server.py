"""약속 잡아줘 — 웹 서버 (FastAPI).

화면은 web/ 의 한 페이지 앱이다. 약속 주소는 /m/{id}.
참석자는 로그인 없이 이름만 쓴다. 자기 답을 고치거나 투표할 때는 브라우저에 저장된 token 으로 본인임을 확인한다.
"""
from __future__ import annotations

import os
import secrets
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

from . import ai, places, planner, store, transit  # noqa: E402

WEB = ROOT / "web"
PUBLIC = os.getenv("PUBLIC_DEMO", "0") == "1"
LIMITS = {"understand": 400, "plan": 120, "range": 200, "settle": 150}
_usage: dict[str, int] = {}
_usage_day = [date.today()]

app = FastAPI(title="약속 잡아줘")
DEMO_ID = "demo"


@app.on_event("startup")
def seed_demo():
    """예시 약속(구경용)을 저장소에 넣어 둔다. 구경만 할 수 있고 고칠 수는 없다."""
    import json
    f = ROOT / "data" / "demo.json"
    if f.exists():  # 예시는 고칠 수 없으니 켤 때마다 파일 내용으로 맞춘다
        store.put(json.loads(f.read_text(encoding="utf-8")))


def _not_demo(mid: str) -> None:
    if mid == DEMO_ID:
        raise HTTPException(403, "예시 약속은 구경만 할 수 있어요. 처음 화면에서 새 약속을 만들어 보세요!")


def _spend(kind: str) -> None:
    if _usage_day[0] != date.today():
        _usage.clear()
        _usage_day[0] = date.today()
    if PUBLIC and _usage.get(kind, 0) >= LIMITS[kind]:
        raise HTTPException(429, "오늘 시연용 AI 사용량을 다 썼어요. 내일 다시 써 주세요.")
    _usage[kind] = _usage.get(kind, 0) + 1


def _need_ai():
    if not ai.enabled():
        raise HTTPException(503, "AI 키가 설정되지 않았어요(ANTHROPIC_API_KEY).")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _doc(mid: str) -> dict:
    d = store.get(mid)
    if not d:
        raise HTTPException(404, "없는 약속이에요. 주소를 다시 확인해 주세요.")
    return d


def _person(doc: dict, pid: str | None, token: str | None) -> dict | None:
    for p in doc["people"]:
        if p["id"] == pid and token and secrets.compare_digest(p["token"], token):
            return p
    return None


# ---------- 화면에 보낼 모양 ----------
def public_view(doc: dict) -> dict:
    v = {k: doc[k] for k in ("id", "title", "range", "created", "status", "questions", "votes", "settle") if k in doc}
    v["people"] = [{"id": p["id"], "name": p["name"], "said": p.get("said", ""), "parsed": p.get("parsed"),
                    "host": p["id"] == doc["host"], "updated": p.get("updated")} for p in doc["people"]]
    v["planning"] = doc.get("planning") or {"running": False, "steps": []}
    v["plan"] = enrich_plan(doc) if doc.get("plan") else None
    v["date_labels"] = {d: planner.day_label(d) for d in doc["range"]["dates"]}
    v["ai"] = ai.enabled()
    return v


def enrich_plan(doc: dict) -> dict:
    p = dict(doc["plan"])
    st = p["station"]
    p["area"] = places.area_label(st)
    p["date_label"] = planner.day_label(p["date"])
    travel = []
    for person in planner.answered(doc):
        o = person["parsed"].get("origin")
        r = transit.minutes(o, st) if o else None
        travel.append({"name": person["name"], "from": o or "", "min": r["min"] if r else None,
                       "transfers": r["transfers"] if r else None, "lines": r["lines"] if r else []})
    p["travel"] = travel
    rests = []
    for r in p.get("restaurants", []):
        rests.append({**r, "link": r.get("url") or places.map_link(r["name"], st)})
    p["restaurants"] = rests
    return p


# ---------- 요청 모양 ----------
class CreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=40)
    when: str = Field(default="", max_length=80)
    name: str = Field(min_length=1, max_length=12)
    said: str = Field(default="", max_length=400)


class SayIn(BaseModel):
    name: str = Field(min_length=1, max_length=12)
    said: str = Field(min_length=1, max_length=400)
    person_id: str | None = None
    token: str | None = None


class AuthIn(BaseModel):
    person_id: str
    token: str


class AnswerIn(AuthIn):
    qid: str
    answer: str = Field(min_length=1, max_length=120)


class VoteIn(AuthIn):
    vote: str  # yes / no


class SettleIn(AuthIn):
    said: str = Field(min_length=1, max_length=300)


# ---------- API ----------
@app.get("/api/status")
def status():
    return {"ok": True, "ai": ai.enabled(), "food_key": bool(os.getenv("KAKAO_REST_KEY")),
            "stations": len(transit.stations()), "public": PUBLIC,
            "db": "postgres" if store.PG_URL else "file"}


@app.post("/api/meetings")
def create(body: CreateIn):
    _need_ai()
    _spend("range")
    rng = ai.read_range(body.when)
    mid = store.new_id()
    while store.get(mid):
        mid = store.new_id()
    host = {"id": store.new_id(8), "token": secrets.token_urlsafe(16), "name": body.name.strip(),
            "said": "", "parsed": None, "updated": None}
    doc = {"id": mid, "title": body.title.strip(), "when": body.when, "range": rng, "created": _now(),
           "host": host["id"], "people": [host], "questions": [], "votes": {}, "plan": None,
           "planning": {"running": False, "steps": []}, "status": "collecting", "settle": None}
    store.put(doc)
    if body.said.strip():
        _say(mid, host, body.said.strip())
    return {"id": mid, "person_id": host["id"], "token": host["token"]}


@app.get("/api/m/{mid}")
def view(mid: str):
    return public_view(_doc(mid))


def _say(mid: str, person: dict, said: str) -> dict:
    doc = _doc(mid)
    _spend("understand")
    parsed = ai.understand(doc, person["name"], said)

    def fn(d):
        for p in d["people"]:
            if p["id"] == person["id"]:
                p.update(said=said, parsed=parsed, updated=_now())
                break
        else:
            d["people"].append({**person, "said": said, "parsed": parsed, "updated": _now()})
        # 조건이 바뀌면 투표는 다시
        if d.get("plan"):
            d["votes"] = {}
    store.update(mid, fn)
    return parsed


@app.post("/api/m/{mid}/people")
def say(mid: str, body: SayIn):
    _not_demo(mid)
    _need_ai()
    doc = _doc(mid)
    me = _person(doc, body.person_id, body.token)
    if me is None:
        if any(p["name"] == body.name.strip() for p in doc["people"]):
            raise HTTPException(409, f"'{body.name}' 이름이 이미 있어요. 다른 이름(예: {body.name}2)으로 써 주세요.")
        if len(doc["people"]) >= 12:
            raise HTTPException(400, "한 약속에는 12명까지 참여할 수 있어요.")
        me = {"id": store.new_id(8), "token": secrets.token_urlsafe(16), "name": body.name.strip()}
    try:
        parsed = _say(mid, me, body.said.strip())
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"AI가 잠깐 답하지 못했어요. 다시 눌러 주세요. ({type(e).__name__})")
    return {"person_id": me["id"], "token": me["token"], "parsed": parsed}


@app.post("/api/m/{mid}/plan")
def start_plan(mid: str):
    _not_demo(mid)
    _need_ai()
    doc = _doc(mid)
    if len(planner.answered(doc)) < 2:
        raise HTTPException(400, "두 명 이상 답하면 정할 수 있어요.")
    if (doc.get("planning") or {}).get("running"):
        started = doc["planning"].get("started_ts", 0)
        if time.time() - started < 240:
            return {"ok": True, "running": True}
    _spend("plan")
    _kick_plan(mid)
    return {"ok": True, "running": True}


def _kick_plan(mid: str) -> None:
    def fn(d):
        d["planning"] = {"running": True, "steps": [], "error": "", "started": _now(), "started_ts": time.time()}
    store.update(mid, fn)
    threading.Thread(target=_run_plan, args=(mid,), daemon=True).start()


STEP_TEXT = {
    "view_people": "참석자 조건 확인", "rank_dates": "날짜 맞추기", "rank_places": "중간 지점 계산",
    "search_food": "식당 찾기", "ask_person": "중재 질문", "propose": "약속 안 정리",
}


def _run_plan(mid: str) -> None:
    def log(kind, why):
        def fn(d):
            d["planning"]["steps"].append({"kind": kind, "title": STEP_TEXT.get(kind, kind), "text": why, "at": _now()})
        store.update(mid, fn)

    asked: list[dict] = []

    def ask(person, q, choices):
        asked.append({"person": person, "q": q, "choices": choices})

    try:
        doc = _doc(mid)
        result = ai.plan(doc, log, ask)

        def fn(d):
            names = {p["name"]: p["id"] for p in d["people"]}
            for a in asked:
                if any(q["to_name"] == a["person"] and q["text"] == a["q"] for q in d["questions"]):
                    continue
                d["questions"].append({"id": store.new_id(6), "to": names.get(a["person"]), "to_name": a["person"],
                                       "text": a["q"], "choices": a["choices"][:3], "answer": None, "asked": _now()})
            d["plan"] = {**result, "made": _now()}
            d["votes"] = {}
            d["status"] = "proposed"
            d["planning"]["running"] = False
        store.update(mid, fn)
    except Exception as e:  # 화면에 보여 줄 짧은 오류
        msg = str(e) if isinstance(e, RuntimeError) else f"AI가 잠깐 답하지 못했어요 ({type(e).__name__}). 다시 눌러 주세요."

        def fn(d):
            d["planning"]["running"] = False
            d["planning"]["error"] = msg
        store.update(mid, fn)


@app.post("/api/m/{mid}/answer")
def answer(mid: str, body: AnswerIn):
    _not_demo(mid)
    doc = _doc(mid)
    me = _person(doc, body.person_id, body.token)
    if not me:
        raise HTTPException(403, "본인만 답할 수 있어요.")
    q = next((q for q in doc["questions"] if q["id"] == body.qid), None)
    if not q or q["to"] != me["id"]:
        raise HTTPException(404, "질문을 찾지 못했어요.")

    def fn(d):
        for x in d["questions"]:
            if x["id"] == body.qid:
                x["answer"] = body.answer
                x["answered"] = _now()
    store.update(mid, fn)
    doc = _doc(mid)
    # 남은 질문이 없으면 답을 반영해 다시 정한다
    if ai.enabled() and not any(x["answer"] is None for x in doc["questions"]):
        _spend("plan")
        _kick_plan(mid)
    return {"ok": True}


@app.post("/api/m/{mid}/vote")
def vote(mid: str, body: VoteIn):
    _not_demo(mid)
    doc = _doc(mid)
    me = _person(doc, body.person_id, body.token)
    if not me:
        raise HTTPException(403, "이 약속에 답한 사람만 투표할 수 있어요.")
    if not doc.get("plan"):
        raise HTTPException(400, "아직 정해진 안이 없어요.")

    def fn(d):
        d["votes"][me["id"]] = "yes" if body.vote == "yes" else "no"
        voters = [p for p in d["people"] if p.get("parsed")]
        yes = sum(1 for p in voters if d["votes"].get(p["id"]) == "yes")
        if voters and yes == len(voters):
            d["status"] = "confirmed"
        elif d["status"] == "confirmed":
            d["status"] = "proposed"
    return {"ok": True, "status": store.update(mid, fn)["status"]}


@app.post("/api/m/{mid}/confirm")
def confirm(mid: str, body: AuthIn):
    _not_demo(mid)
    doc = _doc(mid)
    me = _person(doc, body.person_id, body.token)
    if not me or me["id"] != doc["host"]:
        raise HTTPException(403, "방장만 확정할 수 있어요.")
    if not doc.get("plan"):
        raise HTTPException(400, "아직 정해진 안이 없어요.")
    store.update(mid, lambda d: d.update(status="confirmed"))
    return {"ok": True}


@app.get("/api/m/{mid}/ics")
def ics(mid: str):
    doc = _doc(mid)
    p = doc.get("plan")
    if not p:
        raise HTTPException(404, "아직 정해진 약속이 없어요.")
    start = datetime.fromisoformat(f"{p['date']}T{p.get('time') or '19:00'}")
    end = start + timedelta(hours=2)
    place = f"{p['station']}역"
    if p.get("restaurants"):
        place = f"{p['restaurants'][0]['name']} ({place})"
    fmt = "%Y%m%dT%H%M%S"
    body = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//yaksok//KO", "CALSCALE:GREGORIAN", "BEGIN:VEVENT",
        f"UID:{mid}-{p['date']}@yaksok", f"DTSTAMP:{datetime.utcnow().strftime(fmt)}Z",
        f"DTSTART;TZID=Asia/Seoul:{start.strftime(fmt)}", f"DTEND;TZID=Asia/Seoul:{end.strftime(fmt)}",
        f"SUMMARY:{doc['title']}", f"LOCATION:{place}",
        "DESCRIPTION:" + " / ".join(p.get("reasons", []))[:300].replace(",", "\\,"),
        "BEGIN:VALARM", "TRIGGER:-PT2H", "ACTION:DISPLAY", f"DESCRIPTION:{doc['title']} 2시간 전", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR", ""])
    return Response(body.encode("utf-8"), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename=yaksok-{mid}.ics"})


@app.post("/api/m/{mid}/settle")
def settle(mid: str, body: SettleIn):
    _not_demo(mid)
    _need_ai()
    doc = _doc(mid)
    if not _person(doc, body.person_id, body.token):
        raise HTTPException(403, "이 약속에 답한 사람만 정산할 수 있어요.")
    _spend("settle")
    names = [p["name"] for p in doc["people"]]
    try:
        out = ai.settle(names, body.said)
    except Exception as e:
        raise HTTPException(502, f"AI가 잠깐 답하지 못했어요. 다시 눌러 주세요. ({type(e).__name__})")
    # 합이 총액과 맞는지 규칙으로 확인하고, 어긋나면 첫 사람(보통 계산한 사람) 몫으로 맞춘다
    shares = out.get("shares") or []
    diff = out.get("total", 0) - sum(x["amount"] for x in shares)
    if shares and diff:
        shares[0]["amount"] += diff
        shares[0]["why"] = shares[0].get("why") or "100원 단위 맞춤"
    out["said"] = body.said
    store.update(mid, lambda d: d.update(settle=out))
    return out


# ---------- 화면 ----------
app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(WEB / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/")
@app.get("/m/{mid}")
def page(mid: str | None = None):
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})


@app.exception_handler(HTTPException)
def http_error(_req: Request, exc: HTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)


def main():
    import uvicorn
    port = int(os.getenv("PORT", "8780"))
    if os.getenv("OPEN_BROWSER") == "1":
        import webbrowser
        threading.Timer(2.0, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    uvicorn.run("yaksok.server:app", host="127.0.0.1", port=port, reload=False)


if __name__ == "__main__":
    main()
