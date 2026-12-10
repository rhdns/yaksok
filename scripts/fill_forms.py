"""대회 양식(참가신청서·작품소개서·동의서 PDF)에 작품 내용을 채운다.

이름·연락처·이메일·서명·동의 여부처럼 본인이 정할 칸은 비워 둔다.
실행: dongne/.venv 파이썬 (pymupdf 필요)
  python scripts/fill_forms.py
결과: dist/제출물/AI공모전_참가신청서_및_동의서_약속잡아줘.pdf
      dist/제출물/대표·실행이미지/ (대표 이미지 1장 + 실행 화면 4장)
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "양식" / "AI공모전_참가신청서_및_동의서_참가자명_최종본.pdf"
OUT_DIR = ROOT / "dist" / "제출물"
OUT = OUT_DIR / "AI공모전_참가신청서_및_동의서_약속잡아줘.pdf"
IMG_DIR = OUT_DIR / "대표·실행이미지"
FONT = "C:/Windows/Fonts/malgun.ttf"
INK = (0.08, 0.12, 0.30)

URL = "https://yaksok-7rix.onrender.com"
GIT = "https://github.com/rhdns/yaksok"
NAME = "약속 잡아줘"

SUMMARY = (
    "단톡방에서 약속 하나를 잡으려면 날짜·장소·식당 이야기가 따로 오가며 메시지가 수십 개 쌓이고, "
    "정리는 늘 총무 한 사람 몫이 됩니다. 「약속 잡아줘」는 링크 하나만 단톡방에 올리면 친구들이 각자 "
    "되는 날·출발지·먹고 싶은 것을 글이나 음성으로 편하게 말하고, 나머지는 AI가 정해 주는 서비스입니다. "
    "Claude가 자유로운 말을 정해진 형식으로 이해하고, AI 에이전트가 6개 도구(조건 보기, 날짜 집계, "
    "역별 지하철 이동 시간 계산, 카카오맵 식당 검색, 막힌 사람에게 질문, 최종 안)를 스스로 골라 "
    "날짜·모두에게 공평한 중간 역·식당 3곳을 이유와 함께 제안합니다. 모두 되는 날이 없으면 막힌 "
    "사람에게만 대신 물어보고, 답을 받아 다시 정합니다. 확정 뒤에는 달력 등록과 말로 하는 정산까지 "
    "이어집니다. 가입·설치 없이 링크만 누르면 되어 부모님 모임까지 누구나 쓸 수 있고, 총무의 수고와 "
    "장소 불공평, 어색한 일정 조율을 AI가 덜어 줍니다."
)
ONE_LINE = "단톡방 링크 하나로, 각자 한마디만 하면 AI가 날짜·공평한 장소·식당까지 정해 주는 약속 에이전트"
PURPOSE = (
    "단톡방 약속은 \"언제 돼? 어디서 봐? 뭐 먹지?\"가 따로 오가며 메시지가 수십 개 쌓이고, 정리는 늘 "
    "총무 몫입니다. 장소는 목소리 큰 사람 동네로 정해지기 쉽고, 모두 되는 날이 없으면 누가 양보할지 "
    "어색해 약속이 멈춥니다. 각자 한마디만 하면 AI가 조건을 모아 공평하게 정하고 막힌 곳을 대신 "
    "조율하도록 만들었습니다."
)
FEATURES = [
    "링크 하나로 시작: 로그인·설치 없이 각자 되는 날·출발지·음식을 글이나 음성으로 한마디",
    "AI가 날짜·지하철 시간이 공평한 역·식당 3곳을 이유와 함께 제안, 과정 실시간 표시",
    "막히면 그 사람에게만 대신 질문(중재) → 답하면 다시 정함 · 확정 후 달력·공지·말로 정산",
]
AI_TECH = (
    "Claude API(claude-opus-5-5) · 말 이해: 자유로운 한국어를 날짜·출발역·음식·예산으로 구조화 출력 · "
    "AI 에이전트: 날짜 집계, 역별 지하철 시간 계산, 카카오맵 식당 검색, 막힌 사람에게 질문 등 6개 도구를 "
    "스스로 골라 결정하고 서버가 결과를 다시 검증 · 개발: Claude Code, Python·FastAPI"
)
EFFECT = (
    "회식·동창회·가족 모임처럼 여럿이 만나는 모든 약속에 링크 하나로 씁니다. 날짜·장소 중 하나만 돕는 "
    "투표·중간지점 도구와 달리 날짜·장소·식당·정산을 한 번에 정하고, 장소를 이동 시간 숫자로 정해 "
    "공평하며, 모두 되는 날이 없을 때 AI가 먼저 물어 조율합니다. 가입·설치가 없어 부모님도 쓸 수 있습니다."
)


def clear(page: pymupdf.Page, rect) -> None:
    """칸 안의 안내 문구·밑줄만 지우고 표 선은 남긴다."""
    page.add_redact_annot(pymupdf.Rect(rect), fill=(1, 1, 1))
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                          graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)


def text(page, x, y, s, size=9.0, bold=False):
    page.insert_text((x, y), s, fontname="mg", fontfile=FONT, fontsize=size, color=INK)


def box(page, rect, s, size=8.6, min_size=6.5, lh=1.35):
    """칸에 맞게 글자 크기를 줄여 가며 넣는다."""
    r = pymupdf.Rect(rect)
    while size >= min_size:
        rc = page.insert_textbox(r, s, fontname="mg", fontfile=FONT, fontsize=size,
                                 color=INK, lineheight=lh)
        if rc >= 0:
            return size
        # 넘치면 넣은 것이 없으므로 그대로 다시 시도
        size -= 0.2
    raise SystemExit(f"칸이 너무 작음: {s[:20]}…")


def sign(page, rect, who) -> bool:
    """참가자.json 에 본인 서명 그림(투명 PNG, docs/양식/)이 있으면 넣는다."""
    if not who.get("서명"):
        return False
    page.insert_image(pymupdf.Rect(rect), filename=str(ROOT / "docs/양식" / who["서명"]),
                      keep_proportion=True, overlay=True)
    return True


def check(page, x, y):
    """□ 왼쪽 위 좌표(단어 상자) 기준으로 체크 표시."""
    page.draw_polyline([(x + 2.2, y + 5.8), (x + 4.6, y + 8.6), (x + 9.4, y + 2.2)],
                       color=INK, width=1.6)


def fill() -> None:
    # 참가자 정보(연락처 등)는 저장소에 올리지 않는 docs/양식/참가자.json 에서 읽는다.
    team = json.loads((ROOT / "docs/양식/참가자.json").read_text(encoding="utf-8"))
    lead, members = team["대표"], team["팀원"]
    people = [("대표", lead)] + [("팀원", m) for m in members]
    is_team = bool(members)
    doc = pymupdf.open(SRC)
    # 3·4쪽 동의서는 1인 1부: 팀원 수만큼 덧붙인다
    for _ in members:
        doc.insert_pdf(pymupdf.open(SRC), from_page=2, to_page=3)

    def gubun(x_student, x_general, y, who):
        check(doc_page, x_student if who["구분"] == "재학생" else x_general, y)

    # 1쪽 참가신청서
    p = doc_page = doc[0]
    if is_team:
        check(p, 221.6, 168.7)                             # 참가 방식: 팀
        clear(p, (292, 169, 416, 180))
        text(p, 296, 178, team["팀명"], 9)
        clear(p, (450, 169, 472, 180))
        text(p, 458, 178, str(len(people)), 9)             # 총 _명
    else:
        check(p, 156.9, 168.7)                             # 참가 방식: 개인
    clear(p, (180, 189, 256, 199))
    text(p, 184, 197.5, lead["성명"], 9)
    gubun(301.0, 352.4, 188.0, lead)
    clear(p, (198, 226, 282, 236))
    text(p, 201, 234.3, lead["휴대전화"], 9)
    clear(p, (330, 226, 448, 236))
    text(p, 333, 234.3, lead["이메일"], 9)
    for (y, m) in zip((244.6, 261.6), members):
        clear(p, (196, y + 1.5, 267, y + 10.6))
        text(p, 199, y + 9.4, m["성명"], 9)
        gubun(288.2, 339.5, y, m)
    text(p, 160, 340.5, NAME, 9.5)                         # 작품명
    check(p, 156.9, 351.3)                                 # 개발 방식: A 프로그래밍
    clear(p, (152, 369, 533, 385))
    text(p, 158, 380, "Claude API(claude-opus-5-5), Claude Code, Python·FastAPI, 카카오 로컬 API", 8.8)
    clear(p, (152, 389, 533, 406))
    text(p, 158, 401, f"실행 URL: {URL}   ·   GitHub: {GIT}", 8.4)
    box(p, (158, 481, 530, 590), SUMMARY, 8.4)
    for x, y in [(56.6, 640.5), (217.1, 640.5), (445.6, 640.5),
                 (56.6, 658.9), (218.6, 658.9), (56.6, 677.5)]:
        check(p, x, y)                                     # 제출자료 점검
    text(p, 223, 788.6, "12", 9)                           # 2026년 12월 __일
    if sign(p, (440, 764, 506, 795), lead):                # 대표자 서명
        text(p, 264, 788.6, team.get("작성일", ""), 9)

    # 2쪽 작품 소개서
    p = doc[1]
    text(p, 168, 155, NAME, 9.5)                           # 공개 작품명
    if is_team:
        check(p, 168.1, 200.7)                             # 제작자 표기: 팀명·별칭
        clear(p, (287, 219, 436, 229))
        text(p, 291, 227.2, team["팀명"], 9)
    clear(p, (165, 164, 533, 195))
    box(p, (168, 166, 530, 196), ONE_LINE, 9)
    clear(p, (165, 284, 533, 300))
    box(p, (168, 285, 530, 335), PURPOSE, 8.4)
    for (y, s) in zip((341.0, 358.2, 374.8), FEATURES):
        clear(p, (181, y, 533, y + 10))
        text(p, 183, y + 8.3, s, 8.2)
    clear(p, (165, 391, 533, 404))
    box(p, (168, 391, 530, 440), AI_TECH, 8.2)
    clear(p, (165, 443, 533, 457))
    box(p, (168, 444, 530, 492), EFFECT, 8.2)
    check(p, 168.1, 546.4)                                 # 대표 이미지 1장
    check(p, 293.4, 546.4)                                 # 실행 화면 2~4장
    if lead.get("홍보동의"):
        check(p, 168.1, 584.7)                             # 시연 영상 홍보 활용 가능
    clear(p, (270, 562, 533, 575))
    text(p, 272, 572, "대표·실행이미지 (대표이미지.png, 실행화면_1~4.png)", 8.4)
    clear(p, (320, 607, 533, 621))
    text(p, 322, 617.2, URL, 8.6)

    # 3쪽 개인정보 동의서 · 4쪽 저작물 동의서 (사람마다 한 부). 서명·날짜(일)·홍보 동의는 본인이
    label = f"{team['팀명']} · {NAME}" if is_team else NAME
    for i, (role, who) in enumerate(people):
        p = doc[2 + 2 * i]
        check(p, 205.4, 333.4)                             # 필수 개인정보: 동의합니다
        if not is_team:
            check(p, 164.0, 570.5)                         # 개인 참가자
        else:
            check(p, 237.8 if role == "대표" else 302.6, 570.5)
        clear(p, (408, 569, 533, 583))
        text(p, 412, 579.6, label, 8.8)
        clear(p, (162, 590, 533, 604))
        text(p, 166, 601, who["성명"], 9.5)
        text(p, 208, 621.6, "12", 9)
        if sign(p, (342, 600, 410, 628), who):
            text(p, 249, 621.6, team.get("작성일", ""), 9)
        p = doc[3 + 2 * i]
        clear(p, (238, 669, 350, 682))
        text(p, 242, 679.6, label, 8.8)
        clear(p, (375, 669, 533, 682))
        text(p, 380, 679.6, who["성명"], 9)
        text(p, 202, 700.7, "12", 9)
        if sign(p, (402, 684, 470, 710), who):
            text(p, 240, 700.7, team.get("작성일", ""), 9)
        if who.get("홍보동의"):
            check(p, 120.2, 324.7)                         # ① 저작물 홍보 활용: 동의
            check(p, 120.2, 506.1)                         # ② 홍보 활용: 동의

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.subset_fonts()
    doc.save(OUT, garbage=4, deflate=True)
    print("작성본 →", OUT.name, f"(요약 {len(SUMMARY)}자)")


def images() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "docs/slides/img/slide_01.png", IMG_DIR / "대표이미지.png")
    for i, n in enumerate(["home", "plan_view", "question_view", "settle"], 1):
        shutil.copy(ROOT / f"docs/slides/shots/{n}.png", IMG_DIR / f"실행화면_{i}.png")
    print("이미지 →", IMG_DIR.name, len(list(IMG_DIR.iterdir())), "장")


if __name__ == "__main__":
    fill()
    images()
