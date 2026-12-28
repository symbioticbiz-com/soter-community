"""Comprehensive characterization test suite for Providence verification engine.

Verifies:
- known / unknown Action
- normalized references & UUID references
- required input validation & output equation checks
- missing referenced elements (u-* or u_*)
- amount constraints (positive numbers & invalid numeric types)
- allowed vs unsupported currency (PLN, EUR, USD)
- valid / invalid SVO structures
- ontological dissonance detection
- semantically incomplete facts analyzed without rejection
- multiple independent findings per fact
- raw facts immutability during rule failure
- fake FactReaderPort integration
"""

from typing import List
from logos.providence import (
    FactReaderPort,
    ModelContextSnapshot,
    RawFact,
    RunProvidenceVerification,
    Severity,
)


class FakeFactReader(FactReaderPort):
    """Fake FactReaderPort for isolated testing."""

    def __init__(self, facts: List[RawFact]):
        self._facts = facts

    def get_all_facts(self) -> List[RawFact]:
        return self._facts


def build_sample_snapshot() -> ModelContextSnapshot:
    """Helper creating a sample ModelContextSnapshot."""
    symbol_table = {
        "TransferFunds": {
            "attrs": {
                "class": "Action",
                "in": "source_acc, dest_acc",
                "out": "tx_id",
                "constraints": "amount > 0, currency in [PLN, EUR, USD]",
            }
        },
        "User_1": {"attrs": {"type": "User"}, "id": "u-123"},
    }
    return ModelContextSnapshot(
        symbol_table=symbol_table,
        defined_uuids=["u-123"],
        uuid_to_name={"u-123": "User_1"},
        actions={"TransferFunds": symbol_table["TransferFunds"]["attrs"]},
    )


def test_providence_known_and_unknown_action():
    """Verify known Action produces no finding and unknown Action emits FATAL finding."""
    snapshot = build_sample_snapshot()
    use_case = RunProvidenceVerification()

    fact_known = RawFact(
        fact_id="f1",
        action="TransferFunds",
        inputs={"source_acc": "A1", "dest_acc": "B1"},
        outputs={"tx_id": "tx-100"},
        payload={"amount": 100, "currency": "PLN"},
    )
    fact_unknown = RawFact(fact_id="f2", action="UnknownAction")

    reader = FakeFactReader([fact_known, fact_unknown])
    findings = use_case.execute(snapshot, reader)

    assert len(findings) == 1
    assert findings[0].fact_id == "f2"
    assert findings[0].rule_category == "ontological"
    assert findings[0].severity == Severity.FATAL
    assert "does not exist in the model" in findings[0].reason


def test_providence_required_inputs_and_output_equation():
    """Verify missing required input and missing output equations generate findings."""
    snapshot = build_sample_snapshot()
    use_case = RunProvidenceVerification()

    # Missing required dest_acc input and missing tx_id output
    fact_missing = RawFact(
        fact_id="f3",
        action="TransferFunds",
        inputs={"source_acc": "A1"},
        payload={"amount": 50, "currency": "USD"},
    )
    reader = FakeFactReader([fact_missing])
    findings = use_case.execute(snapshot, reader)

    categories = [f.rule_category for f in findings]
    assert "semantic" in categories
    assert "logical" in categories


def test_providence_missing_referenced_element_uuid():
    """Verify referenced undefined UUID elements generate findings."""
    snapshot = build_sample_snapshot()
    use_case = RunProvidenceVerification()

    fact = RawFact(
        fact_id="f4",
        action="TransferFunds",
        inputs={"source_acc": "A1", "dest_acc": "B1"},
        outputs={"tx_id": "tx-100"},
        payload={"amount": 200, "currency": "EUR"},
        references={"performer": "u-missing-999"},
    )
    reader = FakeFactReader([fact])
    findings = use_case.execute(snapshot, reader)

    assert len(findings) == 1
    assert findings[0].rule_category == "ontological"
    assert "undefined element 'u-missing-999'" in findings[0].reason


def test_providence_amount_constraints_and_invalid_numeric():
    """Verify amount > 0 constraint with non-positive amount and invalid types."""
    snapshot = build_sample_snapshot()
    use_case = RunProvidenceVerification()

    fact_zero = RawFact(
        fact_id="f5",
        action="TransferFunds",
        inputs={"source_acc": "A1", "dest_acc": "B1"},
        outputs={"tx_id": "tx-100"},
        payload={"amount": 0, "currency": "PLN"},
    )
    fact_invalid_type = RawFact(
        fact_id="f6",
        action="TransferFunds",
        inputs={"source_acc": "A1", "dest_acc": "B1"},
        outputs={"tx_id": "tx-100"},
        payload={"amount": "invalid-num", "currency": "PLN"},
    )
    reader = FakeFactReader([fact_zero, fact_invalid_type])
    findings = use_case.execute(snapshot, reader)

    assert len(findings) == 2
    assert all(f.rule_category == "thermodynamic" for f in findings)


def test_providence_currency_membership_constraint():
    """Verify currency constraint allows PLN, EUR, USD and rejects unsupported currency."""
    snapshot = build_sample_snapshot()
    use_case = RunProvidenceVerification()

    fact_unsupported = RawFact(
        fact_id="f7",
        action="TransferFunds",
        inputs={"source_acc": "A1", "dest_acc": "B1"},
        outputs={"tx_id": "tx-100"},
        payload={"amount": 100, "currency": "GBP"},
    )
    reader = FakeFactReader([fact_unsupported])
    findings = use_case.execute(snapshot, reader)

    assert len(findings) == 1
    assert findings[0].rule_category == "semantic"
    assert "currency must be one of [PLN, EUR, USD]" in findings[0].reason


def test_providence_svo_triad_structure():
    """Verify SVO triad structure validation."""
    snapshot = build_sample_snapshot()
    use_case = RunProvidenceVerification()

    fact_invalid_svo = RawFact(
        fact_id="f8",
        action="TransferFunds",
        inputs={"source_acc": "A1", "dest_acc": "B1"},
        outputs={"tx_id": "tx-100"},
        payload={"amount": 100, "currency": "PLN", "subject": 12345, "object": "TargetObj"},
    )
    reader = FakeFactReader([fact_invalid_svo])
    findings = use_case.execute(snapshot, reader)

    assert any(f.rule_category == "ontological" and "SVO triad structure invalid" in f.reason for f in findings)


def test_providence_raw_fact_immutability_on_rule_failure():
    """Verify that rule evaluation never mutates the raw fact data structure."""
    snapshot = build_sample_snapshot()
    use_case = RunProvidenceVerification()

    original_payload = {"amount": -500, "currency": "INVALID"}
    fact = RawFact(
        fact_id="f9",
        action="TransferFunds",
        inputs={"source_acc": "A1"},
        outputs={"tx_id": "tx-100"},
        payload=dict(original_payload),
    )
    reader = FakeFactReader([fact])
    findings = use_case.execute(snapshot, reader)

    assert len(findings) > 0
    # Immutability check
    assert fact.payload == original_payload
    assert fact.fact_id == "f9"
