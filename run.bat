@echo off
chcp 65001 > nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo 처음 실행이라 필요한 프로그램을 설치합니다. 몇 분 걸릴 수 있어요.
  python -m venv .venv
  .venv\Scripts\python.exe -m pip install -r requirements.txt
)
if not exist ".env" copy .env.example .env > nul
set PYTHONPATH=src
set OPEN_BROWSER=1
echo 약속 잡아줘를 켭니다. 잠시 뒤 브라우저가 열려요. 끝내려면 이 창을 닫으세요.
.venv\Scripts\python.exe -m yaksok.server
