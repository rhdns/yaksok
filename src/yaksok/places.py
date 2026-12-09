"""약속 장소 후보와 식당 찾기.

- HUBS: 사람들이 실제로 약속을 많이 잡는 역(먹을 곳이 많은 곳). 중간 지점은 이 안에서 고른다.
- 식당: 카카오 로컬 API(카카오맵에 지금 올라와 있는 가게). 분기마다 갱신되는 공공 상가정보는 폐업 가게가 남아 있어 쓰지 않는다.
  API에는 별점·가격·영업시간이 없다. 그래서 AI는 '맛집'이라고 말하지 않고 조건(업종·피할 음식)에 맞는 가게를 고르며,
  화면에는 영업시간·휴무·리뷰를 바로 볼 수 있게 카카오맵 장소 링크를 붙인다.
  카카오 이용 정책에 따라 검색 결과는 디스크에 쌓아 두지 않고 몇 분만 메모리에 둔다.
"""
from __future__ import annotations

import math
import os
import time
from urllib.parse import quote

import requests

from . import transit


# 약속 장소로 많이 쓰는 역. 지역 이름은 화면에 같이 보여 준다.
HUBS: dict[str, str] = {
    "강남": "강남역", "신논현": "강남·신논현", "역삼": "역삼", "선릉": "선릉", "삼성": "삼성·코엑스",
    "잠실": "잠실", "잠실새내": "잠실새내", "건대입구": "건대", "성수": "성수", "왕십리": "왕십리",
    "을지로3가": "을지로", "종로3가": "종로", "광화문": "광화문", "시청": "시청", "서울": "서울역",
    "용산": "용산", "삼각지": "용리단길", "공덕": "공덕", "합정": "합정", "홍대입구": "홍대",
    "망원": "망원", "신촌": "신촌", "여의도": "여의도", "영등포": "영등포", "신도림": "신도림",
    "문래": "문래", "사당": "사당", "교대": "교대", "고속터미널": "고터", "신사": "신사·가로수길",
    "압구정로데오": "압구정로데오", "이태원": "이태원", "혜화": "대학로", "안국": "안국·익선동",
    "동대문역사문화공원": "동대문", "노원": "노원", "수유": "수유", "회기": "회기", "청량리": "청량리",
    "천호": "천호", "구로디지털단지": "구디", "가산디지털단지": "가산", "신림": "신림",
    "서울대입구": "샤로수길", "마곡나루": "마곡", "목동": "목동", "연신내": "연신내",
    "판교": "판교", "정자": "정자", "서현": "서현", "야탑": "야탑", "수원": "수원역",
    "수원시청": "인계동", "광교중앙": "광교", "인덕원": "인덕원", "범계": "범계", "부평": "부평",
    "주안": "주안", "정발산": "일산 라페스타", "의정부": "의정부", "미사": "미사", "구리": "구리",
}

# 약속 자리로 안 맞는 업종(카카오 분류 둘째 칸)
SKIP_MID = {"간식", "패스트푸드", "도시락", "푸드코트", "샐러드", "분식"}
_mem: dict[str, tuple[float, list[dict]]] = {}
TTL = 600


def hubs() -> list[str]:
    return [h for h in HUBS if transit.has(h)]


def area_label(station: str) -> str:
    return HUBS.get(station, station)


def map_link(name: str, station: str) -> str:
    return "https://map.kakao.com/?q=" + quote(f"{station}역 {name}")


def _key() -> str:
    return os.getenv("KAKAO_REST_KEY", "").strip()


class PlaceError(RuntimeError):
    pass


def _kakao(path: str, params: dict) -> dict:
    try:
        r = requests.get(f"https://dapi.kakao.com/v2/local/search/{path}.json", params=params,
                         headers={"Authorization": f"KakaoAK {_key()}"}, timeout=10)
        data = r.json()
    except Exception as e:
        raise PlaceError(f"카카오맵에 연결하지 못했습니다: {e}") from e
    if "documents" not in data:
        raise PlaceError(f"카카오맵 오류: {data.get('message') or data}")
    return data


def _row(d: dict) -> dict:
    parts = [x.strip() for x in (d.get("category_name") or "").split(">")]
    return {
        "id": d.get("id"), "name": d.get("place_name", "").strip(),
        "mid": parts[1] if len(parts) > 1 else "", "small": parts[2] if len(parts) > 2 else (parts[1] if len(parts) > 1 else ""),
        "category": " > ".join(parts[1:]), "address": d.get("road_address_name") or d.get("address_name") or "",
        "m": int(d.get("distance") or 0), "url": d.get("place_url") or "",
    }


def restaurants_near(station: str, want: list[str] | None = None, radius: int = 500) -> list[dict]:
    """역 근처 음식점. 카카오 정확도순 45곳 + 원하는 업종 키워드마다 15곳을 합친다."""
    s = transit.stations().get(station)
    if not s:
        raise PlaceError(f"모르는 역: {station}")
    if not _key():
        raise PlaceError("카카오 키(KAKAO_REST_KEY)가 없습니다.")
    want = [w for w in (want or []) if w][:3]
    ck = f"{station}|{radius}|{'/'.join(want)}"
    hit = _mem.get(ck)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    base = {"x": s["lon"], "y": s["lat"], "radius": radius, "category_group_code": "FD6"}
    docs: dict[str, dict] = {}
    for page in (1, 2, 3):
        data = _kakao("category", {**base, "sort": "accuracy", "page": page, "size": 15})
        for d in data["documents"]:
            docs.setdefault(d["id"], d)
        if data["meta"].get("is_end"):
            break
    for w in want:
        data = _kakao("keyword", {**base, "query": f"{station}역 {w}", "radius": radius + 200, "sort": "accuracy", "size": 15})
        for d in data["documents"]:
            docs.setdefault(d["id"], d)
    rows = [_row(d) for d in docs.values()]
    rows = [r for r in rows if r["mid"] not in SKIP_MID and r["name"]]
    rows.sort(key=lambda r: r["m"])
    _mem[ck] = (time.time(), rows)
    return rows


def summarize_food(rows: list[dict]) -> dict:
    """AI에게 줄 요약: 업종별 개수."""
    counts: dict[str, int] = {}
    for r in rows:
        k = r["small"] or r["mid"]
        counts[k] = counts.get(k, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1])[:40])
