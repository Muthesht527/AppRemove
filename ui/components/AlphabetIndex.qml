import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Slim A-Z jump rail. Sits in its own reserved strip beside the list.
Item {
    id: root

    property color textColor: Kirigami.Theme.disabledTextColor
    property color highlightColor: Kirigami.Theme.highlightColor
    property real fontSize: Math.max(8, Kirigami.Theme.smallFont.pixelSize * 0.85)

    readonly property var letters: [
        "#", "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M",
        "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z"
    ]

    implicitWidth: Kirigami.Units.gridUnit * 1.4
    implicitHeight: letters.length * Kirigami.Units.gridUnit * 0.9

    signal jumpTo(string letter)

    Column {
        id: column
        anchors.fill: parent

        Repeater {
            model: root.letters
            delegate: Item {
                id: cell

                readonly property bool hovered: mouseArea.containsMouse

                width: column.width
                height: column.height / root.letters.length

                Rectangle {
                    anchors.centerIn: parent
                    width: Math.min(parent.width, height)
                    height: width
                    radius: width / 2
                    color: cell.hovered
                           ? Kirigami.Theme.hoverColor
                           : "transparent"
                }

                Text {
                    anchors.centerIn: parent
                    text: modelData
                    font.pixelSize: root.fontSize
                    font.bold: cell.hovered
                    color: cell.hovered ? root.highlightColor : root.textColor
                    renderType: Text.NativeRendering
                }

                MouseArea {
                    id: mouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.jumpTo(modelData)
                }
            }
        }
    }
}
