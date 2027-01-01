"""Common interface implemented by every package-manager adapter.

The core application only talks to this interface. Adding a distribution or
package manager means adding one adapter here, not editing the UI or detector.
"""

from __future__ import annotations

import re
import shutil
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple


def iter_path_chunks(
    paths: Iterable[Path],
    max_count: int = 500,
    max_bytes: int = 100_000,
) -> Iterator[List[Path]]:
    """Split paths into argument-list-sized chunks.

    Keeps a single ``rpm -qf`` / ``dpkg-query -S`` / ``pacman -Qo`` invocation
    for normal installs while staying safely below ARG_MAX on huge ones.
    """
    chunk: List[Path] = []
    total = 0
    for path in paths:
        text = str(path)
        if chunk and (
            len(chunk) >= max_count or total + len(text) + 1 > max_bytes
        ):
            yield chunk
            chunk = []
            total = 0
        chunk.append(path)
        total += len(text) + 1
    if chunk:
        yield chunk


class PackageManager(ABC):
    """Base class for a native package-manager integration."""

    #: Stable identifier used by the model, UI filters and settings.
    id: str = ""
    #: Human-readable label shown in badges and filters.
    display_name: str = ""
    #: Binary that must exist for this adapter to be usable.
    executable: str = ""
    #: Validation pattern for package identifiers accepted from app data.
    package_pattern: str = r"^[A-Za-z0-9][A-Za-z0-9@._+-]*$"

    def is_available(self) -> bool:
        """Return True when this package manager exists on this system."""
        return bool(shutil.which(self.executable)) if self.executable else True

    def is_valid_package_name(self, package_id: str) -> bool:
        return bool(re.fullmatch(self.package_pattern, package_id or ""))

    @abstractmethod
    def detect_packages(self) -> Dict[str, Dict[str, Any]]:
        """Return installed package metadata keyed by package identifier.

        The metadata dict uses the common fields: ``name``, ``version``,
        ``size`` (bytes), ``summary``, ``arch``, ``vendor``, ``install_time``
        and ``source_package``.
        """

    def resolve_owner(
        self,
        path: Path,
        entry: Dict[str, str],
        packages: Dict[str, Dict[str, Any]],
        desktop_id: str,
    ) -> Optional[str]:
        """Return the package id owning a .desktop file, if any.

        ``packages`` is the result of :meth:`detect_packages` for this adapter.
        Adapters that can match without asking a package database (Flatpak,
        Snap) override this; native teams use :meth:`owner_of_file`.
        """
        owner = self.owner_of_file(path)
        if owner and owner in packages:
            return owner
        return None

    def owner_of_file(self, path: Path) -> Optional[str]:
        """Return the package owning *path*, or None."""
        return None

    def resolve_owners(
        self,
        entries: List[Tuple[Path, Dict[str, str], str]],
        packages: Dict[str, Dict[str, Any]],
    ) -> Dict[Path, Optional[str]]:
        """Resolve owners for many desktop entries at once.

        ``entries`` is a list of ``(path, entry, desktop_id)`` tuples. The
        default calls :meth:`resolve_owner` per entry; adapters with a batch
        ownership query override this while preserving identical results.
        """
        return {
            path: self.resolve_owner(path, entry, packages, desktop_id)
            for path, entry, desktop_id in entries
        }

    def metadata_for(
        self,
        package_id: str,
        path: Path,
        entry: Dict[str, str],
        packages: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Return metadata for an owned desktop entry.

        Native package managers already provide complete data in
        :meth:`detect_packages`; AppImage overrides this to enrich from the
        desktop file and filesystem.
        """
        return packages.get(package_id, {})

    def unlisted_applications(
        self,
        packages: Dict[str, Dict[str, Any]],
        matched_ids: set,
    ) -> List[Dict[str, Any]]:
        """Return applications that have no .desktop entry.

        Most package-manager apps always have desktop entries; AppImage files
        without one are still launchable and should appear in the list.
        """
        return []

    def removal_argv(
        self,
        app: Dict[str, Any],
        extra_packages: Optional[List[str]] = None,
    ) -> List[str]:
        """Return an argument list for the copy-paste removal command, or []."""
        return []

    def related_packages(
        self,
        app: Dict[str, Any],
        all_apps: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Return sibling applications built from the same source package."""
        return []

    def batch_removal_commands(
        self,
        apps: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Return grouped removal commands for several apps.

        Each group is
        ``{"label": str, "argv": list[str], "app_names": list, "package_ids": list}``.
        The default keeps each app's command separate; adapters that can
        remove several packages in one transaction override this.
        """
        groups: List[Dict[str, Any]] = []
        for app in apps:
            argv = self.removal_argv(app, [])
            if argv:
                groups.append({
                    "label": self.display_name,
                    "argv": argv,
                    "app_names": [app.get("name", "")],
                    "package_ids": [app.get("package_id", "")],
                })
        return groups
