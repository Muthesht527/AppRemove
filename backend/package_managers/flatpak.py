"""Flatpak detection and removal (cross-distribution)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..command import run_command
from .base import PackageManager


_FLATPAK_ID_RE = re.compile(
    r"flatpak\s+run\b[^;&|]*(?:^|\s)((?:[A-Za-z0-9_]+\.)+[A-Za-z0-9_]+)"
)


def get_flatpak_details(app_id: str) -> Dict[str, Any]:
    """Get detailed information for a specific Flatpak application."""
    result = run_command(["flatpak", "info", app_id], timeout=10)
    details: Dict[str, str] = {}
    if result is not None and result.returncode == 0:
        for line in result.stdout.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                details[key.strip().lower().replace(" ", "_")] = value.strip()

    size_str = details.get("installed_size", details.get("size", "0"))
    try:
        if "GB" in size_str:
            size = int(float(size_str.replace("GB", "").strip()) * 1024 ** 3)
        elif "MB" in size_str:
            size = int(float(size_str.replace("MB", "").strip()) * 1024 ** 2)
        elif "KB" in size_str:
            size = int(float(size_str.replace("KB", "").strip()) * 1024)
        else:
            size = int(size_str)
    except (ValueError, AttributeError):
        size = 0

    return {
        "size": size,
        "summary": details.get("summary", ""),
        "description": details.get("description", ""),
        "license": details.get("license", ""),
        "url": details.get("website", "") or details.get("url", ""),
        "installation": details.get("installation", ""),
    }


def get_flatpak_files(app_id: str) -> List[str]:
    """Get the installation location for a Flatpak application."""
    result = run_command(["flatpak", "info", "--show-location", app_id], timeout=10)
    if result is None or result.returncode != 0:
        return []
    location = result.stdout.strip()
    return [location] if location else []


def detect_flatpak_apps() -> List[Dict[str, Any]]:
    """Detect installed Flatpak applications."""
    result = run_command(
        [
            "flatpak", "list", "--app",
            "--columns=application,name,version,branch,origin,installation,ref",
        ],
        timeout=30,
    )
    if result is None or result.returncode != 0:
        return []

    apps: List[Dict[str, Any]] = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if parts[0].strip().lower() == "application":
            continue
        if len(parts) < 6:
            continue
        app_id, name, version, branch, origin, installation = parts[:6]
        details = get_flatpak_details(app_id)
        apps.append({
            "id": f"flatpak:{app_id}",
            "name": name if name else app_id,
            "version": version if version else "",
            "branch": branch if branch else "stable",
            "origin": origin if origin else "",
            "installation": installation if installation else "system",
            "app_id": app_id,
            "source": "flatpak",
            "package_id": app_id,
            "size": details.get("size", 0),
            "summary": details.get("summary", ""),
            "description": details.get("description", ""),
            "install_time": 0,
            "arch": "",
            "vendor": "",
            "source_package": "",
        })
    return apps


class FlatpakManager(PackageManager):
    id = "flatpak"
    display_name = "Flatpak"
    executable = "flatpak"
    package_pattern = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"

    def detect_packages(self) -> Dict[str, Dict[str, Any]]:
        return {app["app_id"]: app for app in detect_flatpak_apps()}

    def resolve_owner(
        self,
        path: Path,
        entry: Dict[str, str],
        packages: Dict[str, Dict[str, Any]],
        desktop_id: str,
    ) -> Optional[str]:
        exec_line = entry.get("Exec", "")
        match = _FLATPAK_ID_RE.search(exec_line)
        if match and match.group(1) in packages:
            return match.group(1)
        if "flatpak" in str(path):
            stem = path.stem
            if stem in packages:
                return stem
            # Desktop files may be suffixed with the app id (org.foo.Bar.desktop).
            for app_id in packages:
                if stem.startswith(app_id):
                    return app_id
        return None

    def removal_argv(
        self,
        app: Dict[str, Any],
        extra_packages: Optional[List[str]] = None,
    ) -> List[str]:
        command = ["flatpak", "uninstall"]
        installation = app.get("installation", "")
        if installation == "user":
            command.append("--user")
        elif installation:
            command.append("--system")
        command.append(app["package_id"])
        for extra in extra_packages or []:
            if extra != app["package_id"] and extra not in command:
                command.append(extra)
        return command

    def batch_removal_commands(
        self,
        apps: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        scoped: Dict[str, List[Dict[str, Any]]] = {}
        for app in apps:
            raw = app.get("installation", "")
            scope = "user" if raw == "user" else ("system" if raw else "")
            scoped.setdefault(scope, []).append(app)

        groups: List[Dict[str, Any]] = []
        for scope, scope_apps in scoped.items():
            ids: List[str] = []
            names: List[str] = []
            for app in scope_apps:
                package_id = app.get("package_id", "")
                if package_id and package_id not in ids:
                    ids.append(package_id)
                    names.append(app.get("name", package_id))
            if not ids:
                continue
            command = ["flatpak", "uninstall"]
            label = "Flatpak"
            if scope == "user":
                command.append("--user")
                label = "Flatpak (user)"
            elif scope == "system":
                command.append("--system")
                label = "Flatpak (system)"
            command.extend(ids)
            groups.append({
                "label": label,
                "argv": command,
                "app_names": names,
                "package_ids": ids,
            })
        return groups
