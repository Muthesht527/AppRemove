"""Find other applications installed from the same source package.

Fedora builds application suites (LibreOffice, VLC, ...) from one source RPM.
Binary packages from that source that have their own desktop entries are
independently launchable applications; they are the safe, useful candidates
for "remove the whole suite". Packages without a desktop entry (libraries,
data, language packs) are left to dnf's dependency handling, because removing
them could break sibling applications that are still wanted.
"""

import subprocess
from typing import Any, Dict, List, Optional


def _source_rpm(package: str) -> str:
    """Return the source RPM of an installed binary package."""
    try:
        result = subprocess.run(
            ["rpm", "-q", "--qf", "%{SOURCERPM}", package],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if result.returncode != 0:
        return ""
    value = result.stdout.strip()
    return value if value and value != "(none)" else ""


def _installed_from_source(source_rpm: str) -> List[Dict[str, Any]]:
    """Return installed binary packages built from ``source_rpm``."""
    if not source_rpm:
        return []
    try:
        result = subprocess.run(
            ["rpm", "-qa", "--qf", "%{NAME}\t%{SIZE}\t%{SUMMARY}\t%{SOURCERPM}\n"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []

    peers: List[Dict[str, Any]] = []
    for line in result.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 4:
            continue
        name, size, summary, peer_source = parts[:4]
        if peer_source != source_rpm:
            continue
        try:
            size_bytes = int(size)
        except ValueError:
            size_bytes = 0
        peers.append({
            "name": name,
            "size": size_bytes,
            "summary": summary if summary != "(none)" else "",
        })
    return peers


def find_related_packages(app: Dict[str, Any], all_apps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return sibling applications from the same source RPM.

    A package qualifies only if it is also a detected application (it has its
    own desktop entry), so removing it is an explicit user choice rather than a
    side effect on a shared component.
    """
    if app.get("source") != "rpm":
        return []

    owner = (app.get("package_id") or "").strip()
    if not owner:
        return []

    source_rpm = app.get("source_rpm") or _source_rpm(owner)
    if not source_rpm:
        return []

    desktop_owners = {
        item.get("package_id")
        for item in all_apps
        if item.get("source") == "rpm"
    }

    related: List[Dict[str, Any]] = []
    for peer in _installed_from_source(source_rpm):
        name = peer["name"]
        if name == owner or name not in desktop_owners:
            continue
        related.append({
            "name": name,
            "size": peer["size"],
            "summary": peer["summary"],
        })

    related.sort(key=lambda item: item["name"])
    return related
