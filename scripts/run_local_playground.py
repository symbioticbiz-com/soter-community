#!/usr/bin/env python3
"""Run SOTER Community v1.0 Web Playground + Logos API locally without Docker.

Usage:
    PYTHONPATH=logos/src python3 scripts/run_local_playground.py
    # Opens http://127.0.0.1:8088/
"""
from __future__ import annotations

import os
import pathlib
import sys

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "logos" / "src"))

from logos.api import create_app as create_logos_app  # noqa: E402


def build_local_app() -> FastAPI:
    app = FastAPI(title="SOTER v1.0 Community — Local Playground", docs_url=None, redoc_url=None)
    app.mount("/api/logos", create_logos_app())
    app.mount("/examples", StaticFiles(directory=str(ROOT / "examples")), name="examples")
    app.mount("/", StaticFiles(directory=str(ROOT / "web"), html=True), name="web")
    return app


def main() -> int:
    host = os.environ.get("SOTER_PLAYGROUND_HOST", "127.0.0.1")
    port = int(os.environ.get("SOTER_PLAYGROUND_PORT", "8088"))
    uvicorn.run(build_local_app(), host=host, port=port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
