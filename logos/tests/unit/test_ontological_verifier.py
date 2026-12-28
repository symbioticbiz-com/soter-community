"""
Characterization and Contract Tests for SoterVerifier.
Verifies all domain semantics of SoterVerifier with an injected FactReaderPort mock/fake.
"""

from typing import Any, Dict, List, Optional
from logos.ontological_verifier import SoterVerifier
from logos.ports.ledger import FactReaderPort


class FakeFactReader(FactReaderPort):
    def __init__(self, facts: List[Dict[str, Any]]):
        self.facts = facts

    def get_all_facts(self) -> List[Dict[str, Any]]:
        return self.facts

    def get_fact(self, fact_id: str) -> Optional[Dict[str, Any]]:
        for f in self.facts:
            if f.get("id") == fact_id or f.get("fact") == fact_id:
                return f
        return None

    def verify_deep(self) -> tuple[bool, str]:
        return True, "OK"


class FakePipelineContext:
    def __init__(self, symbol_table=None, defined_uuids=None, uuid_to_name=None):
        self.symbol_table = symbol_table or {}
        self.defined_uuids = defined_uuids or set()
        self.uuid_to_name = uuid_to_name or {}

    def normalize_key(self, key: str) -> str:
        return key.lower().replace(" ", "_").replace("-", "_")


def test_existing_action_accepted():
    """Verify that a fact referencing an existing action produces no dissonance."""
    context = FakePipelineContext(
        symbol_table={
            "ProcessOrder": {
                "attrs": {"class": "Action"},
                "id": "uuid-action-1",
            }
        }
    )
    reader = FakeFactReader([{"id": "fact-1", "action": "ProcessOrder"}])
    verifier = SoterVerifier(context, reader)
    dissonances = verifier.verify()
    assert dissonances == []


def test_unknown_action_reported():
    """Verify that referencing an undefined action raises OntologicalDissonance."""
    context = FakePipelineContext(symbol_table={})
    reader = FakeFactReader([{"id": "fact-1", "action": "UnknownAction"}])
    verifier = SoterVerifier(context, reader)
    dissonances = verifier.verify()
    assert len(dissonances) == 1
    assert dissonances[0].fact_id == "fact-1"
    assert "does not exist in the model" in dissonances[0].reason


def test_normalized_action_resolved():
    """Verify action resolution by normalized key."""
    context = FakePipelineContext(
        symbol_table={
            "process_order": {
                "attrs": {"class": "Action"},
            }
        }
    )
    reader = FakeFactReader([{"id": "fact-1", "action": "Process Order"}])
    verifier = SoterVerifier(context, reader)
    dissonances = verifier.verify()
    assert dissonances == []


def test_uuid_action_resolved():
    """Verify action resolution by UUID in defined_uuids / uuid_to_name."""
    context = FakePipelineContext(
        symbol_table={
            "ProcessOrder": {
                "attrs": {"class": "Action"},
                "id": "u-12345678-uuid",
            }
        },
        defined_uuids={"u-12345678-uuid"},
        uuid_to_name={"u-12345678-uuid": "ProcessOrder"},
    )
    reader = FakeFactReader([{"id": "fact-1", "action": "u-12345678-uuid"}])
    verifier = SoterVerifier(context, reader)
    dissonances = verifier.verify()
    assert dissonances == []


def test_missing_required_input():
    """Verify dissonance when a required input specified in model is missing from fact."""
    context = FakePipelineContext(
        symbol_table={
            "CreateInvoice": {
                "attrs": {"class": "Action", "in": "Customer, Order"},
            }
        }
    )
    reader = FakeFactReader([
        {"id": "fact-1", "action": "CreateInvoice", "inputs": {"Customer": "c-1"}}
    ])
    verifier = SoterVerifier(context, reader)
    dissonances = verifier.verify()
    assert len(dissonances) == 1
    assert "Model requires 'Order' as input" in dissonances[0].reason


def test_missing_referenced_model_element():
    """Verify dissonance when fact references a u-* or u_* element missing from model."""
    context = FakePipelineContext(
        symbol_table={
            "PerformTask": {"attrs": {"class": "Action"}}
        }
    )
    reader = FakeFactReader([
        {"id": "fact-1", "action": "PerformTask", "performer": "u-missing-user"}
    ])
    verifier = SoterVerifier(context, reader)
    dissonances = verifier.verify()
    assert len(dissonances) == 1
    assert "references undefined element 'u-missing-user'" in dissonances[0].reason


def test_amount_less_or_equal_zero_constraint():
    """Verify constraint violation when amount <= 0."""
    context = FakePipelineContext(
        symbol_table={
            "PayInvoice": {
                "attrs": {"class": "Action", "constraints": "amount > 0"},
            }
        }
    )
    reader = FakeFactReader([
        {"id": "fact-1", "action": "PayInvoice", "payload": {"amount": 0}}
    ])
    verifier = SoterVerifier(context, reader)
    dissonances = verifier.verify()
    assert len(dissonances) == 1
    assert "amount must be greater than 0" in dissonances[0].reason


def test_invalid_numeric_amount_constraint():
    """Verify constraint violation when amount is not a valid number."""
    context = FakePipelineContext(
        symbol_table={
            "PayInvoice": {
                "attrs": {"class": "Action", "constraints": "amount > 0"},
            }
        }
    )
    reader = FakeFactReader([
        {"id": "fact-1", "action": "PayInvoice", "payload": {"amount": "invalid-number"}}
    ])
    verifier = SoterVerifier(context, reader)
    dissonances = verifier.verify()
    assert len(dissonances) == 1
    assert "amount is not a valid number" in dissonances[0].reason


def test_unsupported_currency_constraint():
    """Verify constraint violation when currency is not in allowed list [PLN, EUR, USD]."""
    context = FakePipelineContext(
        symbol_table={
            "PayInvoice": {
                "attrs": {"class": "Action", "constraints": "currency in [PLN, EUR, USD]"},
            }
        }
    )
    reader = FakeFactReader([
        {"id": "fact-1", "action": "PayInvoice", "payload": {"currency": "GBP"}}
    ])
    verifier = SoterVerifier(context, reader)
    dissonances = verifier.verify()
    assert len(dissonances) == 1
    assert "currency must be one of [PLN, EUR, USD]" in dissonances[0].reason


def test_valid_constraint_case():
    """Verify no dissonance when constraints amount > 0 and currency PLN are satisfied."""
    context = FakePipelineContext(
        symbol_table={
            "PayInvoice": {
                "attrs": {"class": "Action", "constraints": "amount > 0, currency in [PLN, EUR, USD]"},
            }
        }
    )
    reader = FakeFactReader([
        {"id": "fact-1", "action": "PayInvoice", "payload": {"amount": 100.5, "currency": "PLN"}}
    ])
    verifier = SoterVerifier(context, reader)
    dissonances = verifier.verify()
    assert dissonances == []


def test_fact_without_action_or_trigger_skipped():
    """Verify facts lacking both action and trigger fields are skipped without dissonance."""
    context = FakePipelineContext(symbol_table={})
    reader = FakeFactReader([{"id": "fact-1", "payload": "just info"}])
    verifier = SoterVerifier(context, reader)
    dissonances = verifier.verify()
    assert dissonances == []


def test_reader_injected_as_fake():
    """Verify FactReaderPort can be injected cleanly without importing adapters."""
    context = FakePipelineContext(symbol_table={"Act": {"attrs": {"class": "Action"}}})
    reader = FakeFactReader([{"id": "fact-99", "action": "Act"}])
    verifier = SoterVerifier(context, reader)
    assert verifier.ledger_reader is reader
    assert verifier.verify() == []
