"""Application ports for Providence verification engine.

Decouples Providence application use cases from storage, model parser, and external IO.
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import List
from logos.providence.domain.models import ModelContextSnapshot, RawFact, VerificationFinding


class ModelSnapshotReaderPort(ABC):
    """Port for reading parsed model context snapshots."""

    @abstractmethod
    def get_snapshot(self) -> ModelContextSnapshot:
        """Retrieves current model context snapshot."""


class FactReaderPort(ABC):
    """Port for reading raw facts from event ledger."""

    @abstractmethod
    def get_all_facts(self) -> List[RawFact]:
        """Retrieves raw facts for verification."""


class VerificationFindingSinkPort(ABC):
    """Port for emitting or persisting verification findings."""

    @abstractmethod
    def sink(self, findings: List[VerificationFinding]) -> None:
        """Sinks verification findings."""


class ClockPort(ABC):
    """Port for getting current system timestamp."""

    @abstractmethod
    def now(self) -> datetime:
        """Returns current datetime."""


class RuleCatalogPort(ABC):
    """Port for querying enabled rule set configurations."""

    @abstractmethod
    def get_enabled_rulesets(self) -> List[str]:
        """Returns list of enabled rule set names."""
