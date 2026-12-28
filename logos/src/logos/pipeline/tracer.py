import re
import uuid
from typing import Optional, List, Dict

from logos.logger import Logger
from .context import PipelineContext


class LogosTracer:
    def __init__(self, context: PipelineContext, logger: Logger) -> None:
        self.context = context
        self.logger = logger

    def update_source_files(self) -> None:
        if self.context.dry_run:
            self.logger.detail("Dry run active, skipping source file modification in Tracer")
            return

        for abs_path, info in self.context.loaded_file_info.items():
            current_new_uuids = info["new_uuids"]
            # Check if any modification is enabled
            if not self.context.source_uuid_injection and not self.context.source_comment_injection:
                continue

            if not current_new_uuids and not self.context.source_comment_injection:
                 continue

            with open(abs_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            new_lines: List[str] = []
            i = 0
            while i < len(lines):
                line = lines[i]
                canonical_line = None
                if self.context.source_uuid_injection:
                    canonical_line = self._canonicalize_element_line(line, lines, i, current_new_uuids)

                if canonical_line is not None:
                    new_lines.append(canonical_line)
                    i += 1
                    continue

                if self.context.source_comment_injection and self.context.trace_ref_comments:
                    new_lines.append(self._annotate_reference_comment(line))
                else:
                    new_lines.append(line)
                i += 1

            if "".join(new_lines) != "".join(lines):
                with open(abs_path, "w", encoding="utf-8") as f:
                    f.writelines(new_lines)
                self.logger.info(self.logger.t("artifact_modify_save", path=self.logger.format_path(abs_path)))

    def new_uuid(self) -> str:
        return f"u-{uuid.uuid4()}"

    @staticmethod
    def _looks_like_uuid(value: str) -> bool:
        return re.fullmatch(r"(u-)?[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value) is not None

    @staticmethod
    def _find_name_attribute(lines: List[str], start_idx: int, parent_indent: int) -> Optional[str]:
        for j in range(start_idx, len(lines)):
            candidate = lines[j]
            stripped = candidate.strip()
            if not stripped or stripped.startswith("#"):
                continue

            indent = len(candidate) - len(candidate.lstrip(" \t"))
            if indent <= parent_indent:
                break

            name_match = re.match(r'^[ \t]+name:\s*("?)([^"#\n]+)\1\s*(?:#.*)?$', candidate)
            if name_match:
                return name_match.group(2).strip()

        return None

    def _annotate_reference_comment(self, line: str) -> str:
        attr_match = re.match(r"^([ \t]*)([a-zA-Z0-9_@()]+)\s*:\s*([^#\n]+?)(\s*(?:#.*)?)\n?$", line)
        if not attr_match:
            return line

        indent, key, raw_value, comment = attr_match.groups()
        if key == "name":
            return line
        if "# u-uuid =" in comment:
            return line

        value = raw_value.strip()
        if value.startswith("[") or "," in value:
            return line

        if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
            value = value[1:-1]

        target = self.context.symbol_table.get(value)
        if not target:
            return line

        return f"{indent}{key}: {raw_value.rstrip()} # u-uuid = {target['id']}\n"

    def _canonicalize_element_line(self, line: str, lines: List[str], line_idx: int, current_new_uuids: Dict[str, str]) -> Optional[str]:
        match = re.match(r"^([ \t]*)element\b(.*)$", line)
        if not match:
            return None

        indent, rest = match.groups()
        if re.fullmatch(r"\s+u-[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\(\)\s*:?\s*(?:#.*)?\n?", rest):
            return None

        ident_match = re.match(r"\s*([^\s:(#]+)?\s*(?:\(\s*\))?\s*:?\s*(?:#.*)?\n?$", rest)
        if not ident_match:
            return None

        ident = ident_match.group(1)
        semantic_name = self._find_name_attribute(lines, line_idx + 1, len(indent))

        target_uuid = None
        if semantic_name:
            target_uuid = current_new_uuids.get(semantic_name)
            if not target_uuid and semantic_name in self.context.symbol_table:
                target_uuid = self.context.symbol_table[semantic_name]["id"]

        if not target_uuid and ident:
            if self._looks_like_uuid(ident):
                target_uuid = ident if ident.startswith("u-") else f"u-{ident}"
            elif ident in current_new_uuids:
                target_uuid = current_new_uuids[ident]
            elif ident in self.context.symbol_table:
                target_uuid = self.context.symbol_table[ident]["id"]

        if not target_uuid:
            return None

        return f"{indent}element {target_uuid}()\n"
