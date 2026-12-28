"""Self-contained, offline, XSS-safe HTML and JSON audit report renderer."""
from __future__ import annotations

import html
from datetime import datetime, timezone
from typing import Any, Dict, List


def render_audit_html(audit_data: Dict[str, Any]) -> str:
    """Render a standalone offline HTML audit report with strict escaping and zero external assets."""
    filename = html.escape(str(audit_data.get("filename", "unknown.model")))
    valid = bool(audit_data.get("valid", False))
    generated_at = html.escape(
        str(audit_data.get("generated_at") or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"))
    )
    element_count = int(audit_data.get("element_count", 0))
    elements: List[Dict[str, Any]] = list(audit_data.get("elements", []))
    lint_warnings: List[Dict[str, Any]] = list(audit_data.get("lint_warnings", []))
    business_violations: List[str] = list(audit_data.get("business_violations", []))
    errors: List[str] = list(audit_data.get("errors", []))

    status_label = "PASS — Model Compliant" if valid else "FAIL — Defects Detected"
    status_class = "badge-pass" if valid else "badge-fail"
    total_findings = len(business_violations) + len(errors) + len(lint_warnings)

    def _render_list(items: List[str], empty_text: str, item_class: str) -> str:
        if not items:
            return f'<p class="muted">{html.escape(empty_text)}</p>'
        rows = "".join(f'<li class="{item_class}">{html.escape(str(item))}</li>' for item in items)
        return f"<ul>{rows}</ul>"

    lint_strings = [f"Line {int(w.get('line', 0))}: {w.get('message', '')}" for w in lint_warnings]

    if elements:
        el_rows = "".join(
            "<tr>"
            f"<td><code>{html.escape(str(el.get('id', '')))}</code></td>"
            f"<td>{html.escape(str(el.get('type', '')))}</td>"
            f"<td>{html.escape(str(el.get('name') or '-'))}</td>"
            "</tr>"
            for el in elements
        )
        elements_html = (
            "<table><thead><tr><th>Element ID</th><th>Type</th><th>Name</th></tr></thead>"
            f"<tbody>{el_rows}</tbody></table>"
        )
    else:
        elements_html = '<p class="muted">No elements loaded.</p>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';">
  <title>SOTER Process Audit Report — {filename}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 2rem auto; max-width: 960px; color: #1f2937; background: #f9fafb; padding: 0 1rem; }}
    .card {{ background: #ffffff; border: 1px solid #e5e7eb; border-radius: 10px; padding: 1.25rem 1.5rem; margin-bottom: 1.25rem; }}
    h1 {{ margin: 0 0 0.5rem 0; font-size: 1.5rem; }}
    h2 {{ margin: 0 0 0.75rem 0; font-size: 1.1rem; border-bottom: 1px solid #e5e7eb; padding-bottom: 0.4rem; }}
    .meta {{ color: #6b7280; font-size: 0.9rem; margin-bottom: 1rem; }}
    .badge-pass {{ display: inline-block; padding: 0.3rem 0.75rem; border-radius: 999px; font-weight: 600; background: #dcfce7; color: #166534; }}
    .badge-fail {{ display: inline-block; padding: 0.3rem 0.75rem; border-radius: 999px; font-weight: 600; background: #fee2e2; color: #991b1b; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 0.75rem; margin-top: 1rem; }}
    .kpi {{ background: #f3f4f6; border-radius: 8px; padding: 0.75rem 1rem; }}
    .kpi-label {{ font-size: 0.8rem; color: #6b7280; text-transform: uppercase; }}
    .kpi-val {{ font-size: 1.4rem; font-weight: 700; margin-top: 0.2rem; }}
    ul {{ margin: 0; padding-left: 1.25rem; }}
    li {{ margin-bottom: 0.4rem; }}
    .finding-error {{ color: #991b1b; }}
    .finding-warn {{ color: #92400e; }}
    .muted {{ color: #6b7280; font-style: italic; margin: 0; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; }}
    th, td {{ text-align: left; border-bottom: 1px solid #e5e7eb; padding: 0.5rem; }}
    th {{ background: #f3f4f6; font-weight: 600; }}
    code {{ background: #f3f4f6; padding: 0.1rem 0.3rem; border-radius: 4px; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>SOTER Ontological Process Audit Report</h1>
    <div class="meta">Model: <code>{filename}</code> &middot; Generated: {generated_at} &middot; Mode: On-Premise Offline</div>
    <span class="{status_class}">{status_label}</span>
    <div class="grid">
      <div class="kpi"><div class="kpi-label">Elements</div><div class="kpi-val">{element_count}</div></div>
      <div class="kpi"><div class="kpi-label">Business Violations</div><div class="kpi-val">{len(business_violations)}</div></div>
      <div class="kpi"><div class="kpi-label">Semantic / Syntax Errors</div><div class="kpi-val">{len(errors)}</div></div>
      <div class="kpi"><div class="kpi-label">Total Findings</div><div class="kpi-val">{total_findings}</div></div>
    </div>
  </div>

  <div class="card">
    <h2>1. Business &amp; Ontological Violations</h2>
    {_render_list(business_violations, "No business rule violations detected.", "finding-error")}
  </div>

  <div class="card">
    <h2>2. Syntax &amp; Semantic Errors</h2>
    {_render_list(errors, "No syntax or semantic errors detected.", "finding-error")}
  </div>

  <div class="card">
    <h2>3. Style &amp; Lint Warnings</h2>
    {_render_list(lint_strings, "No lint warnings.", "finding-warn")}
  </div>

  <div class="card">
    <h2>4. Audited Model Elements ({element_count})</h2>
    {elements_html}
  </div>
</body>
</html>
"""
