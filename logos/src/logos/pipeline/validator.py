from logos.config import _, CURRENT_LANG
from logos.exceptions import SemanticError
from logos.linter import LogosLint, BusinessLinter
from logos.logger import Logger
from .context import PipelineContext
import os
from typing import Set

class LogosValidator:
    def __init__(self, context: PipelineContext, logger: Logger) -> None:
        self.context = context
        self.logger = logger

    def run_lint(self) -> None:
        if not self.context.lint_enabled:
            return

        linter = LogosLint(self.logger, strict_mode=self.context.strict_mode)
        for abs_path in self.context.loaded_file_info.keys():
            try:
                with open(abs_path, 'r', encoding='utf-8') as f:
                    file_lines = f.readlines()
                violations = linter.lint_content(file_lines, abs_path)
                for line_no, msg in violations:
                    self.context.track_warning(msg, self.logger)
            except Exception as e:
                self.logger.detail(f"Lint error for {abs_path}: {e}")

    def validate_semantics(self) -> None:

        valid_types: Set[str] = {
            "Organization", "Role", "System", "Activity", "DataArtifact", "DataStore", "Unit",
            "Start", "End", "Task", "UserTask", "ServiceTask", "Pool", "Lane", "Doc", "Database",
            "TimerStart", "MessageStart", "XOR", "AND", "OR", "Subject", "Object", "Action",
            "Fact", "View", "Interaction", "Relationship", "Decision", "Widget", "Form", "Field", "Rule", "Diagram",
            "Command", "Board", "Dashboard", "Association", "Communication", "Message", "Sequence", "Flow", "Succession", "Simulation",
            "Ring"
        }

        for name, data in self.context.symbol_table.items():
            if data["is_gateway"]:
                if not data["attrs"].get("type"):
                    data["attrs"]["type"] = "Decision"
                continue

            source_path = self.context.element_sources.get(name)
            source_type = self.context.file_types.get(source_path, "").lower() if source_path else ""

            if source_type == ".model":
                continue

            el_type = data["attrs"].get("type")
            if not el_type:
                if self.context.strict_mode or self.context.mandatory_type:
                    raise SemanticError(_("err_missing_type_attr", name=name, filename=os.path.basename(source_path) if source_path else "unknown"))
                continue

            if not any(str(el_type).lower() == vt.lower() for vt in valid_types):
                 raise SemanticError(_("unknown_type", type=el_type, name=name))

            # Hierarchy constraints
            parent_id = data.get("parent_id")
            parent_name = None
            if parent_id:
                # 1. Check if parent_id is already a name in symbol_table
                if parent_id in self.context.symbol_table:
                    parent_name = str(parent_id)
                else:
                    # 2. Otherwise try to look it up as a UUID
                    parent_name = self.context.uuid_to_name.get(str(parent_id))

            parent_data = self.context.symbol_table.get(parent_name) if parent_name else None
            parent_type = str(parent_data["attrs"].get("type")).lower() if parent_data else None

            if str(el_type).lower() == "diagram":
                if not parent_type or parent_type != "board":
                    raise SemanticError(f"Element 'Diagram' '{name}' musi mieć rodzica typu 'Board' (atrybut 'parent').")
                source_val = data["attrs"].get("source")
                if source_val and str(source_val).lower().endswith(".fact"):
                    raise SemanticError(f"Element 'Diagram' '{name}' nie może ładować danych z plików '.fact' (zarezerwowane dla Simulation).")
            elif str(el_type).lower() == "simulation":
                if not parent_type or parent_type != "board":
                    raise SemanticError(f"Element 'Simulation' '{name}' musi mieć rodzica typu 'Board' (atrybut 'parent').")
                source_val = data["attrs"].get("source")
                if not source_val or not str(source_val).lower().endswith(".fact"):
                    raise SemanticError(f"Element 'Simulation' '{name}' wymaga atrybutu 'source' wskazującego na plik '.fact' jako nasiona symulacji.")
            elif str(el_type).lower() == "widget":
                if not parent_type or parent_type != "dashboard":
                    raise SemanticError(f"Element 'Widget' '{name}' musi mieć rodzica typu 'Dashboard' (atrybut 'parent').")

            if source_type == ".view" and str(el_type).lower() == "command":
                # Ensure source_path is a string for basename
                fname = os.path.basename(source_path) if source_path else "unknown"
                raise SemanticError(_("err_command_in_view", name=name, filename=fname))

        b_linter = BusinessLinter(self.logger,
                                  strict_mode=self.context.strict_mode,
                                  mandatory_performer=self.context.mandatory_performer)
        b_violations = b_linter.lint_symbol_table(self.context.symbol_table)

        # Check for Explicit Flow if disallowed (SOTER is declarative and implicit by default)
        if self.context.disallow_explicit_flow or self.context.strict_mode:
            for name, data in self.context.symbol_table.items():
                attrs = data["attrs"]
                semantic_class = attrs.get("class") or attrs.get("type")
                if semantic_class in ["Action", "Activity"]:
                    if "next" in attrs or "previous" in attrs:
                        raise SemanticError(f"[{name}] Explicit control flow ('next:' or 'previous:') is prohibited when 'disallow_explicit_flow' is enabled (or in Strict mode). SOTER is declarative.")

        if b_violations:
            raise SemanticError("\n" + "\n".join(b_violations))

        # Localization of attributes based on CURRENT_LANG
        for name, data in self.context.symbol_table.items():
            localized_attrs = {}
            for key, val in data["attrs"].items():
                if "@" in key:
                    base_key, lang = key.split("@", 1)
                    if lang == CURRENT_LANG:
                        localized_attrs[base_key] = val
            data["attrs"].update(localized_attrs)

        # Interaction & Interaction Correspondence check
        for name, data in self.context.symbol_table.items():
            attrs = data["attrs"]
            is_interaction = str(attrs.get("class", attrs.get("type"))).lower() == "interaction"
            if is_interaction:
                receiver = attrs.get("to") or attrs.get("target") or attrs.get("destination")
                if not receiver:
                    self.context.track_warning(f"Interakcja '{name}' nie posiada zdefiniowanego odbiorcy (atrybut 'to').", self.logger)

                # Check for data consumption in receiver's context
                out_objs = attrs.get("out")
                if out_objs:
                    objs = out_objs if isinstance(out_objs, list) else [out_objs]
                    for obj in objs:
                        # Find if anyone consumes this object
                        consumed = False
                        for other_name, other_data in self.context.symbol_table.items():
                            if other_name == name:
                                continue
                            val_in = other_data["attrs"].get("in")
                            in_list = val_in if isinstance(val_in, list) else ([val_in] if val_in else [])
                            if obj in in_list:
                                consumed = True
                                break
                        if not consumed:
                            self.context.track_warning(f"Obiekt '{obj}' wysłany przez '{name}' nie jest odbierany przez żaden inny proces.", self.logger)
