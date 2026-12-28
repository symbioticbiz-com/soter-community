import re
from typing import Any, Dict, List, Optional, Tuple
from .config import _

class LogosLint:
    def __init__(self, logger: Any = None, strict_mode: bool = False) -> None:
        self.logger = logger
        self.strict_mode = strict_mode
        self.statement_keywords: List[str] = ['element', 'alias', 'include', 'soter']

    def lint_content(self, lines: List[str], filename: str) -> List[Tuple[int, str]]:
        violations: List[Tuple[int, str]] = []
        last_stmt_type: Optional[str] = None
        saw_blank_line_since_last_stmt: bool = True
        groupable_keywords: List[str] = ['alias', 'include']
        stmt_regex = re.compile(r'^([a-zA-Z0-9_]+)\b')
        attr_regex = re.compile(r'^([ \t]+)([a-zA-Z0-9_@]+)\s*:')
        canonical_element_regex = re.compile(
            r'^element(?:\s+u-[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\(\))?$'
        )

        in_element_block = False
        attributes_in_block = []

        for i, line in enumerate(lines):
            line_no = i + 1
            stripped = line.strip()

            if not stripped:
                saw_blank_line_since_last_stmt = True
                if in_element_block:
                    in_element_block = False
                    attributes_in_block = []
                continue

            if stripped.startswith('#') or stripped.startswith("'''"):
                continue

            is_indented = line.startswith(' ') or line.startswith('\t')

            if not is_indented:
                match = stmt_regex.match(stripped)
                if match:
                    keyword = match.group(1).lower()

                    if self.strict_mode:
                        is_allowed_grouping = (keyword == last_stmt_type) and (keyword in groupable_keywords)
                        if not saw_blank_line_since_last_stmt and keyword != 'soter' and not is_allowed_grouping:
                            violations.append((line_no, _("lint_missing_blank_line", line=line_no, file=filename)))

                    if keyword == 'element':
                        if '#' in stripped:
                            violations.append((line_no, _("lint_element_inline_comment", line=line_no, file=filename)))
                        if self.strict_mode and not canonical_element_regex.fullmatch(stripped):
                            violations.append((line_no, _("lint_element_canonical", line=line_no, file=filename)))
                        in_element_block = True
                        attributes_in_block = []
                    else:
                        in_element_block = False

                    last_stmt_type = keyword
                    saw_blank_line_since_last_stmt = False
            else:
                if in_element_block and self.strict_mode:
                    attr_match = attr_regex.match(line)
                    if attr_match:
                        attr_name = attr_match.group(2).lower()
                        if not attributes_in_block:
                            if attr_name != 'type' and attr_name != 'alias' and attr_name != 'class':
                                # In Logos, 'type' or 'class' should be first.
                                violations.append((line_no, _("lint_strict_type_first", line=line_no, file=filename)))
                        attributes_in_block.append(attr_name)

        return violations

def lint_file(filepath: str, logger: Any = None, strict_mode: bool = False) -> List[Tuple[int, str]]:
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        linter = LogosLint(logger, strict_mode=strict_mode)
        return linter.lint_content(lines, filepath)
    except Exception as e:
        if logger:
            logger.detail(f"Lint Error: {e}")
        return []

class BusinessLinter:
    def __init__(self, logger: Any = None, strict_mode: bool = False, mandatory_performer: bool = True) -> None:
        self.logger = logger
        self.strict_mode = strict_mode
        self.mandatory_performer = mandatory_performer

    def lint_symbol_table(self, symbol_table: Dict[str, Any]) -> List[str]:
        violations: List[str] = []
        lookup: Dict[str, str] = {}
        for ident, data in symbol_table.items():
            t = data["attrs"].get("class") or data["attrs"].get("type", "Unknown")
            lookup[ident] = t
            biz_name = data["attrs"].get("name")
            if biz_name:
                lookup[biz_name] = t

        def get_target_type(val: Optional[Any]) -> Optional[str]:
            if not val:
                return None
            pure = str(val).split('[')[0].strip()
            return lookup.get(pure)

        def get_first_attr_value(attrs: Dict[str, Any], key: str) -> str:
            value = attrs.get(key, "")
            if isinstance(value, list):
                return str(value[0]) if value else ""
            return str(value)

        def has_inform_reference(attrs: Dict[str, Any]) -> bool:
            for value in attrs.values():
                values = value if isinstance(value, list) else [value]
                for item in values:
                    if "inform(" in str(item).lower():
                        return True
            return False

        def validate_targets(name: str, attr: str, expected_type: str, vals: Any):
            if not isinstance(vals, list):
                vals = [vals]
            for v in vals:
                v_str = str(v).strip()
                if v_str.lower() not in ["none", "brak", "", "[]"]:
                    t = get_target_type(v_str)
                    if t and t != expected_type:
                        violations.append(f"[{name}] Atrybut '{attr}' musi wskazywać na {expected_type} (wskazuje na {t}: {v_str})")

        for name, data in symbol_table.items():
            el_type = data["attrs"].get("type")
            semantic_class = data["attrs"].get("class") or el_type
            if el_type == "Relationship" or semantic_class == "Relationship" or ("source" in data["attrs"] and "target" in data["attrs"]):
                semantic_class = "Relationship"
            if name.startswith("__"):
                continue

            # Decision Logic check
            if el_type == "Decision":
                p_id = data.get("parent_id")
                if not p_id:
                    violations.append(_("lint_decision_nested", name=name))
                else:
                    p_type = lookup.get(p_id)
                    if p_type not in ["Action", "Activity"]:
                        violations.append(_("lint_decision_parent_invalid", name=name, p_type=p_type))

            # Strict Naming for elements
            for key, val in data["attrs"].items():
                if key == "name" and not re.match(r'^[A-Z][a-zA-Z0-9]*$', str(val)):
                    violations.append(_("lint_invalid_name_format", name=name, val=val))

            # --- SEMANTIC RULES: ACTION / ACTIVITY ---
            if semantic_class in ["Action", "Activity"]:
                if not data.get("is_gateway"):
                    attrs = data["attrs"]
                    # 1. Mandatory Performer
                    if "performer" not in attrs:
                        if self.strict_mode or self.mandatory_performer:
                            violations.append(f"[{name}] Akcja musi posiadać atrybut 'performer:' (wykonawcę).")
                    else:
                        validate_targets(name, "performer", "Subject", attrs["performer"])

                    # 2. Control Flow: next, previous
                    for attr in ["next", "previous"]:
                        if attr in attrs:
                            validate_targets(name, attr, "Action", attrs[attr])

                    # 3. Message Flow: from, to (Restricted to Subject in Actions)
                    for attr in ["from", "to"]:
                        if attr in attrs:
                            # In Actions, from/to are purely for cross-subject interaction (Message Flow)
                            validate_targets(name, attr, "Subject", attrs[attr])

                    # 4. Data Flow: in, out (Restricted to Object)
                    for attr in ["in", "out", "consume", "produce"]:
                        if attr in attrs:
                            validate_targets(name, attr, "Object", attrs[attr])

                    # 5. Equipment
                    if "equipment" in attrs:
                        validate_targets(name, "equipment", "Object", attrs["equipment"])
                    if "operator" in attrs:
                        validate_targets(name, "operator", "Subject", attrs["operator"])
                    if "use" in attrs:
                        validate_targets(name, "use", "Subject", attrs["use"])

                    # 6. Decision Enum
                    if "decision" in attrs:
                        d_val = str(attrs["decision"]).lower()
                        if d_val not in ["alternative", "option", "all"]:
                            violations.append(f"[{name}] Niepoprawna wartość 'decision: {d_val}'. Dozwolone: alternative, option, all.")

                    # 7. SOTER Process/Action Anti-Patterns
                    in_val = str(attrs.get("in", "")).strip().lower()
                    out_val = str(attrs.get("out", "")).strip().lower()
                    mut_val = str(attrs.get("mutation", "")).strip().lower()

                    if in_val == "same" and out_val == "same":
                        violations.append(_("lint_circular_loop", name=name))
                    elif in_val == "vague" and out_val == "vague":
                        violations.append(_("lint_empty_ghost", name=name))
                    elif mut_val == "true" and out_val == "same":
                        violations.append(_("lint_silent_edit", name=name))
                    elif mut_val == "false" and out_val == "same":
                        if not has_inform_reference(attrs):
                            violations.append(_("lint_pure_waste", name=name))

            # --- SEMANTIC RULES: RELATIONSHIP ---
            if semantic_class == "Relationship":
                attrs = data["attrs"]
                # from/to in Relationship must point to Subjects (N-ary allowed)
                for attr in ["from", "to"]:
                    if attr in attrs:
                        validate_targets(name, attr, "Subject", attrs[attr])

            # --- SEMANTIC RULES: SUBJECT / OBJECT ---
            if semantic_class == "Subject":
                if "members" in data["attrs"]:
                    validate_targets(name, "members", "Subject", data["attrs"]["members"])

            if semantic_class == "Object":
                category = data["attrs"].get("category")
                if not category:
                    if self.strict_mode:
                        violations.append(_("lint_missing_category", name=name))
                elif str(category).lower() not in ["energy", "matter", "memory"]:
                    if self.strict_mode:
                        violations.append(_("lint_invalid_category", name=name, cat=category))

                if "child" in data["attrs"]:
                    validate_targets(name, "child", "Object", data["attrs"]["child"])
                if "parent" in data["attrs"]:
                    validate_targets(name, "parent", "Object", data["attrs"]["parent"])

        return violations
