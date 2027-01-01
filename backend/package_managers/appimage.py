"""AppImage detection and removal.

AppImages are self-contained executables, not packages installed by a package
manager. Detection is evidence-based: a file must be an ELF binary carrying
the AppImage magic bytes, or be referenced by a .desktop entry whose Exec
resolves to such a file.
"""

from __future__ import annotations

import os
import shlex
import shutil
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .base import PackageManager


def _is_appimage_file(path: Path) -> bool:
    """Return True if *path* is a regular file with a valid AppImage header."""
    try:
        if not path.is_file():
            return False
        with open(path, "rb") as handle:
            head = handle.read(11)
    except OSError:
        return False
    return (
        len(head) >= 11
        and head[:4] == b"\x7fELF"
        and head[8:10] == b"AI"
        and head[10] in (1, 2)
    )


def _normalize(path: Path | str) -> str:
    try:
        return str(Path(path).expanduser().resolve())
    except OSError:
        return str(Path(path).expanduser().absolute())


def _scan_directories() -> List[Tuple[Path, int]]:
    home = Path.home()
    return [
        (home / "Applications", 2),
        (home / "AppImages", 1),
        (home / "Downloads", 1),
        (home / "bin", 1),
        (home / ".local" / "bin", 1),
        (Path("/opt"), 1),
        (Path("/usr/local/bin"), 1),
    ]


def _iter_files(root: Path, max_depth: int) -> Iterable[Path]:
    if not root.is_dir():
        return
    try:
        entries = sorted(root.iterdir())
    except OSError:
        return
    for entry in entries:
        if entry.name.startswith("."):
            continue
        try:
            if entry.is_dir() and not entry.is_symlink():
                if max_depth > 1:
                    yield from _iter_files(entry, max_depth - 1)
            elif entry.is_file():
                yield entry
        except OSError:
            continue


def _scan_appimages() -> Dict[str, Dict[str, Any]]:
    found: Dict[str, Dict[str, Any]] = {}
    for root, depth in _scan_directories():
        for path in _iter_files(root, depth):
            if not _is_appimage_file(path):
                continue
            key = _normalize(path)
            if key in found:
                continue
            try:
                size = path.stat().st_size
            except OSError:
                size = 0
            found[key] = {
                "id": f"appimage:{key}",
                "name": Path(key).stem,
                "version": "",
                "arch": "",
                "size": size,
                "summary": "",
                "install_time": 0,
                "vendor": "",
                "source_package": "",
                "source": "appimage",
                "package_id": key,
                "location": key,
            }
    return found


def _path_from_exec(exec_line: str) -> Optional[str]:
    """Extract an existing AppImage path from a desktop Exec line."""
    try:
        tokens = shlex.split(exec_line)
    except ValueError:
        tokens = exec_line.split()

    for token in tokens:
        token = token.strip()
        if not token or token.startswith("%"):
            continue
        if token in ("env",) or ("=" in token and not token.startswith("/")):
            continue
        candidate = Path(os.path.expanduser(token))
        if not candidate.is_absolute():
            continue
        if not _is_appimage_file(candidate):
            continue
        return _normalize(candidate)
    return None


def _extract_appimage_path_from_exec(exec_line: str) -> Optional[str]:
    """Extract a candidate AppImage path from a desktop Exec line.

    Unlike :func:`_path_from_exec`, this does not require the file to exist
    or be a valid AppImage; it returns the first absolute path that looks
    like an AppImage (ends with .AppImage or .appimage, case-insensitive).
    """
    try:
        tokens = shlex.split(exec_line)
    except ValueError:
        tokens = exec_line.split()

    for token in tokens:
        token = token.strip()
        if not token or token.startswith("%"):
            continue
        if token in ("env",) or ("=" in token and not token.startswith("/")):
            continue
        candidate = Path(os.path.expanduser(token))
        if not candidate.is_absolute():
            continue
        # Heuristic: AppImage files typically have .AppImage or .appimage suffix.
        if candidate.suffix.lower() in (".appimage",):
            return _normalize(candidate)
    return None


def _is_stale_appimage_desktop(entry: Dict[str, str]) -> bool:
    """Return True if the desktop entry points to a deleted AppImage file."""
    exec_line = entry.get("Exec", "")
    # Strong hint: explicit X-AppImage-Version key.
    if entry.get("X-AppImage-Version"):
        appimage_path = _extract_appimage_path_from_exec(exec_line)
        if appimage_path:
            path = Path(appimage_path)
            return not (path.is_file() and _is_appimage_file(path))
    # Fallback: Exec points to a .AppImage file that no longer exists/valid.
    appimage_path = _extract_appimage_path_from_exec(exec_line)
    if not appimage_path:
        return False
    path = Path(appimage_path)
    if not path.is_file():
        return True
    return not _is_appimage_file(path)


class AppImageManager(PackageManager):
    id = "appimage"
    display_name = "AppImage"
    # No package manager executable is required.
    executable = ""
    package_pattern = r"^/.*$"

    def is_available(self) -> bool:
        return True

    def is_valid_package_name(self, package_id: str) -> bool:
        if not package_id or not os.path.isabs(package_id):
            return False
        if any(ch in package_id for ch in ("\x00", "\n", "\r")):
            return False
        if ".." in Path(package_id).parts:
            return False
        return _is_appimage_file(Path(package_id))

    def detect_packages(self) -> Dict[str, Dict[str, Any]]:
        return _scan_appimages()

    def _file_metadata(self, package_id: str) -> Dict[str, Any]:
        path = Path(package_id)
        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        return {
            "id": f"appimage:{package_id}",
            "name": path.stem,
            "version": "",
            "arch": "",
            "size": size,
            "summary": "",
            "install_time": 0,
            "vendor": "",
            "source_package": "",
            "source": "appimage",
            "package_id": package_id,
            "location": package_id,
        }

    def resolve_owner(
        self,
        path: Path,
        entry: Dict[str, str],
        packages: Dict[str, Dict[str, Any]],
        desktop_id: str,
    ) -> Optional[str]:
        appimage_path = _path_from_exec(entry.get("Exec", ""))
        if appimage_path and _is_appimage_file(Path(appimage_path)):
            return appimage_path
        return None

    def metadata_for(
        self,
        package_id: str,
        path: Path,
        entry: Dict[str, str],
        packages: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Any]:
        pkg = dict(packages.get(package_id) or self._file_metadata(package_id))
        version = (entry.get("X-AppImage-Version") or "").strip()
        if version:
            pkg["version"] = version
        summary = (entry.get("Comment") or "").strip()
        if summary:
            pkg["summary"] = summary
        pkg["location"] = package_id
        return pkg

    def unlisted_applications(
        self,
        packages: Dict[str, Dict[str, Any]],
        matched_ids: set,
    ) -> List[Dict[str, Any]]:
        apps: List[Dict[str, Any]] = []
        for package_id, pkg in packages.items():
            if package_id in matched_ids:
                continue
            apps.append({
                "id": f"appimage:{package_id}",
                "name": pkg.get("name") or Path(package_id).stem,
                "version": pkg.get("version", ""),
                "source": "appimage",
                "source_label": self.display_name,
                "package_id": package_id,
                "size": pkg.get("size", 0),
                "summary": pkg.get("summary", ""),
                "arch": "",
                "vendor": "",
                "install_time": 0,
                "installation": "",
                "source_package": "",
                "desktop_id": "",
                "icon": "application-x-executable",
                "exec": package_id,
                "desktop_file": "",
                "location": package_id,
            })
        return apps

    def removal_argv(
        self,
        app: Dict[str, Any],
        extra_packages: Optional[List[str]] = None,
    ) -> List[str]:
        package_id = app.get("package_id", "")
        if not self.is_valid_package_name(package_id):
            return []
        if shutil.which("gio"):
            return ["gio", "trash", "--", package_id]
        return ["rm", "--", package_id]

    def batch_removal_commands(
        self,
        apps: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        paths: List[str] = []
        names: List[str] = []
        for app in apps:
            package_id = app.get("package_id", "")
            if self.is_valid_package_name(package_id) and package_id not in paths:
                paths.append(package_id)
                names.append(app.get("name", package_id))
        if not paths:
            return []
        if shutil.which("gio"):
            argv = ["gio", "trash", "--"] + paths
        else:
            argv = ["rm", "--"] + paths
        return [{
            "label": self.display_name,
            "argv": argv,
            "app_names": names,
            "package_ids": paths,
        }]
