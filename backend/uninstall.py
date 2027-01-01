"""Build copy-paste uninstall commands.

AppRemove never executes these commands. It only shows them so the user can
review the exact package and run it in a terminal themselves. The actual
command syntax lives in each package-manager adapter.
"""

import shlex
from typing import Any, Dict, List, Optional

from .package_managers import manager_for_source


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
    return " ".join(shlex.quote(part) for part in argv)
