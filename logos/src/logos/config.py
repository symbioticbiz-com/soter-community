import os
import tempfile
import tomllib
import subprocess
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

# --- CONFIG LOADING ---


def _resolve_base_dir() -> Path:
    env_base = (os.environ.get("SOTER_BASE_DIR") or "").strip()
    if env_base:
        return Path(env_base).expanduser().resolve()
    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents):
        if (candidate / "soter.py").is_file() or (candidate / "soter.toml").is_file():
            return candidate
    return Path(__file__).resolve().parent.parent


def _resolve_log_dir(base_dir: Path) -> Path:
    env_log = (os.environ.get("LOGOS_LOG_DIR") or "").strip()
    candidates = [Path(env_log).expanduser().resolve()] if env_log else [base_dir / "log"]
    candidates.append(Path(tempfile.gettempdir()) / "logos-log")
    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            return candidate
        except OSError:
            continue
    return Path(tempfile.gettempdir())


BASE_DIR: Path = _resolve_base_dir()
LOG_DIR: Path = _resolve_log_dir(BASE_DIR)

PROTECTED_KEYS = ["data_dir", "data_remote", "api_key"]


def _migrate_conf_to_toml(conf_path: Path, toml_path: Path) -> None:
    if not conf_path.exists() or toml_path.exists():
        return
    try:
        lines = []
        with open(conf_path, 'r', encoding='utf-8') as f:
            for line in f:
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    lines.append(line)
                    continue
                if "=" in line:
                    k, v = line.split("=", 1)
                    val = v.strip().replace("\\", "\\\\").replace('"', '\\"')
                    lines.append(f'{k.strip()} = "{val}"\n')
                else:
                    lines.append(line)
        toml_path.parent.mkdir(parents=True, exist_ok=True)
        with open(toml_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        conf_path.rename(conf_path.with_suffix(".conf.bak"))
    except Exception:
        pass

def _resolve_active_conf_path() -> Path:
    """Resolve the active global config file path.

    Priority:
    1. ``SOTER_ENV`` environment variable → ``soter.{env}.toml``
    2. Legacy ``soter.toml`` in project root
    3. ``~/.config/soter/soter.toml``

    Returns the first existing path, or ``BASE_DIR / "soter.toml"`` as a
    writable fallback (may not exist yet).
    """
    env_name = (os.environ.get("SOTER_ENV") or "").strip().lower()
    if env_name:
        mapped_env = {
            "development": "dev",
            "production": "prod",
        }.get(env_name, env_name)
        
        legacy_candidate = BASE_DIR / f"soter.{mapped_env}.conf"
        candidate = BASE_DIR / f"soter.{mapped_env}.toml"
        _migrate_conf_to_toml(legacy_candidate, candidate)
        
        if candidate.exists():
            return candidate
        # Env is set but file missing — warn once, then fall through
        import warnings
        warnings.warn(
            f"SOTER_ENV={env_name!r} is set but '{candidate.name}' does not exist. "
            "Falling back to soter.toml.",
            RuntimeWarning,
            stacklevel=4,
        )

    legacy_old = BASE_DIR / "soter.conf"
    legacy = BASE_DIR / "soter.toml"
    _migrate_conf_to_toml(legacy_old, legacy)
    
    if legacy.exists():
        return legacy

    home_conf_old = Path.home() / ".config" / "soter" / "soter.conf"
    home_conf = Path.home() / ".config" / "soter" / "soter.toml"
    _migrate_conf_to_toml(home_conf_old, home_conf)
    
    if home_conf.exists():
        return home_conf

    # Writable fallback (will be created by set_config_value)
    return legacy




SETTINGS_DEFAULTS: Dict[str, Any] = {
    "lang": "pl",
    "out_lang": "pl",
    "theme": "default",
    "show_navbar_icons": "true",
    "verbosity": "normal",

    "logging": "true",
    "data_dir": str(Path(__file__).resolve().parent.parent / "workspace"),
    "data_remote": "",
    "api_key": "",
    "rendering_mode": "offline",
    "append_commit_info": "false",
    "git_check_interval": "300",
    "strict_mode": "false",
    "mandatory_type": "true",
    "mandatory_performer": "true",
    "disallow_explicit_flow": "true",
    "implementation_level": "4",
    "auto_uuid": "true",
    "pagination": "5",
    "log_mode": "append",
    "dry_run": "false",
    "save_final": "true",
    "save_sqlite": "true",
    "save_kuzu": "true",
    "save_json": "true",
    "save_manifest": "true",
    "save_element_hierarchy": "true",
    "source_uuid_injection": "true",
    "source_commit_info": "true",
    "run_result_info": "true",
    "source_comment_injection": "true",
    "source_beautification": "true",
    "cli_color": "true",
    "layout": "horizontal",
    "show_diagram_labels": "true",
    "diagram_metadata_format": "{{standard}} {{version}}",
    "multilingual_ui": "true",
    "bpmn_graphviz_layout": "false",
}

# Valid values (can be extended via projections.json)
PIPELINE_PROJECTORS = ("native_svg", "d2", "plantuml", "uml", "bpmn-io", "sparx-ea", "interaction")
PIPELINE_FORMATS = ("native", "svg", "png", "html", "pdf", "md", "bpmn", "puml", "d2", "xmi", "interaction")
VERBOSITY_LEVELS = ("quiet", "normal", "verbose", "debug")
RENDERING_MODES = ("online", "offline")

def is_protected_mode() -> bool:
    """System ALWAYS runs in protected mode now, enforcing authentication."""
    return True

def get_config_value(key: str, default: Any = None) -> Any:
    """Retrieve configuration value from environment variable or soter.toml."""
    # 1. Environment variable (prefix SOTER_)
    env_key = f"SOTER_{key.upper()}"
    if env_key in os.environ:
        return os.environ[env_key]

    def _read_toml_key(path: Path, target_key: str) -> Any:
        try:
            with open(path, 'rb') as f:
                data = tomllib.load(f)
                if target_key in data:
                    val = data[target_key]
                    return str(val).lower() if isinstance(val, bool) else str(val)
        except Exception:
            pass
        return None

    # Resolve base_data_dir using only Env or Global config to avoid recursion
    base_data_dir = os.environ.get("SOTER_DATA_DIR")
    if not base_data_dir:
        active_conf = _resolve_active_conf_path()
        if active_conf.exists():
            val = _read_toml_key(active_conf, "data_dir")
            if val is not None:
                base_data_dir = val

    if not base_data_dir:
        base_data_dir = SETTINGS_DEFAULTS["data_dir"]

    # 2. Project-specific config (if project is active)
    t = get_current_tenant()
    p = get_current_project()
    if t and p and key != "data_dir":
        base_path = Path(base_data_dir)
        tenant_path = base_path / "tenants" / t if ((base_path / "tenants").exists() and ((base_path / "tenants" / t / "realities").exists() or not (base_path / t).exists())) else base_path / t
        if (tenant_path / "realities" / p).exists():
            project_conf = tenant_path / "realities" / p / "soter.toml"
        elif (tenant_path / "models" / p).exists():
            project_conf = tenant_path / "models" / p / "soter.toml"
        else:
            project_conf = tenant_path / p / "soter.toml"

        if project_conf.exists():
            val = _read_toml_key(project_conf, key)
            if val is not None:
                return val

    # 3. Tenant-specific config (if tenant is active)
    if t and key != "data_dir":
        base_path = Path(base_data_dir)
        tenant_path = base_path / "tenants" / t if ((base_path / "tenants").exists() and ((base_path / "tenants" / t / "realities").exists() or not (base_path / t).exists())) else base_path / t
        tenant_conf = tenant_path / "soter.toml"
        if tenant_conf.exists():
            val = _read_toml_key(tenant_conf, key)
            if val is not None:
                return val

    # 4. Global Config file (SOTER_ENV-resolved)
    active_conf = _resolve_active_conf_path()
    if active_conf.exists():
        val = _read_toml_key(active_conf, key)
        if val is not None:
            return val

    return default

def set_config_value(key: str, value: Any) -> None:
    """Save configuration value. Targets Tenant/Project config if active, otherwise Global."""
    t = get_current_tenant()
    p = get_current_project()
    if t and p and key != "data_dir":
        data_root = get_data_root(t)
        config_path = data_root / "soter.toml"
    elif t and key != "data_dir":
        # Save to tenant-specific soter.toml
        base_data_dir = get_config_value("data_dir", SETTINGS_DEFAULTS["data_dir"])
        base_path = Path(base_data_dir)
        tenant_path = base_path / "tenants" / t if ((base_path / "tenants").exists() and ((base_path / "tenants" / t / "realities").exists() or not (base_path / t).exists())) else base_path / t
        config_path = tenant_path / "soter.toml"
    else:
        # Save to active global config file (SOTER_ENV-resolved)
        config_path = _resolve_active_conf_path()

    lines: List[str] = []
    found = False
    
    val_str = str(value).replace("\\", "\\\\").replace('"', '\\"')

    if config_path.exists():
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                for line in f:
                    stripped = line.strip()
                    if not stripped or stripped.startswith("#"):
                        lines.append(line)
                        continue

                    parts = stripped.split("=", 1)
                    if len(parts) == 2 and parts[0].strip() == key:
                        lines.append(f'{key} = "{val_str}"\n')
                        found = True
                    else:
                        lines.append(line)
        except OSError:
            pass

    if not found:
        # If it's a new setting, ensure there's a newline before it
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines.append(f'{key} = "{val_str}"\n')

    if is_protected_mode() and key in PROTECTED_KEYS:
        return

    try:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
    except OSError:
        return


_local = threading.local()

def get_current_tenant() -> Optional[str]:
    """Retrieve current tenant from thread-local storage or environment."""
    t = getattr(_local, 'tenant', None)
    if not t:
        t = os.environ.get("SOTER_TENANT")
    if t and "/" in t:
        return t.split("/", 1)[0]
    return t

def set_current_tenant(tenant: Optional[str]) -> None:
    """Set current tenant for the current thread."""
    _local.tenant = tenant

def get_current_project() -> Optional[str]:
    """Retrieve current project from thread-local storage or environment."""
    p = getattr(_local, 'project', None)
    if not p:
        p = os.environ.get("SOTER_PROJECT")
    if not p:
        t = getattr(_local, 'tenant', None)
        if not t:
            t = os.environ.get("SOTER_TENANT")
        if t and "/" in t:
            return t.split("/", 1)[1]
    return p

def set_current_project(project: Optional[str]) -> None:
    """Set current project for the current thread."""
    _local.project = project

def get_data_root(tenant: Optional[str] = None) -> Path:
    """Resolve data root dynamically. Structure: {data_dir}/{tenant}/{project}/ or {data_dir}/{tenant}/"""
    base_data_dir: str = get_config_value("data_dir", SETTINGS_DEFAULTS["data_dir"])
    base_path = Path(base_data_dir)

    t = tenant or get_current_tenant()
    if t:
        # Check if the new structure "tenants/{tenant}" exists and contains realities/
        if (base_path / "tenants").exists() and ((base_path / "tenants" / t / "realities").exists() or not (base_path / t).exists()):
            path = base_path / "tenants" / t
        else:
            path = base_path / t

        proj = get_current_project()
        if proj:
            # Check if "realities/{proj}" exists
            if (path / "realities" / proj).exists():
                path = path / "realities" / proj
            elif (path / "models" / proj).exists(): # Legacy project layout under tenants/tenant/models/proj
                path = path / "models" / proj
            else:
                # Avoid redundant nested directories (e.g., if t is already bank/retail)
                if not t.endswith(f"/{proj}") and t != proj:
                    path = path / proj
        return path

    return base_path


def infer_data_root_from_entry(entry_file: Union[str, Path]) -> Optional[Path]:
    """Infer workspace root from an entry file path like models/*.model or views/*.view."""
    path = Path(entry_file)
    try:
        resolved = path.resolve()
    except Exception:
        return None

    domain_dirs = {"models", "views", "facts", "interactions", "apis", "queries", "inspections"}
    for parent in [resolved.parent, *resolved.parents]:
        name_clean = parent.name
        if len(name_clean) > 2 and name_clean[0].isdigit() and name_clean[1] == '_':
            name_clean = name_clean[2:]
        if name_clean in domain_dirs:
            p_parent = parent.parent
            if p_parent.name in ("1_input", "input", "reality"):
                return p_parent.parent
            return p_parent
        elif name_clean in ("1_input", "input", "reality"):
            return parent.parent

    return None


def _init_data_root() -> Path:
    """Bootstrap the local data directory and optionally clone a remote repo."""
    data_root = Path(get_config_value("data_dir", SETTINGS_DEFAULTS["data_dir"]))
    existed_before = data_root.exists()
    data_root.mkdir(parents=True, exist_ok=True)

    remote = get_config_value("data_remote")
    if remote and not existed_before:
        try:
            subprocess.run(["git", "clone", remote, str(data_root)], check=True, capture_output=True, text=True)
            print(f"Cloned remote data into {data_root}")
        except Exception as e:
            print(f"Warning: failed to clone remote data: {e}")

    return data_root

def _get_git_version() -> Optional[str]:
    data_root = get_data_root()
    if not (data_root / ".git").exists():
        return None

    try:
        # Check for uncommitted changes
        status = subprocess.run(["git", "-C", str(data_root), "status", "--porcelain"], capture_output=True, text=True)
        has_uncommitted_changes = bool(status.stdout.strip())

        # Get hash
        res_hash = subprocess.run(["git", "-C", str(data_root), "rev-parse", "--short", "HEAD"],
                                 capture_output=True, text=True, check=True, timeout=5)
        git_hash = res_hash.stdout.strip()
        # Get date
        res_date = subprocess.run(["git", "-C", str(data_root), "show", "-s", "--format=%cd", "--date=format:%Y%m%d", "HEAD"],
                                  capture_output=True, text=True, check=True, timeout=5)
        git_date = res_date.stdout.strip()

        version_parts = []
        if git_hash and git_date:
            version_parts.append(f"{git_hash}-{git_date}")
        if has_uncommitted_changes:
            version_parts.append("dirty")

        return "-".join(version_parts) if version_parts else None
    except Exception:
        pass
    return None

def _resolve_soter_version() -> str:
    """Resolve version: 1. ENV, 2. soter.toml, 3. git (and sync to conf), 4. fallback."""
    # 1. ENV
    env_v = os.environ.get("SOTER_VERSION")
    if env_v:
        return env_v.lstrip('v')

    # 2. Check soter.toml
    conf_v = get_config_value("version")

    # 3. Try Git (always try to update if .git exists)
    git_v = _get_git_version()
    if git_v:
        cleaned_git = git_v.lstrip('v')
        if cleaned_git != conf_v and not is_protected_mode():
            # Update soter.toml with new version
            set_config_value("version", cleaned_git)
        return cleaned_git

    # 4. Fallback to conf if git failed, or hardcoded
    res = conf_v if conf_v else "1.10.0"
    return res.lstrip('v')

SOTER_VERSION: str = _resolve_soter_version()



def get_all_config(filter_protected: bool = False) -> Dict[str, Any]:
    """Returns a dictionary of all persistent settings."""
    config = {k: get_config_value(k, SETTINGS_DEFAULTS[k]) for k in SETTINGS_DEFAULTS}

    # Cast implementation_level to int (default 4)
    try:
        config['implementation_level'] = int(config.get('implementation_level') or SETTINGS_DEFAULTS["implementation_level"])
    except (ValueError, TypeError):
        config['implementation_level'] = int(SETTINGS_DEFAULTS["implementation_level"])

    if filter_protected and is_protected_mode():
        for k in PROTECTED_KEYS:
            if k in config:
                config[k] = None # Or remove it: del config[k]

    config['protected_mode'] = is_protected_mode()
    return config

def __getattr__(name: str) -> Any:
    """Dynamic resolution of directory constants."""
    root = get_data_root()

    # Check if we are using the new reality/ structure or if we should default to it
    use_new = (
        (root / "reality").exists() or
        (
            not (root / "1_input").exists() and
            not (root / "input").exists() and
            not (root / "models").exists()
        )
    )

    if use_new:
        reality_dir = root / "reality"
        if name == "DATA_ROOT":
            return root
        if name == "INPUT_DIR":
            return reality_dir
        if name == "MODELS_DIR":
            return reality_dir / "models"
        if name == "VIEWS_DIR":
            return reality_dir / "views"
        if name == "FACTS_DIR":
            return reality_dir / "facts"
        if name == "INTERACTIONS_DIR":
            return reality_dir / "interactions"
        if name == "APIS_DIR":
            return reality_dir / "apis"

    input_dir = root / "1_input" if (root / "1_input").exists() else root / "input"
    output = root / "2_output" if (root / "2_output").exists() else root / "output"
    simulations = root / "5_simulations" if (root / "5_simulations").exists() else root / "simulations"
    ledger = root / "3_ledger" if (root / "3_ledger").exists() else root / "ledger"

    if name == "DATA_ROOT":
        return root

    # Ontology (Input)
    if name == "INPUT_DIR":
        return input_dir
    if name == "MODELS_DIR":
        return input_dir / "1_models" if (input_dir / "1_models").exists() else input_dir / "models"
    if name == "VIEWS_DIR":
        return input_dir / "2_views" if (input_dir / "2_views").exists() else input_dir / "views"
    if name == "FACTS_DIR":
        return input_dir / "3_facts" if (input_dir / "3_facts").exists() else input_dir / "facts"
    if name == "INTERACTIONS_DIR":
        return input_dir / "4_interactions" if (input_dir / "4_interactions").exists() else input_dir / "interactions"
    if name == "APIS_DIR":
        return input_dir / "5_apis" if (input_dir / "5_apis").exists() else (input_dir / "api" if (input_dir / "api").exists() else input_dir / "apis")

    # Results (Output)
    if name == "OUT_DIR":
        return output
    if name == "OUTPUT_DIR":
        return output # Alias
    if name == "BOARDS_DIR":
        return output / "1_boards" if (output / "1_boards").exists() else output / "boards"
    if name == "DIAGRAMS_DIR":
        return output / "1_boards" if (output / "1_boards").exists() else (output / "diagrams" if (output / "diagrams").exists() else output / "boards")
    if name == "DASHBOARDS_DIR":
        return output / "2_dashboards" if (output / "2_dashboards").exists() else output / "dashboards"
    if name == "WIDGETS_DIR":
        return output / "widgets"
    if name == "IMAGES_DIR":
        return output / "4_images" if (output / "4_images").exists() else output / "images"
    if name == "EXPLORATION_DIR":
        return output / "3_databases" if (output / "3_databases").exists() else output / "exploration"
    if name == "DB_DIR":
        return output / "3_databases" if (output / "3_databases").exists() else output / "exploration" # Alias for backward compatibility
    if name == "LOG_PATH":
        return output / "6_logs" / "main.log" if (output / "6_logs").exists() else output / "main.log"
    if name == "LOG_DIR":
        return output / "6_logs" if (output / "6_logs").exists() else output
    if name == "METADATA_DIR":
        return output / "5_metadata" if (output / "5_metadata").exists() else output

    # Simulations
    if name == "SIMULATIONS_DIR":
        return simulations
    if name == "SCENARIOS_DIR":
        return simulations / "scenarios"

    # Ledger
    if name == "LEDGER_DIR":
        return ledger

    if name in ("INSPECTIONS_DIR", "QUERIES_DIR"):
        if (root / "4_inspections").exists():
            return root / "4_inspections"
        elif (root / "inspections").exists():
            return root / "inspections"
        elif (root / "queries").exists():
            return root / "queries"
        elif (root / "_queries").exists():
            return root / "_queries"
        return root / "inspections"
    raise AttributeError(f"module {__name__} has no attribute {name}")

def ensure_dirs():
    """Ensure current tenant directories exist."""
    # We must use the dynamic values
    from . import config
    for d in [config.MODELS_DIR, config.VIEWS_DIR, config.FACTS_DIR, config.INTERACTIONS_DIR, config.APIS_DIR, config.OUT_DIR, config.INSPECTIONS_DIR]:
        d.mkdir(parents=True, exist_ok=True)


TIMESTAMP_FORMAT: str = "%Y-%m-%d_%H-%M-%S"

# --- I18N ---

from logos.i18n import service as _service_i18n  # noqa: E402

LANG_MAP = _service_i18n.LANG_MAP

def resolve_language(
    cli_lang: Optional[str] = None,
    env_var: str = "SOTER_LANG"
) -> str:
    return _service_i18n.resolve_language(cli_lang, env_var, config_func=get_config_value)

def _resolve_lang(config_key: str, env_var: str) -> str:
    """Wrapper for backward compatibility in tests."""
    return _service_i18n.resolve_language(None, env_var, config_func=get_config_value)

# UI language (CLI help, prompts, web interface)
CURRENT_LANG: str = _service_i18n.resolve_language(None, "SOTER_LANG", config_func=get_config_value)

# Output language (pipeline logs, STDOUT/STDERR during genesis)
CURRENT_OUT_LANG: str = CURRENT_LANG

def get_ui_translations(lang: str) -> Dict[str, str]:
    """Returns all UI translations for the given language."""
    return _service_i18n.get_ui_translations(lang)

def _(string_id: str, lang: Optional[str] = None, **kwargs: Any) -> str:
    """Standard translation function. Uses core translation service."""
    return _service_i18n.translate(string_id, lang, **kwargs)

def get_bash_completion_template() -> str:
    template_path = BASE_DIR / "portal" / "portal" / "templates" / "bash_completion.sh"
    if not template_path.is_file():
        return ""
    try:
        return template_path.read_text(encoding="utf-8")
    except Exception:
        return ""

BASH_COMPLETION_TEMPLATE: str = get_bash_completion_template()
