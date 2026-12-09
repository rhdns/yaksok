"""AI가 하는 일.

1. read_range   : 방장이 쓴 '다음 주 평일 저녁', '12월 셋째 주쯤' 같은 말을 날짜 범위로 바꾼다.
2. understand   : 참석자가 편하게 한 말("금요일은 야근, 고기 말고, 나 판교 살아")을
                  날짜별 가능 여부·출발역·음식·예산·술로 정리하고, 빠진 게 있으면 되묻는다.
3. plan (에이전트): 도구(planner.py)를 스스로 골라 부르며 날짜 → 중간 지점 → 식당을 정한다.
                  한 사람 때문에 다 막히면 그 사람에게 물어볼 질문을 만들고(중재), 끝나면 약속 안을 낸다.
4. settle       : "총 12만 8천 원, 민수는 술 안 마셨으니 술값 빼 줘" 같은 말로 정산한다.
"""
from __future__ import annotations

import json
import os
from datetime import date, timedelta
from typing import Callable

from . import places, planner, transit

MODEL = os.getenv("LLM_MODEL", "claude-opus-5-5")
EFFORT = os.getenv("LLM_EFFORT", "low")
PLAN_EFFORT = os.getenv("LLM_PLAN_EFFORT", "low")
BETAS = ["server-side-fallback-2026-07-01"]
WEEK = "월화수목금토일"

_client = None


def enabled() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY"))


def client():
    global _client
    import anthropic
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def _obj(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or list(props), "additionalProperties": False}


STR = {"type": "string"}
STRS = {"type": "array", "items": STR}
INT = {"type": "integer"}


def _ask(system: list[dict] | str, user: str, schema: dict, effort: str = EFFORT, max_tokens: int = 8000) -> dict:
    resp = client().beta.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        betas=BETAS,
        fallbacks="default",
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("AI가 이 내용을 처리하지 않았습니다.")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("AI 답이 너무 길어 잘렸습니다.")
    return json.loads(next(b.text for b in resp.content if b.type == "text"))


def dlabel(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.month}/{x.day}({WEEK[x.weekday()]})"


# ---------- 1. 기간 읽기 ----------
RANGE_SCHEMA = _obj({
    "from": STR, "to": STR, "label": STR, "time_hint": STR,
    "weekdays_only": {"type": "boolean"}, "weekend_only": {"type": "boolean"},
})
RANGE_SYSTEM = """모임 약속을 잡는 서비스다. 방장이 '언제쯤' 만나고 싶은지 편하게 쓴 말을 날짜 범위로 바꾼다.
- from/to: YYYY-MM-DD. 오늘 이후. 범위는 최대 21일. 말이 없으면 내일부터 7일.
- '다음 주'는 다음 주 월요일~일요일. '이번 주말'은 이번 토~일. '연말'은 오늘~12월 31일(21일 넘으면 줄임).
- weekdays_only/weekend_only: '평일'·'주말'이라고 했을 때만 true.
- time_hint: 시간대가 있으면 짧게('저녁 7시쯤', '점심'), 없으면 '저녁'.
- label: 화면에 보일 짧은 말(예: '12/14(월)~12/18(금) 평일 저녁')."""


def read_range(text: str, today: date | None = None) -> dict:
    today = today or date.today()
    if enabled() and text.strip():
        try:
            r = _ask(RANGE_SYSTEM, f"오늘: {today.isoformat()}({WEEK[today.weekday()]})\n방장이 쓴 말: {text}", RANGE_SCHEMA)
            a, b = date.fromisoformat(r["from"]), date.fromisoformat(r["to"])
            if a < today:
                a = today
            if b < a:
                b = a
            if (b - a).days > 20:
                b = a + timedelta(days=20)
            return _range(a, b, r.get("label") or text, r.get("time_hint") or "저녁",
                          r.get("weekdays_only"), r.get("weekend_only"))
        except Exception:
            pass
    a = today + timedelta(days=1)
    return _range(a, a + timedelta(days=6), text or "앞으로 일주일", "저녁", False, False)


def _range(a: date, b: date, label: str, hint: str, weekdays: bool | None, weekend: bool | None) -> dict:
    dates = []
    d = a
    while d <= b:
        if not (weekdays and d.weekday() >= 5) and not (weekend and d.weekday() < 5):
            dates.append(d.isoformat())
        d += timedelta(days=1)
    if not dates:
        dates = [a.isoformat()]
    return {"from": dates[0], "to": dates[-1], "dates": dates, "label": label, "time_hint": hint}


# ---------- 2. 참석자 말 이해하기 ----------
UNDERSTAND_SCHEMA = _obj({
    "days": {"type": "array", "items": _obj({
        "date": STR, "status": {"type": "string", "enum": ["ok", "maybe", "no"]}, "from": STR, "note": STR})},
    "origin": STR,
    "origin_said": STR,
    "likes": STRS,
    "avoid": STRS,
    "budget_max": INT,
    "drink": {"type": "string", "enum": ["yes", "no", "any"]},
    "other": STR,
    "summary": STR,
    "ask_back": STR,
})


def _station_text() -> str:
    names = sorted(transit.stations())
    return " ".join(names)


_UNDERSTAND_SYSTEM = None


def understand_system() -> list[dict]:
    global _UNDERSTAND_SYSTEM
    if _UNDERSTAND_SYSTEM is None:
        _UNDERSTAND_SYSTEM = [{"type": "text", "cache_control": {"type": "ephemeral"}, "text": f"""너는 친구·동료 모임 약속을 잡아 주는 서비스의 AI다.
참석자 한 명이 모임에 대해 편하게 한 말을 읽고 약속에 필요한 조건으로 정리한다.

정리할 것
- days: 모임 후보 날짜마다 하나씩, 빠짐없이. status 는 ok(된다)·maybe(애매/조건부/말 없음)·no(안 된다).
  '금요일은 야근' → 그 금요일 no. '평일은 8시 이후' → 평일 ok, from='20:00'. '주말만 돼' → 평일 no.
  날짜 얘기를 전혀 안 했으면 모두 maybe. from 은 'HH:MM'(그날 올 수 있는 가장 이른 시각, 모르면 '').
  note 는 조건이 있을 때만 짧게(예: '늦게 끝날 수도'), 없으면 ''.
- origin: 출발할 곳에서 가장 가까운 지하철역 이름. 반드시 아래 역 목록에 있는 이름 그대로(‘역’ 빼고).
  '판교 살아' → '판교', '회사가 을지로' → '을지로3가'나 '을지로입구' 중 더 맞는 곳, '분당 정자동' → '정자'.
  동네 이름만 있으면 그 동네 중심 역. 출발지를 말하지 않았으면 ''.
- origin_said: 출발지에 대해 원래 한 말(없으면 '').
- likes: 먹고 싶은 것(예: '파스타', '고기', '술집'). avoid: 못 먹거나 싫은 것(예: '회', '매운 음식', '고기').
  '아무거나'면 둘 다 빈 배열.
- budget_max: 1인 예산 상한(원). '3만 원 넘으면 부담' → 30000. 말 없으면 0.
- drink: 술을 마시면 yes, 안 마시면 no, 말 없으면 any.
- other: 위에 안 들어가는 중요한 조건(예: '아기 데려감', '9시엔 일어나야 함', '조용한 곳'). 없으면 ''.
- summary: '이렇게 이해했어요'로 보여 줄 한두 문장. 친근하게, 존댓말.
- ask_back: 약속을 정하는 데 꼭 필요한데 빠진 것이 있으면 짧은 질문 하나(예: '어디서 출발하세요?'). 없으면 ''.

말하지 않은 것을 지어내지 않는다. 사람 이름·전화번호 같은 개인정보는 옮기지 않는다.

지하철역 목록:
{_station_text()}"""}]
    return _UNDERSTAND_SYSTEM


def understand(doc: dict, name: str, said: str) -> dict:
    dates = doc["range"]["dates"]
    user = (f"오늘: {date.today().isoformat()}\n모임: {doc['title']}\n시간대: {doc['range'].get('time_hint', '')}\n"
            f"후보 날짜: {', '.join(d + '(' + WEEK[date.fromisoformat(d).weekday()] + ')' for d in dates)}\n"
            f"참석자 이름: {name}\n참석자가 한 말:\n{said}")
    out = _ask(understand_system(), user, UNDERSTAND_SCHEMA)
    # 날짜 정리: 후보 날짜만, 빠진 날은 maybe
    by = {d["date"]: d for d in out.get("days", []) if d.get("date") in dates}
    out["days"] = [by.get(d) or {"date": d, "status": "maybe", "from": "", "note": ""} for d in dates]
    if out.get("origin") and not transit.has(out["origin"]):
        cand = out["origin"].removesuffix("역")
        out["origin"] = cand if transit.has(cand) else ""
        if not out["origin"] and not out.get("ask_back"):
            out["ask_back"] = "어느 역 근처에서 출발하세요?"
    return out


# ---------- 3. 약속 정하기 에이전트 ----------
def _tool(name: str, description: str, props: dict, required: list[str] | None = None) -> dict:
    return {"name": name, "description": description, "strict": True,
            "input_schema": _obj(props, required)}


WHY = {"type": "string", "description": "지금 무엇을 확인하려는지 구체적으로 한 줄(화면 진행 상황에 그대로 보임). 도구 이름을 되풀이하지 말고 이번 모임 내용을 넣는다. 예: '금요일 야근인 민수 님 빼고 모두 되는 날 찾기', '판교·노원·홍대 출발 4명에게 공평한 역 찾기'. 25자 안팎, 존댓말 없이."}

TOOLS = [
    _tool("view_people", "참석자들이 한 말과 AI가 정리한 조건(날짜별 가능 여부, 출발역, 음식, 예산, 술)과 지금까지의 중재 질문·답을 본다.",
          {"why": WHY}),
    _tool("rank_dates", "후보 날짜마다 되는 사람·애매한 사람·안 되는 사람을 계산해 좋은 순서로 돌려준다.", {"why": WHY}),
    _tool("rank_places", "참석자들의 출발역에서 약속 장소 후보 역까지 지하철 시간을 계산해, 가장 오래 걸리는 사람의 시간이 짧은(공평한) 순서로 돌려준다.",
          {"why": WHY}),
    _tool("search_food", "역 근처(500m) 음식점을 카카오맵에서 찾는다. 피할 음식은 빼고, 원하는 업종을 앞에 둔다.",
          {"why": WHY, "station": {"type": "string", "description": "rank_places 결과에 있는 역 이름"},
           "want": {"type": "array", "items": STR, "description": "업종 키워드(예: '파스타','양식','고기','이자카야','한식'). 업종 이름에 들어가는 짧은 말로."},
           "avoid": {"type": "array", "items": STR, "description": "뺄 업종 키워드(예: '횟집','곱창')"}}),
    _tool("ask_person", "한 사람의 조건 때문에 모두가 되는 안이 막힐 때, 그 사람에게 물어볼 질문을 남긴다. 꼭 필요할 때만, 한 번에 한두 개.",
          {"why": WHY, "person": STR, "question": {"type": "string", "description": "부드럽고 짧은 존댓말 질문. 상대가 양보하기 쉽게."},
           "choices": {"type": "array", "items": STR, "description": "바로 누를 수 있는 답 2~3개(예: '네, 괜찮아요', '어려워요')"}}),
    _tool("propose", "최종 약속 안을 낸다. 이것을 부르면 끝난다.", {
        "why": WHY,
        "status": {"type": "string", "enum": ["proposed", "waiting_answers"],
                   "description": "proposed: 바로 투표할 안. waiting_answers: 중재 질문 답을 받아야 확정할 수 있는 임시 안."},
        "date": {"type": "string", "description": "YYYY-MM-DD"},
        "time": {"type": "string", "description": "HH:MM"},
        "station": {"type": "string", "description": "약속 역(rank_places 후보 중)"},
        "restaurants": {"type": "array", "description": "search_food 후보에서 고른 가게 1~3곳(첫째가 추천)", "items": _obj({
            "name": {"type": "string", "description": "search_food 결과의 '가게' 이름 그대로"},
            "why": {"type": "string", "description": "누구의 어떤 조건에 맞는지 한 줄. 맛·가격을 단정하지 말 것."}})},
        "headline": {"type": "string", "description": "예: '12/19(금) 저녁 7시, 합정'"},
        "reasons": {"type": "array", "items": STR, "description": "왜 이렇게 정했는지 2~4줄(날짜, 장소 공평함, 음식 조건)"},
        "compromises": {"type": "array", "items": STR, "description": "누가 무엇을 양보했는지(없으면 빈 배열)"},
        "announcement": {"type": "string", "description": "단톡방에 붙일 공지 2~3줄. 이모지 1~2개까지."},
    }),
]

PLAN_SYSTEM = """너는 여러 사람의 모임 약속을 정해 주는 중재자 AI다.
참석자들이 편하게 한 말이 이미 조건으로 정리되어 있다. 도구로 사실을 확인하고 날짜·장소·식당을 정한다.

순서(필요에 따라 판단해서 바꿔도 된다)
1) view_people 로 조건을 본다.
2) rank_dates 로 날짜를 고른다. '안 되는 사람'이 0명인 날을 먼저 찾는다.
   - 모두 되는 날이 없고, 한 사람만 막는 날이 있으면 ask_person 으로 그 사람에게 부드럽게 묻는다
     (예: '목요일 8시 이후로 늦게 오셔도 괜찮으세요?'). 이미 같은 질문의 답이 있으면 다시 묻지 말고 그 답을 따른다.
   - '애매한' 사람만 있는 날은 그대로 정해도 된다(그 사람이 투표에서 고를 수 있다).
   - 시각은 시간대(보통 저녁 7시)와 '가장 늦게 올 수 있는 시각'을 보고 정한다.
3) rank_places 로 장소를 고른다. 가장 오래 걸리는 사람의 시간을 줄이는 것이 우선(공평함).
   한쪽으로 몰린 곳보다 모두 비슷하게 걸리는 곳이 좋다. 출발역 모르는 사람이 있으면 아는 사람들 기준으로 정한다.
4) search_food 로 그 역 근처 가게를 찾는다. 모두의 avoid 를 빼고, likes 를 앞에 둔다.
   avoid 는 글자가 아니라 뜻으로 넓게 피한다: '고기' → 고기구이·삼겹살·갈비·곱창·야키토리·꼬치·스테이크 전문점,
   '회' → 횟집·초밥·오마카세, '매운 음식' → 마라탕·훠궈·불닭·매운 갈비찜 전문점. search_food 의 avoid 에도 이런 업종 이름을 넣는다.
   못 먹는 사람이 있으면 그 음식이 주메뉴인 가게는 고르지 말고, 여러 메뉴가 있는 곳(한식 주점, 양식, 퓨전 주점 등)을 고른다. 술 마시는 사람이 많으면 주점·고깃집도 좋다.
   예산이 낮은 사람이 있으면 오마카세·코스 같은 비싸 보이는 업종은 피한다. 결과가 너무 적으면 키워드를 바꿔 한 번 더 찾는다.
5) propose 로 안을 낸다. 가게는 search_food 결과에 있는 이름만 쓴다. 별점·맛·가격은 데이터에 없으니 단정하지 않는다.

말투: 화면에 보일 글은 친근한 존댓말, 짧게. 도구 호출은 꼭 필요한 만큼만(보통 5~7번)."""


def plan(doc: dict, log: Callable[[str, str], None], ask: Callable[[str, str, list[str]], None]) -> dict:
    """에이전트를 돌려 약속 안을 낸다. log(kind, text)로 진행 상황을, ask(person, q, choices)로 질문을 남긴다."""
    searched: dict[str, dict[str, dict]] = {}
    ranked_places: set[str] = set()
    messages = [{"role": "user", "content": f"오늘: {date.today().isoformat()}. '{doc['title']}' 약속을 정해 줘."}]
    result = None
    for _turn in range(14):
        resp = client().beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=PLAN_SYSTEM,
            tools=TOOLS,
            messages=messages,
            cache_control={"type": "ephemeral"},
            output_config={"effort": PLAN_EFFORT},
            betas=BETAS,
            fallbacks="default",
        )
        if resp.stop_reason == "refusal":
            raise RuntimeError("AI가 이 약속을 정하지 않았습니다.")
        if resp.stop_reason == "max_tokens":
            raise RuntimeError("AI 답이 너무 길어 잘렸습니다.")
        messages.append({"role": "assistant", "content": resp.content})
        uses = [b for b in resp.content if b.type == "tool_use"]
        if not uses:
            if result:
                return result
            messages.append({"role": "user", "content": "propose 도구로 약속 안을 내 줘."})
            continue
        results = []
        for u in uses:
            args = dict(u.input or {})
            why = args.pop("why", "")
            try:
                out = _run_tool(doc, u.name, args, searched, ranked_places, ask)
                if u.name == "propose":
                    result = out
                log(u.name, why)
                results.append({"type": "tool_result", "tool_use_id": u.id,
                                "content": json.dumps(out if u.name != "propose" else {"ok": True}, ensure_ascii=False)})
            except ToolProblem as e:
                if u.name == "search_food":
                    log(u.name, f"{why} — 식당 정보를 받지 못해 장소만 정해요")
                results.append({"type": "tool_result", "tool_use_id": u.id, "content": str(e), "is_error": True})
        messages.append({"role": "user", "content": results})
        if result and all(u.name == "propose" for u in uses):
            return result
    if result:
        return result
    raise RuntimeError("AI가 약속 안을 끝내지 못했습니다.")


class ToolProblem(Exception):
    pass


def _run_tool(doc, name, args, searched, ranked_places, ask):
    if name == "view_people":
        return planner.view_people(doc)
    if name == "rank_dates":
        return planner.rank_dates(doc)
    if name == "rank_places":
        r = planner.rank_places(doc)
        ranked_places.update(x["역"] for x in r["후보"])
        return r
    if name == "search_food":
        st = (args.get("station") or "").removesuffix("역")
        if not transit.has(st):
            raise ToolProblem(f"'{st}' 역을 모릅니다. rank_places 결과의 역 이름을 쓰세요.")
        try:
            r, pool = planner.search_food(st, args.get("want") or [], args.get("avoid") or [])
        except places.PlaceError as e:
            raise ToolProblem(f"식당 정보를 받지 못했습니다({e}). 가게 없이 장소만 정해도 됩니다.")
        found = searched.setdefault(st, {})
        for x in pool:
            found[x["name"]] = x
        return r
    if name == "ask_person":
        names = [p["name"] for p in doc["people"]]
        if args.get("person") not in names:
            raise ToolProblem(f"참석자 이름은 {names} 중 하나여야 합니다.")
        ask(args["person"], args["question"], args.get("choices") or ["네", "아니요"])
        return {"ok": True, "안내": "질문을 남겼다. 답을 기다리는 동안의 임시 안이 필요하면 status='waiting_answers' 로 propose 하라."}
    if name == "propose":
        st = (args.get("station") or "").removesuffix("역")
        if not transit.has(st):
            raise ToolProblem(f"'{st}' 역을 모릅니다.")
        if args.get("date") not in doc["range"]["dates"]:
            raise ToolProblem(f"날짜는 후보 날짜 {doc['range']['dates']} 중 하나여야 합니다.")
        known = searched.get(st, {})
        rests = []
        for r in args.get("restaurants") or []:
            if r["name"] not in known:
                raise ToolProblem(f"'{r['name']}'은 search_food('{st}') 결과에 없습니다. 결과에 있는 이름만 쓰세요.")
            k = known[r["name"]]
            rests.append({**r, "category": k["small"] or k["mid"], "category_full": k["category"],
                          "m": k["m"], "url": k["url"], "kakao_id": k["id"], "address": k["address"]})
        args["station"] = st
        args["restaurants"] = rests
        return args
    raise ToolProblem(f"모르는 도구: {name}")


# ---------- 4. 정산 ----------
SETTLE_SCHEMA = _obj({
    "total": INT,
    "shares": {"type": "array", "items": _obj({"name": STR, "amount": INT, "why": STR})},
    "explain": STR,
})
SETTLE_SYSTEM = """모임 정산을 돕는다. 총액과 사정(누가 술을 안 마셨다, 누가 늦게 와서 안주만 먹었다, 누가 먼저 냈다 등)을 읽고
사람별로 낼 돈을 정한다.
- 특별한 말이 없으면 똑같이 나눈다. 금액은 100원 단위로 하고, 나누어 떨어지지 않아 생기는 차이는 참석자 목록의 첫 사람(방장)이 맡는다.
- shares 의 amount 합은 total 과 정확히 같아야 한다.
- why: 그 사람 몫이 다른 이유가 있을 때만 짧게(예: '늦게 와서 2만 원', '100원 단위 맞춤'), 없으면 ''.
- explain: 결과를 해요체 한 문장으로. 올림·나머지 계산 과정은 쓰지 않는다.
  예: '도윤 님은 늦게 와서 2만 원, 나머지 세 분이 16만 4천 원을 나눠 내요.'"""


def settle(names: list[str], said: str) -> dict:
    out = _ask(SETTLE_SYSTEM, f"참석자: {', '.join(names)}\n정산 요청: {said}", SETTLE_SCHEMA)
    return out
