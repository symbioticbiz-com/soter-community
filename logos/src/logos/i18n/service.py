import os
import locale
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from contextvars import ContextVar

# Load translation catalogs from JSON
DIR = Path(__file__).resolve().parent

try:
    with open(DIR / "en.json", "r", encoding="utf-8") as _f:
        en_strings = json.load(_f)
except Exception:
    en_strings = {}

try:
    with open(DIR / "pl.json", "r", encoding="utf-8") as _f:
        pl_strings = json.load(_f)
except Exception:
    pl_strings = {}

LANG_MAP = {
    "en": en_strings,
    "pl": pl_strings,
}

_active_lang: ContextVar[str] = ContextVar("soter_active_lang", default="en")

def get_supported_languages() -> List[str]:
    return list(LANG_MAP.keys())

def set_active_language(lang: str) -> None:
    if lang in LANG_MAP:
        _active_lang.set(lang)
    else:
        _active_lang.set("en")

def get_active_language() -> str:
    return _active_lang.get()

def resolve_language(
    cli_lang: Optional[str] = None,
    env_var: str = "SOTER_LANG",
    config_func = None
) -> str:
    """Resolve language priority:
    1. CLI parameter
    2. Environment variable
    3. Configuration file (soter.toml)
    4. OS locale
    5. Fallback 'en'
    """
    # 1. CLI parameter
    if cli_lang and cli_lang in LANG_MAP:
        return cli_lang

    # 2. Environment variable
    env_lang = os.environ.get(env_var) or os.environ.get("SOTER_OUT_LANG") # out_lang deprecated, treat as alias
    if env_lang and env_lang in LANG_MAP:
        return env_lang

    # 3. Config file
    if config_func:
        try:
            val = config_func("lang")
            if val and val in LANG_MAP:
                return val
            # check out_lang as alias/fallback
            val_out = config_func("out_lang")
            if val_out and val_out in LANG_MAP:
                return val_out
        except Exception:
            pass
    else:
        # Fallback manual read of soter.toml if config_func not passed
        try:
            from logos.config import _resolve_active_conf_path
            cp = _resolve_active_conf_path()
            if cp.exists():
                with open(cp, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith("#"):
                            continue
                        if "=" in line:
                            k, v = line.split("=", 1)
                            k = k.strip()
                            v = v.strip()
                            if k in ("lang", "out_lang") and v in LANG_MAP:
                                return v
        except Exception:
            pass

    # 4. OS locale
    try:
        sys_lang, _ = locale.getlocale()
        if sys_lang:
            sys_lang = sys_lang.split("_")[0].lower()
            if sys_lang in LANG_MAP:
                return sys_lang
    except Exception:
        pass

    # 5. Fallback
    return "en"

def translate(string_id: str, lang: Optional[str] = None, **kwargs: Any) -> str:
    """Translate string_id using local LANG_MAP without Django dependency."""
    target_lang = lang or get_active_language()
    if target_lang not in LANG_MAP:
        target_lang = "en"

    # Fetch translation
    text = LANG_MAP[target_lang].get(string_id)
    if text is None:
        # fallback to English
        text = LANG_MAP["en"].get(string_id, string_id)

    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, ValueError):
            return text
    return text

def get_translations_dict(lang: str) -> Dict[str, str]:
    """Returns a dictionary of translations (e.g. for portal templates or JavaScript)."""
    target = lang if lang in LANG_MAP else get_active_language()
    return {k: translate(k, lang=target) for k in LANG_MAP[target].keys()}

def get_ui_translations(lang: str) -> Dict[str, str]:
    target = lang if lang in LANG_MAP else get_active_language()
    return {k: translate(k, lang=target) for k in LANG_MAP[target].keys() if k.startswith("ui_")}
