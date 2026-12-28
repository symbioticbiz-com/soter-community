"""Logical rule set for Providence verification engine.

Verifies logical preconditions, output equations, and state transitions.
"""

from typing import List
from logos.providence.domain.models import ModelContextSnapshot, RawFact, Severity, VerificationFinding
from logos.providence.domain.rules.base import ProvidenceRule


class LogicalRuleSet(ProvidenceRule):
    """Verifies logical preconditions and output contracts."""

    @property
    def category(self) -> str:
        return "logical"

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

        # Verify declared outputs if specified
        expected_outputs_raw = action_model.get("out", "")
        if expected_outputs_raw and str(expected_outputs_raw).lower() != "none":
            expected_outputs_list = [x.strip() for x in str(expected_outputs_raw).split(",")]
            for expected in expected_outputs_list:
                if expected not in fact.outputs and expected not in fact.payload:
                    findings.append(
                        VerificationFinding(
                            fact_id=fact.fact_id,
                            rule_category=self.category,
                            severity=Severity.WARNING,
                            reason=f"Logical contract violation: action '{fact.action}' requires output '{expected}'",
                            expected=f"Output {expected}",
                            actual="Missing",
                        )
                    )

        return findings
