"""Compatibility re-exports for Flatpak helpers.

The implementation lives in :mod:`backend.package_managers.flatpak`.
"""

from .package_managers.flatpak import (
    FlatpakManager,
    detect_flatpak_apps,
    get_flatpak_details,
    get_flatpak_files,
)

__all__ = [
    "FlatpakManager",
    "detect_flatpak_apps",
    "get_flatpak_details",
    "get_flatpak_files",
]
