"""End-to-end verification of SOTER Community v1.0 examples, Logos API, and Web Playground assets."""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "logos" / "src"))

from logos.api import create_app  # noqa: E402


async def _asgi_post(app, path: str, payload: dict) -> tuple[int, dict]:
    raw = json.dumps(payload).encode("utf-8")
    sent = False
    status = 500
    chunks: list[bytes] = []

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": raw, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(msg):
        nonlocal status
        if msg["type"] == "http.response.start":
            status = msg["status"]
        elif msg["type"] == "http.response.body":
            chunks.append(msg.get("body", b""))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": [(b"content-type", b"application/json")],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8000),
    }
    await app(scope, receive, send)
    return status, json.loads(b"".join(chunks).decode("utf-8"))


class SoterCommunityTests(unittest.TestCase):
    def test_all_seven_parafractal_levels_and_flawed_demo(self) -> None:
        app = create_app()
        ex_dir = ROOT / "examples"
        manifest = json.loads((ex_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest), 8)

        for item in manifest:
            source = (ex_dir / item["filename"]).read_text(encoding="utf-8")
            for strict in (False, True):
                status, data = asyncio.run(
                    _asgi_post(app, "/v1/validate", {"source": source, "filename": item["filename"], "strict": strict})
                )
                self.assertEqual(status, 200)
                self.assertEqual(data["valid"], item["expected_valid"], f"Mismatch on {item['filename']} (strict={strict})")
                self.assertEqual(data["element_count"], item["expected_elements"], f"Count mismatch on {item['filename']}")
                if item["expected_valid"]:
                    self.assertEqual(data["business_violations"], [], f"Violations on {item['filename']} (strict={strict})")
                    self.assertEqual(data["errors"], [])
                    self.assertEqual(data["lint_warnings"], [], f"Warnings on {item['filename']} (strict={strict})")
                else:
                    self.assertGreaterEqual(len(data["business_violations"]), 3)
                    for msg in data["business_violations"]:
                        self.assertFalse(msg.startswith("lint_"), f"Raw i18n key returned: {msg}")
                    for warn in data["lint_warnings"]:
                        self.assertFalse(str(warn.get("message", "")).startswith("lint_"), f"Raw i18n key in warning: {warn}")

    def test_web_playground_assets_exist_and_avoid_unsafe_innerhtml(self) -> None:
        for rel in ("web/index.html", "web/style.css", "web/app.js", "LICENSE", "docker-compose.yml", "gateway/nginx.conf"):
            self.assertTrue((ROOT / rel).is_file(), f"Missing {rel}")
        app_js = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", app_js)
        self.assertIn("/api/logos", app_js)


if __name__ == "__main__":
    unittest.main()
