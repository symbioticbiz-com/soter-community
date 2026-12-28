"""Unit tests for the optional Logos FastAPI WebAPI."""
from __future__ import annotations

import asyncio
import json

from logos.api import create_app


async def _asgi_request(app, method: str, path: str, body: dict | None = None, headers: dict | None = None):
    raw_body = json.dumps(body).encode("utf-8") if body is not None else b""
    req_headers = [(b"content-type", b"application/json")]
    for k, v in (headers or {}).items():
        req_headers.append((k.lower().encode("latin-1"), v.encode("latin-1")))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": req_headers,
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8100),
    }

    sent = False
    response_status = 500
    response_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": raw_body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal response_status
        if message["type"] == "http.response.start":
            response_status = message["status"]
            for k, v in message.get("headers", []):
                response_headers[k.decode("latin-1").lower()] = v.decode("latin-1")
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    await app(scope, receive, send)
    text = b"".join(chunks).decode("utf-8")
    return response_status, response_headers, json.loads(text) if text else {}


def _request(app, method: str, path: str, body: dict | None = None, headers: dict | None = None):
    return asyncio.run(_asgi_request(app, method, path, body=body, headers=headers))


def test_health_and_security_headers():
    app = create_app()
    status, headers, data = _request(app, "GET", "/v1/health")
    assert status == 200
    assert data["status"] == "ok"
    assert data["service"] == "logos"
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["cache-control"] == "no-store"


def test_parse_valid_and_invalid_source():
    app = create_app()
    status, _, data = _request(
        app,
        "POST",
        "/v1/parse",
        {"source": "soter v1\n\nelement Claim\n    type: Object\n", "filename": "claim.model"},
    )
    assert status == 200
    assert data["ok"] is True
    assert data["statements"] >= 1

    status_bad, _, data_bad = _request(
        app,
        "POST",
        "/v1/parse",
        {"source": "element ??? {{{ broken", "filename": "../../etc/passwd"},
    )
    assert status_bad == 200
    assert data_bad["ok"] is False
    assert data_bad["filename"] == "passwd.model"


def test_lint_detects_strict_violation():
    app = create_app()
    status, _, data = _request(
        app,
        "POST",
        "/v1/lint",
        {"source": "soter v1\n\nelement A\nelement B\n", "strict": True},
    )
    assert status == 200
    assert data["ok"] is False
    assert len(data["issues"]) >= 1


def test_validate_valid_and_flawed_process_model():
    app = create_app()
    valid_model = (
        "soter v1\n\n"
        "element ClaimAnalyst\n"
        '    class: "Subject"\n'
        '    type: "Subject"\n'
        "    name: ClaimAnalyst\n"
        '    title: "Handles customer claims"\n\n'
        "element CustomerClaim\n"
        '    class: "Object"\n'
        '    type: "Object"\n'
        "    name: CustomerClaim\n"
        '    title: "Submitted banking claim"\n\n'
        "element VerifyClaim\n"
        '    class: "Action"\n'
        '    type: "Action"\n'
        "    name: VerifyClaim\n"
        '    title: "Validates claim completeness"\n'
        "    performer: ClaimAnalyst\n"
        "    in: CustomerClaim\n"
        "    out: CustomerClaim\n"
    )
    status, _, data = _request(app, "POST", "/v1/validate", {"source": valid_model, "filename": "clean.model"})
    assert status == 200
    assert data["valid"] is True
    assert data["element_count"] == 3
    assert data["business_violations"] == []

    flawed_model = (
        "soter v1\n\n"
        "element CustomerClaim\n"
        '    class: "Object"\n'
        '    type: "Object"\n'
        "    name: CustomerClaim\n"
        '    title: "Submitted banking claim"\n\n'
        "element OrphanAction\n"
        '    class: "Action"\n'
        '    type: "Action"\n'
        "    name: OrphanAction\n"
        '    title: "Wrong performer type and circular loop"\n'
        "    performer: CustomerClaim\n"
        "    in: same\n"
        "    out: same\n"
    )
    status_bad, _, data_bad = _request(app, "POST", "/v1/validate", {"source": flawed_model, "filename": "flawed.model"})
    assert status_bad == 200
    assert data_bad["valid"] is False
    assert len(data_bad["business_violations"]) >= 2


def test_optional_api_key_enforcement(monkeypatch):
    monkeypatch.setenv("LOGOS_API_KEY", "test-secret-key")
    app = create_app()
    status_denied, _, _ = _request(app, "POST", "/v1/lint", {"source": "soter v1\n"})
    assert status_denied == 401

    status_ok, _, data_ok = _request(
        app,
        "POST",
        "/v1/lint",
        {"source": "soter v1\n"},
        headers={"X-API-Key": "test-secret-key"},
    )
    assert status_ok == 200
    assert data_ok["ok"] is True


def test_validate_multifile_include_bundle_and_traversal_guard():
    app = create_app()
    org_model = (
        "soter v1\n\n"
        "element ClaimAnalyst\n"
        '    class: "Subject"\n'
        '    type: "Subject"\n'
        "    name: ClaimAnalyst\n"
        '    title: "Analyst"\n'
    )
    main_model = (
        "soter v1\n\n"
        'include "org.model"\n\n'
        "element CustomerClaim\n"
        '    class: "Object"\n'
        '    type: "Object"\n'
        "    name: CustomerClaim\n"
        '    title: "Claim"\n\n'
        "element ReviewClaim\n"
        '    class: "Action"\n'
        '    type: "Action"\n'
        "    name: ReviewClaim\n"
        '    title: "Review"\n'
        "    performer: ClaimAnalyst\n"
        "    in: CustomerClaim\n"
        "    out: CustomerClaim\n"
    )
    status, _, data = _request(
        app,
        "POST",
        "/v1/validate",
        {"source": main_model, "filename": "main.model", "files": {"org.model": org_model}},
    )
    assert status == 200
    assert data["valid"] is True
    assert data["element_count"] == 3

    status_bad, _, _ = _request(
        app,
        "POST",
        "/v1/validate",
        {"source": main_model, "filename": "main.model", "files": {"../escape.model": org_model}},
    )
    assert status_bad == 400

