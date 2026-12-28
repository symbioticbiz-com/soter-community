"""Thermodynamic rule set for Providence verification engine.

Verifies flow positivity and value balance constraints (e.g. amount > 0).
"""

from typing import List
from logos.providence.domain.models import ModelContextSnapshot, RawFact, Severity, VerificationFinding
from logos.providence.domain.rules.base import ProvidenceRule


class ThermodynamicRuleSet(ProvidenceRule):
    """Verifies thermodynamic / value flow constraints."""

    @property
    def category(self) -> str:
        return "thermodynamic"

    def evaluate(self, snapshot: ModelContextSnapshot, fact: RawFact) -> List[VerificationFinding]:
        findings: List[VerificationFinding] = []
        if not fact.action:
            return findings

        action_model = snapshot.actions.get(fact.action)
        if not action_model:
            norm_name = fact.action.lower().replace("-", "_").replace(" ", "_")
            action_model = snapshot.actions.get(norm_name)

        if not action_model:
            return findings

        constraints_raw = str(action_model.get("constraints", ""))
        if "amount > 0" in constraints_raw:
            amount = fact.payload.get("amount", 0)
            try:
                if float(amount) <= 0:
                    findings.append(
                        VerificationFinding(
                            fact_id=fact.fact_id,
                            rule_category=self.category,
                            severity=Severity.FATAL,
                            reason=f"Constraint violation for action '{fact.action}': amount must be greater than 0",
                            expected="amount > 0",
                            actual=f"amount = {amount}",
                        )
                    )
            except (ValueError, TypeError):
                findings.append(
                    VerificationFinding(
                        fact_id=fact.fact_id,
                        rule_category=self.category,
                        severity=Severity.FATAL,
                        reason=f"Constraint violation for action '{fact.action}': amount is not a valid number",
                        expected="amount > 0",
                        actual=f"amount = {amount} (invalid type)",
                    )
                )

        return findings
