"""Providence analytical verification engine for SOTER.

Providence is an independent bounded context responsible for semantic,
logical, thermodynamic, and ontological verification of event ledger facts
against domain model snapshots.
"""

from .application.ports import (
    ClockPort,
    FactReaderPort,
    ModelSnapshotReaderPort,
    RuleCatalogPort,
    VerificationFindingSinkPort,
)
from .application.use_cases import RunProvidenceVerification
from .domain.models import (
    EvidenceReference,
    FactEnvelopeMetadata,
    ModelContextSnapshot,
    OntologicalDissonance,
    RawFact,
    Severity,
    VerificationFinding,
    VerificationRequest,
)
from .facade import SoterVerifier

__all__ = [
    "ModelContextSnapshot",
    "RawFact",
    "FactEnvelopeMetadata",
    "VerificationRequest",
    "VerificationFinding",
    "OntologicalDissonance",
    "Severity",
    "EvidenceReference",
    "ModelSnapshotReaderPort",
    "FactReaderPort",
    "VerificationFindingSinkPort",
    "ClockPort",
    "RuleCatalogPort",
    "RunProvidenceVerification",
    "SoterVerifier",
]
