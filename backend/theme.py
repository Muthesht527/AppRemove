"""Apply the selected light/dark/system colour scheme to the app.

On KDE, Kirigami reads its colours from ``KColorSchemeManager`` (not from
``QGuiApplication.setPalette``), so we activate the matching KDE colour
scheme there.  On other desktops we fall back to Qt's style-hints colour
scheme when available.
"""

from __future__ import annotations

import ctypes

from PySide6.QtCore import Q_ARG, QMetaObject, Qt
from PySide6.QtGui import QGuiApplication

_KDE_SCHEMES = {
    "light": "BreezeLight",
    "dark": "BreezeDark",
    "system": "",
}

_manager = None  # keep the Shiboken wrapper alive


def _get_kde_manager():
    """Return a wrapped KColorSchemeManager, or None if unavailable."""
    global _manager
    if _manager is not None:
        return _manager
    try:
        import shiboken6
        from PySide6.QtCore import QObject as _QObject

        lib = ctypes.CDLL("libKF6ColorScheme.so.6")
        instance_fn = lib._ZN19KColorSchemeManager8instanceEv
        instance_fn.restype = ctypes.c_void_p
        pointer = instance_fn()
        if not pointer:
            return None

        manager = shiboken6.wrapInstance(pointer, _QObject)

        # Do not persist our choice in the app's config file.
        try:
            set_autosave = lib._ZN19KColorSchemeManager18setAutosaveChangesEb
            set_autosave.argtypes = [ctypes.c_void_p, ctypes.c_bool]
            set_autosave(ctypes.c_void_p(pointer), False)
        except AttributeError:
            pass

        _manager = manager
        return manager
    except Exception:
        return None


def apply_theme(theme: str) -> None:
    """Apply ``theme`` (``"system"``, ``"light"`` or ``"dark"``)."""
    normalized = theme if theme in _KDE_SCHEMES else "system"
    scheme_id = _KDE_SCHEMES[normalized]

    manager = _get_kde_manager()
    if manager is not None:
        try:
            QMetaObject.invokeMethod(
                manager,
                "activateSchemeId",
                Qt.ConnectionType.DirectConnection,
                Q_ARG(str, scheme_id),
            )
            return
        except Exception:
            pass

    # Fallback for desktops without KColorSchemeManager.
    try:
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "setColorScheme"):
            scheme = {
                "light": Qt.ColorScheme.Light,
                "dark": Qt.ColorScheme.Dark,
            }.get(normalized, Qt.ColorScheme.Unknown)
            hints.setColorScheme(scheme)
    except Exception:
        pass
