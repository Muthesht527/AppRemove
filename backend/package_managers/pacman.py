"""Pacman detection and removal for Arch-based distributions."""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..command import run_command
from .base import PackageManager, iter_path_chunks


_SIZE_UNITS = {
    "B": 1,
    "KiB": 1024,
    "MiB": 1024 ** 2,
    "GiB": 1024 ** 3,
    "TiB": 1024 ** 4,
}


def _parse_size(value: str) -> int:
    match = re.match(r"([0-9.]+)\s*([A-Za-z]+)", value.strip())
    if not match:
        return 0
    try:
        amount = float(match.group(1))
    except ValueError:
        return 0
    unit = match.group(2)
    return int(amount * _SIZE_UNITS.get(unit, 0))


def _parse_install_time(value: str) -> int:
    # pacman -Qi prints e.g. "Tue 15 Oct 2024 10:00:00 AM IST".
    # Drop the trailing timezone abbreviation and parse in C locale.
    words = value.strip().split()
    if len(words) < 6:
        return 0
    try:
        parsed = dt.datetime.strptime(
            " ".join(words[:6]), "%a %d %b %Y %I:%M:%S %p"
        )
        return int(parsed.timestamp())
    except ValueError:
        return 0


def _query_packages() -> List[Dict[str, Any]]:
    result = run_command(["pacman", "-Qi"], timeout=30)
    if result is None or result.returncode != 0:
        return []

    packages: List[Dict[str, Any]] = []
    block: Dict[str, str] = {}

    def flush():
        if not block.get("Name"):
            return
        name = block["Name"]
        packages.append({
            "id": f"pacman:{name}",
            "name": name,
            "version": block.get("Version", ""),
            "arch": block.get("Architecture", ""),
            "size": _parse_size(block.get("Installed Size", "")),
            "summary": block.get("Description", ""),
            "install_time": _parse_install_time(block.get("Install Date", "")),
            "vendor": block.get("Packager", ""),
            "source_package": "",
            "source": "pacman",
            "package_id": name,
        })

    for line in result.stdout.splitlines():
        if not line.strip():
            flush()
            block = {}
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        block[key.strip()] = value.strip()
    flush()
    return packages


def _parse_owner_line(line: str) -> Tuple[Optional[str], Optional[str]]:
    """Parse ``/<path> is owned by <pkg> <version>`` into (path, owner)."""
    marker = " is owned by "
    if marker not in line:
        return None, None
    path_text, rest = line.split(marker, 1)
    tokens = rest.split()
    if not tokens:
        return None, None
    return path_text, tokens[0]


def _query_owners_chunk(paths: List[Path]) -> Optional[Dict[Path, Optional[str]]]:
    result = run_command(
        ["pacman", "-Qo"] + [str(path) for path in paths], timeout=30
    )
    if result is None or result.returncode not in (0, 1):
        return None
    by_text = {str(path): path for path in paths}
    owners: Dict[Path, Optional[str]] = {}
    unmatched_owner_line = False
    for line in result.stdout.splitlines():
        path_text, owner = _parse_owner_line(line)
        if not path_text or not owner:
            continue
        path = by_text.get(path_text)
        if path is None:
            unmatched_owner_line = True
            continue
        owners[path] = owner
    if unmatched_owner_line:
        return None
    for path in paths:
        owners.setdefault(path, None)
    return owners


class PacmanManager(PackageManager):
    id = "pacman"
    display_name = "Pacman"
    executable = "pacman"
    package_pattern = r"^[A-Za-z0-9][A-Za-z0-9@._+-]*$"

    def detect_packages(self) -> Dict[str, Dict[str, Any]]:
        return {pkg["name"]: pkg for pkg in _query_packages()}

    def owner_of_file(self, path: Path) -> Optional[str]:
        result = run_command(["pacman", "-Qoq", str(path)], timeout=10)
        if result is not None and result.returncode == 0:
            owner = result.stdout.strip()
            if owner:
                return owner
        result = run_command(["pacman", "-Qo", str(path)], timeout=10)
        if result is None or result.returncode != 0:
            return None
        # Output: "/path is owned by package-name 1.2.3-1"
        text = result.stdout.strip()
        marker = " is owned by "
        if marker not in text:
            return None
        tokens = text.split(marker, 1)[1].split()
        return tokens[0] if tokens else None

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
        packages = [app["package_id"]]
        for extra in extra_packages or []:
            if extra not in packages:
                packages.append(extra)
        return ["sudo", "pacman", "-R"] + packages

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
