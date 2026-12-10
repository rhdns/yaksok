"""발표자료를 만든다: docs/slides/slides.html → 약속잡아줘_발표자료.pdf / .pptx

슬라이드마다 1280×720 그림으로 찍어 PPT 한 장에 한 그림씩 넣고, 발표 대본을 메모에 넣는다.
실행: <playwright·python-pptx 있는 파이썬> scripts/build_slides.py   (먼저 scripts/slide_shots.py 로 화면을 찍어 둔다)
"""
import os
from pathlib import Path

from playwright.sync_api import sync_playwright
from pptx import Presentation
from pptx.util import Emu

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "docs" / "slides"
SRC = DIR / "slides.html"
BUILT = DIR / "slides.built.html"
IMG = DIR / "img"
PDF = DIR / "약속잡아줘_발표자료.pdf"
PPTX = DIR / "약속잡아줘_발표자료.pptx"

NOTES = [
    "약속 잡아줘입니다. 단톡방에 링크 하나만 올리면, 각자 편하게 남긴 한마디를 AI가 읽고 날짜와 모두에게 공평한 장소, 식당까지 정해 주는 서비스입니다.",
    "단톡방에서 약속 하나 잡으려면 메시지가 수십 개 오갑니다. 날짜, 장소, 식당을 따로 정하느라 투표를 세 번 하고, 멀리 사는 사람은 늘 손해를 보고, 모두 되는 날이 없으면 거기서 멈춥니다. 그리고 그 정리는 늘 한 사람 몫입니다.",
    "지금 쓰는 방법들은 날짜만, 장소만, 식당만 도와줍니다. AI 대화창도 누군가 모두의 조건을 모아서 붙여 넣어야 합니다. 약속 잡아줘는 각자 말만 하면 처음부터 끝까지 이어집니다.",
    "쓰는 법은 네 단계입니다. 약속을 만들면 링크가 생기고, 친구들은 링크를 눌러 되는 날과 출발지, 먹고 싶은 걸 편하게 말합니다. AI가 날짜와 중간 역, 식당을 정하고, 모두 좋아요를 누르면 확정되어 달력 파일과 공지 문구, 정산까지 이어집니다. 로그인도 앱 설치도 없습니다.",
    "첫 번째 AI는 말을 이해합니다. 회사가 을지로라는 말에서 을지로입구역을, 목요일은 8시부터라는 말에서 시각을, 매운 거 못 먹는다는 말에서 피할 음식을 뽑아 바로 카드로 보여 줍니다. 빠진 내용이 있으면 한 줄로 되묻습니다.",
    "두 번째는 약속을 정하는 AI 에이전트입니다. 클로드가 조건 보기, 날짜 순위, 중간 지점 계산, 식당 검색 같은 도구를 스스로 골라 부르며 정합니다. 지하철 시간 같은 계산은 코드가 정확히 하고, AI는 판단과 설명을 맡습니다. 서버는 AI가 낸 날짜와 역, 가게 이름이 실제 도구 결과에 있는지 다시 확인합니다.",
    "세 번째는 중재입니다. 네 사람 일정이 하루씩 엇갈려 모두 되는 날이 없으면, AI는 목요일이면 세 명이 된다는 걸 찾아 도윤 님에게만 질문을 남깁니다. 도윤 님이 늦게라도 가겠다고 버튼을 누르면 자동으로 다시 정해, 목요일 저녁 신논현으로 결정했습니다.",
    "장소는 강남 어때가 아니라 모두의 이동 시간으로 정합니다. 수도권 지하철 608개 역의 노선 그래프로 환승까지 따져 사람별 시간을 계산하고, 가장 오래 걸리는 사람의 시간을 먼저 줄입니다. 식당은 카카오맵에서 실시간으로 찾고, 영업시간과 리뷰 링크를 함께 보여 줍니다.",
    "휴대폰 웹 화면, FastAPI 서버, 클로드 API, 지하철과 카카오 데이터로 만들었습니다. 한마디를 이해하는 데 약 4초, 네 명의 조건으로 약속을 정하는 데 약 17초가 걸립니다. 개발은 클로드 코드와 함께 기획부터 코딩, 브라우저 자동 검사까지 했습니다.",
    "약속 잡아줘는 정하는 사람 없이도 약속이 잡히는 단톡방을 만듭니다. 다음 단계로 버스와 실시간 길찾기, 식당 예약 연결, 전국 지원을 더하겠습니다. 감사합니다.",
]


def main() -> None:
    url = os.getenv("DEPLOY_URL", "https://yaksok-7rix.onrender.com")
    BUILT.write_text(SRC.read_text(encoding="utf-8").replace("<!--URL-->", url), encoding="utf-8")
    IMG.mkdir(parents=True, exist_ok=True)
    for old in IMG.glob("*.png"):
        old.unlink()
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge")
        pg = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=2)
        pg.goto(BUILT.as_uri())
        pg.wait_for_load_state("networkidle")
        pg.evaluate("document.fonts.ready")
        over = pg.evaluate("""() => [...document.querySelectorAll('.slide')].flatMap((s, i) => {
            const r = s.getBoundingClientRect();
            return [...s.querySelectorAll('*')].filter(e => { if (e.closest('.crop')) return false; const b = e.getBoundingClientRect(); return b.width && (b.bottom > r.bottom + 1 || b.right > r.right + 1); })
                     .slice(0, 1).map(e => `${i + 1}: ${e.tagName} ${e.textContent.trim().slice(0, 20)}`); })""")
        n = pg.locator(".slide").count()
        shots = []
        for i in range(n):
            p = IMG / f"slide_{i + 1:02d}.png"
            pg.locator(".slide").nth(i).screenshot(path=str(p), animations="disabled", timeout=90000)
            shots.append(p)
        pg.pdf(path=str(PDF), width="1280px", height="720px", print_background=True)
        b.close()

    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)   # 16:9
    for i, p in enumerate(shots):
        s = prs.slides.add_slide(prs.slide_layouts[6])
        s.shapes.add_picture(str(p), 0, 0, width=prs.slide_width, height=prs.slide_height)
        if i < len(NOTES):
            s.notes_slide.notes_text_frame.text = NOTES[i]
    prs.save(PPTX)
    print(f"슬라이드 {n}장 → {PDF.name}, {PPTX.name}")
    if over:
        print("넘치는 곳:", *over, sep="\n  ")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
