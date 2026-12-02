#!/usr/bin/env python3
"""AppRemove — Linux application manager & intelligent uninstaller."""

import sys
import os
from pathlib import Path

from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtCore import QUrl, QCoreApplication


def main():
    app = QGuiApplication(sys.argv)
    app.setOrganizationName("AppRemove")
    app.setApplicationName("AppRemove")
    app.setApplicationVersion("0.1.0")

    engine = QQmlApplicationEngine()

    # Locate Main.qml (works from source or installed)
    base_dir = Path(__file__).parent
    qml_path = base_dir / "ui" / "Main.qml"
    if not qml_path.exists():
        # Fallback for development
        qml_path = Path("/mnt/Local/Development/AppRemove/ui/Main.qml")

    url = QUrl.fromLocalFile(str(qml_path))
    engine.addImportPath(str(base_dir))

    def handle_failure():
        QCoreApplication.exit(-1)

    engine.objectCreationFailed.connect(handle_failure)
    engine.load(url)

    if not engine.rootObjects():
        print(f"Failed to load QML from {qml_path}", file=sys.stderr)
        return -1

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())