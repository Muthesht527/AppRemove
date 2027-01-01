"""Background worker for application detection using concurrent.futures."""

from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import QObject, Signal, Slot, QTimer


class DetectionManager(QObject):
    """Manages the detection worker thread."""

    detectionStarted = Signal()
    detectionFinished = Signal(list, list)
    detectionError = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._future = None

    def start_detection(self):
        self.detectionStarted.emit()
        self._future = self._executor.submit(self._run_detection)

        # Poll for completion
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(100)
        self._poll_timer.timeout.connect(self._check_future)
        self._poll_timer.start()

    def _run_detection(self):
        from .detector import detect_all_applications, get_application_sources
        apps = detect_all_applications()
        sources = ['all'] + get_application_sources(apps)
        return apps, sources

    @Slot()
    def _check_future(self):
        if self._future and self._future.done():
            self._poll_timer.stop()
            try:
                apps, sources = self._future.result()
                self.detectionFinished.emit(apps, sources)
            except Exception as e:
                self.detectionError.emit(str(e))
