"""Точка входа: python -m uvicorn app.main:app --reload."""

from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Path as ApiPath
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.database import initialize_database, list_videos, record_view, get_video


PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = PROJECT_ROOT / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


class Video(BaseModel):
    id: int
    title: str
    file_path: str
    views: int


class ViewCount(BaseModel):
    id: int
    views: int


app = FastAPI(
    title="IfBest Enterprise",
    description="Корпоративная видеотека: каталог видео и учёт просмотров.",
    version="0.4.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", response_class=FileResponse, include_in_schema=False)
def index():
    """Показать главную страницу."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health", tags=["Состояние сервера"])
def health():
    """Простая проверка доступности приложения."""
    return {"status": "ok"}


@app.get("/api/videos", response_model=list[Video], tags=["Видео"])
def videos():
    """Получить каталог. Само чтение списка не считается просмотром."""
    return list_videos()


@app.post("/api/videos/{video_id}/view", response_model=ViewCount, tags=["Видео"])
def add_view(video_id: int = ApiPath(gt=0, le=9223372036854775807)):
    """Каждый успешный POST увеличивает счётчик на один и возвращает новое значение."""
    result = record_view(video_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Видео не найдено")
    return result


@app.get("/api/videos/{video_id}", response_model=Video, tags=["Видео"])
def video_details(video_id: int = ApiPath(gt=0, le=9223372036854775807)):
    result = get_video(video_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Видео не найдено")
    return result


@app.get("/video/{video_id}", response_class=FileResponse, include_in_schema=False)
def watch(video_id: str):
    # Для страниц возвращаем понятную HTML-ошибку, а не технический JSON валидации.
    if (len(video_id) > 19 or not video_id.isascii() or not video_id.isdecimal()
            or not 0 < int(video_id) <= 9223372036854775807
            or get_video(int(video_id)) is None):
        return FileResponse(STATIC_DIR / "not-found.html", status_code=404)
    return FileResponse(STATIC_DIR / "watch.html")
