@echo off
REM Hermeticism - one-click start on Windows
if not exist .venv (python -m venv .venv)
call .venv\Scripts\activate
pip install -r requirements.txt
if not exist .env copy .env.example .env
python seed.py
python run.py
