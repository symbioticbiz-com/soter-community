import pytest
from unittest.mock import MagicMock, patch
from logos.linter import LogosLint, lint_file, BusinessLinter

# --- LogosLint Tests ---

def test_logos_lint_missing_blank_line():
    linter = LogosLint(strict_mode=True)
    content = [
        "soter v1",
        "",
        "element MyFact",
        "element MyFact2", # Missing blank line here!
    ]
    violations = linter.lint_content(content, "test.logos")
    assert any(line == 4 for line, _ in violations)
    assert any("pustej linii" in msg.lower() or "blank line" in msg.lower() for _, msg in violations)

def test_logos_lint_groupable_keywords():
    linter = LogosLint()
    content = [
        "soter v1",
        "",
        "include \"file1.logos\"",
        "include \"file2.logos\"", # Allowed grouping
        "",
        "alias UUID as ID",
        "alias NAME as N",        # Allowed grouping
        "",
        "element E1"
    ]
    violations = linter.lint_content(content, "test.logos")
    assert len(violations) == 0

def test_lint_file_success(tmp_path):
    f = tmp_path / "valid.logos"
    f.write_text("soter v1\n\nelement E1\n")
    violations = lint_file(str(f))
    assert len(violations) == 0

def test_lint_file_error():
    # Test error handling in lint_file
    with patch("builtins.open", side_effect=Exception("Read error")):
        logger = MagicMock()
        violations = lint_file("non-existent", logger)
        assert violations == []
        logger.detail.assert_called()

def test_logos_lint_skips_multiline_comments():
    linter = LogosLint()
    content = [
        "soter v1",
        "",
        "''' single line multiline-style comment '''",
        "",
        "element MyFact"
    ]
    violations = linter.lint_content(content, "test.logos")
    assert len(violations) == 0

def test_logos_lint_rejects_inline_comment_on_element_line():
    linter = LogosLint()
    content = [
        "soter v1",
        "",
        "element u-12345678-1234-1234-1234-1234567890ab() # comment",
    ]
    violations = linter.lint_content(content, "test.logos")
    assert any("inline comment" in msg.lower() or "komentarza na końcu" in msg.lower() for _, msg in violations)

def test_logos_lint_strict_canonical_element_form():
    linter = LogosLint(strict_mode=True)
    content = [
        "soter v1",
        "",
        "element LegacyName",
        "  type: Object",
    ]
    violations = linter.lint_content(content, "test.logos")
    assert any("canonical form" in msg.lower() or "kanonicznej formy" in msg.lower() for _, msg in violations)

# --- BusinessLinter Tests ---

@pytest.fixture
def business_linter():
    return BusinessLinter()

def test_business_linter_decision_nesting(business_linter):
    # Decision NOT nested
    symbol_table = {
        "D1": {
            "attrs": {"type": "Decision", "description": "test"},
            "is_gateway": False,
            "parent_id": None
        }
    }
    violations = business_linter.lint_symbol_table(symbol_table)
    print(f"Violations: {violations}")
    assert any("musi być zagnieżdżony wewnątrz Action" in v or "Decision" in v for v in violations)

    # Decision nested in wrong parent
    symbol_table["D1"]["parent_id"] = "O1"
    symbol_table["O1"] = {"attrs": {"type": "Object"}, "is_gateway": False}
    violations = business_linter.lint_symbol_table(symbol_table)
    assert any("może być zagnieżdżony tylko w Action/Activity" in v or "Decision" in v for v in violations)

def test_naming_rules(business_linter):
    symbol_table = {
        "E1": {
            "attrs": {
                "type": "Object",
                "name": "invalid_name", # Should be CamelCase
                "name@en": "Translated", # name@lang not allowed
                "description": "test"
            },
            "is_gateway": False
        }
    }
    violations = business_linter.lint_symbol_table(symbol_table)
    assert len(violations) > 0

def test_action_missing_fields(business_linter):
    symbol_table = {
        "A1": {
            "attrs": {"type": "Action", "description": "test"},
            "is_gateway": False
        }
    }
    violations = business_linter.lint_symbol_table(symbol_table)
    assert len(violations) > 0

def test_action_type_checks(business_linter):
    symbol_table = {
        "A1": {
            "attrs": {
                "type": "Action",
                "description": "test",
                "from": "Subj1",
                "to": "Obj1", # 'to' must be Subject
                "in": "Subj1", # 'in' must be Object
                "out": "Obj1",
                "mutation": "false",
                "intent": "test"
            },
            "is_gateway": False
        },
        "Subj1": {"attrs": {"type": "Subject"}, "is_gateway": False},
        "Obj1": {"attrs": {"type": "Object"}, "is_gateway": False}
    }
    violations = business_linter.lint_symbol_table(symbol_table)
    assert len(violations) >= 2

def test_action_operator_equipment_use_checks(business_linter):
    symbol_table = {
        "A1": {
            "attrs": {
                "type": "Action", "description": "test",
                "from": "S1", "to": "S1", "in": "O1", "out": "same",
                "mutation": "false", "intent": "test",
                "operator": "O1",  # Should be Subject
                "equipment": "S1", # Should be Object
                "use": "O1"        # Should be Subject
            },
            "is_gateway": False
        },
        "S1": {"attrs": {"type": "Subject", "description": "t", "role": "r", "autonomy": "a"}, "is_gateway": False},
        "O1": {"attrs": {"type": "Object", "description": "t", "category": "energy"}, "is_gateway": False}
    }
    violations = business_linter.lint_symbol_table(symbol_table)
    assert any("operator" in v.lower() for v in violations)
    assert any("equipment" in v.lower() for v in violations)
    assert any("use" in v.lower() for v in violations)

def test_object_category():
    business_linter = BusinessLinter(strict_mode=True)
    symbol_table = {
        "O1": {
            "attrs": {"type": "Object", "description": "test", "category": "invalid"},
            "is_gateway": False
        }
    }
    violations = business_linter.lint_symbol_table(symbol_table)
    assert len(violations) > 0

def test_pure_waste_check(business_linter):
    symbol_table = {
        "A1": {
            "attrs": {
                "type": "Action",
                "description": "test",
                "performer": "S1",
                "from": "S1", "to": "S1", "in": "O1", "out": "same",
                "mutation": "false", "intent": "test"
            },
            "is_gateway": False
        },
        "S1": {
            "attrs": {"type": "Subject", "description": "test", "role": "admin", "autonomy": "high"},
            "is_gateway": False
        },
        "O1": {
            "attrs": {"type": "Object", "description": "test", "category": "memory"},
            "is_gateway": False
        }
    }
    violations = business_linter.lint_symbol_table(symbol_table)
    # Only waste should remain
    assert len(violations) == 1
    assert any("pure_waste" in v or "waste" in v.lower() for v in violations)

    # Now add inform() and it should be fine
    symbol_table["A1"]["attrs"]["some_attr"] = "inform(user)"
    violations = business_linter.lint_symbol_table(symbol_table)
    assert len(violations) == 0

def test_business_linter_gateway_skip(business_linter):
    symbol_table = {
        "G1": {"attrs": {"type": "Action"}, "is_gateway": True}
    }
    violations = business_linter.lint_symbol_table(symbol_table)
    assert len(violations) == 0

def test_business_linter_action_logic_errors(business_linter):
    base_action = {
        "is_gateway": False,
        "attrs": {
            "type": "Action", "description": "test",
            "from": "S1", "to": "S1", "in": "O1", "out": "same",
            "mutation": "false", "intent": "test"
        }
    }
    s1 = {"attrs": {"type": "Subject", "description": "t", "role": "r", "autonomy": "a"}, "is_gateway": False}
    o1 = {"attrs": {"type": "Object", "description": "t", "category": "energy"}, "is_gateway": False}

    # Circular Loop: in=same, out=same
    symbol_table = {
        "A1": {**base_action, "attrs": {**base_action["attrs"], "in": "same", "out": "same"}},
        "S1": s1, "O1": o1
    }
    v = business_linter.lint_symbol_table(symbol_table)
    assert any("circular_loop" in x or "loop" in x.lower() for x in v)

    # Empty Ghost: in=vague, out=vague
    symbol_table["A1"]["attrs"]["in"] = "vague"
    symbol_table["A1"]["attrs"]["out"] = "vague"
    v = business_linter.lint_symbol_table(symbol_table)
    assert any("empty_ghost" in x or "ghost" in x.lower() for x in v)

    # Silent Edit: mutation=true, out=same
    symbol_table["A1"]["attrs"]["mutation"] = "true"
    symbol_table["A1"]["attrs"]["out"] = "same"
    v = business_linter.lint_symbol_table(symbol_table)
    assert any("silent_edit" in x or "edit" in x.lower() for x in v)
