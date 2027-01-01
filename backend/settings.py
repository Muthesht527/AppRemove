"""Persistent settings for AppRemove."""

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional
from PySide6.QtCore import QObject, Signal, Slot, Property


SETTINGS_DIR = Path.home() / ".config" / "AppRemove"
SETTINGS_FILE = SETTINGS_DIR / "settings.json"

DEFAULTS: Dict[str, Any] = {
    "theme": "system",          # "system", "light", "dark"
    "defaultSourceFilter": "all",  # "all", "rpm", "flatpak"
    "confirmBeforeCopy": True,
    "showVersion": True,
    "showSize": True,
    "showSource": True,
    "showInstallDate": True,
    "autoRefreshAfterUninstall": False,
    "workerThreadCount": 1,
}


class Settings(QObject):
    """Application settings with persistence."""

    themeChanged = Signal(str)
    defaultSourceFilterChanged = Signal(str)
    confirmBeforeCopyChanged = Signal(bool)
    showVersionChanged = Signal(bool)
    showSizeChanged = Signal(bool)
    showSourceChanged = Signal(bool)
    showInstallDateChanged = Signal(bool)
    autoRefreshAfterUninstallChanged = Signal(bool)
    workerThreadCountChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = DEFAULTS.copy()
        self._load()

    def _load(self):
        SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                for k, v in loaded.items():
                    if k in self._data:
                        self._data[k] = v
            except (json.JSONDecodeError, OSError):
                pass

    def _save(self):
        SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
        tmp = SETTINGS_FILE.with_suffix(".tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2)
            tmp.replace(SETTINGS_FILE)
        except OSError:
            pass

    # Properties
    @Property(str, notify=themeChanged)
    def theme(self) -> str:
        return self._data["theme"]

    @theme.setter
    def theme(self, value: str):
        if self._data["theme"] != value:
            self._data["theme"] = value
            self.themeChanged.emit(value)
            self._save()

    @Property(str, notify=defaultSourceFilterChanged)
    def defaultSourceFilter(self) -> str:
        return self._data["defaultSourceFilter"]

    @defaultSourceFilter.setter
    def defaultSourceFilter(self, value: str):
        if self._data["defaultSourceFilter"] != value:
            self._data["defaultSourceFilter"] = value
            self.defaultSourceFilterChanged.emit(value)
            self._save()

    @Property(bool, notify=confirmBeforeCopyChanged)
    def confirmBeforeCopy(self) -> bool:
        return self._data["confirmBeforeCopy"]

    @confirmBeforeCopy.setter
    def confirmBeforeCopy(self, value: bool):
        if self._data["confirmBeforeCopy"] != value:
            self._data["confirmBeforeCopy"] = value
            self.confirmBeforeCopyChanged.emit(value)
            self._save()

    @Property(bool, notify=showVersionChanged)
    def showVersion(self) -> bool:
        return self._data["showVersion"]

    @showVersion.setter
    def showVersion(self, value: bool):
        if self._data["showVersion"] != value:
            self._data["showVersion"] = value
            self.showVersionChanged.emit(value)
            self._save()

    @Property(bool, notify=showSizeChanged)
    def showSize(self) -> bool:
        return self._data["showSize"]

    @showSize.setter
    def showSize(self, value: bool):
        if self._data["showSize"] != value:
            self._data["showSize"] = value
            self.showSizeChanged.emit(value)
            self._save()

    @Property(bool, notify=showSourceChanged)
    def showSource(self) -> bool:
        return self._data["showSource"]

    @showSource.setter
    def showSource(self, value: bool):
        if self._data["showSource"] != value:
            self._data["showSource"] = value
            self.showSourceChanged.emit(value)
            self._save()

    @Property(bool, notify=showInstallDateChanged)
    def showInstallDate(self) -> bool:
        return self._data["showInstallDate"]

    @showInstallDate.setter
    def showInstallDate(self, value: bool):
        if self._data["showInstallDate"] != value:
            self._data["showInstallDate"] = value
            self.showInstallDateChanged.emit(value)
            self._save()

    @Property(bool, notify=autoRefreshAfterUninstallChanged)
    def autoRefreshAfterUninstall(self) -> bool:
        return self._data["autoRefreshAfterUninstall"]

    @autoRefreshAfterUninstall.setter
    def autoRefreshAfterUninstall(self, value: bool):
        if self._data["autoRefreshAfterUninstall"] != value:
            self._data["autoRefreshAfterUninstall"] = value
            self.autoRefreshAfterUninstallChanged.emit(value)
            self._save()

    @Property(int, notify=workerThreadCountChanged)
    def workerThreadCount(self) -> int:
        return self._data["workerThreadCount"]

    @workerThreadCount.setter
    def workerThreadCount(self, value: int):
        value = max(1, min(4, value))
        if self._data["workerThreadCount"] != value:
            self._data["workerThreadCount"] = value
            self.workerThreadCountChanged.emit(value)
            self._save()


# Global instance
_settings_instance: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = Settings()
    return _settings_instance
