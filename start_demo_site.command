#!/bin/bash
# Запуск навчального сайту для демонстрації (macOS): http://localhost:8000/index.html
# Щоб зупинити — закрийте це вікно Терміналу.
cd "$(dirname "$0")/demo-site" || exit 1
echo "Навчальний сайт працює: http://localhost:8000/index.html"
python3 -m http.server 8000
