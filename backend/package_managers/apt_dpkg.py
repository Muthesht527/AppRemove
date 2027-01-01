"""APT/DPKG detection and removal for Debian-based distributions."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..command import run_command
from .base import PackageManager, iter_path_chunks


_QUERY_WITH_SUMMARY = (
    "${Package}\t${Version}\t${Architecture}\t${Installed-Size}\t"
    "${binary:Summary}\t${Status}\n"
)
_QUERY_BASIC = (
    "${Package}\t${Version}\t${Architecture}\t${Installed-Size}\t${Status}\n"
)


def _query_packages() -> List[Dict[str, Any]]:
    result = run_command(
        ["dpkg-query", "-W", "-f", _QUERY_WITH_SUMMARY], timeout=30
    )
    has_summary = result is not None and result.returncode == 0
    if not has_summary:
        result = run_command(["dpkg-query", "-W", "-f", _QUERY_BASIC], timeout=30)
    if result is None or result.returncode != 0:
        return []

    packages: List[Dict[str, Any]] = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if has_summary:
            if len(parts) < 6:
                continue
            name, version, arch, installed_kb, summary, status = parts[:6]
        else:
            if len(parts) < 5:
                continue
            name, version, arch, installed_kb, status = parts[:5]
            summary = ""
        if "installed" not in status.split():
            continue
        try:
            size = int(installed_kb) * 1024
        except ValueError:
            size = 0
        packages.append({
            "id": f"deb:{name}",
            "name": name,
            "version": version,
            "arch": arch,
            "size": size,
            "summary": summary,
            "install_time": 0,
            "vendor": "",
            "source_package": "",
            "source": "deb",
            "package_id": name,
        })
    return packages


def _first_owner(owners_part: str) -> Optional[str]:
    for owner in owners_part.split(","):
        owner = owner.strip()
        if owner and "/" not in owner:
            return owner
    return None


def _query_owners_chunk(paths: List[Path]) -> Optional[Dict[Path, Optional[str]]]:
    result = run_command(
        ["dpkg-query", "-S"] + [str(path) for path in paths], timeout=30
    )
    if result is None or result.returncode not in (0, 1):
        return None
    by_text = {str(path): path for path in paths}
    owners: Dict[Path, Optional[str]] = {}
    unmatched_owner_line = False
    for line in result.stdout.splitlines():
        if ": " not in line:
            continue
        owners_part, rest = line.split(": ", 1)
        owner = _first_owner(owners_part)
        if not owner:
            continue
        candidates = [rest]
        if ", " in rest:
            candidates.extend(rest.split(", "))
        matched = False
        for candidate in candidates:
            path = by_text.get(candidate)
            if path is not None:
                owners.setdefault(path, owner)
                matched = True
        if not matched:
            unmatched_owner_line = True
    if unmatched_owner_line:
        return None
    for path in paths:
        owners.setdefault(path, None)
    return owners


class DebManager(PackageManager):
    id = "deb"
    display_name = "APT/DEB"
    executable = "dpkg-query"
    package_pattern = r"^[a-z0-9][a-z0-9+.-]*$"

    def detect_packages(self) -> Dict[str, Dict[str, Any]]:
        return {pkg["name"]: pkg for pkg in _query_packages()}

    def owner_of_file(self, path: Path) -> Optional[str]:
        result = run_command(["dpkg-query", "-S", str(path)], timeout=10)
        if result is None or result.returncode != 0:
            return None
        for line in result.stdout.splitlines():
            if ": " not in line:
                continue
            owner = _first_owner(line.split(": ", 1)[0])
            if owner:
                return owner
        return None

    def _owners_of_files(self, paths: List[Path]) -> Dict[Path, Optional[str]]:
        unique_paths = list(dict.fromkeys(paths))
        owners: Dict[Path, Optional[str]] = {}
        for chunk in iter_path_chunks(unique_paths):
            batch = _query_owners_chunk(chunk)
            if batch is None:
                for path in chunk:
                    owners[path] = self.owner_of_file(path)
            else:
                owners.update(batch)
        return owners

    def resolve_owners(
        self,
        entries: List[Tuple[Path, Dict[str, str], str]],
        packages: Dict[str, Dict[str, Any]],
    ) -> Dict[Path, Optional[str]]:
        owners = self._owners_of_files([path for path, _, _ in entries])
        return {
            path: owner if owner in packages else None
            for path, owner in owners.items()
        }

    def removal_argv(
        self,
        app: Dict[str, Any],
        extra_packages: Optional[List[str]] = None,
    ) -> List[str]:
        tool = "apt" if shutil.which("apt") else "apt-get"
        if not shutil.which(tool):
            return []
        packages = [app["package_id"]]
        for extra in extra_packages or []:
            if extra not in packages:
                packages.append(extra)
        return ["sudo", tool, "remove"] + packages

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
