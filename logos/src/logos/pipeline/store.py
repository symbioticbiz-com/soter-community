import sqlite3
import shutil
import os
import json
import hashlib
from pathlib import Path
from .context import PipelineContext
from logos.logger import Logger

class LogosStore:
    def __init__(self, context: PipelineContext, logger: Logger) -> None:
        self.context = context
        self.logger = logger

    def materialize_sqlite(self) -> None:
        if not self.context.save_sqlite or self.context.dry_run:
            self.logger.detail(f"Skipping SQLite materialization: save_sqlite={self.context.save_sqlite}, dry_run={self.context.dry_run}")
            return

        if not self.context.out_dir or not self.context.base_name:
            self.logger.warning("Skipping SQLite materialization: out_dir or base_name not set")
            return

        db_dir = self.context.out_dir / "3_databases" if (self.context.out_dir / "3_databases").exists() else self.context.out_dir / "databases"
        db_dir.mkdir(parents=True, exist_ok=True)

        # Hashing and conditional materialization
        candidate_paths = list(self.context.loaded_file_info.keys())
        if not candidate_paths and self.context.entry_file:
            candidate_paths = [self.context.entry_file]

        allowed_extensions = {'.model', '.view', '.fact', '.interaction', '.api'}
        source_paths = []
        for p in candidate_paths:
            if p:
                path_obj = Path(p).resolve()
                if path_obj.suffix in allowed_extensions and path_obj.is_file():
                    source_paths.append(path_obj)

        use_hashing = len(source_paths) > 0
        db_path = None
        sha_path = None
        sha_content = ""

        if use_hashing:
            # Sort source paths alphabetically to ensure deterministic hash/file format
            sorted_source_paths = sorted(
                source_paths,
                key=lambda p: str(p.relative_to(self.context.data_root.resolve())) if self.context.data_root else str(p)
            )
            for path_obj in sorted_source_paths:
                h = hashlib.sha256()
                try:
                    with open(path_obj, "rb") as f:
                        while True:
                            chunk = f.read(65536)
                            if not chunk:
                                break
                            h.update(chunk)
                    file_hash = h.hexdigest()
                except Exception as e:
                    self.logger.warning(f"Failed to read file {path_obj} for hashing: {e}")
                    use_hashing = False
                    break

                if self.context.data_root:
                    try:
                        rel_path = path_obj.relative_to(self.context.data_root.resolve())
                    except ValueError:
                        rel_path = path_obj
                else:
                    rel_path = path_obj
                rel_str = str(rel_path).replace("\\", "/")
                sha_content += f"{file_hash}  {rel_str}\n"

        if use_hashing:
            combined_hash = hashlib.sha256(sha_content.encode("utf-8")).hexdigest()[:16]
            db_path = db_dir / f"{self.context.base_name}.{combined_hash}.sqlite3"
            sha_path = db_dir / f"{self.context.base_name}.sha"

            if sha_path.exists() and db_path.exists():
                try:
                    with open(sha_path, "r", encoding="utf-8") as f:
                        existing_sha_content = f.read()
                    if existing_sha_content == sha_content:
                        self.logger.info(f"Skipping SQLite materialization for model '{self.context.base_name}': source files unchanged (matching .sha)")
                        return
                except Exception as e:
                    self.logger.warning(f"Failed to read existing .sha file: {e}")

            # Clean up old databases
            for old_db in db_dir.glob(f"{self.context.base_name}.*.sqlite3"):
                try:
                    old_db.unlink()
                    self.logger.detail(f"Deleted old SQLite database {old_db}")
                except Exception as e:
                    self.logger.warning(f"Failed to delete old SQLite database {old_db}: {e}")

            legacy_db = db_dir / f"{self.context.base_name}.sqlite3"
            if legacy_db.exists():
                try:
                    legacy_db.unlink()
                    self.logger.detail(f"Deleted legacy SQLite database {legacy_db}")
                except Exception as e:
                    self.logger.warning(f"Failed to delete legacy SQLite database {legacy_db}: {e}")
        else:
            db_path = db_dir / f"{self.context.base_name}.sqlite3"

        self.logger.detail(f"Materializing SQL ontology to {self.logger.format_path(db_path)}...")
        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        c.execute("DROP TABLE IF EXISTS elements")
        c.execute("DROP TABLE IF EXISTS attributes")
        c.execute("CREATE TABLE elements (name TEXT, uuid TEXT, type TEXT, is_gateway INTEGER)")
        c.execute("CREATE TABLE attributes (element_uuid TEXT, key TEXT, value TEXT)")

        for name, data in self.context.symbol_table.items():
            uuid_str = data['id']
            display_name = str(data['attrs'].get('name', name))
            c.execute("INSERT INTO elements VALUES (?, ?, ?, ?)",
                      (display_name, uuid_str, str(data['attrs'].get('type', 'Unknown')),
                       1 if data['is_gateway'] else 0))
            for key, value in data['attrs'].items():
                if key == 'type':
                    continue
                vals = value if isinstance(value, list) else [value]
                for v in vals:
                    c.execute("INSERT INTO attributes VALUES (?, ?, ?)",
                              (uuid_str, key, str(v)))
        conn.commit()
        conn.close()

        if use_hashing and sha_path:
            try:
                with open(sha_path, "w", encoding="utf-8") as f:
                    f.write(sha_content)
                self.logger.detail(f"Saved SHA catalog to {self.logger.format_path(sha_path)}")
            except Exception as e:
                self.logger.warning(f"Failed to write .sha file: {e}")

        self.logger.info(self.logger.t("artifact_save", path=self.logger.format_path(db_path)))

    def materialize_kuzu(self) -> None:
        if not self.context.save_kuzu or self.context.dry_run:
            self.logger.detail(f"Skipping Kuzu materialization: save_kuzu={self.context.save_kuzu}, dry_run={self.context.dry_run}")
            return

        if not self.context.out_dir or not self.context.base_name:
            self.logger.warning("Skipping Kuzu materialization: out_dir or base_name not set")
            return

        try:
            import kuzu # type: ignore
            db_dir = self.context.out_dir / "3_databases" if (self.context.out_dir / "3_databases").exists() else self.context.out_dir / "databases"
            kuzu_dir = db_dir / f"{self.context.base_name}.kuzu"
            kuzu_dir.parent.mkdir(parents=True, exist_ok=True)
            self.logger.detail(f"Materializing Graph ontology to {self.logger.format_path(kuzu_dir)}...")
            if kuzu_dir.exists():
                shutil.rmtree(kuzu_dir, ignore_errors=True)

            db_kuzu = kuzu.Database(str(kuzu_dir))
            conn_kuzu = kuzu.Connection(db_kuzu)

            # Robust cleanup: try to drop tables in correct order (edges first)
            for tbl in ["SoterRelation", "SoterIncludes", "SoterElement", "SoterFile"]:
                try:
                    conn_kuzu.execute(f"DROP TABLE {tbl}")
                except Exception:
                    pass

            # Create schema with more specific names
            conn_kuzu.execute("CREATE NODE TABLE SoterElement(uuid STRING, name STRING, type STRING, PRIMARY KEY (uuid))")
            conn_kuzu.execute("CREATE NODE TABLE SoterFile(path STRING, name STRING, type STRING, PRIMARY KEY (path))")
            conn_kuzu.execute("CREATE REL TABLE SoterRelation(FROM SoterElement TO SoterElement, type STRING, carries STRING, generates STRING)")
            conn_kuzu.execute("CREATE REL TABLE SoterIncludes(FROM SoterFile TO SoterFile)")

            for name, data in self.context.symbol_table.items():
                uuid_str = data['id']
                safe_name = (str(data['attrs'].get('name', name)) or '').replace("'", "\\'")
                safe_type = (str(data['attrs'].get('type', 'Unknown'))).replace("'", "\\'")
                conn_kuzu.execute(f"CREATE (e:SoterElement {{uuid: '{uuid_str}', name: '{safe_name}', type: '{safe_type}'}})")

            for u, v, g_data in self.context.G.edges(data=True):
                r_type = (str(g_data.get('type') or 'unknown')).replace("'", "\\'")
                if u in self.context.symbol_table and v in self.context.symbol_table:
                    uuid_u, uuid_v = self.context.symbol_table[u]['id'], self.context.symbol_table[v]['id']
                    conn_kuzu.execute(f"MATCH (a:SoterElement), (b:SoterElement) WHERE a.uuid='{uuid_u}' AND b.uuid='{uuid_v}' "
                                    f"CREATE (a)-[:SoterRelation {{type: '{r_type}', carries: '', generates: ''}}]->(b)")

            # Materialize Files
            for node in self.context.file_deps.nodes():
                safe_path = str(node).replace("'", "\\'")
                safe_fname = os.path.basename(str(node)).replace("'", "\\'")
                safe_ftype = str(self.context.file_types.get(str(node), "unknown")).replace("'", "\\'")
                conn_kuzu.execute(f"CREATE (f:SoterFile {{path: '{safe_path}', name: '{safe_fname}', type: '{safe_ftype}'}})")

            for u, v in self.context.file_deps.edges():
                safe_u = str(u).replace("'", "\\'")
                safe_v = str(v).replace("'", "\\'")
                conn_kuzu.execute(f"MATCH (a:SoterFile), (b:SoterFile) WHERE a.path='{safe_u}' AND b.path='{safe_v}' "
                                f"CREATE (a)-[:SoterIncludes]->(b)")
            self.logger.info(self.logger.t("artifact_save", path=self.logger.format_path(kuzu_dir)))
            self.logger.step_success()
        except Exception as e:
            # Kuzu might not be installed or other DB issues
            self.logger.warning(f"Kuzu materialization failed: {e}")

    def materialize_json(self) -> None:
        if not self.context.save_json or self.context.dry_run:
            self.logger.detail(f"Skipping JSON materialization: save_json={self.context.save_json}, dry_run={self.context.dry_run}")
            return

        if not self.context.out_dir or not self.context.base_name:
            self.logger.warning("Skipping JSON materialization: out_dir or base_name not set")
            return

        # 1. Elements and their attributes
        elements = []
        for name, data in self.context.symbol_table.items():
            elements.append({
                "id": data['id'],
                "name": data['attrs'].get('name', name),
                "type": data['attrs'].get('type', 'Unknown'),
                "attributes": data['attrs']
            })

        # 2. Relationships (Edges from context.G)
        edges = []
        for u, v, g_data in self.context.G.edges(data=True):
            if u in self.context.symbol_table and v in self.context.symbol_table:
                edges.append({
                    "source": self.context.symbol_table[u]['id'],
                    "target": self.context.symbol_table[v]['id'],
                    "type": g_data.get('type', 'dependency'),
                    "metadata": g_data
                })

        output = {
            "version": "1.1.0",
            "metadata": {
                "base_name": self.context.base_name,
                "timestamp": self.context.timestamp or "STABLE"
            },
            "elements": elements,
            "edges": edges
        }

        json_path = self.context.out_dir / f"{self.context.base_name}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2)
        self.logger.info(self.logger.t("artifact_save", path=self.logger.format_path(json_path)))
