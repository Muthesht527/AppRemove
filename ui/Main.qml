import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami.controls as Kirigami
import org.kde.kirigami.primitives as KirigamiPrimitives

Kirigami.ApplicationWindow {
    id: root
    width: 800
    height: 600
    title: qsTr("AppRemove")

    pageStack.initialPage: Kirigami.Page {
        title: qsTr("AppRemove")

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing

            Kirigami.Heading {
                Layout.fillWidth: true
                level: 1
                text: qsTr("AppRemove")
            }

            KirigamiPrimitives.Separator {
                Layout.fillWidth: true
            }

            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: qsTr("Version 0.1 — Foundation")
            }

            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: qsTr("Native Linux application manager & intelligent uninstaller.")
            }

            KirigamiPrimitives.Separator {
                Layout.fillWidth: true
            }

            Button {
                Layout.alignment: Qt.AlignHCenter
                text: qsTr("Quit")
                onClicked: Qt.quit()
            }
        }
    }
}