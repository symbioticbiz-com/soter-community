"""Domain data models and DTOs for Providence analytical engine.

Pure data representations of model snapshots, raw observed facts,
dissonance findings, and verification requests.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class Severity(str, Enum):
    """Finding severity level."""

    INFO = "INFO"
    WARNING = "WARNING"
    FATAL = "FATAL"


@dataclass(frozen=True)
class ModelContextSnapshot:
    """Immutable snapshot of the parsed model symbol table and entity metadata."""

    symbol_table: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    defined_uuids: List[str] = field(default_factory=list)
    uuid_to_name: Dict[str, str] = field(default_factory=dict)
    actions: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def element_exists(self, ref: str) -> bool:
        """Check if an element reference exists in symbol table, defined UUIDs, or mappings."""
        if ref in self.symbol_table or ref in self.defined_uuids or ref in self.uuid_to_name:
            return True
        norm = ref.lower().replace("-", "_").replace(" ", "_")
        return norm in self.symbol_table


@dataclass(frozen=True)
class FactEnvelopeMetadata:
    """Ledger fact envelope metadata."""

    ingested_at: Optional[str] = None
    recorded_at: Optional[str] = None
    source_system: Optional[str] = None


@dataclass(frozen=True)
class RawFact:
    """Raw observed fact recorded in event ledger."""

    fact_id: str
    action: str
    inputs: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)
    payload: Dict[str, Any] = field(default_factory=dict)
    references: Dict[str, Any] = field(default_factory=dict)
    occurred_at: Optional[str] = None
    recorded_at: Optional[str] = None
    metadata: FactEnvelopeMetadata = field(default_factory=FactEnvelopeMetadata)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RawFact":
        """Factory creating RawFact from plain dictionary."""
        fact_id = str(data.get("id") or data.get("fact") or "unknown")
        action = str(data.get("action") or data.get("trigger") or "")
        inputs = data.get("inputs", {}) if isinstance(data.get("inputs"), dict) else {}
        outputs = data.get("outputs", {}) if isinstance(data.get("outputs"), dict) else {}
        payload = data.get("payload", {}) if isinstance(data.get("payload"), dict) else data

        references = {
            k: v
            for k, v in data.items()
            if k
            not in (
                "id",
                "fact",
                "action",
                "trigger",
                "inputs",
                "outputs",
                "occurred_at",
                "recorded_at",
                "seq",
                "payload",
            )
        }

        return cls(
            fact_id=fact_id,
            action=action,
            inputs=inputs,
            outputs=outputs,
            payload=payload,
            references=references,
            occurred_at=data.get("occurred_at"),
            recorded_at=data.get("recorded_at"),
            metadata=FactEnvelopeMetadata(
                ingested_at=data.get("ingested_at"),
                recorded_at=data.get("recorded_at"),
                source_system=data.get("source_system"),
            ),
        )


@dataclass(frozen=True)
class EvidenceReference:
    """Reference linking finding to supporting model element or fact."""

    element_id: str
    element_type: str
    location: Optional[str] = None


@dataclass(frozen=True)
class VerificationFinding:
    """Finding or dissonance detected during verification."""

    fact_id: str
    rule_category: str
    severity: Severity
    reason: str
    expected: str
    actual: str
    evidence: Optional[EvidenceReference] = None

    def __str__(self) -> str:
        return (
            f"[{self.rule_category} {self.severity.value}] Fact {self.fact_id}: "
            f"{self.reason} (Expected: {self.expected}, Actual: {self.actual})"
        )


# Alias for legacy compatibility
OntologicalDissonance = VerificationFinding


@dataclass(frozen=True)
class VerificationRequest:
    """Request payload for running Providence verification."""

    snapshot: ModelContextSnapshot
    rulesets: List[str] = field(default_factory=lambda: ["semantic", "logical", "thermodynamic", "ontological"])
