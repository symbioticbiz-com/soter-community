"""Fact ledger ports for the SOTER Logos core.

SOTER applications communicate with a fact ledger exclusively through these
hexagonal ports. Reader semantics are raw-faithful by default: duplicates,
gaps, and reordering on the tape are returned as-is; any cleanup is an
explicit, opt-in lens layered on top by the consumer.
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple


class FactWriterPort(ABC):
    """Write side: append-only submission of testimony."""

    @abstractmethod
    def append_fact(self, fact_id: str, payload_dict: dict, source_name: str = "unknown") -> str:
        """Appends a JSON-payload fact; returns the sealed entry hash."""

    @abstractmethod
    def append_raw_fact(self, fact_id: str, fact_content: str, source_name: str,
                        occurred_at: Optional[str] = None) -> str:
        """Appends raw (already canonicalized, if Logos) content; returns the entry hash."""

    @abstractmethod
    def head(self) -> Tuple[int, str]:
        """Returns (current_seq, last_entry_hash) of the tape."""


class FactReaderPort(ABC):
    """Read side: raw-faithful access to the recorded tape."""

    @abstractmethod
    def get_all_facts(self) -> List[Dict[str, Any]]:
        """Returns all facts in tape order, envelope metadata merged in."""

    @abstractmethod
    def get_fact(self, fact_id: str) -> Optional[Dict[str, Any]]:
        """Returns a single fact by ID, or None."""

    @abstractmethod
    def verify_deep(self) -> Tuple[bool, str]:
        """Cryptographically verifies the whole chain; returns (valid, message)."""
