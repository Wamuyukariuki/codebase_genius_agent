"""
Git utilities for cloning and managing repositories.
"""
import os
import shutil
import re
from pathlib import Path
from typing import Optional, Dict, List, Any
from git import Repo, GitCommandError
import logging
import fnmatch
import subprocess
import tempfile
import stat

logger = logging.getLogger(__name__)


class GitHelper:
    """Helper class for Git operations."""

    # Use globs for ignore patterns where appropriate
    IGNORE_DIRS = {
        ".git",
        "__pycache__",
        "node_modules",
        ".venv",
        "venv",
        ".pytest_cache",
        ".mypy_cache",
        "dist",
        "build",
        ".tox",
        ".eggs",
        "*.egg-info",
        ".DS_Store",
        "coverage",
        ".coverage",
        "htmlcov",
        ".idea",
        ".vscode",
        "temp",
        "tmp",
    }

    IGNORE_EXTENSIONS = {
        ".pyc",
        ".pyo",
        ".pyd",
        ".so",
        ".dll",
        ".dylib",
        ".egg",
        ".log",
        ".swp",
        ".swo",
        ".bak",
        ".tmp",
    }

    def __init__(self, temp_dir: str = "./temp"):
        """Initialize Git helper with temp directory."""
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def _normalize_url(self, url: str) -> str:
        return url.strip()

    def validate_github_url(self, url: str) -> Dict[str, Any]:
        """
        Validate and parse GitHub URL.

        Returns dict with: valid (bool), owner (str|None), repo (str|None), full_name (str|None), error (str|None)
        """
        url = self._normalize_url(url)
        patterns = [
            r"https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$",
            r"git@github\.com:([^/]+)/([^/]+?)(?:\.git)?$",
        ]

        for pattern in patterns:
            match = re.match(pattern, url)
            if match:
                owner, repo = match.groups()
                repo = repo.rstrip("/")
                return {
                    "valid": True,
                    "owner": owner,
                    "repo": repo,
                    "full_name": f"{owner}/{repo}",
                    "error": None,
                }

        return {"valid": False, "owner": None, "repo": None, "full_name": None, "error": "Invalid GitHub URL format"}

    def clone_repository(self, url: str, force: bool = False, shallow: bool = True, timeout: int = 120) -> Dict[str, Any]:
        """
        Clone a GitHub repository.

        Args:
            url: GitHub repository URL
            force: If True, remove existing directory and re-clone
            shallow: If True, perform a shallow clone (depth=1)
            timeout: maximum seconds allowed for clone subprocess fallback

        Returns:
            Dict with: success (bool), path (str|None), error (str|None), cached (bool)
        """
        validation = self.validate_github_url(url)
        if not validation["valid"]:
            return {"success": False, "path": None, "error": validation["error"], "cached": False}

        repo_name = validation["repo"]
        clone_path = (self.temp_dir / repo_name).resolve()

        # If already cloned
        if clone_path.exists():
            if force:
                logger.info("Removing existing directory: %s", clone_path)
                self._safe_rmtree(clone_path)
            else:
                logger.info("Repository already exists at: %s", clone_path)
                return {"success": True, "path": str(clone_path), "error": None, "cached": True}

        # Prefer GitPython for clone, but fallback to subprocess if needed (to support timeout)
        try:
            logger.info("Attempting shallow clone via GitPython: %s -> %s", url, clone_path)
            depth = 1 if shallow else None
            if shallow:
                # GitPython doesn't have direct depth parameter; use subprocess for shallow
                raise RuntimeError("Use subprocess for shallow clone to support depth and timeout reliably")
            Repo.clone_from(url, clone_path)
            return {"success": True, "path": str(clone_path), "error": None, "cached": False}
        except Exception as e:
            logger.debug("GitPython clone failed or skipped: %s", e)
            # Fallback to robust subprocess call (supports depth and timeout)
            try:
                logger.info("Falling back to git subprocess clone (timeout=%ss)", timeout)
                clone_cmd = ["git", "clone"]
                if shallow:
                    clone_cmd += ["--depth", "1"]
                clone_cmd += [url, str(clone_path)]
                subprocess.run(clone_cmd, check=True, timeout=timeout, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                return {"success": True, "path": str(clone_path), "error": None, "cached": False}
            except subprocess.CalledProcessError as cpe:
                stderr = cpe.stderr.decode(errors="ignore") if cpe.stderr else str(cpe)
                msg = f"Failed to clone repository (git error): {stderr}"
                logger.error(msg)
                # ensure partial clone cleaned
                if clone_path.exists():
                    self._safe_rmtree(clone_path)
                return {"success": False, "path": None, "error": msg, "cached": False}
            except subprocess.TimeoutExpired:
                msg = f"Git clone timed out after {timeout} seconds"
                logger.error(msg)
                if clone_path.exists():
                    self._safe_rmtree(clone_path)
                return {"success": False, "path": None, "error": msg, "cached": False}
            except Exception as e2:
                msg = f"Unexpected error during cloning: {e2}"
                logger.exception(msg)
                if clone_path.exists():
                    self._safe_rmtree(clone_path)
                return {"success": False, "path": None, "error": msg, "cached": False}

    def _matches_ignore(self, name: str) -> bool:
        """Check a filename/dirname against ignore patterns (globs supported)."""
        for pat in self.IGNORE_DIRS:
            if fnmatch.fnmatch(name, pat):
                return True
        return False

    def _safe_rmtree(self, path: Path) -> None:
        """Recursively remove directory and handle readonly files on Windows."""
        def onerror(func, path_str, exc_info):
            # attempt to make writable and retry
            try:
                os.chmod(path_str, stat.S_IWRITE)
                func(path_str)
            except Exception:
                logger.exception("Failed to remove %s", path_str)
        shutil.rmtree(path, onerror=onerror)

    def build_file_tree(self, repo_path: str, max_depth: int = 5) -> Dict[str, Any]:
        """
        Build a hierarchical file tree structure.

        Args:
            repo_path: Path to the repository
            max_depth: Maximum depth to traverse

        Returns:
            Dict with tree structure and statistics
        """
        repo_path = Path(repo_path)
        if not repo_path.exists():
            return {"success": False, "error": "Repository path does not exist", "tree": None, "stats": None}

        file_tree: Dict[str, Any] = {"name": repo_path.name, "type": "directory", "children": [], "path": str(repo_path)}
        stats = {"total_files": 0, "total_dirs": 0, "file_types": {}, "largest_files": []}

        def should_ignore(path: Path) -> bool:
            """Check if path should be ignored."""
            # Skip hidden files/dirs (but allow .env and .gitignore)
            if path.name.startswith(".") and path.name not in {".env", ".gitignore"}:
                # allow .git handling below
                pass
            # Exact or glob match against IGNORE_DIRS
            if self._matches_ignore(path.name):
                return True
            # extension based ignores
            if path.suffix and path.suffix in self.IGNORE_EXTENSIONS:
                return True
            # ignore .git directory contents
            if ".git" in path.parts:
                return True
            return False

        def traverse(current_path: Path, current_node: Dict[str, Any], depth: int):
            if depth > max_depth:
                return
            try:
                items = sorted(current_path.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
            except PermissionError:
                logger.warning("Permission denied: %s", current_path)
                return
            except Exception as e:
                logger.error("Error listing directory %s: %s", current_path, e)
                return

            for item in items:
                if should_ignore(item):
                    continue
                if item.is_dir():
                    stats["total_dirs"] += 1
                    dir_node: Dict[str, Any] = {
                        "name": item.name,
                        "type": "directory",
                        "children": [],
                        "path": str(item.relative_to(repo_path)),
                    }
                    current_node["children"].append(dir_node)
                    traverse(item, dir_node, depth + 1)
                elif item.is_file():
                    stats["total_files"] += 1
                    ext = item.suffix or "no_extension"
                    stats["file_types"][ext] = stats["file_types"].get(ext, 0) + 1
                    try:
                        size = item.stat().st_size
                    except Exception:
                        size = 0
                    stats["largest_files"].append({"name": item.name, "path": str(item.relative_to(repo_path)), "size": size})
                    file_node = {"name": item.name, "type": "file", "path": str(item.relative_to(repo_path)), "extension": item.suffix, "size": size}
                    current_node["children"].append(file_node)

        traverse(repo_path, file_tree, 0)

        stats["largest_files"] = sorted(stats["largest_files"], key=lambda x: x["size"], reverse=True)[:10]

        return {"success": True, "tree": file_tree, "stats": stats, "error": None}

    def find_entry_points(self, repo_path: str) -> List[str]:
        """
        Find likely entry point files in the repository.

        Returns list of file paths relative to repo root.
        """
        repo_path = Path(repo_path)
        entry_points: List[str] = []

        patterns = [
            "main.py",
            "app.py",
            "run.py",
            "manage.py",
            "main.jac",
            "server.jac",
            "__main__.py",
            "index.py",
            "start.py",
            "cli.py",
        ]

        for pattern in patterns:
            for match in repo_path.rglob(pattern):
                if not any(self._matches_ignore(part) for part in match.parts):
                    entry_points.append(str(match.relative_to(repo_path)))
        # Deduplicate while preserving order
        seen = set()
        unique = []
        for p in entry_points:
            if p not in seen:
                unique.append(p)
                seen.add(p)
        return unique

    def read_readme(self, repo_path: str) -> Optional[str]:
        """
        Find and read README file.

        Returns README content or None if not found.
        """
        repo_path = Path(repo_path)
        readme_patterns = ["README.md", "README.rst", "README.txt", "README"]

        for pattern in readme_patterns:
            readme_path = repo_path / pattern
            if readme_path.exists():
                try:
                    return readme_path.read_text(encoding="utf-8")
                except Exception as e:
                    logger.error("Error reading README: %s", e)
                    return None
        # fallback: search case-insensitively
        for p in repo_path.iterdir():
            if p.is_file() and p.name.lower().startswith("readme"):
                try:
                    return p.read_text(encoding="utf-8")
                except Exception:
                    return None
        return None

    def cleanup(self, repo_name: Optional[str] = None) -> None:
        """
        Clean up cloned repositories.

        Args:
            repo_name: Specific repo to clean, or None to clean all
        """
        if repo_name:
            repo_path = (self.temp_dir / repo_name).resolve()
            if repo_path.exists():
                self._safe_rmtree(repo_path)
                logger.info("Cleaned up repository: %s", repo_name)
        else:
            if self.temp_dir.exists():
                self._safe_rmtree(self.temp_dir)
                self.temp_dir.mkdir(parents=True, exist_ok=True)
                logger.info("Cleaned up all repositories")
