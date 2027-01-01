"""Compatibility re-exports for RPM helpers.

The implementation lives in :mod:`backend.package_managers.rpm_dnf`.
"""

from .package_managers.rpm_dnf import (
    RpmManager,
    detect_rpm_packages,
    get_rpm_files,
    get_rpm_package_details,
)

__all__ = [
    "RpmManager",
    "detect_rpm_packages",
    "get_rpm_files",
    "get_rpm_package_details",
]
