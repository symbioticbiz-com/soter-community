"""Command-line entry point for SOTER CLI Shell (`soter-cli`)."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

from soter_cli import __version__
from soter_cli.client import SoterApiError, SoterClient
from soter_cli.report import render_audit_html

_INCLUDE_RE = re.compile(r'^\s*include\s+"([^"]+)"', re.MULTILINE)


def _make_client(args: argparse.Namespace) -> SoterClient:
    prefix = "" if args.direct else "/api/logos"
    return SoterClient(
        base_url=args.base_url,
        api_key=args.api_key or None,
        logos_prefix=prefix,
    )


def _read_model_file(path_str: str) -> tuple[str, str]:
    path = Path(path_str)
    if not path.is_file():
        raise FileNotFoundError(f"Model file not found: {path}")
    return path.read_text(encoding="utf-8"), path.name


def _collect_included_files(entry_path: Path) -> Dict[str, str]:
    """Recursively collect local `include \"...\"` files relative to entry_path's directory."""
    root_dir = entry_path.resolve().parent
    collected: Dict[str, str] = {}
    queue = [entry_path.resolve()]
    visited = {entry_path.resolve()}

    while queue:
        current = queue.pop(0)
        text = current.read_text(encoding="utf-8")
        for match in _INCLUDE_RE.finditer(text):
            inc_rel = match.group(1).strip()
            candidate = (current.parent / inc_rel).resolve()
            if not candidate.is_file():
                continue
            try:
                rel_key = candidate.relative_to(root_dir).as_posix()
            except ValueError:
                continue
            if candidate not in visited:
                visited.add(candidate)
                collected[rel_key] = candidate.read_text(encoding="utf-8")
                queue.append(candidate)
    return collected


def cmd_health(args: argparse.Namespace) -> int:
    data = _make_client(args).health()
    print(json.dumps(data, indent=2))
    return 0 if data.get("status") == "ok" else 1


def cmd_parse(args: argparse.Namespace) -> int:
    source, filename = _read_model_file(args.file)
    data = _make_client(args).parse(source, filename)
    print(json.dumps(data, indent=2))
    return 0 if data.get("ok") else 1


def cmd_lint(args: argparse.Namespace) -> int:
    source, filename = _read_model_file(args.file)
    data = _make_client(args).lint(source, filename, strict=args.strict)
    print(json.dumps(data, indent=2))
    return 0 if data.get("ok") else 1


def cmd_validate(args: argparse.Namespace) -> int:
    source, filename = _read_model_file(args.file)
    included = _collect_included_files(Path(args.file))
    data = _make_client(args).validate(
        source,
        filename,
        strict=args.strict,
        mandatory_performer=not args.no_mandatory_performer,
        files=included,
    )
    print(json.dumps(data, indent=2))
    return 0 if data.get("valid") else 1


def cmd_audit(args: argparse.Namespace) -> int:
    source, filename = _read_model_file(args.file)
    included = _collect_included_files(Path(args.file))
    client = _make_client(args)
    result = client.validate(
        source,
        filename,
        strict=args.strict,
        mandatory_performer=not args.no_mandatory_performer,
        files=included,
    )
    result["generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    if args.out_html:
        out_html = Path(args.out_html)
        out_html.parent.mkdir(parents=True, exist_ok=True)
        out_html.write_text(render_audit_html(result), encoding="utf-8")
        print(f"HTML report written to: {out_html}")

    if args.out_json:
        out_json = Path(args.out_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"JSON report written to: {out_json}")

    if not args.out_html and not args.out_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0 if result.get("valid") else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="soter-cli",
        description="Thin CLI Shell client for SOTER umbrella APIs.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("SOTER_API_URL", "http://127.0.0.1:8080"),
        help="SOTER umbrella gateway URL (default: http://127.0.0.1:8080 or $SOTER_API_URL)",
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("SOTER_API_KEY", ""),
        help="Optional X-API-Key header value (or $SOTER_API_KEY)",
    )
    parser.add_argument(
        "--direct",
        action="store_true",
        help="Call Logos WebAPI directly at /v1/... instead of umbrella /api/logos/v1/...",
    )

    sub = parser.add_subparsers(dest="command")

    p_health = sub.add_parser("health", help="Check Logos API health through the umbrella gateway")
    p_health.set_defaults(func=cmd_health)

    p_parse = sub.add_parser("parse", help="Parse a Logos .model file via API")
    p_parse.add_argument("file", help="Path to .model file")
    p_parse.set_defaults(func=cmd_parse)

    p_lint = sub.add_parser("lint", help="Lint a Logos .model file via API")
    p_lint.add_argument("file", help="Path to .model file")
    p_lint.add_argument("--strict", action="store_true", help="Enable strict Logos lint rules")
    p_lint.set_defaults(func=cmd_lint)

    p_val = sub.add_parser("validate", help="Validate a Logos .model file via API")
    p_val.add_argument("file", help="Path to .model file")
    p_val.add_argument("--strict", action="store_true", help="Enable strict validation")
    p_val.add_argument("--no-mandatory-performer", action="store_true", help="Allow actions without performer")
    p_val.set_defaults(func=cmd_validate)

    p_audit = sub.add_parser("audit", help="Audit a .model file and generate offline HTML/JSON reports")
    p_audit.add_argument("file", help="Path to .model file")
    p_audit.add_argument("--out-html", "-o", help="Write self-contained offline HTML report to path")
    p_audit.add_argument("--out-json", help="Write structured JSON audit report to path")
    p_audit.add_argument("--strict", action="store_true", help="Enable strict audit rules")
    p_audit.add_argument("--no-mandatory-performer", action="store_true", help="Allow actions without performer")
    p_audit.set_defaults(func=cmd_audit)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    try:
        return int(args.func(args))
    except (FileNotFoundError, SoterApiError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
