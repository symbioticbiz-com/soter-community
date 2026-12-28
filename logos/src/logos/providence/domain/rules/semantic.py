"""Semantic rule set for Providence verification engine.

Verifies action required inputs completeness and allowed currency set constraints.
"""

from typing import List
from logos.providence.domain.models import ModelContextSnapshot, RawFact, Severity, VerificationFinding
from logos.providence.domain.rules.base import ProvidenceRule


class SemanticRuleSet(ProvidenceRule):
    """Verifies semantic contracts of model actions."""

    @property
    def category(self) -> str:
        return "semantic"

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

        # 1. Verify required inputs
        expected_inputs_raw = action_model.get("in", "")
        if expected_inputs_raw and str(expected_inputs_raw).lower() != "none":
            expected_inputs_list = [x.strip() for x in str(expected_inputs_raw).split(",")]
            for expected in expected_inputs_list:
                if expected not in fact.inputs:
                    findings.append(
                        VerificationFinding(
                            fact_id=fact.fact_id,
                            rule_category=self.category,
                            severity=Severity.WARNING,
                            reason=f"Model requires '{expected}' as input for action '{fact.action}'",
                            expected=f"Input {expected}",
                            actual="Missing",
                        )
                    )

        # 2. Verify currency membership constraint
        constraints_raw = str(action_model.get("constraints", ""))
        if "currency in [PLN, EUR, USD]" in constraints_raw:
            currency = fact.payload.get("currency", "")
            if currency not in ["PLN", "EUR", "USD"]:
                findings.append(
                    VerificationFinding(
                        fact_id=fact.fact_id,
                        rule_category=self.category,
                        severity=Severity.WARNING,
                        reason=f"Constraint violation for action '{fact.action}': currency must be one of [PLN, EUR, USD]",
                        expected="currency in [PLN, EUR, USD]",
                        actual=f"currency = {currency}",
                    )
                )

        return findings
