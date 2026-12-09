# Корпоративная видеотека IfBest Enterprise

Сайт для просмотра видео с подсчётом просмотров. Можно выбрать ролик из списка и скопировать ссылку на него.

Использовал Python, FastAPI, SQLite, HTML, CSS и JavaScript.

## Запуск

Нужен Python 3.11 или новее. Открой PowerShell в папке проекта и выполни:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

После запуска открой http://127.0.0.1:8000/ в браузере.

База данных с тремя видео создаётся автоматически. Для остановки сервера нажми Ctrl+C.
