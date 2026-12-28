"""Compatibility facade for legacy SoterVerifier.

Emits DeprecationWarning and delegates verification requests to Providence.
"""

import warnings
from typing import Any, Dict, List
from logos.providence.application.ports import FactReaderPort as ProvidenceFactReaderPort
from logos.providence.application.use_cases import RunProvidenceVerification
from logos.providence.domain.models import ModelContextSnapshot, RawFact, VerificationFinding


class CoreFactReaderAdapter(ProvidenceFactReaderPort):
    """Adapter mapping legacy Core FactReaderPort to Providence FactReaderPort."""

    def __init__(self, core_reader: Any):
        self.core_reader = core_reader

    def get_all_facts(self) -> List[RawFact]:
        raw_list = self.core_reader.get_all_facts()
        return [RawFact.from_dict(f if isinstance(f, dict) else {}) for f in raw_list]


class SoterVerifier:
    """Legacy compatibility facade for SoterVerifier.

    DEPRECATED: Use logos.providence.application.use_cases.RunProvidenceVerification directly.
    """

    def __init__(self, model_context: Any, ledger_reader: Any):
        warnings.warn(
            "SoterVerifier is deprecated; use logos.providence.application.use_cases.RunProvidenceVerification instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        self.model_context = model_context
        self.ledger_reader = ledger_reader
        self._use_case = RunProvidenceVerification()

    def _build_snapshot(self) -> ModelContextSnapshot:
        symbol_table: Dict[str, Dict[str, Any]] = {}
        actions: Dict[str, Dict[str, Any]] = {}
        defined_uuids: List[str] = []
        uuid_to_name: Dict[str, str] = {}

        if hasattr(self.model_context, "symbol_table") and isinstance(self.model_context.symbol_table, dict):
            symbol_table = self.model_context.symbol_table
            for name, entry in symbol_table.items():
                attrs = entry.get("attrs", {}) if isinstance(entry, dict) else {}
                if attrs.get("class") == "Action" or attrs.get("type") == "Action":
                    actions[name] = attrs
                    uuid = entry.get("id")
                    if uuid:
                        actions[uuid] = attrs

        if hasattr(self.model_context, "defined_uuids") and isinstance(self.model_context.defined_uuids, list):
            defined_uuids = self.model_context.defined_uuids

        if hasattr(self.model_context, "uuid_to_name") and isinstance(self.model_context.uuid_to_name, dict):
            uuid_to_name = self.model_context.uuid_to_name

        return ModelContextSnapshot(
            symbol_table=symbol_table,
            defined_uuids=defined_uuids,
            uuid_to_name=uuid_to_name,
            actions=actions,
        )

    def verify(self) -> List[VerificationFinding]:
        snapshot = self._build_snapshot()
        fact_reader = CoreFactReaderAdapter(self.ledger_reader)
        return self._use_case.execute(snapshot, fact_reader)
