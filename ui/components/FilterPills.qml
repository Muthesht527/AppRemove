import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Flat, static filter pills. No animation, no close buttons.
Item {
    id: root

    property var filters: [
        { value: "all", label: qsTr("All") }
    ]
    property string currentFilter: "all"

    signal filterChanged(string filter)

    implicitWidth: pillsRow.implicitWidth
    implicitHeight: pillsRow.implicitHeight

    Row {
        id: pillsRow
        anchors.verticalCenter: parent.verticalCenter
        spacing: Kirigami.Units.smallSpacing

        Repeater {
            model: root.filters
            delegate: Item {
                id: pill

                readonly property bool active: modelData.value === root.currentFilter

                width: pillLabel.implicitWidth + Kirigami.Units.largeSpacing * 2
                height: pillLabel.implicitHeight + Kirigami.Units.smallSpacing * 1.5
                opacity: root.enabled ? 1.0 : 0.55

                Rectangle {
                    anchors.fill: parent
                    radius: height / 2
                    color: pill.active
                           ? Kirigami.Theme.highlightColor
                           : Kirigami.Theme.alternateBackgroundColor
                    border.width: pill.active ? 0 : 1
                    border.color: Kirigami.ColorUtils.linearInterpolation(
                                      Kirigami.Theme.backgroundColor,
                                      Kirigami.Theme.textColor, 0.18)
                }

                Label {
                    id: pillLabel
                    anchors.centerIn: parent
                    text: modelData.label
                    font.family: Kirigami.Theme.smallFont.family
                    font.pointSize: Kirigami.Theme.smallFont.pointSize
                    font.bold: pill.active
                    color: pill.active
                           ? Kirigami.Theme.highlightedTextColor
                           : Kirigami.Theme.textColor
                }

                MouseArea {
                    anchors.fill: parent
                    enabled: root.enabled
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        if (modelData.value !== root.currentFilter) {
                            root.filterChanged(modelData.value)
                        }
                    }
                }
            }
        }
    }
}
