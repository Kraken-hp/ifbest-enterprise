"""Хранение видео и просмотров в SQLite."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_PATH = Path(os.environ.get("IFBEST_DATABASE_PATH", PROJECT_ROOT / "videos.db")).resolve()

DEMO_VIDEOS = (
    (1, "Тестовое видео: городская дорога", "static/videos/sample-5s.mp4"),
    (2, "Тестовое видео: автобусы у парка", "static/videos/sample-10s.mp4"),
    (3, "Тестовое видео: транспортный поток", "static/videos/sample-15s.mp4"),
)


@contextmanager
def connection():
    """Отдельное соединение на операцию; запись завершается одной транзакцией."""
    db = sqlite3.connect(DATABASE_PATH, timeout=15)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize_database():
    """Создать таблицу и добавить примеры, сохранив существующие записи и просмотры."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS videos (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                file_path TEXT NOT NULL,
                views INTEGER NOT NULL DEFAULT 0 CHECK (views >= 0)
            )
        """)
        db.executemany(
            "INSERT OR IGNORE INTO videos (id, title, file_path) VALUES (?, ?, ?)",
            DEMO_VIDEOS,
        )


def list_videos():
    with connection() as db:
        return [dict(row) for row in db.execute(
            "SELECT id, title, file_path, views FROM videos ORDER BY id"
        )]


def get_video(video_id: int):
    with connection() as db:
        row = db.execute(
            "SELECT id, title, file_path, views FROM videos WHERE id = ?", (video_id,)
        ).fetchone()
        return dict(row) if row else None


def record_view(video_id: int):
    """Атомарно прибавить один просмотр, даже при одновременных запросах."""
    with connection() as db:
        result = db.execute("UPDATE videos SET views = views + 1 WHERE id = ?", (video_id,))
        if result.rowcount == 0:
            return None
        row = db.execute("SELECT id, views FROM videos WHERE id = ?", (video_id,)).fetchone()
        return dict(row)
