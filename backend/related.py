"""Find other applications installed from the same source package.

The package-manager adapter for the application's source decides how to
determine siblings; adapters without that concept return an empty list.
"""

from typing import Any, Dict, List

from .package_managers import manager_for_source


def find_related_packages(app: Dict[str, Any], all_apps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    manager = manager_for_source(app.get("source", ""))
    if manager is None:
        return []
    return manager.related_packages(app, all_apps)
