"""제출물을 모은다.

dist/제출물/
  약속잡아줘_발표자료.pdf / .pptx, 약속잡아줘_시연영상.mp4, 약속잡아줘_작품소개서_초안.md
  약속잡아줘_소스코드.zip   (.env·.venv·DB·캐시는 넣지 않음)
마지막에 묶은 파일 안에 API 키처럼 보이는 글자가 있는지 검사하고, 있으면 zip 을 지운다.
참가신청서·동의서는 대회 양식에 직접 써서 이 폴더에 넣은 뒤, 폴더째 'AI공모전_약속잡아줘_참가자명.zip' 으로 묶는다.
실행: python scripts/make_submission.py
"""
import os
import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist" / "제출물"
ZIP = OUT / "약속잡아줘_소스코드.zip"
INCLUDE = ["README.md", "run.bat", "requirements.txt", ".env.example", "render.yaml", ".gitignore",
           "src", "web", "scripts", "data/subway.json", "data/demo.json", "docs/slides/slides.html", "docs/slides/shots"]
SKIP_PARTS = {"__pycache__", ".venv", ".pytest_cache"}
SECRET = re.compile(rb"sk-ant-[A-Za-z0-9_-]{10,}|serviceKey=[A-Za-z0-9%+/=]{20,}|KakaoAK [0-9a-f]{32}|"
                    rb"(?:DATA_GO_KR_KEY|ANTHROPIC_API_KEY|KAKAO_REST_KEY|DATABASE_URL)=\S{10,}|postgres(?:ql)?://\S+:\S+@")
DOCS = {
    "docs/slides/약속잡아줘_발표자료.pptx": "약속잡아줘_발표자료.pptx",
    "docs/slides/약속잡아줘_발표자료.pdf": "약속잡아줘_발표자료.pdf",
    "dist/약속잡아줘_시연영상.mp4": "약속잡아줘_시연영상.mp4",
    "docs/작품소개서_초안.md": "약속잡아줘_작품소개서_초안.md",
}


def real_keys() -> list[bytes]:
    """내 PC의 .env 에 든 실제 키 값도 그대로 검사한다(파일에 섞여 들어갔는지)."""
    env = ROOT / ".env"
    if not env.exists():
        return []
    vals = []
    for line in env.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            v = line.split("=", 1)[1].strip().strip('"')
            if len(v) >= 16:
                vals.append(v.encode())
    return vals


def files():
    for item in INCLUDE:
        p = ROOT / item
        if p.is_file():
            yield p
        elif p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and not SKIP_PARTS & set(f.relative_to(ROOT).parts):
                    yield f


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    keys = real_keys()
    leaks, n, size = [], 0, 0
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files():
            rel = f.relative_to(ROOT).as_posix()
            if f.name == ".env" or f.suffix == ".db":
                raise SystemExit(f"{rel} 가 들어가려 합니다. 멈춥니다.")
            data = f.read_bytes()
            if (f != Path(__file__).resolve() and SECRET.search(data)) or any(k in data for k in keys):
                leaks.append(rel)
            z.writestr(f"yaksok/{rel}", data)
            n += 1
            size += len(data)
    if leaks:
        ZIP.unlink()
        raise SystemExit("키로 보이는 글자가 있어 zip 을 지웠습니다: " + ", ".join(leaks))
    print(f"{ZIP.name}  파일 {n}개, {size / 1e6:.1f}MB → {ZIP.stat().st_size / 1e6:.1f}MB, 키 검사 통과")
    for src, name in DOCS.items():
        p = ROOT / src
        if p.exists():
            shutil.copy2(p, OUT / name)
            if any(k in p.read_bytes() for k in keys):
                os.remove(OUT / name)
                raise SystemExit(f"{name} 에 키가 들어 있어 지웠습니다")
            print(" ", name, f"{p.stat().st_size / 1e6:.1f}MB")
        else:
            print("  없음:", src)


if __name__ == "__main__":
    main()
