import os
from pathlib import Path
from typing import List, Dict, Any

def get_workspace_entry_points(data_root: Path) -> List[Dict[str, Any]]:
    """
    Scans the workspace for entry points based on priority:
    1. main.view
    2. alphabetical first *.view
    3. main.model
    4. alphabetical first *.model

    Skips directories starting with '_' and technical dirs like 'output', 'tenants'.
    Returns a list of dicts with:
      - 'abs_path': absolute path to entry file
      - 'rel_path': relative path to data_root
      - 'subdir': name of the subdirectory (tenant)
      - 'type': 'view' or 'model'
      - 'error': error message if no entry point found
    """
    results = []
    if not data_root.exists():
        return results

    # Sort subdirectories alphabetically
    tenants_dir = data_root / "tenants"
    is_tenants_layout = tenants_dir.exists() and tenants_dir.is_dir() and any(
        (tenants_dir / d / "realities").exists() for d in os.listdir(tenants_dir) if os.path.isdir(tenants_dir / d)
    )

    if is_tenants_layout:
        subdirs = sorted([d for d in os.listdir(tenants_dir)
                          if os.path.isdir(tenants_dir / d)
                          and not d.startswith("_")])
    else:
        subdirs = sorted([d for d in os.listdir(data_root)
                          if os.path.isdir(data_root / d)
                          and not d.startswith("_")
                          and d not in ('output', 'tenants')])

    for subdir in subdirs:
        subdir_path = (tenants_dir / subdir) if is_tenants_layout else (data_root / subdir)

        # Check if the tenant itself has reality, 1_input, input, main.view, main.model, or any *.view/*.model files directly inside
        is_direct = False
        if subdir_path.exists():
            try:
                is_direct = (
                    (subdir_path / "reality").exists() or
                    (subdir_path / "1_input").exists() or
                    (subdir_path / "input").exists() or
                    (subdir_path / "main.view").exists() or
                    (subdir_path / "main.model").exists() or
                    any(f.endswith((".view", ".model")) for f in os.listdir(subdir_path) if os.path.isfile(subdir_path / f))
                )
            except Exception:
                pass

        # Look for project subdirectories if not direct
        project_subdirs = []
        if not is_direct and subdir_path.exists():
            try:
                # 1. Check realities/
                realities_dir = subdir_path / "realities"
                if realities_dir.exists() and realities_dir.is_dir():
                    for item in sorted(os.listdir(realities_dir)):
                        item_path = realities_dir / item
                        if os.path.isdir(item_path) and not item.startswith("_"):
                            project_subdirs.append(("realities", item))

                # 2. Check models/
                models_dir = subdir_path / "models"
                if not project_subdirs and models_dir.exists() and models_dir.is_dir():
                    for item in sorted(os.listdir(models_dir)):
                        item_path = models_dir / item
                        if os.path.isdir(item_path) and not item.startswith("_") and item not in ('output', 'tenants', '5_metadata', 'metadata', '4_outputs', '3_databases', 'databases'):
                            has_entry = (
                                (item_path / "reality").exists() or
                                (item_path / "1_input").exists() or
                                (item_path / "input").exists() or
                                (item_path / "main.view").exists() or
                                (item_path / "main.model").exists() or
                                any(f.endswith((".view", ".model")) for f in os.listdir(item_path) if os.path.isfile(item_path / f))
                            )
                            if has_entry:
                                project_subdirs.append(("models", item))

                # 3. Check direct child subfolders
                if not project_subdirs:
                    for item in sorted(os.listdir(subdir_path)):
                        item_path = subdir_path / item
                        if os.path.isdir(item_path) and not item.startswith("_") and item not in (
                            'output', 'tenants', '5_metadata', 'metadata', '4_outputs', '3_databases', 'databases', 'realities', 'models',
                            '1_input', '2_output', '3_ledger', '4_inspections', '5_simulations'
                        ):
                            has_entry = (
                                (item_path / "reality").exists() or
                                (item_path / "1_input").exists() or
                                (item_path / "input").exists() or
                                (item_path / "main.view").exists() or
                                (item_path / "main.model").exists() or
                                any(f.endswith((".view", ".model")) for f in os.listdir(item_path) if os.path.isfile(item_path / f))
                            )
                            if has_entry:
                                project_subdirs.append(("", item))
            except Exception:
                pass

        # If we have project subdirectories, process each as a project under the tenant
        if project_subdirs:
            for prefix_folder, proj in project_subdirs:
                proj_path = (subdir_path / prefix_folder / proj) if prefix_folder else (subdir_path / proj)
                entry_file = None
                found_type = None
                error = None

                if (proj_path / "reality").exists():
                    input_dir_name = "reality"
                    views_dir_name = "views"
                    models_dir_name = "models"
                else:
                    input_dir_name = "1_input" if (proj_path / "1_input").exists() else "input"
                    views_dir_name = "2_views" if (proj_path / input_dir_name / "2_views").exists() else "views"
                    models_dir_name = "1_models" if (proj_path / input_dir_name / "1_models").exists() else "models"

                if (proj_path / "main.view").exists():
                    entry_file = "main.view"
                    found_type = "view"
                elif (proj_path / input_dir_name / views_dir_name / "main.view").exists():
                    entry_file = f"{input_dir_name}/{views_dir_name}/main.view"
                    found_type = "view"
                else:
                    all_files = os.listdir(proj_path) if proj_path.exists() else []
                    views = sorted([f for f in all_files if f.endswith(".view")])

                    input_views_dir = proj_path / input_dir_name / views_dir_name
                    input_views = []
                    if input_views_dir.exists():
                        try:
                            input_views = sorted([f"{input_dir_name}/{views_dir_name}/{f}" for f in os.listdir(input_views_dir) if f.endswith(".view")])
                        except Exception:
                            pass

                    if views:
                        entry_file = views[0]
                        found_type = "view"
                    elif input_views:
                        entry_file = input_views[0]
                        found_type = "view"
                    elif (proj_path / "main.model").exists():
                        entry_file = "main.model"
                        found_type = "model"
                    elif (proj_path / input_dir_name / models_dir_name / "main.model").exists():
                        entry_file = f"{input_dir_name}/{models_dir_name}/main.model"
                        found_type = "model"
                    else:
                        models = sorted([f for f in all_files if f.endswith(".model")])

                        input_models_dir = proj_path / input_dir_name / models_dir_name
                        input_models = []
                        if input_models_dir.exists():
                            try:
                                input_models = sorted([f"{input_dir_name}/{models_dir_name}/{f}" for f in os.listdir(input_models_dir) if f.endswith(".model")])
                            except Exception:
                                pass

                        if models:
                            entry_file = models[0]
                            found_type = "model"
                        elif input_models:
                            entry_file = input_models[0]
                            found_type = "model"
                        else:
                            error = "No .view or .model entry point found in directory."

                if entry_file:
                    abs_path = proj_path / entry_file
                    results.append({
                        "abs_path": str(abs_path.resolve()),
                        "rel_path": str(abs_path.relative_to(data_root)),
                        "subdir": f"{subdir}/{proj}",
                        "file": entry_file,
                        "type": found_type,
                        "error": None
                    })
                else:
                    results.append({
                        "abs_path": None,
                        "rel_path": None,
                        "subdir": f"{subdir}/{proj}",
                        "file": None,
                        "type": "error",
                        "error": error
                    })
        else:
            # Fallback to direct tenant structure (legacy)
            entry_file = None
            found_type = None
            error = None

            if (subdir_path / "reality").exists():
                input_dir_name = "reality"
                views_dir_name = "views"
                models_dir_name = "models"
            else:
                input_dir_name = "1_input" if (subdir_path / "1_input").exists() else "input"
                views_dir_name = "2_views" if (subdir_path / input_dir_name / "2_views").exists() else "views"
                models_dir_name = "1_models" if (subdir_path / input_dir_name / "1_models").exists() else "models"

            if (subdir_path / "main.view").exists():
                entry_file = "main.view"
                found_type = "view"
            elif (subdir_path / input_dir_name / views_dir_name / "main.view").exists():
                entry_file = f"{input_dir_name}/{views_dir_name}/main.view"
                found_type = "view"
            else:
                all_files = os.listdir(subdir_path) if subdir_path.exists() else []
                views = sorted([f for f in all_files if f.endswith(".view")])

                input_views_dir = subdir_path / input_dir_name / views_dir_name
                input_views = []
                if input_views_dir.exists():
                    try:
                        input_views = sorted([f"{input_dir_name}/{views_dir_name}/{f}" for f in os.listdir(input_views_dir) if f.endswith(".view")])
                    except Exception:
                        pass

                if views:
                    entry_file = views[0]
                    found_type = "view"
                elif input_views:
                    entry_file = input_views[0]
                    found_type = "view"
                elif (subdir_path / "main.model").exists():
                    entry_file = "main.model"
                    found_type = "model"
                elif (subdir_path / input_dir_name / models_dir_name / "main.model").exists():
                    entry_file = f"{input_dir_name}/{models_dir_name}/main.model"
                    found_type = "model"
                else:
                    models = sorted([f for f in all_files if f.endswith(".model")])

                    input_models_dir = subdir_path / input_dir_name / models_dir_name
                    input_models = []
                    if input_models_dir.exists():
                        try:
                            input_models = sorted([f"{input_dir_name}/{models_dir_name}/{f}" for f in os.listdir(input_models_dir) if f.endswith(".model")])
                        except Exception:
                            pass

                    if models:
                        entry_file = models[0]
                        found_type = "model"
                    elif input_models:
                        entry_file = input_models[0]
                        found_type = "model"
                    else:
                        error = "No .view or .model entry point found in directory."

            if entry_file:
                abs_path = subdir_path / entry_file
                results.append({
                    "abs_path": str(abs_path.resolve()),
                    "rel_path": str(abs_path.relative_to(data_root)),
                    "subdir": subdir,
                    "file": entry_file,
                    "type": found_type,
                    "error": None
                })
            else:
                results.append({
                    "abs_path": None,
                    "rel_path": None,
                    "subdir": subdir,
                    "file": None,
                    "type": "error",
                    "error": error
                })

    return results
