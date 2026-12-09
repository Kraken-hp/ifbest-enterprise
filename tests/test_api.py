"""Проверки настоящего HTTP-сервера; рабочая videos.db не затрагивается."""

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, ProxyHandler, Request
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent


class VideoApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_dir = ROOT / ".test-data" / uuid4().hex
        cls.test_dir.mkdir(parents=True)
        cls.env = dict(os.environ, IFBEST_DATABASE_PATH=str(cls.test_dir / "videos.db"))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            cls.port = sock.getsockname()[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.start_server()

    @classmethod
    def start_server(cls):
        cls.log = (cls.test_dir / "server.log").open("ab")
        cls.server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
             "--port", str(cls.port), "--app-dir", str(ROOT)],
            cwd=cls.test_dir, env=cls.env, stdout=cls.log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            try:
                if cls.request("/api/health")[0] == 200:
                    return
            except (URLError, OSError):
                pass
            if cls.server.poll() is not None:
                break
            time.sleep(0.1)
        cls.stop_server()
        raise RuntimeError((cls.test_dir / "server.log").read_text(encoding="utf-8", errors="replace"))

    @classmethod
    def stop_server(cls):
        if cls.server.poll() is None:
            cls.server.terminate()
            cls.server.wait(timeout=15)
        cls.log.close()

    @classmethod
    def tearDownClass(cls):
        cls.stop_server()

    @classmethod
    def request(cls, path, method="GET", headers=None):
        opener = build_opener(ProxyHandler({}))
        req = Request(cls.base + path, method=method, headers=headers or {})
        try:
            response = opener.open(req, timeout=20)
        except HTTPError as error:
            response = error
        with response:
            body = response.read()
            if "application/json" in response.headers.get("Content-Type", ""):
                body = json.loads(body)
            return response.status, body, response.headers

    def test_catalog_does_not_count_views(self):
        status, videos, _ = self.request("/api/videos")
        self.assertEqual(status, 200)
        self.assertEqual(len(videos), 3)
        for video in videos:
            self.assertEqual(set(video), {"id", "title", "file_path", "views"})
            self.assertTrue((ROOT / video["file_path"]).is_file())
        self.assertEqual(videos, self.request("/api/videos")[1])

    def test_concurrent_views_are_not_lost(self):
        before = self.request("/api/videos")[1][1]["views"]
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.request("/api/videos/2/view", "POST"), range(24)))
        self.assertTrue(all(result[0] == 200 for result in results))
        self.assertEqual(sorted(result[1]["views"] for result in results), list(range(before + 1, before + 25)))
        self.assertEqual(self.request("/api/videos")[1][1]["views"], before + 24)

    def test_invalid_ids_and_unknown_video(self):
        before = self.request("/api/videos")[1]
        status, body, _ = self.request("/api/videos/999999/view", "POST")
        self.assertEqual(status, 404)
        self.assertEqual(body["detail"], "Видео не найдено")
        for value in ("0", "-1", "abc", "999999999999999999999999999"):
            self.assertEqual(self.request(f"/api/videos/{value}/view", "POST")[0], 422)
        self.assertEqual(self.request("/api/videos")[1], before)

    def test_post_counts_exactly_once_per_request(self):
        before = self.request("/api/videos")[1]
        for delta in (1, 2):
            status, body, _ = self.request("/api/videos/1/view", "POST")
            self.assertEqual(status, 200)
            self.assertEqual(body, {"id": 1, "views": before[0]["views"] + delta})
        self.assertEqual(self.request("/api/videos")[1][1:], before[1:])

    def test_start_page_and_health(self):
        self.assertEqual(self.request("/api/health")[1], {"status": "ok"})
        self.assertIn("Корпоративная видеотека IfBest", self.request("/")[1].decode("utf-8"))
        self.assertEqual(self.request("/static/styles.css")[0], 200)
        self.assertEqual(self.request("/missing")[0], 404)
        schema = self.request("/openapi.json")[1]
        self.assertIn("/api/videos", schema["paths"])

    def test_video_details_and_page_do_not_count_views(self):
        before = self.request("/api/videos")[1]
        status, video, _ = self.request("/api/videos/1")
        self.assertEqual(status, 200)
        self.assertEqual(video, before[0])
        status, body, headers = self.request("/video/1")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn('id="player"', body.decode("utf-8"))
        self.assertEqual(self.request("/api/videos")[1], before)

    def test_unknown_video_page_and_api(self):
        self.assertEqual(self.request("/api/videos/999999")[0], 404)
        status, body, headers = self.request("/video/999999")
        self.assertEqual(status, 404)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn("Видео не найдено", body.decode("utf-8"))
        for path in ("/video/0", "/video/abc", "/video/-1", "/video/999999999999999999999999999"):
            status, body, headers = self.request(path)
            self.assertEqual(status, 404)
            self.assertIn("text/html", headers["Content-Type"])
            self.assertIn("Видео не найдено", body.decode("utf-8"))
        self.assertEqual(self.request("/api/videos/-1")[0], 422)

    def test_video_files_support_range_requests(self):
        before = self.request("/api/videos")[1]
        for video in before:
            status, body, headers = self.request("/" + video["file_path"], headers={"Range": "bytes=0-31"})
            self.assertEqual(status, 206)
            self.assertEqual(len(body), 32)
            self.assertEqual(body[4:8], b"ftyp")
            self.assertIn("video/mp4", headers["Content-Type"])
        self.assertEqual(self.request("/api/videos")[1], before)

    def test_z_restart_preserves_views_without_duplicate_seeds(self):
        before = self.request("/api/videos")[1]
        self.stop_server()
        self.start_server()
        self.assertEqual(self.request("/api/videos")[1], before)
        self.assertEqual(len(before), 3)


if __name__ == "__main__":
    unittest.main()
