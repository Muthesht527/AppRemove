#!/usr/bin/env python3
"""AppRemove — Linux application manager & intelligent uninstaller."""

import sys
from pathlib import Path

from PySide6.QtGui import QGuiApplication, QIcon, QPixmap, QPainter, QColor
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtCore import QUrl, QCoreApplication, QSize, Qt

from backend.model import ApplicationModel
from backend.settings import Settings, get_settings
from backend.theme import apply_theme


class IconProvider(QQuickImageProvider):
    """Serves freedesktop icon names as ``image://appicon/<name>``."""

    FALLBACK = "application-x-executable"

    def __init__(self):
        super().__init__(QQuickImageProvider.Pixmap)

    def requestPixmap(self, icon_name, size, requested_size):
        # QML passes a percent-encoded name; strip any query/prefix noise.
        name = icon_name.split("?")[0]
        pixel = max(requested_size.width(), requested_size.height()) if requested_size.isValid() else 48
        pixel = max(pixel, 16)

        icon = QIcon.fromTheme(name) if name else QIcon()
        if icon.isNull():
            icon = QIcon.fromTheme(self.FALLBACK)

        # Some platforms/themes have no icon at all; return a transparent tile
        # instead of drawing uninitialised pixmap memory.
        if icon.isNull():
            empty = QPixmap(pixel, pixel)
            empty.fill(QColor(0, 0, 0, 0))
            return empty

        pixmap = icon.pixmap(QSize(pixel, pixel))

        # Preserve aspect ratio and paint centred on a square canvas.
        canvas = QPixmap(pixel, pixel)
        canvas.fill(QColor(0, 0, 0, 0))
        painter = QPainter(canvas)
        scaled = pixmap.scaled(
            pixel,
            pixel,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        painter.drawPixmap(
            (pixel - scaled.width()) // 2,
            (pixel - scaled.height()) // 2,
            scaled,
        )
        painter.end()
        return canvas


def main():
    app = QGuiApplication(sys.argv)
    app.setOrganizationName("AppRemove")
    app.setApplicationName("AppRemove")
    app.setApplicationVersion("0.1.0")
    app.setDesktopFileName("io.github.appremove.AppRemove")

    # Register the ApplicationModel type for QML
    qmlRegisterType(ApplicationModel, "AppRemove", 1, 0, "ApplicationModel")
    qmlRegisterType(Settings, "AppRemove", 1, 0, "Settings")

    engine = QQmlApplicationEngine()
    engine.addImageProvider("appicon", IconProvider())

    # Expose global settings instance to QML
    settings = get_settings()
    engine.rootContext().setContextProperty("appSettings", settings)

    # Apply the saved colour scheme and keep it in sync with the setting.
    apply_theme(settings.theme)
    settings.themeChanged.connect(apply_theme)

    # Locate Main.qml
    base_dir = Path(__file__).parent
    qml_path = base_dir / "ui" / "Main.qml"
    if not qml_path.exists():
        qml_path = Path("/mnt/Local/Development/AppRemove/ui/Main.qml")

    url = QUrl.fromLocalFile(str(qml_path))
    engine.addImportPath(str(base_dir))

    engine.load(url)

    # QML loading is async; process events and wait briefly for objects
    for _ in range(10):
        if engine.rootObjects():
            break
        QCoreApplication.processEvents()
        import time
        time.sleep(0.05)

    if not engine.rootObjects():
        print(f"Failed to load QML from {qml_path}", file=sys.stderr)
        return -1

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
