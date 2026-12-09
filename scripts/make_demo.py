"""예시 약속(data/demo.json)을 실제 AI로 다시 만든다.

켜져 있는 서버(기본 http://127.0.0.1:8780)에 '팀 회식' 약속을 만들고 네 사람이 답한 뒤 AI에게 정하게 한다.
AI가 막힌 사람에게 질문을 남기면 '늦게 합류' 쪽으로 답하고, 다시 정한 안에 세 사람이 찬성한 상태를 저장한다.
    python scripts/make_demo.py [서버주소]
"""
import json
import sys
import time
from pathlib import Path

import requests

B = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8780"
OUT = Path(__file__).resolve().parents[1] / "data" / "demo.json"
PEOPLE = [
    ("수진", "월화는 출장이라 안 돼요. 강남에서 출발해요"),
    ("태호", "수요일은 야간 근무예요. 사당 살아요"),
    ("하늘", "금요일은 가족 모임이 있어요. 잠실에서 가요"),
    ("도윤", "목요일은 회식이 잡혀 있어서 어려울 것 같아요. 나머지는 다 괜찮고 여의도에서 출발해요"),
]


def wait(mid, need_plan=True, limit=240):
    t = time.time()
    while time.time() - t < limit:
        d = requests.get(f"{B}/api/m/{mid}").json()
        if not d["planning"]["running"] and (d.get("plan") or any(q.get("answer") is None for q in d.get("questions", []))):
            return d
        time.sleep(2)
    raise SystemExit("AI가 시간 안에 끝내지 못했어요")


def main():
    name, said = PEOPLE[0]
    r = requests.post(f"{B}/api/meetings", json={"title": "팀 회식", "when": "다음 주 평일 저녁", "name": name, "said": said})
    r.raise_for_status()
    mid = r.json()["id"]
    auth = {name: r.json()}
    for name, said in PEOPLE[1:]:
        r = requests.post(f"{B}/api/m/{mid}/people", json={"name": name, "said": said})
        r.raise_for_status()
        auth[name] = r.json()
    requests.post(f"{B}/api/m/{mid}/plan").raise_for_status()
    d = wait(mid)
    for q in [q for q in d["questions"] if q.get("answer") is None]:
        who = next(n for n, a in auth.items() if a["person_id"] == q["to"])
        pick = next((c for c in q["choices"] if "늦" in c), q["choices"][0])
        print("질문:", q["to_name"], q["text"], "→", pick)
        requests.post(f"{B}/api/m/{mid}/answer", json={**_a(auth[who]), "qid": q["id"], "answer": pick}).raise_for_status()
        time.sleep(1)
        d = wait(mid)
    if not d.get("plan") or d["plan"].get("status") != "proposed":
        raise SystemExit(f"안이 확정 단계까지 오지 않았어요: {d.get('plan')}")
    for name in [p[0] for p in PEOPLE[:3]]:
        requests.post(f"{B}/api/m/{mid}/vote", json={**_a(auth[name]), "vote": "yes"}).raise_for_status()

    # 서버 안의 원본 문서(토큰 포함)는 API로 안 보이므로, 저장소에서 직접 꺼낸다
    sys.path.insert(0, str(OUT.parents[1] / "src"))
    from dotenv import load_dotenv
    load_dotenv(OUT.parents[1] / ".env")
    from yaksok import store
    doc = store.get(mid)
    doc["id"] = "demo"
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    for s in doc["planning"]["steps"]:
        print("-", s["title"], "|", s["text"])
    print(doc["plan"]["headline"], "→", OUT)


def _a(x):
    return {"person_id": x["person_id"], "token": x["token"]}


if __name__ == "__main__":
    main()
