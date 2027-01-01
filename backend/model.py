"""QAbstractListModel for exposing applications to QML."""

from typing import List, Dict, Any, Optional
from PySide6.QtCore import (
    QAbstractListModel, QModelIndex, Qt, QObject, Signal, Slot, Property
)
from PySide6.QtGui import QGuiApplication
from .detector import filter_applications
from .package_managers import source_label
from .uninstall import build_batch_uninstall, build_uninstall_command, build_cleanup_stale_appimages
from .related import find_related_packages
from .worker import DetectionManager


class ApplicationModel(QAbstractListModel):
    """Model for application list with search and filter support."""
    
    # Roles for QML access
    IdRole = Qt.UserRole + 1
    NameRole = Qt.UserRole + 2
    VersionRole = Qt.UserRole + 3
    SourceRole = Qt.UserRole + 4
    PackageIdRole = Qt.UserRole + 5
    SizeRole = Qt.UserRole + 6
    SummaryRole = Qt.UserRole + 7
    ArchRole = Qt.UserRole + 8
    VendorRole = Qt.UserRole + 9
    InstallTimeRole = Qt.UserRole + 10
    IconRole = Qt.UserRole + 11
    ExecRole = Qt.UserRole + 12
    DesktopIdRole = Qt.UserRole + 13
    DesktopFileRole = Qt.UserRole + 14
    SourceLabelRole = Qt.UserRole + 15
    SelectedRole = Qt.UserRole + 16
    
    # Signals
    searchTextChanged = Signal(str)
    sourceFilterChanged = Signal(str)
    sourcesChanged = Signal(list)
    countChanged = Signal(int)
    loadingChanged = Signal(bool)
    errorChanged = Signal(str)
    selectionModeChanged = Signal(bool)
    selectionChanged = Signal()
    
    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._all_applications: List[Dict[str, Any]] = []
        self._filtered_applications: List[Dict[str, Any]] = []
        self._search_text: str = ''
        self._source_filter: str = 'all'
        self._sources: List[str] = ['all']
        self._source_filters: List[Dict[str, str]] = [
            {'value': 'all', 'label': 'All'}
        ]
        self._loading: bool = False
        self._error: str = ''
        self._selection_mode: bool = False
        self._selected_ids: set = set()
        
        # Detection manager
        self._detection_manager = DetectionManager(self)
        self._detection_manager.detectionStarted.connect(self._on_detection_started)
        self._detection_manager.detectionFinished.connect(self._on_detection_finished)
        self._detection_manager.detectionError.connect(self._on_detection_error)
        
        # Load initial data
        self.refresh()
    
    def roleNames(self) -> dict:
        return {
            self.IdRole: b'id',
            self.NameRole: b'name',
            self.VersionRole: b'version',
            self.SourceRole: b'source',
            self.PackageIdRole: b'packageId',
            self.SizeRole: b'size',
            self.SummaryRole: b'summary',
            self.ArchRole: b'arch',
            self.VendorRole: b'vendor',
            self.InstallTimeRole: b'installTime',
            self.IconRole: b'icon',
            self.ExecRole: b'exec',
            self.DesktopIdRole: b'desktopId',
            self.DesktopFileRole: b'desktopFile',
            self.SourceLabelRole: b'sourceLabel',
            self.SelectedRole: b'selected',
        }
    
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self._filtered_applications)
    
    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid() or index.row() >= len(self._filtered_applications):
            return None
        
        app = self._filtered_applications[index.row()]
        
        if role == self.IdRole:
            return app.get('id', '')
        elif role == self.NameRole:
            return app.get('name', '')
        elif role == self.VersionRole:
            return app.get('version', '')
        elif role == self.SourceRole:
            return app.get('source', '')
        elif role == self.PackageIdRole:
            return app.get('package_id', '')
        elif role == self.SizeRole:
            return app.get('size', 0)
        elif role == self.SummaryRole:
            return app.get('summary', '')
        elif role == self.ArchRole:
            return app.get('arch', '')
        elif role == self.VendorRole:
            return app.get('vendor', '')
        elif role == self.InstallTimeRole:
            return app.get('install_time', 0)
        elif role == self.IconRole:
            return app.get('icon', '')
        elif role == self.ExecRole:
            return app.get('exec', '')
        elif role == self.DesktopIdRole:
            return app.get('desktop_id', '')
        elif role == self.DesktopFileRole:
            return app.get('desktop_file', '')
        elif role == self.SourceLabelRole:
            return app.get('source_label', '')
        elif role == self.SelectedRole:
            return app.get('id', '') in self._selected_ids
        
        return None
    
    @Property(str, notify=searchTextChanged)
    def searchText(self) -> str:
        return self._search_text
    
    @searchText.setter
    def searchText(self, text: str):
        if self._search_text != text:
            self._search_text = text
            self._rebuild_filtered()
            self.searchTextChanged.emit(text)
    
    @Property(str, notify=sourceFilterChanged)
    def sourceFilter(self) -> str:
        return self._source_filter
    
    @sourceFilter.setter
    def sourceFilter(self, source: str):
        if self._source_filter != source:
            self._source_filter = source
            self._rebuild_filtered()
            self.sourceFilterChanged.emit(source)
    
    @Property(list, notify=sourcesChanged)
    def sources(self) -> list:
        return self._sources

    @Property(list, notify=sourcesChanged)
    def sourceFilters(self) -> list:
        return self._source_filters
    
    @Property(int, notify=countChanged)
    def count(self) -> int:
        return len(self._filtered_applications)
    
    @Property(bool, notify=loadingChanged)
    def loading(self) -> bool:
        return self._loading
    
    @Property(str, notify=errorChanged)
    def error(self) -> str:
        return self._error

    @Property(bool, notify=selectionModeChanged)
    def selectionMode(self) -> bool:
        return self._selection_mode

    @selectionMode.setter
    def selectionMode(self, active: bool):
        active = bool(active)
        if self._selection_mode == active:
            return
        self._selection_mode = active
        if not active and self._selected_ids:
            self._selected_ids.clear()
            self._emit_selection_data_changed()
        self.selectionModeChanged.emit(active)
        self.selectionChanged.emit()

    @Property(int, notify=selectionChanged)
    def selectedCount(self) -> int:
        return len(self._selected_ids)

    def _emit_selection_data_changed(self):
        if not self._filtered_applications:
            return
        self.dataChanged.emit(
            self.index(0),
            self.index(len(self._filtered_applications) - 1),
            [self.SelectedRole],
        )

    @Slot()
    def enterSelectionMode(self):
        self.selectionMode = True

    @Slot()
    def exitSelectionMode(self):
        self.selectionMode = False

    @Slot(int)
    def toggleSelectionRow(self, row: int):
        """Toggle selection for the app at *row* in the filtered list."""
        if not self._selection_mode:
            return
        if not (0 <= row < len(self._filtered_applications)):
            return
        app_id = self._filtered_applications[row].get('id', '')
        if not app_id:
            return
        if app_id in self._selected_ids:
            self._selected_ids.discard(app_id)
        else:
            self._selected_ids.add(app_id)
        self.dataChanged.emit(
            self.index(row), self.index(row), [self.SelectedRole]
        )
        self.selectionChanged.emit()

    @Slot()
    def selectAllVisible(self):
        """Select every app currently passing the search/source filter."""
        if not self._selection_mode:
            return
        visible_ids = {
            app.get('id', '')
            for app in self._filtered_applications
            if app.get('id', '')
        }
        if not visible_ids or visible_ids <= self._selected_ids:
            return
        self._selected_ids.update(visible_ids)
        self._emit_selection_data_changed()
        self.selectionChanged.emit()

    @Slot()
    def clearSelection(self):
        if not self._selected_ids:
            return
        self._selected_ids.clear()
        self._emit_selection_data_changed()
        self.selectionChanged.emit()

    @Slot(result='QVariant')
    def batchRemovalPreview(self) -> Dict[str, Any]:
        """Build the command preview for all currently selected apps."""
        selected_apps = [
            app
            for app in self._all_applications
            if app.get('id', '') in self._selected_ids
        ]
        return build_batch_uninstall(selected_apps)

    @Slot(result='QVariant')
    def cleanupStaleAppImagesPreview(self) -> Dict[str, Any]:
        """Build the command preview for cleaning up stale AppImage .desktop files."""
        return build_cleanup_stale_appimages()
    
    def _rebuild_filtered(self):
        """Rebuild filtered list and notify views."""
        new_filtered = filter_applications(
            self._all_applications,
            self._search_text,
            self._source_filter if self._source_filter != 'all' else ''
        )
        if new_filtered != self._filtered_applications:
            self.beginResetModel()
            self._filtered_applications = new_filtered
            self.endResetModel()
            self.countChanged.emit(len(self._filtered_applications))
    
    @Slot()
    def refresh(self):
        """Reload applications from all sources (async)."""
        self._error = ''
        self.errorChanged.emit('')
        self._detection_manager.start_detection()
    
    @Slot()
    def _on_detection_started(self):
        self._loading = True
        self.loadingChanged.emit(True)
    
    @Slot(list, list)
    def _on_detection_finished(self, apps: List[Dict[str, Any]], sources: List[str]):
        self.beginResetModel()
        self._all_applications = apps
        self._sources = sources
        self._source_filters = [{'value': 'all', 'label': 'All'}] + [
            {'value': source_id, 'label': source_label(source_id)}
            for source_id in sources
            if source_id != 'all'
        ]
        # Drop selections whose app disappeared after a refresh.
        selection_pruned = False
        if self._selected_ids:
            valid_ids = {app.get('id', '') for app in apps}
            before = len(self._selected_ids)
            self._selected_ids &= valid_ids
            selection_pruned = len(self._selected_ids) != before
        # Rebuild filtered after updating all_applications
        self._filtered_applications = filter_applications(
            self._all_applications,
            self._search_text,
            self._source_filter if self._source_filter != 'all' else ''
        )
        self.endResetModel()
        self._loading = False
        self.loadingChanged.emit(False)
        self.sourcesChanged.emit(self._sources)
        self.countChanged.emit(len(self._filtered_applications))
        if selection_pruned:
            self.selectionChanged.emit()
    
    @Slot(str)
    def _on_detection_error(self, error: str):
        self._loading = False
        self.loadingChanged.emit(False)
        self._error = error
        self.errorChanged.emit(error)
    
    @Slot(int, result='QVariant')
    def getApplication(self, row: int) -> Dict[str, Any]:
        """Get full application data for a row (for detail view)."""
        if 0 <= row < len(self._filtered_applications):
            return self._filtered_applications[row]
        return {}
    
    @Slot(str, result=int)
    def findByPackageId(self, package_id: str) -> int:
        """Find row index by package ID."""
        for i, app in enumerate(self._filtered_applications):
            if app.get('package_id') == package_id:
                return i
        return -1
    
    @Slot(str, result=int)
    def findFirstByLetter(self, letter: str) -> int:
        """Return the first row whose name starts with *letter*.

        ``#`` matches names that do not begin with an ASCII letter.
        Returns -1 when nothing matches.
        """
        wanted = letter.strip().upper()
        for i, app in enumerate(self._filtered_applications):
            name = (app.get('name') or '').strip()
            if not name:
                continue
            first = name[0].upper()
            if wanted == '#':
                if not ('A' <= first <= 'Z'):
                    return i
            elif first == wanted:
                return i
        return -1

    @Slot(int, result=str)
    def uninstallCommand(self, row: int) -> str:
        """Return the copy-paste command that removes this application."""
        if 0 <= row < len(self._filtered_applications):
            return build_uninstall_command(self._filtered_applications[row])
        return ''
    
    @Slot(int, result='QVariantList')
    def relatedPackages(self, row: int) -> List[Dict[str, Any]]:
        """Return sibling applications built from the same source package."""
        if 0 <= row < len(self._filtered_applications):
            return find_related_packages(
                self._filtered_applications[row], self._all_applications
            )
        return []
    
    @Slot(int, 'QVariantList', result=str)
    def uninstallCommandWith(self, row: int, extra_packages: list) -> str:
        """Command including user-selected related packages.

        Only packages actually reported by :meth:`relatedPackages` are
        accepted, so the extra list can never introduce arbitrary names.
        """
        if not (0 <= row < len(self._filtered_applications)):
            return ''
        app = self._filtered_applications[row]
        allowed = {
            item.get('name')
            for item in find_related_packages(app, self._all_applications)
        }
        extras = [str(name) for name in extra_packages if str(name) in allowed]
        return build_uninstall_command(app, extras)
    
    @Slot(str)
    def copyText(self, text: str):
        """Copy text to the system clipboard (used by the detail sheet)."""
        QGuiApplication.clipboard().setText(text)
