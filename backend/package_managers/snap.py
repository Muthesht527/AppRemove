"""Snap detection and removal (cross-distribution)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..command import run_command
from .base import PackageManager


_SNAP_BIN_RE = re.compile(r"(?:/snap/bin/|snap\s+run\s+)([a-z0-9][a-z0-9-]*)")


def detect_snap_apps() -> List[Dict[str, Any]]:
    """Detect installed Snap packages via ``snap list``."""
    result = run_command(["snap", "list"], timeout=30)
    if result is None or result.returncode != 0:
        return []

    apps: List[Dict[str, Any]] = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if parts[0].lower() == "name" or line.startswith("No snaps"):
            continue
        if len(parts) < 2:
            continue
        name = parts[0]
        version = parts[1]
        apps.append({
            "id": f"snap:{name}",
            "name": name,
            "version": version,
            "arch": "",
            "size": 0,
            "summary": "",
            "install_time": 0,
            "vendor": parts[4] if len(parts) > 4 else "",
            "source_package": "",
            "source": "snap",
            "package_id": name,
        })
    return apps


class SnapManager(PackageManager):
    id = "snap"
    display_name = "Snap"
    executable = "snap"
    package_pattern = r"^[a-z0-9][a-z0-9-]*$"

    def detect_packages(self) -> Dict[str, Dict[str, Any]]:
        return {pkg["name"]: pkg for pkg in detect_snap_apps()}

    def resolve_owner(
        self,
        path: Path,
        entry: Dict[str, str],
        packages: Dict[str, Dict[str, Any]],
        desktop_id: str,
    ) -> Optional[str]:
        path_text = str(path)
        if "snapd/desktop/applications" in path_text:
            prefix = path.stem.split("_", 1)[0]
            if prefix in packages:
                return prefix
        match = _SNAP_BIN_RE.search(entry.get("Exec", ""))
        if match and match.group(1) in packages:
            return match.group(1)
        return None

    def removal_argv(
        self,
        app: Dict[str, Any],
        extra_packages: Optional[List[str]] = None,
    ) -> List[str]:
        packages = [app["package_id"]]
        for extra in extra_packages or []:
            if extra not in packages:
                packages.append(extra)
        return ["sudo", "snap", "remove"] + packages

    def batch_removal_commands(
        self,
        apps: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        packages: List[str] = []
        names: List[str] = []
        for app in apps:
            package_id = app.get("package_id", "")
            if package_id and package_id not in packages:
                packages.append(package_id)
                names.append(app.get("name", package_id))
        if not packages:
            return []
        argv = self.removal_argv({"package_id": packages[0]}, packages[1:])
        if not argv:
            return []
        return [{
            "label": self.display_name,
            "argv": argv,
            "app_names": names,
            "package_ids": packages,
        }]
