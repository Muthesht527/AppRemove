"""Build copy-paste uninstall commands.

AppRemove never executes these commands. It only shows them so the user can
review the exact package and run it in a terminal themselves.
"""

import shlex
import shutil
from typing import Any, Dict, List, Optional


def build_uninstall_command(app: Dict[str, Any], extra_packages: Optional[List[str]] = None) -> str:
    """Return a shell command that removes ``app``, or '' if not removable.

    ``extra_packages`` are additional related packages the user explicitly
    selected. They are only honoured for RPM, where one dnf transaction can
    remove several packages. Arguments are quoted with ``shlex.quote`` so
    package names can never inject shell syntax.
    """
    source = app.get("source", "")
    package_id = (app.get("package_id") or "").strip()
    if not package_id:
        return ""

    if source == "rpm":
        packages = [package_id]
        for extra in extra_packages or []:
            extra = (extra or "").strip()
            if extra and extra not in packages:
                packages.append(extra)
        # dnf resolves dependencies and prints a transaction for confirmation,
        # which is exactly the review step we want.
        if shutil.which("dnf"):
            command = ["sudo", "dnf", "remove"] + packages
        else:
            command = ["sudo", "rpm", "-e"] + packages
    elif source == "flatpak":
        command = ["flatpak", "uninstall"]
        installation = app.get("installation", "")
        if installation == "user":
            command.append("--user")
        elif installation:
            command.append("--system")
        command.append(package_id)
    else:
        # Local .desktop entries and AppImages are not owned by a package
        # manager, so there is no safe generated command.
        return ""

    return " ".join(shlex.quote(part) for part in command)
