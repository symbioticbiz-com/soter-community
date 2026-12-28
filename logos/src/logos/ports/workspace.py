"""Workspace ports (FS and VCS handling separation from Portal).

SOTER core and SOTER portal talk to workspace storage (files and version control)
exclusively through these ports. Two adapters implement them: local filesystem
(`adapters/workspace/local_fs.py`) and Git local mirror (`adapters/workspace/git_local_mirror.py`).
Direct imports of workspace internals or raw filesystem/subprocess operations outside
`adapters/workspace/` are forbidden (enforced by `tests/unit/test_architecture.py`).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional


class WorkspaceContextError(ValueError):
    """Exception raised when workspace context configuration is invalid or missing."""


SUPPORTED_VCS_MODES = {"fs_git_mirror", "git_mirror", "fs_only", "disabled", "remote_git_source"}


@dataclass(frozen=True)
class WorkspaceContext:
    """Explicit value object describing a tenant workspace configuration."""

    workspace_dir: Path
    enabled: bool = True
    mode: str = "fs_git_mirror"
    git_remote_url: Optional[str] = None
    subdomain: Optional[str] = None

    def __post_init__(self) -> None:
        path = Path(self.workspace_dir)
        if not path.is_absolute():
            raise WorkspaceContextError(f"Workspace directory must be an absolute path, got '{self.workspace_dir}'")

        if self.mode not in SUPPORTED_VCS_MODES:
            raise WorkspaceContextError(
                f"Unsupported VCS mode '{self.mode}'. Must be one of {sorted(list(SUPPORTED_VCS_MODES))}"
            )

        if self.mode == "git_mirror" and not self.git_remote_url:
            raise WorkspaceContextError("git_remote_url is required when mode is 'git_mirror'")


class WorkspaceFilePort(ABC):
    """File side: filesystem operations inside tenant workspace."""

    @abstractmethod
    def read_file(self, rel_path: str) -> str:
        """Reads text content of a file relative to workspace root."""

    @abstractmethod
    def write_file(self, rel_path: str, content: str) -> None:
        """Writes text content to a file relative to workspace root."""

    @abstractmethod
    def delete_file(self, rel_path: str) -> None:
        """Deletes a file or empty directory relative to workspace root."""

    @abstractmethod
    def rename_file(self, old_rel_path: str, new_rel_path: str) -> None:
        """Renames or moves a file/directory relative to workspace root."""

    @abstractmethod
    def create_directory(self, rel_path: str) -> None:
        """Creates a directory (and parents) relative to workspace root."""

    @abstractmethod
    def list_tree(self, type_name: str = "search", recursive: bool = True) -> List[Dict[str, Any]]:
        """Returns the full recursive file tree structure for workspace."""

    @abstractmethod
    def exists(self, rel_path: str) -> bool:
        """Checks if a path exists relative to workspace root."""


class WorkspaceVcsPort(ABC):
    """Version control side: repository state and synchronization."""

    @abstractmethod
    def init(self) -> None:
        """Initializes a version control repository in tenant workspace if not present."""

    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """Returns version control status (installed, is_repo, branch, status_text)."""

    @abstractmethod
    def sync(self, commit_msg: Optional[str] = None) -> Dict[str, Any]:
        """Stages, commits, pulls, and pushes workspace changes; returns status dict."""

    @abstractmethod
    def is_repo(self) -> bool:
        """Returns True if tenant workspace is a version control repository."""
