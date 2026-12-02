#!/bin/bash
# Збирання WebCrawler.app для macOS (потрібен Python 3.12 з Tk 8.6 або новішим)
cd "$(dirname "$0")" || exit 1
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt pyinstaller
.venv/bin/pyinstaller --noconfirm --windowed --name WebCrawler main.py
echo "Готово: dist/WebCrawler.app"
