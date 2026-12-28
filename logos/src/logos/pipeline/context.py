from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Set, TypedDict
from pathlib import Path
import networkx as nx
from logos.logger import Logger

class SymbolTableEntry(TypedDict):
    id: str
    parent_id: Optional[str]
    is_gateway: bool
    attrs: Dict[str, Any]
    line: Optional[int]

class RelationshipEntry(TypedDict):
    u: str
    v: str
    type: Optional[str]
    attrs: Dict[str, Any]
    id: str

class FileInfo(TypedDict):
    new_uuids: Dict[str, str]
    has_header: bool
    top_level_entity: Optional[str]

@dataclass
class PipelineContext:
    entry_file: str
    symbol_table: Dict[str, SymbolTableEntry] = field(default_factory=dict)
    relationships: List[RelationshipEntry] = field(default_factory=list)
    views: List[str] = field(default_factory=list)
    uuid_to_name: Dict[str, str] = field(default_factory=dict)
    element_sources: Dict[str, str] = field(default_factory=dict)
    aliases: Dict[str, str] = field(default_factory=dict)
    loaded_file_info: Dict[str, FileInfo] = field(default_factory=dict)
    file_deps: nx.DiGraph = field(default_factory=nx.DiGraph)
    file_types: Dict[str, str] = field(default_factory=dict)
    defined_uuids: Set[str] = field(default_factory=set)

    # Graphs
    G: nx.DiGraph = field(default_factory=nx.DiGraph)
    H: nx.DiGraph = field(default_factory=nx.DiGraph)

    # Paths and state
    out_dir: Optional[Path] = None
    data_root: Optional[Path] = None
    base_name: Optional[str] = None
    timestamp: Optional[str] = None
    had_warnings: bool = False

    # Config/Options
    projector: str = "d2"
    output_format: str = "svg"
    commit_hash_mode: str = "insert"
    processing_result_mode: str = "add"
    trace_ref_comments: bool = False
    lint_enabled: bool = True
    strict_mode: bool = False
    mandatory_type: bool = True
    mandatory_performer: bool = True
    disallow_explicit_flow: bool = False
    auto_uuid: bool = True
    dry_run: bool = False
    save_final: bool = True
    save_sqlite: bool = True
    save_kuzu: bool = True
    save_json: bool = True
    save_manifest: bool = True
    save_element_hierarchy: bool = True
    source_uuid_injection: bool = True
    source_commit_info: bool = True
    run_result_info: bool = True
    source_comment_injection: bool = True
    source_beautification: bool = True
    bpmn_graphviz_layout: bool = False  # Use Graphviz 'dot' for BPMN layout instead of built-in algorithm

    # Tracks which fields were explicitly provided by CLI/UI
    overrides: Set[str] = field(default_factory=set)

    def track_warning(self, msg: str, logger: Logger) -> None:
        self.had_warnings = True
        logger.warning(msg)

    def normalize_key(self, key: str) -> str:
        return self.aliases.get(key, key)
