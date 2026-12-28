from logos.validation.model import validate_model_in_memory
from logos.validation.fact import validate_fact_file

def test_validate_model_success(tmp_path):
    model_content = """soter v1
element u_t001:
    class: "Action"
    type: "Action"
    name: CreateCard
    title: "Create Card"
    performer: User
    in: "Lane[1]"
    constraints: "amount > 0"
"""
    model_file = tmp_path / "test.model"
    model_file.write_text(model_content, encoding="utf-8")

    # We validate this simple model
    res = validate_model_in_memory(str(model_file))
    assert res is True

def test_validate_model_syntax_error(tmp_path):
    model_content = """invalid header here
element u_t001
"""
    model_file = tmp_path / "invalid.model"
    model_file.write_text(model_content, encoding="utf-8")

    res = validate_model_in_memory(str(model_file))
    assert res is False

def test_validate_fact_success(tmp_path):
    fact_content = """soter v1
fact f_001
    occurred_at: 2026-07-10T12:00:00
    trigger: u_t001
    amount: 100
"""
    fact_file = tmp_path / "valid.fact"
    fact_file.write_text(fact_content, encoding="utf-8")

    valid, diags = validate_fact_file(str(fact_file))
    assert valid is True
    assert len(diags) == 0

def test_validate_fact_failures(tmp_path):
    # 1. Missing header
    fact_content = """fact f_001
    occurred_at: 2026-07-10T12:00:00
"""
    fact_file = tmp_path / "no_header.fact"
    fact_file.write_text(fact_content, encoding="utf-8")
    valid, diags = validate_fact_file(str(fact_file))
    assert valid is False
    assert any("SYN-001" in d.code for d in diags)

    # 2. Missing occurred_at and trigger/action
    fact_content2 = """soter v1
fact f_002
    amount: 100
"""
    fact_file2 = tmp_path / "missing_fields.fact"
    fact_file2.write_text(fact_content2, encoding="utf-8")
    valid, diags = validate_fact_file(str(fact_file2))
    assert valid is False
    assert any("FAC-001" in d.code for d in diags)
    assert any("FAC-003" in d.code for d in diags)

    # 3. Unicode smart quotes
    fact_content3 = """soter v1
fact f_003
    occurred_at: 2026-07-10T12:00:00
    trigger: “smart_quote_trigger”
"""
    fact_file3 = tmp_path / "smart_quotes.fact"
    fact_file3.write_text(fact_content3, encoding="utf-8")
    valid, diags = validate_fact_file(str(fact_file3))
    assert valid is False
    assert any("SYN-004" in d.code for d in diags)

def test_validate_scenario(tmp_path):
    fact_content = """soter v1
fact f_001
    occurred_at: 2026-07-10T12:00:00
    trigger: u_t001
"""
    fact_file = tmp_path / "f1.fact"
    fact_file.write_text(fact_content, encoding="utf-8")

    scenario_content = """soter v1
element Scenario MyScenario
    files:
        - f1.fact
"""
    scenario_file = tmp_path / "my.scenario"
    scenario_file.write_text(scenario_content, encoding="utf-8")

    valid, diags = validate_fact_file(str(scenario_file))
    assert valid is True
    assert len(diags) == 0
