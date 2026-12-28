"""Base abstract evaluation rule for Providence engine."""

from abc import ABC, abstractmethod
from typing import List
from logos.providence.domain.models import ModelContextSnapshot, RawFact, VerificationFinding


class ProvidenceRule(ABC):
    """Abstract evaluation rule executed against a model snapshot and raw fact."""

    @property
    @abstractmethod
    def category(self) -> str:
        """Returns the rule category name (e.g. semantic, logical, thermodynamic, ontological)."""

    @abstractmethod
    def evaluate(self, snapshot: ModelContextSnapshot, fact: RawFact) -> List[VerificationFinding]:
        """Evaluates fact against model snapshot and returns list of findings."""
