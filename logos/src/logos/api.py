"""Optional thin HTTP WebAPI for Logos ontological DSL compiler and validator.

Core `logos` library remains free of web/DB dependencies; install with `pip install "logos[api]"`.
"""
from __future__ import annotations

import hmac
import logging
import os
import re
import tempfile
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Deque, Dict, List

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from lark import Lark
from lark.exceptions import LarkError
from pydantic import BaseModel, Field

from logos.exceptions import SemanticError
from logos.linter import BusinessLinter, LogosLint
from logos.logger import Logger
from logos.parser import LogosIndenter, grammar
from logos.pipeline.context import PipelineContext
from logos.pipeline.graph import LogosGraphBuilder
from logos.pipeline.loader import LogosLoader
from logos.pipeline.validator import LogosValidator

logger = logging.getLogger("logos.api")

LOGOS_API_VERSION = "0.1.3"
MAX_SOURCE_BYTES = 1_048_576  # 1 MiB per file
MAX_BUNDLE_BYTES = 5_242_880  # 5 MiB total bundle
MAX_BUNDLE_FILES = 64
RATE_LIMIT_REQUESTS = int(os.environ.get("LOGOS_RATE_LIMIT_RPM", "120"))
RATE_LIMIT_WINDOW_SEC = 60.0

_SAFE_FILENAME_RE = re.compile(r"[^a-zA-Z0-9._-]")
_SAFE_RELPATH_SEGMENT_RE = re.compile(r"^[a-zA-Z0-9._-]+$")
_rate_buckets: Dict[str, Deque[float]] = defaultdict(deque)


def _sanitize_model_filename(raw_name: str) -> str:
    base = Path(raw_name).name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).lstrip(".")
    if not cleaned:
        cleaned = "input.model"
    if not cleaned.endswith(".model"):
        cleaned = f"{cleaned}.model"
    return cleaned


def _resolve_safe_bundle_path(root: Path, rel_path: str) -> Path:
    """Resolve a relative bundle path strictly inside root, rejecting traversal."""
    normalized = rel_path.replace("\\", "/").strip("/")
    parts = [p for p in normalized.split("/") if p]
    if not parts:
        raise HTTPException(status_code=400, detail="Invalid bundle file path")
    for part in parts:
        if part in (".", "..") or not _SAFE_RELPATH_SEGMENT_RE.match(part):
            raise HTTPException(status_code=400, detail=f"Invalid bundle path segment: {part}")
    root_resolved = root.resolve()
    target = (root_resolved / Path(*parts)).resolve()
    if not str(target).startswith(str(root_resolved) + os.sep):
        raise HTTPException(status_code=400, detail="Bundle path escapes sandbox directory")
    return target


def _verify_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    """Enforce X-API-Key authentication when LOGOS_API_KEY is configured.

    TODO(security): Integrate OIDC/JWT validation when exposing Logos beyond
    an isolated on-premise / air-gapped internal network.
    """
    expected = os.environ.get("LOGOS_API_KEY", "").strip()
    if not expected:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")


def _check_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    bucket = _rate_buckets[client_ip]
    cutoff = now - RATE_LIMIT_WINDOW_SEC
    while bucket and bucket[0] < cutoff:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_REQUESTS:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    bucket.append(now)


class SourcePayload(BaseModel):
    source: str = Field(..., min_length=1, max_length=MAX_SOURCE_BYTES)
    filename: str = Field(default="input.model", max_length=128)


class LintPayload(SourcePayload):
    strict: bool = False


class ValidatePayload(SourcePayload):
    strict: bool = False
    mandatory_performer: bool = True
    files: Dict[str, str] = Field(default_factory=dict)


class LintIssueOut(BaseModel):
    line: int
    message: str


class ParseResponse(BaseModel):
    ok: bool
    filename: str
    statements: int = 0
    error: str | None = None


class LintResponse(BaseModel):
    ok: bool
    filename: str
    issues: List[LintIssueOut] = Field(default_factory=list)


class ElementSummary(BaseModel):
    id: str
    type: str
    name: str | None = None


class ValidateResponse(BaseModel):
    valid: bool
    filename: str
    element_count: int = 0
    elements: List[ElementSummary] = Field(default_factory=list)
    lint_warnings: List[LintIssueOut] = Field(default_factory=list)
    business_violations: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)


def create_app() -> FastAPI:
    app = FastAPI(
        title="SOTER Logos WebAPI",
        version=LOGOS_API_VERSION,
        description="Deterministic Logos ontological DSL parser, linter, and validator API.",
        docs_url=None,
        redoc_url=None,
        openapi_url="/v1/openapi.json",
    )

    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response

    @app.get("/v1/health")
    def health() -> Dict[str, str]:
        return {
            "status": "ok",
            "service": "logos",
            "version": LOGOS_API_VERSION,
        }

    @app.post(
        "/v1/parse",
        response_model=ParseResponse,
        dependencies=[Depends(_check_rate_limit), Depends(_verify_api_key)],
    )
    def parse_model(payload: SourcePayload) -> ParseResponse:
        safe_name = _sanitize_model_filename(payload.filename)
        try:
            parser = Lark(grammar, parser="lalr", postlex=LogosIndenter())
            tree = parser.parse(payload.source + "\n")
            return ParseResponse(
                ok=True,
                filename=safe_name,
                statements=len(tree.children),
            )
        except LarkError as exc:
            return ParseResponse(
                ok=False,
                filename=safe_name,
                statements=0,
                error=f"Syntax error: {exc}",
            )

    @app.post(
        "/v1/lint",
        response_model=LintResponse,
        dependencies=[Depends(_check_rate_limit), Depends(_verify_api_key)],
    )
    def lint_model(payload: LintPayload) -> LintResponse:
        safe_name = _sanitize_model_filename(payload.filename)
        linter = LogosLint(strict_mode=payload.strict)
        raw_issues = linter.lint_content(payload.source.splitlines(keepends=True), safe_name)
        issues = [LintIssueOut(line=line_no, message=msg) for line_no, msg in raw_issues]
        return LintResponse(
            ok=len(issues) == 0,
            filename=safe_name,
            issues=issues,
        )

    @app.post(
        "/v1/validate",
        response_model=ValidateResponse,
        dependencies=[Depends(_check_rate_limit), Depends(_verify_api_key)],
    )
    def validate_model(payload: ValidatePayload) -> ValidateResponse:
        safe_name = _sanitize_model_filename(payload.filename)
        lint_warnings: List[LintIssueOut] = []
        business_violations: List[str] = []
        errors: List[str] = []
        elements: List[ElementSummary] = []

        linter = LogosLint(strict_mode=payload.strict)
        for line_no, msg in linter.lint_content(payload.source.splitlines(keepends=True), safe_name):
            lint_warnings.append(LintIssueOut(line=line_no, message=msg))

        if len(payload.files) > MAX_BUNDLE_FILES:
            raise HTTPException(status_code=400, detail="Too many files in bundle")
        total_bytes = len(payload.source.encode("utf-8")) + sum(
            len(content.encode("utf-8")) for content in payload.files.values()
        )
        if total_bytes > MAX_BUNDLE_BYTES:
            raise HTTPException(status_code=413, detail="Total bundle size exceeds limit")

        with tempfile.TemporaryDirectory(prefix="logos_val_") as tmpdir:
            tmp_root = Path(tmpdir)
            for rel_path, content in payload.files.items():
                dest = _resolve_safe_bundle_path(tmp_root, rel_path)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(content, encoding="utf-8")

            model_path = tmp_root / safe_name
            model_path.write_text(payload.source, encoding="utf-8")

            pipe_logger = Logger(lang="en", verbosity="quiet", log_file=None)
            context = PipelineContext(
                entry_file=str(model_path.resolve()),
                dry_run=True,
                lint_enabled=False,
                strict_mode=payload.strict,
                mandatory_performer=payload.mandatory_performer,
                save_final=False,
                save_sqlite=False,
                save_kuzu=False,
                save_json=False,
                save_manifest=False,
                save_element_hierarchy=False,
                source_uuid_injection=False,
                source_commit_info=False,
                run_result_info=False,
                source_comment_injection=False,
                source_beautification=False,
            )

            try:
                loader = LogosLoader(context, pipe_logger)
                loader.load_recursive(str(model_path.resolve()))
            except (LarkError, SemanticError, ValueError) as exc:
                errors.append(str(exc))
                return ValidateResponse(
                    valid=False,
                    filename=safe_name,
                    lint_warnings=lint_warnings,
                    errors=errors,
                )
            except Exception:
                logger.exception("Unexpected loader error for %s", safe_name)
                errors.append("Internal model loading error.")
                return ValidateResponse(
                    valid=False,
                    filename=safe_name,
                    lint_warnings=lint_warnings,
                    errors=errors,
                )

            for ident, data in context.symbol_table.items():
                attrs = data.get("attrs", {})
                el_type = str(attrs.get("class") or attrs.get("type") or "Unknown")
                el_name = attrs.get("name")
                elements.append(
                    ElementSummary(
                        id=str(ident),
                        type=el_type,
                        name=str(el_name) if el_name is not None else None,
                    )
                )

            b_linter = BusinessLinter(
                pipe_logger,
                strict_mode=payload.strict,
                mandatory_performer=payload.mandatory_performer,
            )
            business_violations = b_linter.lint_symbol_table(context.symbol_table)

            if not business_violations:
                try:
                    validator = LogosValidator(context, pipe_logger)
                    validator.validate_semantics()
                    graph_builder = LogosGraphBuilder(context, pipe_logger)
                    graph_builder.build_graphs()
                except SemanticError as exc:
                    errors.append(str(exc))
                except Exception:
                    logger.exception("Unexpected validation error for %s", safe_name)
                    errors.append("Internal validation error.")

        is_valid = len(business_violations) == 0 and len(errors) == 0
        return ValidateResponse(
            valid=is_valid,
            filename=safe_name,
            element_count=len(elements),
            elements=elements,
            lint_warnings=lint_warnings,
            business_violations=business_violations,
            errors=errors,
        )

    return app


app = create_app()


def main() -> None:
    import uvicorn

    host = os.environ.get("LOGOS_API_HOST", "127.0.0.1")
    port = int(os.environ.get("LOGOS_API_PORT", "8100"))
    uvicorn.run("logos.api:app", host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
