"""RPM-based detection and removal (Fedora, RHEL, openSUSE, ...)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..command import run_command
from .base import PackageManager


_QUERY_FORMAT = (
    "%{NAME}\\t%{VERSION}\\t%{RELEASE}\\t%{ARCH}\\t"
    "%{SIZE}\\t%{SUMMARY}\\t%{INSTALLTIME}\\t%{VENDOR}\\t%{SOURCERPM}\\n"
)

_DETAILS_FORMAT = (
    "%{NAME}\\t%{VERSION}\\t%{RELEASE}\\t%{ARCH}\\t"
    "%{SIZE}\\t%{SUMMARY}\\t%{DESCRIPTION}\\t%{URL}\\t"
    "%{LICENSE}\\t%{VENDOR}\\t%{INSTALLTIME}\\t%{BUILDTIME}\\n"
)


def _clean(value: str) -> str:
    return "" if value in ("", "(none)") else value


def detect_rpm_packages() -> List[Dict[str, Any]]:
    """Detect installed RPM packages using the rpm database."""
    result = run_command(["rpm", "-qa", "--queryformat", _QUERY_FORMAT])
    if result is None or result.returncode != 0:
        return []

    packages: List[Dict[str, Any]] = []
    for line in result.stdout.splitlines():
        if not line:
            continue
        parts = line.split("\t")
        if len(parts) < 8:
            continue
        name, version, release, arch, size_str, summary, install_time, vendor = parts[:8]
        source_package = parts[8] if len(parts) > 8 else ""
        packages.append({
            "id": f"rpm:{name}",
            "name": name,
            "version": version,
            "release": release,
            "arch": arch,
            "size": int(size_str) if size_str.isdigit() else 0,
            "summary": _clean(summary),
            "install_time": int(install_time) if install_time.isdigit() else 0,
            "vendor": _clean(vendor),
            "source_package": _clean(source_package),
            "source": "rpm",
            "package_id": name,
        })
    return packages


def get_rpm_package_details(package_name: str) -> Dict[str, Any]:
    """Get detailed information for one RPM package."""
    result = run_command(["rpm", "-q", "--queryformat", _DETAILS_FORMAT, package_name], timeout=10)
    if result is None or result.returncode != 0:
        return {}
    parts = result.stdout.strip().split("\t")
    if len(parts) < 11:
        return {}
    return {
        "name": parts[0],
        "version": parts[1],
        "release": parts[2],
        "arch": parts[3],
        "size": int(parts[4]) if parts[4].isdigit() else 0,
        "summary": _clean(parts[5]),
        "description": _clean(parts[6]),
        "url": _clean(parts[7]),
        "license": _clean(parts[8]),
        "vendor": _clean(parts[9]),
        "install_time": int(parts[10]) if parts[10].isdigit() else 0,
        "build_time": int(parts[11]) if len(parts) > 11 and parts[11].isdigit() else 0,
    }


def get_rpm_files(package_name: str) -> List[str]:
    """Get the file list installed by an RPM package."""
    result = run_command(["rpm", "-ql", package_name], timeout=10)
    if result is None or result.returncode != 0:
        return []
    return [line for line in result.stdout.splitlines() if line]


def _installed_from_source(source_package: str) -> List[Dict[str, Any]]:
    if not source_package:
        return []
    result = run_command(
        ["rpm", "-qa", "--qf", "%{NAME}\t%{SIZE}\t%{SUMMARY}\t%{SOURCERPM}\n"]
    )
    if result is None or result.returncode != 0:
        return []

    peers: List[Dict[str, Any]] = []
    for line in result.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 4:
            continue
        name, size, summary, peer_source = parts[:4]
        if peer_source != source_package:
            continue
        peers.append({
            "name": name,
            "size": int(size) if size.isdigit() else 0,
            "summary": _clean(summary),
        })
    return peers


class RpmManager(PackageManager):
    id = "rpm"
    display_name = "RPM"
    executable = "rpm"
    package_pattern = r"^[A-Za-z0-9][A-Za-z0-9+._-]*$"

    def detect_packages(self) -> Dict[str, Dict[str, Any]]:
        return {pkg["name"]: pkg for pkg in detect_rpm_packages()}

    def owner_of_file(self, path: Path) -> Optional[str]:
        result = run_command(
            ["rpm", "-qf", "--qf", "%{NAME}", str(path)], timeout=10
        )
        if result is None or result.returncode != 0:
            return None
        owner = result.stdout.strip()
        return owner or None

    def removal_argv(
        self,
        app: Dict[str, Any],
        extra_packages: Optional[List[str]] = None,
    ) -> List[str]:
        packages = [app["package_id"]]
        for extra in extra_packages or []:
            if extra not in packages:
                packages.append(extra)

        # Prefer a dependency-aware transaction; rpm -e is only a fallback.
        for tool, args in (
            ("dnf", ["sudo", "dnf", "remove"]),
            ("zypper", ["sudo", "zypper", "remove"]),
        ):
            if shutil.which(tool):
                return args + packages
        return ["sudo", "rpm", "-e"] + packages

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

    def related_packages(
        self,
        app: Dict[str, Any],
        all_apps: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        owner = (app.get("package_id") or "").strip()
        if not owner:
            return []
        source_package = app.get("source_package") or ""
        if not source_package:
            result = run_command(
                ["rpm", "-q", "--qf", "%{SOURCERPM}", owner], timeout=10
            )
            if result is not None and result.returncode == 0:
                source_package = result.stdout.strip()
        if not source_package or source_package == "(none)":
            return []

        desktop_owners = {
            item.get("package_id")
            for item in all_apps
            if item.get("source") == "rpm"
        }
        related = [
            peer
            for peer in _installed_from_source(source_package)
            if peer["name"] != owner and peer["name"] in desktop_owners
        ]
        related.sort(key=lambda item: item["name"])
        return related
