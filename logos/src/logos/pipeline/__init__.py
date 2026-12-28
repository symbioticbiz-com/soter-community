import datetime
from pathlib import Path
from typing import List, Optional, Any

import logos.config as config
from logos.config import TIMESTAMP_FORMAT
from logos.logger import Logger
from logos.exceptions import LogosError
from .context import PipelineContext, SymbolTableEntry as SymbolTableEntry
try:
    from t12r import (
        resolve_standard_from_symbol_table,
        get_standard_config,
        get_projector_info,
    )
except ImportError:
    resolve_standard_from_symbol_table = None  # type: ignore[assignment]
    get_standard_config = None  # type: ignore[assignment]
    get_projector_info = None  # type: ignore[assignment]
from .loader import LogosLoader
from .tracer import LogosTracer
from .validator import LogosValidator
from .graph import LogosGraphBuilder
from .store import LogosStore
from .provenance import LogosProvenance


def _resolve_entry_path(entry_file: str) -> Path:
    input_path = Path(entry_file)
    if input_path.exists() or input_path.is_absolute():
        return input_path

    for root in (
        config.MODELS_DIR,
        config.VIEWS_DIR,
        config.FACTS_DIR,
        config.INTERACTIONS_DIR,
        config.APIS_DIR,
    ):
        candidate = root / entry_file
        if candidate.exists():
            return candidate

    return input_path


def _resolve_data_root(entry_path: Path) -> Path:
    inferred = config.infer_data_root_from_entry(entry_path)
    if inferred is not None:
        return inferred
    return config.DATA_ROOT


def _is_timestamped_run_dir(path: Path) -> bool:
    if not path.is_dir():
        return False
    try:
        datetime.datetime.strptime(path.name, TIMESTAMP_FORMAT)
        return True
    except ValueError:
        return False


def _collect_generated_artifacts(out_dir: Path, *, timestamped_run: bool) -> List[Path]:
    artifacts: List[Path] = []
    if not out_dir.exists():
        return artifacts

    for path in sorted(out_dir.iterdir()):
        if path.name in ("main.log", "run.log"):
            continue
        if not timestamped_run and _is_timestamped_run_dir(path):
            continue
        artifacts.append(path)
    return artifacts







def run_pipeline(
    entry_file: str,
    projector: Optional[str] = None,
    output_format: Optional[str] = None,
    logger: Optional[Logger] = None,
    commit_hash_mode: Optional[str] = None,
    processing_result_mode: Optional[str] = None,
    trace_ref_comments: Optional[bool] = None,
    lint_enabled: Optional[bool] = None,
    strict_mode: Optional[bool] = None,
    mandatory_type: Optional[bool] = None,
    mandatory_performer: Optional[bool] = None,
    disallow_explicit_flow: Optional[bool] = None,
    auto_uuid: Optional[bool] = None,
    dry_run: bool = False,
    save_final: Optional[bool] = None,
    save_sqlite: Optional[bool] = None,
    save_kuzu: Optional[bool] = None,
    save_json: Optional[bool] = None,
    save_manifest: Optional[bool] = None,
    save_element_hierarchy: Optional[bool] = None,
    source_uuid_injection: Optional[bool] = None,
    source_commit_info: Optional[bool] = None,
    run_result_info: Optional[bool] = None,
    source_comment_injection: Optional[bool] = None,
    source_beautification: Optional[bool] = None,
    bpmn_graphviz_layout: Optional[bool] = None
) -> bool:
    if logger is None:
        logger = Logger()

    if entry_file.endswith(".interaction"):
        projector = "interaction"
        output_format = "interaction"

    # Fetch defaults from configuration cascade
    def c(key: str, default: Any) -> Any:
        return config.get_config_value(key, default)

    context = PipelineContext(
        entry_file=entry_file,
        projector=projector or c("projector", None),
        output_format=output_format or c("output_format", "svg"),
        commit_hash_mode=commit_hash_mode or c("commit_hash_mode", "insert"),
        processing_result_mode=processing_result_mode or c("processing_result_mode", "add"),
        trace_ref_comments=trace_ref_comments if trace_ref_comments is not None else c("trace_ref_comments", False),
        lint_enabled=lint_enabled if lint_enabled is not None else c("lint_enabled", True),
        strict_mode=strict_mode if strict_mode is not None else c("strict_mode", False),
        mandatory_type=mandatory_type if mandatory_type is not None else c("mandatory_type", True),
        mandatory_performer=mandatory_performer if mandatory_performer is not None else c("mandatory_performer", True),
        disallow_explicit_flow=disallow_explicit_flow if disallow_explicit_flow is not None else (config.get_config_value("disallow_explicit_flow", "false") == "true"),
        auto_uuid=auto_uuid if auto_uuid is not None else c("auto_uuid", True),
        dry_run=dry_run,
        save_final=save_final if save_final is not None else c("save_final", True),
        save_sqlite=save_sqlite if save_sqlite is not None else c("save_sqlite", True),
        save_kuzu=save_kuzu if save_kuzu is not None else c("save_kuzu", True),
        save_json=save_json if save_json is not None else c("save_json", True),
        save_manifest=save_manifest if save_manifest is not None else c("save_manifest", True),
        save_element_hierarchy=save_element_hierarchy if save_element_hierarchy is not None else c("save_element_hierarchy", True),
        source_uuid_injection=source_uuid_injection if source_uuid_injection is not None else c("source_uuid_injection", True),
        source_commit_info=source_commit_info if source_commit_info is not None else c("source_commit_info", True),
        run_result_info=run_result_info if run_result_info is not None else c("run_result_info", True),
        source_comment_injection=source_comment_injection if source_comment_injection is not None else c("source_comment_injection", True),
        source_beautification=source_beautification if source_beautification is not None else c("source_beautification", True),
        bpmn_graphviz_layout=bpmn_graphviz_layout if bpmn_graphviz_layout is not None else (config.get_config_value("bpmn_graphviz_layout", "false") == "true")
    )

    # Track overrides
    if projector is not None:
        context.overrides.add("projector")
    if output_format is not None:
        context.overrides.add("output_format")
    if save_final is not None:
        context.overrides.add("save_final")
    if save_sqlite is not None:
        context.overrides.add("save_sqlite")
    if save_kuzu is not None:
        context.overrides.add("save_kuzu")
    if save_json is not None:
        context.overrides.add("save_json")
    if save_manifest is not None:
        context.overrides.add("save_manifest")
    if save_element_hierarchy is not None:
        context.overrides.add("save_element_hierarchy")

    # Setup output directory
    input_path = _resolve_entry_path(entry_file).resolve()
    context.base_name = input_path.stem

    # 1. Identify the local "data root" (the project folder like workspace/projectName)
    data_root = config.infer_data_root_from_entry(input_path)
    if not data_root:
        data_root = input_path.parent
    context.data_root = data_root

    # 2. Setup output directory (out_base)
    # Changed: Output now goes to output/ subdirectory of project directory (data_root)
    # This ensures Ledger is per-tenant but ignored by Git (via workspace/*/output/)
    context.out_dir = data_root / "2_output" if (data_root / "2_output").exists() else data_root / "output"
    context.timestamp = None

    if context.out_dir:
        context.out_dir.mkdir(parents=True, exist_ok=True)
        # Fix: Logger initialized with log_file=True already converted it to Path("soter.log")
        if not context.dry_run and hasattr(logger, 'log_file') and (logger.log_file is True or (logger.log_file and str(logger.log_file).endswith("main.log"))):
            log_dir = context.out_dir / "6_logs" if (context.out_dir / "6_logs").exists() else context.out_dir
            logger.log_file = log_dir / "main.log"
        elif context.dry_run:
            logger.log_file = None # Disable file logging in dry run

    # Set data_root on logger for format_path helper if not already set
    if not logger.data_root:
        logger.data_root = data_root

    logger.info(logger.t("pipeline_start", filename=logger.format_path(input_path)))

    step_idx = 0

    # Step 0: Style Check (LogosLint)
    logger.step_start(step_idx, logger.t("step_0"))
    validator = LogosValidator(context, logger)
    validator.run_lint()
    logger.step_success()
    step_idx += 1

    # Step 1: Loading
    logger.step_start(step_idx, logger.t("step_1", filename=logger.format_path(input_path)))
    loader = LogosLoader(context, logger)
    loader.load_recursive(entry_file)

    # Optional SOTER analytics dependency export (no-op in standalone logos)
    try:
        from analytics.projections.dependency import project_dependency_graph
    except ImportError:
        project_dependency_graph = None
    if project_dependency_graph is not None:
        project_dependency_graph(context, logger)

    logger.step_success()
    step_idx += 1

    # Step 2: Parse (Lark)
    logger.step_start(step_idx, logger.t("step_2"))
    logger.detail("Converting AST to internal model representation...")
    logger.step_success()
    step_idx += 1

    # Step 3: Semantic Validation
    logger.step_start(step_idx, logger.t("step_3"))
    validator.validate_semantics()
    logger.step_success()
    step_idx += 1

    # Step 3.1: Resolution of Pipeline Settings from View/Model
    v_attrs = resolve_standard_from_symbol_table(context.symbol_table) if resolve_standard_from_symbol_table else {}
    std_name = v_attrs.get("standard")
    std_ver = v_attrs.get("version")
    std_config = {}

    # Cascade level: .view/.model attributes override defaults (unless overridden by CLI/UI)
    # NOTE: projector is NOT read from .view — it is always resolved from standards.json.

    if v_attrs.get("format") and "output_format" not in context.overrides:
        fmt = v_attrs['format'].lower()
        if fmt == "none":
            fmt = "native"
        logger.info(f"Overriding output_format to '{fmt}' based on element attribute")
        context.output_format = fmt

    if v_attrs.get("save_sqlite") is not None and "save_sqlite" not in context.overrides:
        context.save_sqlite = v_attrs["save_sqlite"]
    if v_attrs.get("save_kuzu") is not None and "save_kuzu" not in context.overrides:
        context.save_kuzu = v_attrs["save_kuzu"]
    if v_attrs.get("save_json") is not None and "save_json" not in context.overrides:
        context.save_json = v_attrs["save_json"]
    if v_attrs.get("save_final") is not None and "save_final" not in context.overrides:
        context.save_final = v_attrs["save_final"]
    if v_attrs.get("save_manifest") is not None and "save_manifest" not in context.overrides:
        context.save_manifest = v_attrs["save_manifest"]
    if v_attrs.get("save_element_hierarchy") is not None and "save_element_hierarchy" not in context.overrides:
        context.save_element_hierarchy = v_attrs["save_element_hierarchy"]

    # Standard-level defaults (if not already overridden)
    if std_name and get_standard_config:
        res_projector, std_config = get_standard_config(std_name, std_ver)
        if res_projector and "projector" not in context.overrides and not v_attrs.get("projector"):
            logger.info(f"Using projector '{res_projector}' defined by standard '{std_name}'")
            context.projector = res_projector

    # Step 4: Graph Building
    logger.step_start(step_idx, logger.t("step_4"))
    logger.detail(f"Building model graph for {context.base_name}...")
    graph_builder = LogosGraphBuilder(context, logger)
    graph_builder.build_graphs()
    logger.step_success()
    step_idx += 1

    # Step 5: Materialization (SQLite)
    logger.step_start(step_idx, logger.t("step_5"))
    store = LogosStore(context, logger)
    store.materialize_sqlite()
    logger.step_success()
    step_idx += 1

    # Step 6: Materialization (KùzuDB)
    logger.step_start(step_idx, logger.t("step_6"))
    store.materialize_kuzu()
    logger.step_success()
    step_idx += 1

    # Step 7: Materialization (JSON)
    logger.step_start(step_idx, logger.t("step_7"))
    store.materialize_json() # Export full graph as JSON for extensions
    logger.step_success()
    step_idx += 1

    # Step 8: Traceability & Provenance (Source modification)
    tracer = LogosTracer(context, logger)
    tracer.update_source_files()
    provenance = LogosProvenance(context, logger)
    provenance.update_source_files()

    # If compiling a model without interaction format, the pipeline stops here.
    if entry_file.endswith(".model") and context.output_format != 'interaction' and context.projector != 'interaction':
        # Step 9: skipped (no rendering for models)
        # Step 10: Run settings
        logger.step_start(10, logger.t("step_10"))
        _log_pipeline_run_settings(context, logger)
        logger.step_success()

        # Step 11: Generating artifacts
        logger.step_start(11, logger.t("step_11"))
        artifacts = _collect_generated_artifacts(context.out_dir, timestamped_run=bool(context.timestamp))
        if artifacts:
            logger.info(logger.t("pipeline_artifacts_header"))
            for art in artifacts:
                logger.info(logger.t("pipeline_artifact_item", path=logger.format_path(art)))
        logger.step_success()

        logger.info(logger.t("pipeline_end"))
        return context.had_warnings

    # --- VIEW SPECIFIC STEPS ---

    if not context.projector:
        if std_name:
            logger.error(f"Brak zdefiniowanego rzutnika (projectora) dla standardu '{std_name}'. Uzupełnij plik projectors/projections.json!")
        else:
            logger.error("Brak zdefiniowanego rzutnika (projectora) i brak określonego 'standard:' w pliku .view!")
        return False

    # Resolved Projector Capabilities (Formats)
    proj_info = get_projector_info(context.projector)
    if proj_info:
        # If output_format matches the global default from config, try to use projector's native format
        native_proj_format = str(proj_info.get("native_format", "")).lstrip('.')
        if native_proj_format:
            # Check if current format is building toward specific default
            if context.output_format == "svg":
                 logger.info(f"Using projector '{context.projector}' native format: {native_proj_format}")
                 if native_proj_format in ("bpmn", "d2", "puml", "xmi"):
                     context.output_format = "native"
                 else:
                     context.output_format = native_proj_format

    # Step 8: Projections
    logger.step_start(8, logger.t("step_8"))

    # Build Visual Graph Model (VGM)
    logger.detail(logger.t("step_vgm"))
    # Build Visual Graph Model (VGM)
    logger.detail(logger.t("step_vgm"))
    from t12r import VGMBuilder
    builder = VGMBuilder(context.symbol_table, context.G,
                         loaded_file_info=context.loaded_file_info,
                         element_sources=context.element_sources,
                         logger=logger,
                         standard_config=std_config)
    builder.context = context
    vgm = builder.build()
    vgm.model_name = context.base_name
    vgm.meta["standard"] = std_name
    vgm.meta["version"] = std_ver
    vgm.meta["projector"] = context.projector

    # Resolve exact output extension
    ext = f".{context.output_format}"
    if context.output_format == "native" and context.projector:
        import t12r.standards as proj_std
        ext = proj_std.get_projector_info(context.projector).get("native_format", ".svg")
    vgm.meta["output_extension"] = ext

    # Apply Topology Layout Solver
    logger.detail("Calculating Topology via TopologySolver...")
    from t12r import TopologySolver
    solver = TopologySolver(vgm)
    vgm = solver.solve()

    # Apply layout
    if context.projector == 'bpmn-io':
        if context.bpmn_graphviz_layout:
            # Graphviz mode: TopologySolver already ran above and filled coordinates.
            # Check if it actually produced positions (dot command available).
            has_positions = any(n.x is not None for n in vgm.nodes.values())
            if not has_positions:
                logger.warning("Graphviz 'dot' unavailable or produced no layout — falling back to built-in BPMN layout.")
                from t12r.layout.bpmn_layout import apply_bpmn_layout
                apply_bpmn_layout(vgm, config=std_config)
            else:
                logger.detail("BPMN layout: using Graphviz coordinates.")
        else:
            # Default built-in topological layout
            from t12r.layout.bpmn_layout import apply_bpmn_layout
            apply_bpmn_layout(vgm, config=std_config)

    # Export diagnostics
    builder.export_diagnostics(str(context.out_dir))

    # Step 9: Rendering
    if context.output_format == 'interaction' or context.projector == 'interaction':
        logger.detail("Projection (Interaction Form) ...")
        from analytics.projectors.interaction_form import project_interaction_form
        interaction_json = project_interaction_form(vgm)

        forms_dir = context.out_dir / "3_interactions" if (context.out_dir / "3_interactions").exists() else context.out_dir
        forms_dir.mkdir(parents=True, exist_ok=True)
        form_path = forms_dir / f"{context.base_name}.interaction.json"
        if context.save_final and not context.dry_run:
             form_path.write_text(interaction_json, encoding="utf-8")
             logger.info(logger.t("artifact_save", path=logger.format_path(form_path)))
        else:
             logger.detail(f"Dry run / save_final disabled, skipping {form_path.name}")
        logger.step_success()

    elif context.projector == 'native_svg':
        logger.detail("Projection (Native SVG) ...")
        from t12r import NativeSVGProjector
        proj = NativeSVGProjector()
        svg_content = proj.generate(vgm)
        boards_dir = context.out_dir / "1_boards" if (context.out_dir / "1_boards").exists() else (context.out_dir / "diagrams" if (context.out_dir / "diagrams").exists() else context.out_dir)
        svg_path = boards_dir / f"{context.base_name}.svg"
        if context.save_final and not context.dry_run and svg_content is not None:
            svg_path.write_text(svg_content, encoding="utf-8")
            logger.info(logger.t("artifact_save", path=logger.format_path(svg_path)))
        else:
            logger.detail(f"Dry run / save_final disabled, skipping {svg_path.name}")
        logger.step_success()

    elif context.projector == 'd2':
        logger.detail("Projection (D2) ...")
        from t12r import render_vgm_to_d2, render_d2
        d2_content = render_vgm_to_d2(vgm)
        boards_dir = context.out_dir / "1_boards" if (context.out_dir / "1_boards").exists() else (context.out_dir / "diagrams" if (context.out_dir / "diagrams").exists() else context.out_dir)
        d2_path = boards_dir / f"{context.base_name}.d2"
        if context.save_final and not context.dry_run:
            d2_path.write_text(d2_content, encoding="utf-8")
            logger.info(logger.t("artifact_save", path=logger.format_path(d2_path)))
        else:
            logger.detail(f"Dry run / save_final disabled, skipping {d2_path.name}")
        logger.step_success()

        # Step 9: Rendering
        logger.step_start(9, logger.t("step_7", format=context.output_format.upper(), projector=context.projector))
        try:
            render_d2(d2_path, context.out_dir, context.base_name, context.output_format, logger)
            logger.step_success()
        except Exception as e:
            raise LogosError(logger.t("render_error", engine="D2", error=str(e)))

    elif context.projector == 'bpmn-io':
        logger.detail("Projection (BPMN) ...")
        from t12r import render_vgm_to_bpmn
        bpmn_xml = render_vgm_to_bpmn(vgm)

        # Save to file
        boards_dir = context.out_dir / "1_boards" if (context.out_dir / "1_boards").exists() else (context.out_dir / "diagrams" if (context.out_dir / "diagrams").exists() else context.out_dir)
        bpmn_path = boards_dir / f"{context.base_name}.bpmn"
        if (context.save_final or context.output_format == "html") and not context.dry_run:
             bpmn_path.write_text(bpmn_xml, encoding="utf-8")
             logger.info(logger.t("artifact_save", path=logger.format_path(bpmn_path)))
        else:
             logger.detail(f"Dry run / save_final disabled, skipping {bpmn_path.name}")

        if context.output_format == "html":
            from t12r import wrap_bpmn_html
            html_wrap = wrap_bpmn_html(context.base_name, bpmn_xml)
            dashboards_dir = context.out_dir / "2_dashboards" if (context.out_dir / "2_dashboards").exists() else context.out_dir
            html_path = dashboards_dir / f"{context.base_name}.html"
            if context.save_final and not context.dry_run:
                html_path.write_text(html_wrap, encoding="utf-8")
                logger.info(logger.t("artifact_save", path=logger.format_path(html_path)))
        elif context.output_format == "md":
            md_content = f"# Diagram: {context.base_name}\n\nModel analityczny procesu zapisany jako znacznik standardu BPMN 2.0 XML: [Pobierz plik {context.base_name}.bpmn]({context.base_name}.bpmn)\n"
            dashboards_dir = context.out_dir / "2_dashboards" if (context.out_dir / "2_dashboards").exists() else context.out_dir
            md_path = dashboards_dir / f"{context.base_name}.md"
            if context.save_final and not context.dry_run:
                md_path.write_text(md_content, encoding="utf-8")
                logger.info(logger.t("artifact_save", path=logger.format_path(md_path)))

        logger.step_success()

        # Step 9: Integrity Verification
        logger.step_start(9, logger.t("step_9", engine="BPMN.io"))
        _verify_bpmn_integrity(context, logger)
        logger.step_success()

    elif context.projector in ('plantuml', 'uml'):
        logger.detail(f"Projection ({context.projector.upper()}) ...")
        from t12r import render_vgm_to_puml, render_plantuml
        puml_content = render_vgm_to_puml(vgm, projector_type=context.projector)
        boards_dir = context.out_dir / "1_boards" if (context.out_dir / "1_boards").exists() else (context.out_dir / "diagrams" if (context.out_dir / "diagrams").exists() else context.out_dir)
        puml_path = boards_dir / f"{context.base_name}.puml"
        if context.save_final and not context.dry_run:
            puml_path.write_text(puml_content, encoding="utf-8")
            logger.info(logger.t("artifact_save", path=logger.format_path(puml_path)))
        else:
            logger.detail(f"Dry run / save_final disabled, skipping {puml_path.name}")
        logger.step_success()

        # Step 9: Rendering
        logger.step_start(9, logger.t("step_7", format=context.output_format.upper(), projector=context.projector))
        try:
            render_plantuml(puml_path, context.out_dir, context.base_name, context.output_format, logger)
            logger.step_success()
        except Exception as e:
            raise LogosError(logger.t("render_error", engine="PlantUML", error=str(e)))
    else:
        logger.step_success()

    # Step 9.1: Board Layout Manifest (Always generate if Board/Dashboard is detected)
    has_board = any(c.container_type in ("board", "dashboard") for c in vgm.containers.values())
    if has_board:
        logger.detail("Generating Board Layout Manifest (.board.yaml) ...")
        from t12r import render_vgm_to_board_yaml
        board_yaml = render_vgm_to_board_yaml(vgm)
        boards_dir = context.out_dir / "1_boards" if (context.out_dir / "1_boards").exists() else (context.out_dir / "diagrams" if (context.out_dir / "diagrams").exists() else context.out_dir)
        board_path = boards_dir / f"{context.base_name}.board.yaml"
        if context.save_final and not context.dry_run:
            board_path.write_text(board_yaml, encoding="utf-8")
            logger.info(logger.t("artifact_save", path=logger.format_path(board_path)))

            # Sub-diagrams generation for Board widgets
            if context.projector in ('plantuml', 'uml'):
                from t12r import project_plantuml, render_plantuml
                logger.detail(f"Board detected, checking {len(vgm.containers)} containers for sub-diagrams...")
                for cid, container in vgm.containers.items():
                    logger.detail(f"  Container: {cid}, type: {container.container_type}, label: {container.label}")
                    if container.container_type == "diagram":
                        # Use source_name if available, otherwise slugified label
                        base_name = container.meta.get("source_name")
                        if not base_name:
                            base_name = container.label.lower().replace(' ', '_').replace('&', '_').strip('_')

                        logger.detail(f"Generating sub-diagram artifact: {base_name}.svg")
                        try:
                            boards_dir = context.out_dir / "1_boards" if (context.out_dir / "1_boards").exists() else (context.out_dir / "diagrams" if (context.out_dir / "diagrams").exists() else context.out_dir)
                            # Project only this container
                            sub_puml = project_plantuml(context.symbol_table, context.G, boards_dir, base_name, container_id=container.meta.get("source_name"))
                            # Render to SVG
                            render_plantuml(sub_puml, context.out_dir, base_name, "svg", logger)
                        except Exception as e:
                            logger.warning(f"Failed to generate sub-diagram {base_name}: {e}")
            elif context.projector == 'bpmn-io':
                import shutil
                logger.detail("Board detected for BPMN, copying main diagram to sub-diagram files...")
                for cid, container in vgm.containers.items():
                    if container.container_type == "diagram":
                        base_name = container.meta.get("source_name")
                        if not base_name:
                            base_name = container.label.lower().replace(' ', '_').replace('&', '_').strip('_')

                        boards_dir = context.out_dir / "1_boards" if (context.out_dir / "1_boards").exists() else (context.out_dir / "diagrams" if (context.out_dir / "diagrams").exists() else context.out_dir)
                        src_path = boards_dir / f"{context.base_name}.bpmn"
                        tgt_path = boards_dir / f"{base_name}.bpmn"

                        if src_path.exists():
                            try:
                                shutil.copy(src_path, tgt_path)
                                logger.detail(f"Copied main BPMN to {tgt_path.name} for Board widget")
                            except Exception as e:
                                logger.warning(f"Failed to copy BPMN sub-diagram {base_name}: {e}")

    # Step 10: Run settings
    logger.step_start(10, logger.t("step_10"))
    _log_pipeline_run_settings(context, logger)
    logger.step_success()

    # Step 11: Generating artifacts
    logger.step_start(11, logger.t("step_11"))
    artifacts = _collect_generated_artifacts(context.out_dir, timestamped_run=bool(context.timestamp))
    if artifacts:
        logger.info(logger.t("pipeline_artifacts_header"))
        for art in artifacts:
            logger.info(logger.t("pipeline_artifact_item", path=logger.format_path(art)))
    logger.step_success()

    logger.info(logger.t("pipeline_end"))
    return bool(logger.had_warnings)


def _log_pipeline_run_settings(context: PipelineContext, logger: Logger) -> None:
    logging_enabled = bool(getattr(logger, "log_file", None))
    logger.info(
        logger.t(
            "pipeline_settings",
            projector=context.projector,
            format=context.output_format,
            lint=str(context.lint_enabled).lower(),
            strict=str(context.strict_mode).lower(),
            mandatory_type=str(context.mandatory_type).lower(),
            mandatory_performer=str(context.mandatory_performer).lower(),
            disallow_explicit_flow=str(context.disallow_explicit_flow).lower(),
            trace_ref_comments=str(context.trace_ref_comments).lower(),
            logging=str(logging_enabled).lower(),
        )
    )
    logger.info(logger.t("pipeline_output_dir", path=logger.format_path(context.out_dir)))


def _verify_bpmn_integrity(context: PipelineContext, logger: Logger) -> None:
    import subprocess
    if context.out_dir is None:
        return
    bpmn_out_path = context.out_dir / f"{context.base_name}.bpmn"
    if not bpmn_out_path.exists():
        return

    try:
        val_script = Path(__file__).parent.parent.parent / "scripts" / "bpmn_io_validator.mjs"
        result = subprocess.run(
            ["node", str(val_script), str(bpmn_out_path)],
            capture_output=True, text=True, check=False
        )
        log_dir = context.out_dir / "6_logs" if (context.out_dir / "6_logs").exists() else context.out_dir
        log_path = log_dir / "bpmn_io.log"
        if context.save_element_hierarchy and not context.dry_run:
            log_path.write_text(result.stdout + result.stderr, encoding="utf-8")
            logger.info(logger.t("artifact_save", path=logger.format_path(log_path)))
        else:
            logger.detail(f"Dry run / save_element_hierarchy disabled, skipping {log_path.name}")

        if "[WARNING]" in result.stdout:
            logger.warning(f"BPMN-IO engine reported warnings. Details in {log_path.name}")
    except Exception as e:
        logger.detail(f"BPMN-IO validation failed to run: {e}")
