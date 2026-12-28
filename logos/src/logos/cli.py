"""Standalone Logos DSL compiler CLI."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from lark import Lark

from logos.canonical import canonicalize_or_raw
from logos.linter import lint_file
from logos.parser import LogosIndenter, grammar
from logos.validation.model import validate_model_in_memory


def cmd_parse(args: argparse.Namespace) -> int:
    path = Path(args.file)
    parser = Lark(grammar, parser="lalr", postlex=LogosIndenter())
    tree = parser.parse(path.read_text(encoding="utf-8") + "\n")
    print(json.dumps({"file": str(path), "ok": True, "statements": len(tree.children)}, indent=2))
    return 0


def cmd_lint(args: argparse.Namespace) -> int:
    path = Path(args.file)
    issues = lint_file(str(path))
    if not issues:
        print(f"OK: {path} (0 issues)")
        return 0
    for issue in issues:
        print(issue)
    return 1


def cmd_validate(args: argparse.Namespace) -> int:
    path = Path(args.file)
    ok = validate_model_in_memory(str(path))
    print(json.dumps({"file": str(path), "valid": bool(ok)}, indent=2))
    return 0 if ok else 1


def cmd_canonicalize(args: argparse.Namespace) -> int:
    path = Path(args.file)
    print(canonicalize_or_raw(path.read_text(encoding="utf-8")))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="logos", description="Logos ontological DSL compiler and CLI")
    sub = p.add_subparsers(dest="command")

    for name, fn, help_text in [
        ("parse", cmd_parse, "Parse a Logos .model/.view/.fact/.interaction file"),
        ("lint", cmd_lint, "Run BusinessLinter on a Logos file"),
        ("validate", cmd_validate, "Validate a Logos model file in memory"),
        ("canonicalize", cmd_canonicalize, "Emit canonical Logos representation"),
    ]:
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="Path to Logos source file")
        sp.set_defaults(func=fn)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
