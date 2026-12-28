import re
import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

class FactDiagnostic:
    def __init__(self, filepath: str, line_num: int, code: str, severity: str, message: str):
        self.filepath = filepath
        self.line_num = line_num
        self.code = code
        self.severity = severity
        self.message = message

    def __str__(self):
        return f"{self.filepath}:{self.line_num} [{self.code}] {self.severity}: {self.message}"

def parse_logos_file(filepath: Path) -> Tuple[List[Dict[str, Any]], List[FactDiagnostic]]:
    """
    Parses a Logos fact or scenario file line-by-line.
    Returns: (parsed_blocks, list_of_diagnostics)
    """
    diagnostics: List[FactDiagnostic] = []
    blocks: List[Dict[str, Any]] = []

    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    except Exception as e:
        diagnostics.append(FactDiagnostic(str(filepath), 0, "IO-001", "ERROR", f"Failed to read file: {e}"))
        return [], diagnostics

    has_header = False
    current_block: Dict[str, Any] | None = None
    in_list_key: str | None = None

    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if not has_header:
            if stripped.lower() == "soter v1":
                has_header = True
                continue
            else:
                diagnostics.append(FactDiagnostic(str(filepath), idx, "SYN-001", "ERROR", "File must start with 'soter v1' header."))
                return [], diagnostics

        # Check for block definition: fact <id>, element <id>, element Scenario <id>
        block_match = re.match(r'^(fact|element)\s+([A-Za-z0-9.\-_()]+(?:\s+[A-Za-z0-9.\-_()]+)*)$', stripped)
        if block_match:
            kind, head_part = block_match.groups()
            parts = head_part.split()
            if len(parts) >= 2 and parts[0] == "Scenario":
                current_block = {
                    "kind": "scenario",
                    "name": parts[1],
                    "attributes": {},
                    "line_num": idx
                }
            else:
                current_block = {
                    "kind": kind,
                    "id": parts[0],
                    "attributes": {},
                    "line_num": idx
                }
            blocks.append(current_block)
            in_list_key = None
            continue

        # If we are inside a block, parse attributes
        if current_block is not None:
            if not (line.startswith(" ") or line.startswith("\t")):
                diagnostics.append(FactDiagnostic(str(filepath), idx, "SYN-002", "ERROR", "Expected indentation inside block."))
                current_block = None
                continue

            if stripped.startswith("-") and in_list_key:
                val = stripped[1:].strip()
                if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                    val = val[1:-1]

                smart_quotes = ['\u201c', '\u201d', '\u2018', '\u2019']
                if any(q in val for q in smart_quotes):
                    diagnostics.append(FactDiagnostic(str(filepath), idx, "SYN-004", "ERROR", "Attribute contains Unicode smart quotes."))

                current_block["attributes"][in_list_key].append(val)
                continue

            if ":" in stripped:
                key, val = stripped.split(":", 1)
                key = key.strip()
                val = val.strip()
                in_list_key = None

                if not key:
                    diagnostics.append(FactDiagnostic(str(filepath), idx, "SYN-003", "ERROR", "Empty attribute key."))
                    continue

                if not val:
                    current_block["attributes"][key] = []
                    in_list_key = key
                else:
                    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                        val = val[1:-1]

                    if val.isdigit():
                        val = int(val)
                    elif val.lower() == "true":
                        val = True
                    elif val.lower() == "false":
                        val = False

                    smart_quotes = ['\u201c', '\u201d', '\u2018', '\u2019']
                    if isinstance(val, str) and any(q in val for q in smart_quotes):
                        diagnostics.append(FactDiagnostic(str(filepath), idx, "SYN-004", "ERROR", "Attribute contains Unicode smart quotes."))

                    current_block["attributes"][key] = val
            else:
                diagnostics.append(FactDiagnostic(str(filepath), idx, "SYN-005", "ERROR", f"Invalid line format: '{stripped}'"))

    if not has_header:
        diagnostics.append(FactDiagnostic(str(filepath), 1, "SYN-001", "ERROR", "File is empty or missing 'soter v1' header."))

    return blocks, diagnostics

def validate_fact_block(filepath: str, block: Dict[str, Any]) -> List[FactDiagnostic]:
    """
    Validates a single parsed fact block.
    """
    diagnostics = []
    attrs = block.get("attributes", {})
    line_num = block.get("line_num", 1)
    fact_id = block.get("id", "unknown")

    occurred_at = attrs.get("occurred_at")
    if not occurred_at:
        diagnostics.append(FactDiagnostic(filepath, line_num, "FAC-001", "ERROR", f"Fact '{fact_id}' is missing required field 'occurred_at'."))
    else:
        try:
            # We support both YYYY-MM-DD and full ISO timestamps.
            # Convert to string and try to parse.
            val_str = str(occurred_at)
            if "T" in val_str:
                datetime.datetime.fromisoformat(val_str)
            else:
                datetime.date.fromisoformat(val_str)
        except ValueError:
            diagnostics.append(FactDiagnostic(filepath, line_num, "FAC-002", "WARNING", f"Fact '{fact_id}' occurred_at '{occurred_at}' is not a valid ISO-8601 timestamp."))

    trigger = attrs.get("trigger")
    action = attrs.get("action")
    kind = attrs.get("type")

    if not (trigger or action or kind):
        diagnostics.append(FactDiagnostic(filepath, line_num, "FAC-003", "ERROR", f"Fact '{fact_id}' must specify at least one of: 'trigger', 'action', or 'type'."))

    return diagnostics

def validate_scenario_block(filepath: str, block: Dict[str, Any]) -> List[FactDiagnostic]:
    """
    Validates a Scenario block.
    """
    diagnostics = []
    attrs = block.get("attributes", {})
    line_num = block.get("line_num", 1)
    scenario_name = block.get("name", "unknown")

    files = attrs.get("files")
    if files is None:
        diagnostics.append(FactDiagnostic(filepath, line_num, "SCE-001", "ERROR", f"Scenario '{scenario_name}' is missing required 'files:' list."))
    elif not isinstance(files, list):
        diagnostics.append(FactDiagnostic(filepath, line_num, "SCE-002", "ERROR", f"Scenario '{scenario_name}' 'files' attribute must be a list."))
    else:
        scenario_dir = Path(filepath).parent
        for f_path in files:
            resolved_path = scenario_dir / f_path
            if not resolved_path.exists():
                diagnostics.append(FactDiagnostic(filepath, line_num, "SCE-003", "ERROR", f"Scenario '{scenario_name}' refers to missing file: {f_path}"))
            else:
                _, fact_diags = validate_fact_file(str(resolved_path))
                diagnostics.extend(fact_diags)

    return diagnostics

def validate_fact_file(filepath: str) -> Tuple[bool, List[FactDiagnostic]]:
    """
    Validates a fact or scenario file.
    Returns (is_valid, diagnostics)
    """
    path = Path(filepath)
    if not path.exists():
        return False, [FactDiagnostic(filepath, 0, "IO-001", "ERROR", f"File does not exist: {filepath}")]

    blocks, diagnostics = parse_logos_file(path)
    if any(d.severity == "ERROR" for d in diagnostics):
        return False, diagnostics

    for block in blocks:
        kind = block.get("kind")
        if kind == "scenario":
            diagnostics.extend(validate_scenario_block(filepath, block))
        else:
            diagnostics.extend(validate_fact_block(filepath, block))

    is_valid = not any(d.severity == "ERROR" for d in diagnostics)
    return is_valid, diagnostics
