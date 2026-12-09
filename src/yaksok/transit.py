"""지하철 이동 시간 어림 (data/subway.json).

역 사이 시간은 거리로 어림한 값이고, 처음 기다리는 시간 3분과 갈아탈 때마다 5분을 더한다.
실제 앱 안내보다 몇 분 차이 날 수 있어 화면에는 '약 ○분'으로 보여 준다.
"""
from __future__ import annotations

import heapq
import json
import math
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "subway.json"
FIRST_WAIT = 3.0
TRANSFER = 6.0


@lru_cache(maxsize=1)
def _load():
    d = json.loads(DATA.read_text(encoding="utf-8"))
    adj: dict[tuple[str, str], list[tuple[str, float]]] = {}
    for a, b, line, m in d["edges"]:
        adj.setdefault((a, line), []).append((b, m))
        adj.setdefault((b, line), []).append((a, m))
    return d["stations"], adj


def stations() -> dict:
    return _load()[0]


def has(name: str) -> bool:
    return name in stations()


def km(a: str, b: str) -> float:
    s = stations()
    la1, lo1, la2, lo2 = map(math.radians, (s[a]["lat"], s[a]["lon"], s[b]["lat"], s[b]["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


@lru_cache(maxsize=512)
def from_station(origin: str) -> dict[str, tuple[float, int, tuple[str, ...]]]:
    """origin 에서 모든 역까지: {역: (분, 환승 횟수, 탄 노선들)}"""
    st, adj = _load()
    if origin not in st:
        return {}
    dist: dict[tuple[str, str], float] = {}
    info: dict[tuple[str, str], tuple[int, tuple[str, ...]]] = {}
    heap = []
    for line in st[origin]["lines"]:
        dist[(origin, line)] = FIRST_WAIT
        info[(origin, line)] = (0, (line,))
        heapq.heappush(heap, (FIRST_WAIT, origin, line))
    while heap:
        d, u, line = heapq.heappop(heap)
        if d > dist.get((u, line), 1e9):
            continue
        tr, lines = info[(u, line)]
        for v, m in adj.get((u, line), []):
            nd = d + m
            if nd < dist.get((v, line), 1e9):
                dist[(v, line)] = nd
                info[(v, line)] = (tr, lines)
                heapq.heappush(heap, (nd, v, line))
        for other in st[u]["lines"]:
            if other == line:
                continue
            nd = d + TRANSFER
            if nd < dist.get((u, other), 1e9):
                dist[(u, other)] = nd
                info[(u, other)] = (tr + 1, lines + (other,))
                heapq.heappush(heap, (nd, u, other))
    best: dict[str, tuple[float, int, tuple[str, ...]]] = {}
    for (s, _line), d in dist.items():
        if s not in best or d < best[s][0]:
            tr, lines = info[(s, _line)]
            best[s] = (d, tr, lines)
    return best


def minutes(a: str, b: str) -> dict | None:
    """a -> b 이동: {"min": 반올림 분, "transfers": n, "lines": [...]}. 같은 역이면 0분."""
    if a == b:
        return {"min": 0, "transfers": 0, "lines": []}
    r = from_station(a).get(b)
    if not r:
        return None
    return {"min": round(r[0]), "transfers": r[1], "lines": list(r[2])}
