import datetime
import re
from typing import Any, Optional, Union
from pathlib import Path
from .config import _

class Logger:
    # ANSI Color Escape Codes
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    DIM = '\033[2m'

    def __init__(
        self,
        quiet: bool = False,
        verbose: bool = False,
        debug: bool = False,
        verbosity: str = "normal",
        log_file: Optional[Union[str, Path, bool]] = None,
        show_timestamp: bool = True,
        lang: Optional[str] = None,
        log_mode: str = "append",
        data_root: Optional[Union[str, Path]] = None,
        use_color: Optional[bool] = None
    ) -> None:
        self.verbosity = verbosity
        self.quiet = quiet or verbosity == "quiet"
        self.verbose = verbose or verbosity in ("verbose", "debug")
        self.debug_mode = debug or verbosity == "debug"
        self.show_timestamp = show_timestamp
        self.lang = lang
        self.log_mode = log_mode
        self.data_root = Path(data_root) if data_root else None
        self._log_file: Optional[Path] = None
        self.had_warnings: bool = False
        self.captured_messages: list[str] = []

        # Color handling
        if use_color is None:
            # Auto-detect if not explicitly provided
            import sys
            import os
            self.use_color = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
        else:
            self.use_color = use_color

        if not self.use_color:
            self._disable_colors()

        if log_file:
            self.set_log_file(log_file)

    def _disable_colors(self) -> None:
        """Clear all ANSI escape codes."""
        self.HEADER = ''
        self.OKBLUE = ''
        self.OKCYAN = ''
        self.OKGREEN = ''
        self.WARNING = ''
        self.FAIL = ''
        self.ENDC = ''
        self.BOLD = ''
        self.UNDERLINE = ''
        self.DIM = ''

    @property
    def log_file(self) -> Optional[Path]:
        return self._log_file

    @log_file.setter
    def log_file(self, value: Optional[Union[str, Path, bool]]) -> None:
        self.set_log_file(value)

    def set_log_file(self, log_file: Optional[Union[str, Path, bool]]) -> None:
        if log_file is True:
            log_file = "main.log"

        if not log_file:
            self._log_file = None
            return

        from . import config
        path = Path(log_file)
        if not path.is_absolute():
            # Use project-root log directory for relative paths
            self._log_file = config.LOG_DIR / path
        else:
            self._log_file = path

        if self.log_mode == "overwrite":
            # Create/truncate file once
            try:
                self._log_file.parent.mkdir(parents=True, exist_ok=True)
                with open(self._log_file, 'w', encoding='utf-8'):
                    pass
            except Exception:
                pass

    def format_path(self, path: Optional[Union[str, Path]]) -> str:
        if not path:
            return ""

        # Convert to path object and simplify
        path_obj = Path(path).resolve()

        # 1. Try to format relative to data_root
        if self.data_root:
            try:
                # If path equals data_root, it should be soter://workspace/
                if path_obj == self.data_root.resolve():
                    return "soter://workspace/"

                # If path is inside data_root
                if path_obj.is_relative_to(self.data_root.resolve()):
                    rel = path_obj.relative_to(self.data_root.resolve())
                    return f"soter://workspace/{rel}"
            except ValueError:
                pass

        # 2. Fallback to just name or absolute path if not in data_root
        return str(path_obj)


    def debug(self, msg: str) -> None:
        """Debug message; only shown in debug mode."""
        if self.debug_mode:
            self._print(f"{self.DIM}[DEBUG]{self.ENDC} {msg}")

    def t(self, key: str, **kwargs: Any) -> str:
        """Translation helper that uses logger's language"""
        return _(key, lang=self.lang, **kwargs)

    def _format(self, msg: str) -> str:
        if self.show_timestamp:
            now = datetime.datetime.now()
            ts = now.strftime("%Y-%m-%d %H:%M:%S.") + f"{now.microsecond:06d} "
            return f"{self.DIM}{ts}{self.ENDC}{msg}"
        return msg

    def _strip_ansi(self, text: str) -> str:
        """Remove ANSI escape sequences from a string."""
        ansi_escape = re.compile(r'\x1b\[[0-9;]*m')
        return ansi_escape.sub('', text)

    def _print(self, msg: str, **kwargs: Any) -> None:
        formatted = self._format(msg)
        if not self.quiet:
            print(formatted, **kwargs)

        if self.log_file and isinstance(self.log_file, (str, Path)):
            plain_text = self._strip_ansi(formatted)
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(plain_text + kwargs.get('end', '\n'))

    def step_start(self, step_num: Union[int, str], title: str) -> None:
        msg = f"{self.BOLD}{self.OKBLUE}" + _("logger_step_alt", num=step_num, title=title, lang=self.lang) + f"{self.ENDC}"
        self._print(msg, end='')

    def detail(self, msg: str) -> None:
        msg_str = str(msg)
        if "[Warning]" in msg_str or "WARNING" in msg_str:
            self.had_warnings = True
            if msg_str not in self.captured_messages:
                self.captured_messages.append(msg_str)
        if self.verbose:
            self._print(f"{self.OKCYAN}" + _("logger_details", msg=msg, lang=self.lang) + f"{self.ENDC}")

    def step_success(self) -> None:
        if self.verbose:
            self._print(f" {self.OKGREEN}" + _("logger_done", lang=self.lang) + f"{self.ENDC}")
        else:
            msg = f" {self.OKGREEN}" + _("logger_ok", lang=self.lang) + f"{self.ENDC}"
            if not self.quiet:
                print(msg)
            if self.log_file and isinstance(self.log_file, (str, Path)):
                with open(self.log_file, 'a', encoding='utf-8') as f:
                    f.write(self._strip_ansi(msg) + "\n")

    def info(self, msg: str) -> None:
        """Informational message; suppressed by quiet flag."""
        formatted = self._format(msg)
        if not self.quiet:
            print(formatted)
        if self.log_file and isinstance(self.log_file, (str, Path)):
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(self._strip_ansi(formatted) + '\n')

    def warning(self, msg: str) -> None:
        self.had_warnings = True
        msg_str = str(msg)
        if msg_str not in self.captured_messages:
            self.captured_messages.append(msg_str)
        self._print(f"{self.WARNING}" + self.t("logger_warning_prefix", msg=msg) + f"{self.ENDC}")

    def error(self, msg: str) -> None:
        self.step_error(msg)

    def step_error(self, msg: str) -> None:
        if not self.verbose:
            if not self.quiet:
                print(f"{self.FAIL}" + _("logger_fail", lang=self.lang) + f"{self.ENDC}")
            if self.log_file and isinstance(self.log_file, (str, Path)):
                with open(self.log_file, 'a', encoding='utf-8') as f:
                    f.write(_("logger_fail", lang=self.lang) + "\n")
        msg_str = str(msg)
        if msg_str not in self.captured_messages:
            self.captured_messages.append(msg_str)
        self._print(f"{self.FAIL}" + _("logger_error_prefix", lang=self.lang, msg=msg) + f"{self.ENDC}")
