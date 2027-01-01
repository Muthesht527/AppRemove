"""Desktop-entry based application detection.

Groups installed packages into user-facing applications by reading
freedesktop .desktop files, which every GUI application installs. Package
ownership and metadata come from the registered package-manager adapters.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

from .package_managers import available_managers, source_label
from .package_managers.appimage import _is_stale_appimage_desktop, _extract_appimage_path_from_exec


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
    """Parse the [Desktop Entry] section of a .desktop file.

    Mirrors the subset of configparser semantics desktop entries rely on
    (case-sensitive keys, ``=`` delimiter, full-line ``#`` comments, and
    indented continuation lines) without the per-file parser overhead.
    """
    item: Dict[str, str] = {}
    in_desktop = False
    seen_section = False
    seen_desktop = False
    current_key: Optional[str] = None

    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as handle:
            for raw_line in handle:
                line = raw_line.rstrip("\r\n")
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if stripped.startswith("["):
                    if not stripped.endswith("]"):
                        return None
                    section = stripped[1:-1].strip()
                    seen_section = True
                    in_desktop = section == "Desktop Entry"
                    if in_desktop:
                        seen_desktop = True
                    current_key = None
                    continue
                if not seen_section:
                    # Preserve configparser's missing-section-header error.
                    return None
                if line[0].isspace():
                    if not in_desktop or current_key is None:
                        return None
                    item[current_key] = item[current_key] + "\n" + stripped
                    continue
                if not in_desktop:
                    continue
                if "=" not in line:
                    return None
                key, value = line.split("=", 1)
                key = key.strip()
                if not key:
                    return None
                current_key = key
                item[key] = value.strip()
    except OSError:
        return None

    if not seen_desktop:
        return None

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


def _collect_desktop_entries() -> List[Tuple[Path, Dict[str, str], str]]:
    """Parse every visible .desktop entry in directory precedence order."""
    entries: List[Tuple[Path, Dict[str, str], str]] = []
    for directory in _application_directories():
        for path in sorted(directory.rglob("*.desktop")):
            entry = _parse_desktop_file(path)
            if not entry:
                continue
            entries.append((path, entry, _desktop_id(path, directory)))
    return entries


def find_stale_appimage_desktop_entries() -> List[Dict[str, Any]]:
    """Find .desktop files pointing to deleted AppImage files.

    Returns a list of dicts with:
    - ``desktop_file``: path to the .desktop file
    - ``name``: application name from the entry
    - ``exec``: the Exec line
    - ``missing_appimage``: the AppImage path that no longer exists
    """
    stale: List[Dict[str, Any]] = []
    for directory in _application_directories():
        for path in sorted(directory.rglob("*.desktop")):
            entry = _parse_desktop_file(path)
            if not entry:
                continue
            if _is_stale_appimage_desktop(entry):
                missing = _extract_appimage_path_from_exec(entry.get("Exec", ""))
                stale.append({
                    "desktop_file": str(path),
                    "name": entry.get("Name", ""),
                    "exec": entry.get("Exec", ""),
                    "missing_appimage": missing or "",
                })
    return stale


def detect_desktop_applications() -> List[Dict[str, Any]]:
    """Detect user-facing applications from .desktop entries."""
    managers = available_managers()

    # Package databases and .desktop files are independent; query them
    # concurrently so slow subprocesses overlap with file parsing.
    max_workers = max(1, len(managers) + 1)
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        package_futures = {
            manager.id: pool.submit(manager.detect_packages)
            for manager in managers
        }
        entries_future = pool.submit(_collect_desktop_entries)
        packages_by_manager = {
            manager_id: future.result()
            for manager_id, future in package_futures.items()
        }
        entries = entries_future.result()

    # Resolve ownership a manager at a time so native adapters can query all
    # unmatched desktop files in one subprocess instead of one per file.
    resolved_by_entry: List[Optional[Tuple[Any, str]]] = [None] * len(entries)
    unresolved = list(range(len(entries)))
    for manager in managers:
        if not unresolved:
            break
        packages = packages_by_manager.get(manager.id, {})
        batch_entries = [
            (entries[i][0], entries[i][1], entries[i][2])
            for i in unresolved
        ]
        resolved = manager.resolve_owners(batch_entries, packages)
        still_unresolved: List[int] = []
        for i, (path, _entry, _desktop_id_value) in zip(unresolved, batch_entries):
            owner = resolved.get(path)
            if owner:
                resolved_by_entry[i] = (manager, owner)
            else:
                still_unresolved.append(i)
        unresolved = still_unresolved

    seen = set()
    apps: List[Dict[str, Any]] = []

    for (path, entry, desktop_id), owner_info in zip(entries, resolved_by_entry):
        # Skip stale .desktop entries that point to deleted AppImage files.
        if owner_info is None and _is_stale_appimage_desktop(entry):
            continue

        exec_line = entry.get("Exec", "").strip()
        name = entry.get("Name", "").strip()
        comment = entry.get("Comment", "").strip()
        icon = entry.get("Icon", "").strip()

        if owner_info is not None:
            manager, package_id = owner_info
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
