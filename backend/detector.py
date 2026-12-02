"""Unified application detector.

Applications are grouped from .desktop entries so that package libraries,
fonts and plugins do not appear as separate "apps". A Flatpak or RPM
installation of the same application remains a separate installation.
"""

from typing import List, Dict, Any

from .desktop import detect_desktop_applications


def detect_all_applications() -> List[Dict[str, Any]]:
    """Detect user-facing applications from installed desktop entries."""
    return detect_desktop_applications()


def group_by_application_name(apps: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Group installations by normalized application name."""
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for app in apps:
        name = app.get("name", "").strip().lower() or app.get("id", "unknown")
        groups.setdefault(name, []).append(app)
    return groups


def get_application_sources(apps: List[Dict[str, Any]]) -> List[str]:
    """Get unique installation sources."""
    return sorted({app.get("source", "unknown") for app in apps})


def filter_applications(
    apps: List[Dict[str, Any]],
    search_text: str = "",
    source_filter: str = "",
) -> List[Dict[str, Any]]:
    """Filter applications by search text and source."""
    filtered = apps

    if search_text:
        needle = search_text.lower()
        filtered = [
            app for app in filtered
            if needle in app.get("name", "").lower()
            or needle in app.get("package_id", "").lower()
            or needle in app.get("desktop_id", "").lower()
            or needle in app.get("summary", "").lower()
        ]

    if source_filter and source_filter != "all":
        filtered = [app for app in filtered if app.get("source") == source_filter]

    return filtered