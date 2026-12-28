import re
import datetime
import os
from .context import PipelineContext
from .utils import get_git_commit_hash

class LogosProvenance:
    def __init__(self, context: PipelineContext, logger):
        self.context = context
        self.logger = logger

    def update_source_files(self):
        if self.context.dry_run:
            self.logger.detail("Dry run active, skipping provenance update")
            return

        # Pre-calculate current values
        pipeline_result = "warnings" if self.context.had_warnings else "pass"
        compiler_hash = get_git_commit_hash()

        write_hash = self.context.source_commit_info and self.context.commit_hash_mode != "ignore"
        write_result = self.context.run_result_info and self.context.processing_result_mode != "ignore"

        # Both disabled: don't go silent on provenance, just stop writing it
        # into tracked source files — log one line per file to the run log
        # (6_logs/main.log) instead, so commit/result history moves to
        # per-run history rather than mutating .model files on every run.
        if not write_hash and not write_result:
            for abs_path in self.context.loaded_file_info.keys():
                if not os.path.exists(abs_path):
                    continue
                self.logger.info(self.logger.t(
                    "provenance_log_entry",
                    path=self.logger.format_path(abs_path),
                    commit=compiler_hash,
                    result=pipeline_result,
                ))
            return

        for abs_path in self.context.loaded_file_info.keys():
            if not os.path.exists(abs_path):
                continue

            try:
                with open(abs_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()

                # Search for existing provenance line and header
                prov_line_idx = -1
                header_line_idx = -1
                existing_hash = None
                existing_result = None

                # We check the first few lines
                for idx, line in enumerate(lines[:10]):
                    stripped = line.strip().lower()
                    if stripped == "soter v1":
                        header_line_idx = idx
                    if line.startswith("# soter commit:"):
                        prov_line_idx = idx
                        # Parse existing values if any
                        match = re.search(r"commit: ([^, \n]+)", line)
                        if match:
                            existing_hash = match.group(1)
                        match = re.search(r"result: ([^ \n)]+)", line)
                        if match:
                            existing_result = match.group(1)
                        if header_line_idx != -1:
                            break # Found both

                # Determine new values
                final_hash = compiler_hash if write_hash else existing_hash
                final_result = pipeline_result if write_result else existing_result

                if not final_hash and not final_result:
                    continue # Nothing to write

                # Construct the new line
                parts = []
                if final_hash:
                    parts.append(f"commit: {final_hash}")
                if final_result:
                    parts.append(f"result: {final_result}")

                new_prov_line = "# soter " + ", ".join(parts) + f" ({datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')})\n"

                # Update or Insert
                if prov_line_idx != -1:
                    lines.pop(prov_line_idx)
                    # Adjust header_line_idx if it was after the removed line
                    if header_line_idx != -1 and header_line_idx > prov_line_idx:
                        header_line_idx -= 1

                # Insert after header or at top
                insert_idx = header_line_idx + 1 if header_line_idx != -1 else 0
                lines.insert(insert_idx, new_prov_line)

                # Save back to file
                with open(abs_path, 'w', encoding='utf-8') as f:
                    f.writelines(lines)

                self.logger.info(self.logger.t("artifact_modify_save", path=self.logger.format_path(abs_path)))

            except Exception as e:
                self.logger.warning(f"Failed to update provenance in {abs_path}: {e}")
