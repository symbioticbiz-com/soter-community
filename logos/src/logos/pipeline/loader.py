import os
import re
from pathlib import Path
from lark import Lark, Tree
from typing import List, Optional, Any, Dict

import logos.config as config
from logos.config import _
from logos.exceptions import SemanticError, SyntacticError
from logos.parser import grammar, LogosIndenter
from logos.logger import Logger
from .context import PipelineContext, FileInfo, SymbolTableEntry, RelationshipEntry
from .tracer import LogosTracer
from .utils import node_to_str, parse_logos_value

class LogosLoader:
    def __init__(self, context: PipelineContext, logger: Logger) -> None:
        self.context = context
        self.logger = logger
        self.tracer = LogosTracer(context, logger)

    def _candidate_roots(self) -> List[Path]:
        roots = []
        root = self.context.data_root
        if root:
            input_dir = root / "1_input" if (root / "1_input").exists() else root / "input"
            reality_dir = root / "reality"
            roots.extend([
                reality_dir / "models",
                reality_dir / "views",
                reality_dir / "facts",
                reality_dir / "interactions",
                reality_dir / "apis",
                input_dir / "1_models",
                input_dir / "models",
                input_dir / "2_views",
                input_dir / "views",
                input_dir / "3_facts",
                input_dir / "facts",
                input_dir / "4_interactions",
                input_dir / "interactions",
                input_dir / "5_apis",
                input_dir / "api",
                root / "reality" / "models",
                root / "reality" / "views",
                root / "reality" / "facts",
                root / "reality" / "interactions",
                root / "reality" / "apis",
                root / "1_models",
                root / "models",
                root / "2_views",
                root / "views",
                root / "3_facts",
                root / "facts",
                root / "4_interactions",
                root / "interactions",
                root / "5_apis",
                root / "api",
            ])
        roots.extend([
            config.MODELS_DIR,
            config.VIEWS_DIR,
            config.FACTS_DIR,
            config.INTERACTIONS_DIR,
            config.APIS_DIR,
        ])
        return roots

    @staticmethod
    def _append_list_value(existing: Any, parsed_val: Any) -> List[Any]:
        """Append one dash-list entry to whatever the attribute already holds.

        A dash is an explicit list declaration, so unlike a repeated key it is
        not restricted to ``MANY_VALUED_KEYS``. The bare ``key:`` that precedes
        the dashes leaves an empty string behind; that placeholder is replaced
        rather than kept as the first element.
        """
        if isinstance(existing, list):
            existing.append(parsed_val)
            return existing
        if existing is None or existing == "":
            return [parsed_val]
        return [existing, parsed_val]

    def _normalize_value(self, children: Any, key: str) -> Any:
        """Extract and normalise the VALUE token of an attribute or a list item.

        Returns ``(value, value_node)``. Shared by the ``attr_def`` and
        ``list_item`` branches so that both syntaxes obey identical rules for
        comment stripping, Unicode quotes and quoting constraints.
        """
        val = ""
        val_node: Optional[Any] = None
        for c in children:
            if hasattr(c, 'type') and c.type == 'VALUE':
                # Strip comments that might have been included in the VALUE node
                val_raw = str(c).strip()
                if '#' in val_raw:
                    # Simple heuristic: if not fully quoted, strip from the first #
                    if not ((val_raw.startswith('"') and val_raw.endswith('"')) or
                            (val_raw.startswith("'") and val_raw.endswith("'"))):
                        val = val_raw.split('#')[0].strip()
                    else:
                        val = val_raw
                else:
                    val = val_raw
                val_node = c
                break

        # Unicode "smart quotes" check
        smart_quotes = ['“', '”', '‘', '’', '«', '»']
        if any(q in val for q in smart_quotes):
             raise SemanticError(f"Atrybut '{key}' zawiera niedozwolone cudzysłowy Unicode (użyj standardowych ASCII ' lub \")")

        # Linter constraints for quoting
        is_quoted = (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'"))

        if key == "name" and is_quoted:
            raise SemanticError(_("err_attr_name_quoted", value=val))

        # Keys that MUST be quoted
        needs_quotes = key in ["description", "title", "label"] or key.startswith("description@") or key.startswith("title@") or key.startswith("label@")

        if needs_quotes:
             if not is_quoted:
                 raise SemanticError(_("err_attr_must_be_quoted", key=key, value=val))
             val = val[1:-1]
        elif is_quoted:
             # Strip quotes from other fields if present and matched
             val = val[1:-1]
        return val, val_node

    def load_recursive(self, filepath: str, loaded_files: Optional[List[str]] = None) -> None:
        if loaded_files is None:
            loaded_files = []

        input_path = Path(filepath)
        if not input_path.exists():
            if not input_path.is_absolute():
                for root in self._candidate_roots():
                    candidate = root / filepath
                    if candidate.exists():
                        input_path = candidate
                        break

            if not input_path.exists():
                base = os.path.dirname(loaded_files[-1]) if loaded_files else "root"
                raise SemanticError(_("include_not_found", file=filepath, base=base))

        abs_path = str(input_path.resolve())
        self.context.file_types[abs_path] = input_path.suffix.lower()
        if not self.context.file_deps.has_node(abs_path):
            self.context.file_deps.add_node(abs_path)

        if loaded_files:
            parent_file = loaded_files[-1]
            self.context.file_deps.add_edge(parent_file, abs_path)

        if abs_path in loaded_files:
            raise SemanticError(_("include_cycle", file=filepath))

        if abs_path in self.context.loaded_file_info:
            return  # Global include guard: already loaded

        self.context.loaded_file_info[abs_path] = FileInfo(
            new_uuids={},
            has_header=False,
            top_level_entity=None
        )

        loaded_files.append(abs_path)

        with open(input_path, 'r', encoding='utf-8') as f:
            self.logger.info(f"  {_('step_word', lang=self.logger.lang)} 1: {_('logger_reading', filename=self.logger.format_path(abs_path), lang=self.logger.lang)}")
            lines = f.readlines()
            text = "".join(lines)
            if not text.endswith('\n'):
                text += '\n'

        has_soter_header = False
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                continue
            if stripped.lower() == "soter v1":
                has_soter_header = True
                self.logger.detail(f"Detected valid SOTER v1 header in {self.logger.format_path(abs_path)}")
                break
            else:
                raise SyntacticError(_("header_missing", filename=filepath))

        # Strip leading comments and newlines before header for Lark parsing
        header_pos = re.search(r'(?i)\bsoter\s+v1\b', text)
        if header_pos:
            text = text[header_pos.start():]

        try:
            parser = Lark(grammar, parser='lalr', postlex=LogosIndenter(), start='start', propagate_positions=True)
            tree = parser.parse(text)
        except Exception as e:
            raise SyntacticError(f"In {self.logger.format_path(abs_path)}: {str(e)}")

        current_new_uuids: Dict[str, str] = {}
        self.context.loaded_file_info[abs_path]['new_uuids'] = current_new_uuids
        self.context.loaded_file_info[abs_path]['has_header'] = has_soter_header

        # 1. Aliases
        for alias_item in tree.find_data('alias_def'):
            src = node_to_str(alias_item.children[0])
            dst = node_to_str(alias_item.children[2])
            if not src or not dst:
                 continue

            if src.startswith('"') or src.startswith("'"):
                src = src[1:-1]

            if not src or not dst:
                 continue
            if not re.match(r'^[A-Za-z0-9][a-zA-Z0-9.\-_]*$', dst): # More liberal alias name check
                raise SemanticError(_("err_alias_format", name=dst))
            if dst in self.context.aliases and self.context.aliases[dst] != src:
                raise SemanticError(_("err_id_used_as_alias", name=dst))
            self.context.aliases[dst] = src

        # 2. Includes
        for inc in tree.find_data('include_def'):
            inc_file = str(inc.children[1])[1:-1]
            if abs_path.endswith(".model") and inc_file.endswith(".view"):
                raise SemanticError(_("err_ontology_view_include", filename=inc_file))

            base_dir = os.path.dirname(abs_path)
            candidate_rel = os.path.join(base_dir, inc_file)

            if os.path.exists(candidate_rel):
                self.load_recursive(candidate_rel, loaded_files)
            else:
                # Fallback to global search (candidate roots)
                self.load_recursive(inc_file, loaded_files)

        # 3. Unified Element Registration (V2)
        def process_element(node: Any, p_id: Optional[str] = None) -> None:
            source_ext = input_path.suffix.lower()
            id_node: Optional[Any] = None
            legacy_ident: Optional[str] = None
            for child in node.children:
                if hasattr(child, 'data') and child.data == 'element_head':
                    for grandchild in child.children:
                        if hasattr(grandchild, 'data') and grandchild.data == 'element_id':
                            id_node = grandchild
                            break
                    break

            if id_node:
                legacy_ident = node_to_str(id_node)

            name: Optional[str] = None
            if legacy_ident and not re.match(r'^(u-)?[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$', legacy_ident):
                if not self.context.auto_uuid:
                    raise SemanticError(_("err_model_invalid_uuid", name=legacy_ident, filename=os.path.basename(abs_path)))
                name = legacy_ident

            block_node: Optional[Any] = None
            for child in node.children:
                if hasattr(child, 'data') and child.data == 'block':
                    block_node = child
                    break

            attrs: Dict[str, Any] = {}
            if block_node:
                # Tracks the attribute a dash-list belongs to. Reset by anything
                # that is neither an attribute nor a list item, so a list can
                # never attach itself across a nested element definition.
                last_key: Optional[str] = None

                for item in block_node.children:
                    if not hasattr(item, 'data') or item.data != 'indent_item' or not item.children:
                        continue

                    child_item = item.children[0]
                    item_kind = getattr(child_item, 'data', None)

                    if item_kind == 'list_item':
                        if last_key is None:
                            raise SemanticError(
                                f"Pozycja listy ('- ...') bez poprzedzającego atrybutu "
                                f"w pliku {os.path.basename(abs_path)}"
                            )

                        item_val, _unused = self._normalize_value(child_item.children, last_key)
                        attrs[last_key] = self._append_list_value(attrs.get(last_key), parse_logos_value(item_val))
                        continue

                    if item_kind != 'attr_def':
                         last_key = None
                         continue

                    attr = child_item
                    key = self.context.normalize_key(str(attr.children[0]))
                    last_key = key
                    val, val_node = self._normalize_value(attr.children, key)

                    # Recursive load for source/model (only if it looks like a filename)
                    if key in ["source", "model"] and not hasattr(val_node, 'data'):
                        inc_file = val.strip()
                        if inc_file.endswith(".model") or inc_file.endswith(".view"):
                            if abs_path.endswith(".model") and inc_file.endswith(".view"):
                                raise SemanticError(_("err_ontology_view_source", filename=inc_file))

                            base_dir = os.path.dirname(abs_path)
                            candidate_rel = os.path.join(base_dir, inc_file)

                            if os.path.exists(candidate_rel):
                                self.load_recursive(candidate_rel, loaded_files)
                            else:
                                # Fallback to global search (candidate roots)
                                self.load_recursive(inc_file, loaded_files)

                    parsed_val = parse_logos_value(val)
                    if key == "name":
                        name = str(parsed_val) if parsed_val else None

                    if key in attrs:
                        MANY_VALUED_KEYS = {"in", "out", "use", "consume", "produce", "receives", "gives", "equipment", "operator", "focus", "tag"}
                        if key in MANY_VALUED_KEYS:
                            existing = attrs[key]
                            if not isinstance(existing, list):
                                attrs[key] = [existing, parsed_val]
                            else:
                                existing.append(parsed_val)
                        else:
                            raise SemanticError(_("err_duplicate_attribute", key=key, name=name or "unnamed"))
                    else:
                        attrs[key] = parsed_val

                    # Dash list indented *under* the key, rather than at the same
                    # level. The grammar attaches it to the attribute, so it is
                    # unambiguous which key it belongs to.
                    for sub in attr.children:
                        if getattr(sub, 'data', None) != 'list_block':
                            continue
                        for list_node in sub.children:
                            if getattr(list_node, 'data', None) != 'list_item':
                                continue
                            item_val, _unused = self._normalize_value(list_node.children, key)
                            attrs[key] = self._append_list_value(attrs.get(key), parse_logos_value(item_val))

            if source_ext == ".model":
                required = [field for field in ("class", "name", "type") if field not in attrs]
                if required:
                    raise SemanticError(_("err_model_missing_attrs", name=name or legacy_ident or "unnamed", filename=os.path.basename(abs_path), fields=", ".join(required)))

                model_class = str(attrs["class"])
                if model_class not in {"Subject", "Object", "Action"}:
                    raise SemanticError(_("err_model_invalid_class", name=str(attrs["name"]), filename=os.path.basename(abs_path), value=model_class))

                model_ident_re = re.compile(r'^[A-Z][A-Za-z0-9]*$')
                if not model_ident_re.fullmatch(str(attrs["name"])):
                    raise SemanticError(_("err_model_invalid_name", name=str(attrs["name"]), filename=os.path.basename(abs_path), value=str(attrs["name"])))
                if not model_ident_re.fullmatch(str(attrs["type"])):
                    raise SemanticError(_("err_model_invalid_type", name=str(attrs["name"]), filename=os.path.basename(abs_path), value=str(attrs["type"])))
            else:
                if "type" not in attrs:
                    if self.context.strict_mode or self.context.mandatory_type:
                        raise SemanticError(_("err_missing_type_attr", name=name or 'unnamed', filename=os.path.basename(abs_path)))

            semantic_kind = self.context.normalize_key(str(attrs.get('class') or attrs.get('type', 'Unknown'))).lower()

            # Enforce single Board/Dashboard per file
            if source_ext == ".view" and semantic_kind in ["board", "dashboard"]:
                file_info = self.context.loaded_file_info.get(abs_path)
                if file_info:
                    already_has = file_info.get('top_level_entity')
                    if already_has:
                        raise SemanticError(f"Plik '{os.path.basename(abs_path)}' może zawierać tylko jeden element typu 'Board' lub 'Dashboard'. Znaleziono już: '{already_has}'.")
                    file_info['top_level_entity'] = name or semantic_kind

            # Handle explicit parent attribute
            if 'parent' in attrs:
                p_id = str(attrs['parent'])

            if not name:
                name = f"Anonymous_{semantic_kind}_{self.tracer.new_uuid().removeprefix('u-')[:8]}"

            if name in self.context.aliases:
                raise SemanticError(_("err_id_used_as_alias", name=name))

            raw_uuid: Optional[str] = None
            if id_node:
                child0 = id_node.children[0] if hasattr(id_node, 'children') and id_node.children else id_node
                if hasattr(child0, 'type') and child0.type == 'UUID_STRING':
                    raw_uuid = str(child0)

            if not raw_uuid:
                raw_uuid = self.tracer.new_uuid()
                if name:
                    current_new_uuids[name] = raw_uuid
                if legacy_ident and legacy_ident != name:
                    current_new_uuids[legacy_ident] = raw_uuid

            # Rule: UUID must be unique among definitions
            if raw_uuid in self.context.defined_uuids:
                raise SemanticError(_("err_duplicate_uuid", uuid=raw_uuid, name=name))

            self.context.defined_uuids.add(str(raw_uuid))

            self.context.symbol_table[name] = SymbolTableEntry(
                id=str(raw_uuid),
                parent_id=p_id,
                is_gateway=semantic_kind in ["decision", "xor", "and", "or"],
                attrs=attrs,
                line=node.meta.line if hasattr(node, 'meta') else None
            )
            self.context.uuid_to_name[str(raw_uuid)] = name
            self.context.element_sources[name] = abs_path

            # Jeśli element miał czytelny ID (legacy_ident) inny od atrybutu name,
            # zarejestruj go jako alias, żeby resolver w graph.py mógł go znaleźć.
            # Przykład: element u-zarzad() + name: Zarzad → alias u-zarzad → Zarzad
            if legacy_ident and legacy_ident != name:
                if legacy_ident not in self.context.aliases:
                    self.context.aliases[legacy_ident] = name

            RELATIONSHIP_TYPES = {"relationship", "association", "message", "sequence", "communication", "flow", "succession"}
            if semantic_kind in RELATIONSHIP_TYPES or ('source' in attrs and 'target' in attrs):
                u_val = str(attrs.get('source', ''))
                v_val = str(attrs.get('target', ''))
                if u_val and v_val:
                    self.context.relationships.append(RelationshipEntry(
                        u=u_val,
                        v=v_val,
                        type=str(attrs.get('rel_type')) if attrs.get('rel_type') else semantic_kind,
                        attrs=attrs,
                        id=str(raw_uuid)
                    ))
            if semantic_kind == "view":
                self.context.views.append(name)

            if block_node:
                for item in block_node.children:
                    if hasattr(item, 'data') and item.data == 'indent_item' and item.children:
                        child_el = item.children[0]
                        if hasattr(child_el, 'data') and child_el.data == 'element_def':
                            if source_ext == ".model":
                                raise SemanticError(_("err_model_nested_elements", name=name, filename=os.path.basename(abs_path)))
                            process_element(child_el, p_id=name or str(raw_uuid))

        for stmt in tree.children:
            if isinstance(stmt, Tree) and stmt.data == 'statement' and stmt.children:
                node = stmt.children[0]
                if isinstance(node, Tree) and node.data == 'element_def':
                    process_element(node)

        loaded_files.pop()
