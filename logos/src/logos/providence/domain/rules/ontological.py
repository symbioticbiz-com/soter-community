"""Ontological rule set for Providence verification engine.

Verifies action existence in model ontology, referenced element UUIDs, and SVO triad consistency.
"""

from typing import List
from logos.providence.domain.models import ModelContextSnapshot, RawFact, Severity, VerificationFinding
from logos.providence.domain.rules.base import ProvidenceRule


class OntologicalRuleSet(ProvidenceRule):
    """Verifies ontological model existence and reference consistency."""

    @property
    def category(self) -> str:
        return "ontological"

    def evaluate(self, snapshot: ModelContextSnapshot, fact: RawFact) -> List[VerificationFinding]:
        findings: List[VerificationFinding] = []
        if not fact.action:
            return findings

        # 1. Verify Action exists in model ontology
        if not snapshot.element_exists(fact.action):
            findings.append(
                VerificationFinding(
                    fact_id=fact.fact_id,
                    rule_category=self.category,
                    severity=Severity.FATAL,
                    reason=f"Action '{fact.action}' does not exist in the model.",
                    expected="Action defined in model",
                    actual=fact.action,
                )
            )
            return findings

        # 2. Verify referenced UUID elements (u-* or u_*)
        for k, v in fact.references.items():
            if isinstance(v, str) and (v.startswith("u-") or v.startswith("u_")):
                if not snapshot.element_exists(v):
                    findings.append(
                        VerificationFinding(
                            fact_id=fact.fact_id,
                            rule_category=self.category,
                            severity=Severity.WARNING,
                            reason=f"Fact references undefined element '{v}' via key '{k}'",
                            expected=f"Element {v} in model",
                            actual="Not found",
                        )
                    )

        # 3. Verify SVO triad structure if present
        subject = fact.payload.get("subject") or fact.references.get("subject")
        obj = fact.payload.get("object") or fact.references.get("object")
        if subject and obj and (not isinstance(subject, str) or not isinstance(obj, str)):
            findings.append(
                VerificationFinding(
                    fact_id=fact.fact_id,
                    rule_category=self.category,
                    severity=Severity.WARNING,
                    reason=f"SVO triad structure invalid for action '{fact.action}'",
                    expected="Subject and Object as string references",
                    actual=f"Subject={type(subject)}, Object={type(obj)}",
                )
            )

        return findings
