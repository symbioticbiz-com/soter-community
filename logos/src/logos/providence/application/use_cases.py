"""Application use cases for Providence verification engine."""

from typing import Dict, List, Optional
from logos.providence.application.ports import FactReaderPort, ModelSnapshotReaderPort, VerificationFindingSinkPort
from logos.providence.domain.models import ModelContextSnapshot, RawFact, VerificationFinding
from logos.providence.domain.rules.base import ProvidenceRule
from logos.providence.domain.rules.logical import LogicalRuleSet
from logos.providence.domain.rules.ontological import OntologicalRuleSet
from logos.providence.domain.rules.semantic import SemanticRuleSet
from logos.providence.domain.rules.thermodynamic import ThermodynamicRuleSet


class RunProvidenceVerification:
    """Application use case for executing Providence verification rules.

    Guarantees:
    1. Raw facts are NEVER mutated.
    2. Fact ingestion into the ledger is NEVER blocked or altered.
    3. Rulesets run immutably against model context snapshots and fact streams.
    """

    def __init__(self, rulesets: Optional[List[ProvidenceRule]] = None):
        self._rulesets: Dict[str, ProvidenceRule] = {}
        default_rules = [
            OntologicalRuleSet(),
            SemanticRuleSet(),
            LogicalRuleSet(),
            ThermodynamicRuleSet(),
        ]
        for rule in rulesets or default_rules:
            self._rulesets[rule.category] = rule

    def execute(
        self,
        snapshot_or_reader: ModelContextSnapshot | ModelSnapshotReaderPort,
        fact_reader: FactReaderPort,
        sink: Optional[VerificationFindingSinkPort] = None,
        enabled_categories: Optional[List[str]] = None,
    ) -> List[VerificationFinding]:
        """Executes verification and returns findings."""
        if isinstance(snapshot_or_reader, ModelContextSnapshot):
            snapshot = snapshot_or_reader
        else:
            snapshot = snapshot_or_reader.get_snapshot()

        facts: List[RawFact] = fact_reader.get_all_facts()
        findings: List[VerificationFinding] = []

        active_categories = (
            enabled_categories if enabled_categories is not None else list(self._rulesets.keys())
        )

        for fact in facts:
            for category in active_categories:
                rule = self._rulesets.get(category)
                if rule:
                    rule_findings = rule.evaluate(snapshot, fact)
                    findings.extend(rule_findings)

        if sink:
            sink.sink(findings)

        return findings
