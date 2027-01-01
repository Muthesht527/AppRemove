"""Build copy-paste uninstall commands.

AppRemove never executes these commands. It only shows them so the user can
review the exact package and run it in a terminal themselves. The actual
command syntax lives in each package-manager adapter.
"""

import shlex
from typing import Any, Dict, List, Optional

from .package_managers import manager_for_source, source_label
from .desktop import find_stale_appimage_desktop_entries


def _quote_argv(argv: List[str]) -> str:
    return " ".join(shlex.quote(part) for part in argv)


def _preview_entry(app: Dict[str, Any]) -> Dict[str, Any]:
    source = app.get("source", "")
    return {
        "id": app.get("id", ""),
        "name": app.get("name", ""),
        "version": app.get("version", ""),
        "source": source,
        "source_label": app.get("source_label") or source_label(source),
        "package_id": app.get("package_id", ""),
        "icon": app.get("icon", ""),
    }


def build_uninstall_command(app: Dict[str, Any], extra_packages: Optional[List[str]] = None) -> str:
    """Return a shell command that removes ``app``, or '' if not removable.

    Package identifiers are validated by the adapter before use, and every
    argument is quoted with ``shlex.quote`` so values can never inject shell
    syntax.
    """
    source = app.get("source", "")
    package_id = (app.get("package_id") or "").strip()
    if not package_id:
        return ""

    manager = manager_for_source(source)
    if manager is None or not manager.is_valid_package_name(package_id):
        return ""

    extras: List[str] = []
    for extra in extra_packages or []:
        extra = (extra or "").strip()
        if (
            extra
            and extra != package_id
            and extra not in extras
            and manager.is_valid_package_name(extra)
        ):
            extras.append(extra)

    argv = manager.removal_argv(app, extras)
    if not argv:
        return ""
    return _quote_argv(argv)


def build_batch_uninstall(selected_apps: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Build grouped copy-paste commands for a batch of selected apps.

    Returns a preview dict with ``groups`` (one entry per manager/scope),
    ``command`` (the newline-joined text for one clipboard copy), ``selected``
    entries and ``skipped`` entries explaining why no command was generated.
    """
    selected_entries: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    by_source: Dict[str, List[Dict[str, Any]]] = {}
    managers = {}

    for app in selected_apps:
        selected_entries.append(_preview_entry(app))
        source = app.get("source", "")
        package_id = (app.get("package_id") or "").strip()

        if source == "local":
            skipped.append({
                **_preview_entry(app),
                "reason": "Not managed by a package manager",
            })
            continue

        manager = manager_for_source(source)
        if manager is None:
            skipped.append({
                **_preview_entry(app),
                "reason": "Unknown package source",
            })
            continue

        if not package_id or not manager.is_valid_package_name(package_id):
            skipped.append({
                **_preview_entry(app),
                "reason": "Identifier failed validation",
            })
            continue

        normalized = dict(app)
        normalized["package_id"] = package_id
        managers[source] = manager
        by_source.setdefault(source, []).append(normalized)

    groups: List[Dict[str, Any]] = []
    for source, source_apps in by_source.items():
        manager = managers[source]
        covered_ids = set()
        for raw_group in manager.batch_removal_commands(source_apps):
            argv = raw_group.get("argv") or []
            if not argv:
                continue
            package_ids = list(raw_group.get("package_ids") or [])
            covered_ids.update(package_ids)
            groups.append({
                "label": raw_group.get("label", manager.display_name),
                "command": _quote_argv(argv),
                "app_names": list(raw_group.get("app_names") or []),
                "source": source,
            })
        for app in source_apps:
            if app.get("package_id", "") not in covered_ids:
                skipped.append({
                    **_preview_entry(app),
                    "reason": "No removal command available",
                })

    return {
        "groups": groups,
        "command": "\n".join(group["command"] for group in groups),
        "selected": selected_entries,
        "skipped": skipped,
        "commandCount": len(groups),
        "selectedCount": len(selected_entries),
    }


def build_cleanup_stale_appimages() -> Dict[str, Any]:
    """Build copy-paste commands to remove stale AppImage .desktop files.

    Scans all application directories for .desktop entries that point to
    deleted AppImage files (checked via X-AppImage-Version or .AppImage path
    in Exec). Returns a preview dict with the same structure as
    :func:`build_batch_uninstall`.
    """
    stale_entries = find_stale_appimage_desktop_entries()
    if not stale_entries:
        return {
            "groups": [],
            "command": "",
            "selected": [],
            "skipped": [],
            "commandCount": 0,
            "selectedCount": 0,
            "message": "No stale AppImage desktop entries found.",
        }

    selected_entries: List[Dict[str, Any]] = []
    commands: List[str] = []

    for entry in stale_entries:
        desktop_file = entry.get("desktop_file", "")
        if not desktop_file:
            continue
        selected_entries.append({
            "name": entry.get("name", "Unknown"),
            "desktop_file": desktop_file,
            "missing_appimage": entry.get("missing_appimage", ""),
        })
        # Prefer gio trash for safety; fall back to rm.
        try:
            import shutil
            if shutil.which("gio"):
                commands.append(f"gio trash -- {shlex.quote(desktop_file)}")
            else:
                commands.append(f"rm -- {shlex.quote(desktop_file)}")
        except Exception:
            commands.append(f"rm -- {shlex.quote(desktop_file)}")

    return {
        "groups": [{
            "label": "Stale .desktop files",
            "command": "\n".join(commands),
            "app_names": [e["name"] for e in selected_entries],
            "source": "cleanup",
        }],
        "command": "\n".join(commands),
        "selected": selected_entries,
        "skipped": [],
        "commandCount": 1,
        "selectedCount": len(selected_entries),
    }
