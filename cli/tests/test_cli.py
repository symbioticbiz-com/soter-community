"""Unit tests for the thin SOTER CLI Shell client."""
from __future__ import annotations

import json
from unittest.mock import patch

from soter_cli.cli import main
from soter_cli.report import render_audit_html


def test_bare_invocation_shows_help_and_exits_zero(capsys):
    code = main([])
    assert code == 0
    out = capsys.readouterr().out
    assert "soter-cli" in out
    assert "audit" in out


def test_audit_generates_escaped_offline_html_and_json(tmp_path):
    model = tmp_path / "demo.model"
    model.write_text('soter v1\n\nelement A\n    class: "Action"\n', encoding="utf-8")
    out_html = tmp_path / "report.html"
    out_json = tmp_path / "report.json"

    fake_response = {
        "valid": False,
        "filename": "demo.model",
        "element_count": 1,
        "elements": [{"id": "A", "type": "Action", "name": "<script>alert(1)</script>"}],
        "lint_warnings": [{"line": 3, "message": "Sample warning"}],
        "business_violations": ["[A] Missing performer"],
        "errors": [],
    }

    with patch("soter_cli.client.SoterClient.validate", return_value=fake_response):
        code = main(["audit", str(model), "-o", str(out_html), "--out-json", str(out_json)])

    assert code == 1
    assert out_html.is_file()
    assert out_json.is_file()

    html_text = out_html.read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in html_text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_text
    assert "[A] Missing performer" in html_text

    parsed = json.loads(out_json.read_text(encoding="utf-8"))
    assert parsed["valid"] is False
    assert parsed["element_count"] == 1


def test_render_audit_html_pass_state():
    html_text = render_audit_html(
        {
            "valid": True,
            "filename": "clean.model",
            "element_count": 2,
            "elements": [],
            "lint_warnings": [],
            "business_violations": [],
            "errors": [],
        }
    )
    assert "PASS — Model Compliant" in html_text
    assert "Content-Security-Policy" in html_text


def test_collect_included_files_recursively(tmp_path):
    from soter_cli.cli import _collect_included_files

    (tmp_path / "org.model").write_text('soter v1\ninclude "sub/roles.model"\n', encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "roles.model").write_text("soter v1\n", encoding="utf-8")
    entry = tmp_path / "main.model"
    entry.write_text('soter v1\ninclude "org.model"\n', encoding="utf-8")

    bundle = _collect_included_files(entry)
    assert "org.model" in bundle
    assert "sub/roles.model" in bundle

