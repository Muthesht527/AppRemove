"""Registry of package-manager adapters."""

from __future__ import annotations

from typing import Optional

from .base import PackageManager
from .appimage import AppImageManager
from .rpm_dnf import RpmManager
from .apt_dpkg import DebManager
from .pacman import PacmanManager
from .flatpak import FlatpakManager
from .snap import SnapManager


def all_managers():
    """Return one instance of every supported adapter, in match order."""
    return [
        FlatpakManager(),
        SnapManager(),
        AppImageManager(),
        RpmManager(),
        DebManager(),
        PacmanManager(),
    ]


def available_managers():
    """Return adapters whose underlying package manager is installed."""
    return [manager for manager in all_managers() if manager.is_available()]


def manager_for_source(source: str) -> Optional[PackageManager]:
    for manager in all_managers():
        if manager.id == source:
            return manager
    return None


def source_label(source: str) -> str:
    if source == "local":
        return "Local"
    manager = manager_for_source(source)
    if manager is not None:
        return manager.display_name
    return source.upper() if source else "Unknown"
