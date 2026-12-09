"""AI 에이전트가 부르는 도구들. 계산은 모두 여기서 규칙으로 한다(같은 입력에 늘 같은 결과).

AI는 '무엇을 먼저 볼지, 누구에게 물을지, 어느 안이 모두에게 공평한지'를 판단하고,
날짜 맞추기·이동 시간·식당 목록 같은 사실은 이 도구들이 계산해서 돌려준다.
"""
from __future__ import annotations

from datetime import date

from . import places, transit

WEEK = "월화수목금토일"


def day_label(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.month}/{x.day}({WEEK[x.weekday()]})"


def answered(doc: dict) -> list[dict]:
    return [p for p in doc["people"] if p.get("parsed")]


# ---------- 1. 사람들 조건 보기 ----------
def view_people(doc: dict) -> dict:
    out = []
    for p in answered(doc):
        a = p["parsed"]
        days = {"ok": [], "maybe": [], "no": []}
        for d in a.get("days", []):
            label = day_label(d["date"]) + (f" {d['from']}~" if d.get("from") else "")
            if d.get("note"):
                label += f" ({d['note']})"
            days.get(d["status"], days["maybe"]).append(label)
        out.append({
            "이름": p["name"],
            "원래 한 말": p.get("said", ""),
            "출발역": a.get("origin") or "모름",
            "되는 날": days["ok"], "애매한 날": days["maybe"], "안 되는 날": days["no"],
            "먹고 싶은 것": a.get("likes", []), "못 먹거나 싫은 것": a.get("avoid", []),
            "예산(1인, 원)": a.get("budget_max") or "상관없음",
            "술": {"yes": "마심", "no": "안 마심"}.get(a.get("drink"), "상관없음"),
            "기타": a.get("other", ""),
        })
    qs = [{"누구에게": q["to_name"], "질문": q["text"], "답": q.get("answer") or "(아직 답 없음)"}
          for q in doc.get("questions", [])]
    waiting = [p["name"] for p in doc["people"] if not p.get("parsed")]
    return {"모임": doc["title"], "기간": doc["range"]["label"], "시간대": doc["range"].get("time_hint", ""),
            "답한 사람": out, "아직 안 답한 사람": waiting, "중재 질문": qs}


# ---------- 2. 날짜 맞추기 ----------
def rank_dates(doc: dict) -> dict:
    people = answered(doc)
    rng = doc["range"]
    rows = []
    for d in rng["dates"]:
        ok, maybe, no, starts = [], [], [], []
        for p in people:
            entry = next((x for x in p["parsed"].get("days", []) if x["date"] == d), None)
            st = entry["status"] if entry else "maybe"
            (ok if st == "ok" else no if st == "no" else maybe).append(p["name"])
            if entry and entry.get("from") and st != "no":
                starts.append((entry["from"], p["name"]))
        latest = max(starts) if starts else None
        rows.append({
            "날짜": d, "표시": day_label(d),
            "되는 사람": ok, "애매한 사람": maybe, "안 되는 사람": no,
            "가장 늦게 올 수 있는 시각": f"{latest[0]} ({latest[1]})" if latest else "",
            "_score": (len(no), len(maybe), latest[0] if latest else ""),
        })
    rows.sort(key=lambda r: r["_score"])
    for r in rows:
        r.pop("_score")
    return {"인원": len(people), "날짜 순위": rows[:6],
            "설명": "안 되는 사람이 적은 날 → 애매한 사람이 적은 날 → 일찍 모일 수 있는 날 순서"}


# ---------- 3. 중간 지점 ----------
def place_table(doc: dict, stations: list[str] | None = None) -> list[dict]:
    people = [p for p in answered(doc) if p["parsed"].get("origin")]
    rows = []
    for h in stations or places.hubs():
        times = {}
        for p in people:
            r = transit.minutes(p["parsed"]["origin"], h)
            if r is None:
                break
            times[p["name"]] = r["min"]
        else:
            if not times:
                continue
            vals = list(times.values())
            mx, avg = max(vals), sum(vals) / len(vals)
            rows.append({"역": h, "지역": places.area_label(h), "사람별 분": times,
                         "가장 오래 걸리는 사람(분)": mx, "평균(분)": round(avg),
                         "_score": mx + 0.35 * avg})
    rows.sort(key=lambda r: r["_score"])
    for r in rows:
        r.pop("_score")
    return rows


def rank_places(doc: dict) -> dict:
    rows = place_table(doc)
    no_origin = [p["name"] for p in answered(doc) if not p["parsed"].get("origin")]
    return {"후보": rows[:8], "출발역 모르는 사람": no_origin,
            "설명": "지하철 기준 어림 시간. 가장 오래 걸리는 사람의 시간을 줄이는 순서(공평함 우선), 같으면 평균이 짧은 곳."}


# ---------- 4. 식당 찾기 ----------
def search_food(station: str, want: list[str], avoid: list[str]) -> tuple[dict, list[dict]]:
    """(AI에게 줄 요약, 후보 원본) 을 돌려준다."""
    rows = places.restaurants_near(station, want)
    want = [w for w in (want or []) if w]
    avoid = [a for a in (avoid or []) if a]

    def text(r):
        return f"{r['category']} {r['name']}"

    kept = [r for r in rows if not any(a in text(r) for a in avoid)]
    hits = [r for r in kept if any(w in text(r) for w in want)] if want else []
    pool, seen_small = [], {}
    for r in hits + kept:
        if r in pool:
            continue
        k = r["small"]
        if r not in hits and seen_small.get(k, 0) >= 3:
            continue
        seen_small[k] = seen_small.get(k, 0) + 1
        pool.append(r)
        if len(pool) >= 30:
            break
    summary = {
        "역": station, "반경": "역에서 걸어서 약 7분(500m) 안", "출처": "카카오맵",
        "찾은 음식점 수": len(rows), "피할 음식 뺀 뒤": len(kept), "원하는 것과 맞는 가게": len(hits),
        "업종별 개수": places.summarize_food(kept),
        "후보": [{"가게": r["name"], "업종": r["category"], "거리(m)": r["m"]} for r in pool],
        "주의": "별점·가격·영업시간은 없다. 맛이나 가격을 단정하지 말 것.",
    }
    return summary, pool
