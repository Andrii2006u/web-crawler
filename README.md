# Веб-сканер (курсовий проєкт ТРПЗ, тема 11)

Віконна програма на Python: обходить сайт за посиланнями, прибирає рекламу і скрипти,
шукає термін, зберігає результати в SQLite, експортує їх у HTML, вміє ділити роботу
між кількома комп'ютерами (P2P).

## Швидкий запуск у Windows

Двічі клацнути `run_windows.bat` (потрібен Python 3.12+), навчальний сайт — `start_demo_site.bat`.
Докладніше — у файлі `ЯК_ЗАПУСТИТИ.txt`.

## Для розробника

Запуск з вихідного коду (Python 3.12):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python main.py
```

Навчальний сайт для перевірки (в окремому терміналі):

```bash
cd demo-site && python3 -m http.server 8000
```

Тести (сайт для них піднімається автоматично):

```bash
.venv/bin/python -m unittest -v tests.test_requirements
```

Збирання готової програми: `build_mac.sh` (macOS) або `build_windows.bat` (Windows).
