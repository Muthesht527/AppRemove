"""Desktop-entry based application detection.

Groups installed packages into user-facing applications by reading
freedesktop .desktop files, which every GUI application installs. Package
ownership and metadata come from the registered package-manager adapters.
"""

import configparser
import os
from pathlib import Path
from typing import Dict, List, Optional, Any

from .package_managers import available_managers, source_label


def _data_home() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))


def _application_directories() -> List[Path]:
    """Return application directories in precedence order (user first)."""
    candidates: List[Path] = [
        Path.home() / ".local" / "share" / "applications",
        Path.home() / ".local" / "share" / "flatpak" / "exports" / "share" / "applications",
        Path.home() / ".local" / "share" / "snapd" / "desktop" / "applications",
    ]

    data_dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
    for directory in data_dirs.split(":"):
        if directory:
            candidates.append(Path(directory) / "applications")

    candidates.extend([
        Path("/usr/local/share/applications"),
        Path("/var/lib/flatpak/exports/share/applications"),
        Path("/var/lib/snapd/desktop/applications"),
    ])

    seen = set()
    result = []
    for path in candidates:
        try:
            resolved = path.resolve()
        except OSError:
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        if path.is_dir():
            result.append(path)
    return result


def _parse_desktop_file(path: Path) -> Optional[Dict[str, str]]:
    """Parse the [Desktop Entry] section of a .desktop file."""
    parser = configparser.ConfigParser(
        interpolation=None,
        strict=False,
        delimiters=("=",),
        comment_prefixes=("#",),
    )
    # Desktop-entry keys are case-sensitive (Name, Type, NoDisplay...).
    parser.optionxform = str
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as handle:
            parser.read_file(handle, source=str(path))
    except (OSError, configparser.Error):
        return None

    if not parser.has_section("Desktop Entry"):
        return None

    item = dict(parser.items("Desktop Entry"))

    if item.get("Type", "").strip() != "Application":
        return None
    if item.get("NoDisplay", "").strip().lower() == "true":
        return None
    if item.get("Hidden", "").strip().lower() == "true":
        return None

    # Ignore localized keys and actions; keep the default values only.
    cleaned = {
        key: value for key, value in item.items()
        if "[" not in key and "]" not in key
    }
    if not cleaned.get("Name"):
        return None
    return cleaned


def _desktop_id(path: Path, root: Path) -> str:
    try:
        relative = path.relative_to(root)
    except ValueError:
        relative = Path(path.name)
    return str(relative.with_suffix("")).replace(os.sep, "-")


def detect_desktop_applications() -> List[Dict[str, Any]]:
    """Detect user-facing applications from .desktop entries."""
    managers = available_managers()
    packages_by_manager = {
        manager.id: manager.detect_packages() for manager in managers
    }

    seen = set()
    apps: List[Dict[str, Any]] = []

    for directory in _application_directories():
        for path in sorted(directory.rglob("*.desktop")):
            entry = _parse_desktop_file(path)
            if not entry:
                continue

            desktop_id = _desktop_id(path, directory)
            exec_line = entry.get("Exec", "").strip()
            name = entry.get("Name", "").strip()
            comment = entry.get("Comment", "").strip()
            icon = entry.get("Icon", "").strip()

            manager = None
            package_id = ""
            for candidate in managers:
                owner = candidate.resolve_owner(
                    path,
                    entry,
                    packages_by_manager.get(candidate.id, {}),
                    desktop_id,
                )
                if owner:
                    manager = candidate
                    package_id = owner
                    break

            if manager is not None:
                source = manager.id
                pkg = manager.metadata_for(
                    package_id,
                    path,
                    entry,
                    packages_by_manager.get(source, {}),
                )
                version = pkg.get("version", "")
                size = pkg.get("size", 0)
                summary = pkg.get("summary", "") or comment
                arch = pkg.get("arch", "")
                vendor = pkg.get("vendor", "")
                install_time = pkg.get("install_time", 0)
                installation = pkg.get("installation", "")
                source_package = pkg.get("source_package", "")
                location = pkg.get("location", "")
                if not name:
                    name = pkg.get("name") or package_id
            else:
                source = "local"
                package_id = desktop_id
                version = ""
                size = 0
                summary = comment
                arch = ""
                vendor = ""
                install_time = 0
                installation = ""
                source_package = ""
                location = ""

            key = (desktop_id, source)
            if key in seen:
                continue
            seen.add(key)

            apps.append({
                "id": f"{source}:{desktop_id}",
                "name": name or package_id,
                "version": version,
                "source": source,
                "source_label": source_label(source),
                "package_id": package_id,
                "size": size,
                "summary": summary,
                "arch": arch,
                "vendor": vendor,
                "install_time": install_time,
                "installation": installation,
                "source_package": source_package,
                "desktop_id": desktop_id,
                "icon": icon,
                "exec": exec_line,
                "desktop_file": str(path),
                "location": location,
            })

    matched = {(app["source"], app["package_id"]) for app in apps}
    for manager in managers:
        manager_packages = packages_by_manager.get(manager.id, {})
        matched_ids = {
            package_id
            for source, package_id in matched
            if source == manager.id
        }
        apps.extend(manager.unlisted_applications(manager_packages, matched_ids))

    apps.sort(key=lambda item: item.get("name", "").lower())
    return apps
