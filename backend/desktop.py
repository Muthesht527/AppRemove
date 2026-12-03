"""Desktop-entry based application detection.

Groups installed packages into user-facing applications by reading
freedesktop .desktop files, which every GUI application installs.
"""

import configparser
import os
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Any

from .rpm import detect_rpm_packages
from .flatpak import detect_flatpak_apps


# Regex to find a flatpak application ID in an Exec line:
#   flatpak run org.example.App
#   /usr/bin/flatpak run --branch=stable org.example.App
_FLATPAK_ID_RE = re.compile(
    r"flatpak\s+run\b[^;&|]*(?:^|\s)((?:[A-Za-z0-9_]+\.)+[A-Za-z0-9_]+)"
)


def _data_home() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))


def _application_directories() -> List[Path]:
    """Return application directories in precedence order (user first)."""
    candidates: List[Path] = [
        _data_home() / "applications",
        Path.home() / ".local" / "share" / "flatpak" / "exports" / "share" / "applications",
    ]

    data_dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
    for d in data_dirs.split(":"):
        if d:
            candidates.append(Path(d) / "applications")

    candidates.extend([
        Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
        Path("/var/lib/flatpak/exports/share/applications"),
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


def _rpm_owner(path: Path) -> Optional[str]:
    """Return the RPM package owning a file, if any."""
    try:
        result = subprocess.run(
            ["rpm", "-qf", "--qf", "%{NAME}", str(path)],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    owner = result.stdout.strip()
    return owner or None


def _flatpak_id_from_exec(exec_line: str, path: Path) -> Optional[str]:
    match = _FLATPAK_ID_RE.search(exec_line)
    if match:
        return match.group(1)
    # Flatpak desktop files are usually named after the application ID.
    stem = path.stem
    if "." in stem and not stem.startswith("org.freedesktop."):
        parent = str(path)
        if "flatpak" in parent:
            return stem
    if "flatpak" in str(path):
        return stem
    return None


def detect_desktop_applications() -> List[Dict[str, Any]]:
    """Detect user-facing applications from .desktop entries."""
    rpm_packages = {pkg["name"]: pkg for pkg in detect_rpm_packages()}
    flatpak_apps = {app["app_id"]: app for app in detect_flatpak_apps()}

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

            flatpak_id = _flatpak_id_from_exec(exec_line, path)
            source = "rpm"
            package_id = ""
            version = ""
            size = 0
            summary = comment
            arch = ""
            vendor = ""
            install_time = 0
            installation = ""
            source_rpm = ""

            if flatpak_id:
                source = "flatpak"
                package_id = flatpak_id
                fp = flatpak_apps.get(flatpak_id)
                if fp:
                    version = fp.get("version", "")
                    size = fp.get("size", 0)
                    summary = fp.get("summary", "") or comment
                    installation = fp.get("installation", "")
                if not name:
                    name = flatpak_id
            else:
                owner = _rpm_owner(path)
                if owner:
                    package_id = owner
                    pkg = rpm_packages.get(owner)
                    if pkg:
                        version = pkg.get("version", "")
                        size = pkg.get("size", 0)
                        summary = pkg.get("summary", "") or comment
                        arch = pkg.get("arch", "")
                        vendor = pkg.get("vendor", "")
                        install_time = pkg.get("install_time", 0)
                        source_rpm = pkg.get("source_rpm", "")
                else:
                    source = "local"
                    package_id = desktop_id

            key = (desktop_id, source)
            if key in seen:
                continue
            seen.add(key)

            apps.append({
                "id": f"{source}:{desktop_id}",
                "name": name or package_id,
                "version": version,
                "source": source,
                "package_id": package_id,
                "size": size,
                "summary": summary,
                "arch": arch,
                "vendor": vendor,
                "install_time": install_time,
                "installation": installation,
                "source_rpm": source_rpm,
                "desktop_id": desktop_id,
                "icon": icon,
                "exec": exec_line,
                "desktop_file": str(path),
            })

    apps.sort(key=lambda item: item.get("name", "").lower())
    return apps