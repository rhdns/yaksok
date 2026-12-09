"""수도권 지하철 그래프 만들기 (한 번만 돌리면 됨).

원본: 위키데이터(역 좌표, 인접역·노선). 위키데이터에 빠진 구간은 아래 MANUAL 에 역 순서를 직접 적어 채운다.
결과: data/subway.json
  stations: {역이름: {"lat", "lon", "lines": [...]}}
  edges:    [[역A, 역B, 노선, 분], ...]   (양방향)
역 사이 시간은 실제 시간표가 아니라 거리로 어림한다(정차·가감속 0.7분 + 1km당 1.15분, 빠른 노선은 거리 항을 줄임).
"""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "data" / "build"

# 위키데이터에 빠졌거나 끊긴 구간: 노선 이름 -> 역 순서
MANUAL = {
    "수인분당선": "청량리 왕십리 서울숲 압구정로데오 강남구청 선정릉 선릉 한티 도곡 구룡 개포동 대모산입구 수서 복정 가천대 태평 모란 야탑 이매 서현 수내 정자 미금 오리 죽전 보정 구성 신갈 기흥 상갈 청명 영통 망포 매탄권선 수원시청 매교 수원 고색 오목천 어천 야목 사리 한대앞 중앙 고잔 초지 안산 신길온천 정왕 오이도 달월 월곶 소래포구 인천논현 호구포 남동인더스파크 원인재 연수 송도 인하대 숭의 신포 인천",
    "경의·중앙선": "문산 파주 월롱 금촌 금릉 운정 야당 탄현 일산 풍산 백마 곡산 대곡 능곡 행신 강매 한국항공대 수색 디지털미디어시티 가좌 신촌(경의·중앙선) 서울",
    "경의·중앙선(용산)": "가좌 홍대입구 서강대 공덕 효창공원앞 용산 이촌 서빙고 한남 옥수 응봉 왕십리 청량리 회기 중랑 상봉 망우 양원 구리 도농 양정 덕소 도심 팔당 운길산 양수 신원 국수 아신 오빈 양평 원덕 용문",
    "3호선(일산선)": "대화 주엽 정발산 마두 백석 대곡 화정 원당 원흥 삼송 지축 구파발",
    "신분당선": "신사 논현 신논현 강남 양재 양재시민의숲 청계산입구 판교 정자 미금 동천 수지구청 성복 상현 광교중앙 광교",
    "1호선": "시청 종각 종로3가 종로5가 동대문 동묘앞 신설동 제기동 청량리",
    "3호선": "종로3가 을지로3가 충무로",
    "4호선": "동대문 동대문역사문화공원 충무로",
    "4호선(동작)": "이촌 동작 이수 사당 남태령",
    "5호선(하남)": "상일동 강일 미사 하남풍산 하남시청 하남검단산",
    "의정부경전철": "회룡 범골",
    "경춘선": "상봉 망우 신내 갈매 별내 퇴계원 사릉 금곡 평내호평 천마산 마석",
}
# 위키데이터에서 좌표를 못 찾은 역
MANUAL_COORD = {
    "강일": (37.5575, 127.1757),
    "미사": (37.5630, 127.1929),
    "신길온천": (37.3380, 126.7660),
    "신촌(경의·중앙선)": (37.5598, 126.9426),
    "별내": (37.6421, 127.1272),
    "신내": (37.6128, 127.1035),
    "갈매": (37.6345, 127.1146),
}
# 위키데이터 이름 -> 사람들이 부르는 이름
NAME_ALIAS = {"건국대": "건대입구", "건국대학교입구": "건대입구", "지하철 영등포": "영등포", "Q124260856": "수원", "총신대입구": "이수"}


def clean_name(label: str) -> str:
    label = re.sub(r"\s*\(.*?\)\s*$", "", label.strip())
    if label.endswith("역") and len(label) > 1:
        label = label[:-1]
    return NAME_ALIAS.get(label, label)


def clean_line(label: str) -> str:
    if "인천" in label and "1호선" in label:
        return "인천1호선"
    if "인천" in label and "2호선" in label:
        return "인천2호선"
    m = re.search(r"(\d)호선", label)
    if m:
        return f"{m.group(1)}호선"
    for key, val in [("경의", "경의·중앙선"), ("중앙선", "경의·중앙선"), ("신분당", "신분당선"), ("분당", "수인분당선"),
                     ("수인", "수인분당선"), ("공항철도", "공항철도"), ("인천국제공항철도", "공항철도"), ("우이신설", "우이신설선"),
                     ("신림선", "신림선"), ("김포골드", "김포골드라인"), ("용인", "용인경전철"), ("의정부", "의정부경전철"),
                     ("경춘", "경춘선"), ("경강", "경강선"), ("서해", "서해선"), ("하남", "5호선"), ("일산선", "3호선"),
                     ("A노선", "GTX-A"), ("경부선", "1호선"), ("경원", "1호선"), ("병점", "1호선")]:
        if key in label:
            return val
    return label


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


# 빠른 노선(역 간격이 길고 최고 속도가 높음)은 거리 항을 줄인다
FAST = {"신분당선": 0.65, "공항철도": 0.85, "GTX-A": 0.45, "9호선": 0.9, "경의·중앙선": 0.9, "경춘선": 0.85}


def minutes(a, b, line=""):
    return round(0.7 + km(a, b) * 1.15 * FAST.get(line, 1.0), 1)


def point(v):
    lon, lat = map(float, re.findall(r"[-\d.]+", v))
    return lat, lon


def main():
    coord = {}   # 역이름 -> (lat, lon)
    qname = {}   # QID -> 역이름
    rows = json.loads((BUILD / "wd2.json").read_text(encoding="utf-8"))["results"]["bindings"]

    def register(qid, label, pt):
        """같은 이름이 멀리 떨어져 있으면(예: 5호선 양평 / 경의·중앙선 양평) 다른 역으로 나눈다."""
        n = clean_name(label)
        if n == "양평" and pt[1] < 127.0:
            n = "양평(5호선)"
        while n in coord and km(coord[n], pt) > 2:
            n += "·2"
        coord.setdefault(n, pt)
        qname[qid] = n

    for x in rows:
        register(x["st"]["value"], x["stLabel"]["value"], point(x["coord"]["value"]))
    for f in ("wd4.json", "wd3.json"):
        for x in json.loads((BUILD / f).read_text(encoding="utf-8"))["results"]["bindings"]:
            if "label" in x and "coord" in x and x["st"]["value"] not in qname:
                register(x["st"]["value"], x["label"]["value"], point(x["coord"]["value"]))
    coord.update(MANUAL_COORD)

    edges = {}
    def add(a, b, line):
        if a == b or a not in coord or b not in coord:
            return
        key = (min(a, b), max(a, b), line)
        edges[key] = minutes(coord[a], coord[b], line)

    skip_lines = ("고속", "KTX", "셔틀", "자기부상", "기지", "급행", "평부", "망우선", "용산선", "한국고속철도")
    for x in rows:
        line = clean_line(x["lineLabel"]["value"])
        if any(s in x["lineLabel"]["value"] for s in skip_lines):
            continue
        a = qname.get(x["st"]["value"])
        b = qname.get(x["adj"]["value"])
        if a and b:
            add(a, b, line)

    missing = set()
    for line, seq in MANUAL.items():
        names = seq.split()
        line = clean_line(line) if not line.startswith("경의") else "경의·중앙선"
        for a, b in zip(names, names[1:]):
            for n in (a, b):
                if n not in coord:
                    missing.add(n)
            add(a, b, line)
    if missing:
        print("좌표 없는 역:", sorted(missing))

    # 너무 먼 인접(잘못된 데이터) 제거: 12km 넘는 역 간격은 버림 (공항철도 일부 제외)
    edges = {k: v for k, v in edges.items() if v < 0.7 + 12 * 1.15 or k[2] == "공항철도"}

    stations = {}
    for (a, b, line) in edges:
        for n in (a, b):
            s = stations.setdefault(n, {"lat": round(coord[n][0], 6), "lon": round(coord[n][1], 6), "lines": []})
            if line not in s["lines"]:
                s["lines"].append(line)
    # 수도권 밖(천안 아래, 연천 위)은 뺀다
    stations = {n: s for n, s in stations.items() if 37.0 < s["lat"] < 38.05}
    out = {
        "note": "역 좌표·인접역은 위키데이터(CC0), 일부 구간은 직접 입력. 역 사이 시간은 거리로 어림한 값.",
        "stations": dict(sorted(stations.items())),
        "edges": [[a, b, l, m] for (a, b, l), m in sorted(edges.items()) if a in stations and b in stations],
    }
    (ROOT / "data" / "subway.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print("역", len(out["stations"]), "구간", len(out["edges"]))


if __name__ == "__main__":
    main()
