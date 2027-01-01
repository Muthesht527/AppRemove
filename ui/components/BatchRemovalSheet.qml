import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Preview for removing several selected applications at once.
ColumnLayout {
    id: root

    property var preview: ({})
    property var groups: preview.groups || []
    property var selectedApps: preview.selected || []
    property var skippedApps: preview.skipped || []
    property string batchCommand: preview.command || ""

    signal copyAll(string text)
    signal closeRequested()

    function clearCopyFeedback() {
        copiedLabel.visible = false
    }

    spacing: Kirigami.Units.smallSpacing

    ScrollView {
        id: scrollView
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(contentColumn.implicitHeight, Kirigami.Units.gridUnit * 24)
        contentWidth: availableWidth
        clip: true
        ScrollBar.vertical.policy: ScrollBar.AsNeeded

        ColumnLayout {
            id: contentColumn
            width: scrollView.availableWidth
            spacing: Kirigami.Units.smallSpacing

            Label {
                Layout.fillWidth: true
                text: qsTr("Selected applications")
                font.bold: true
            }

            Repeater {
                model: root.selectedApps

                delegate: RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing

                    Image {
                        Layout.preferredWidth: Kirigami.Units.iconSizes.small
                        Layout.preferredHeight: Kirigami.Units.iconSizes.small
                        source: (modelData.icon || "").length > 0
                                ? "image://appicon/" + encodeURIComponent(modelData.icon)
                                : "image://appicon/application-x-executable"
                        sourceSize.width: Kirigami.Units.iconSizes.small * 2
                        sourceSize.height: Kirigami.Units.iconSizes.small * 2
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                    }

                    Label {
                        Layout.fillWidth: true
                        text: modelData.name
                        elide: Text.ElideRight
                        font: Kirigami.Theme.smallFont
                    }

                    Label {
                        text: modelData.source_label || modelData.source
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                    }
                }
            }

            Label {
                Layout.fillWidth: true
                Layout.topMargin: Kirigami.Units.largeSpacing
                text: qsTr("Skipped")
                font.bold: true
                visible: root.skippedApps.length > 0
            }

            Repeater {
                model: root.skippedApps

                delegate: ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    visible: root.skippedApps.length > 0

                    Label {
                        Layout.fillWidth: true
                        text: modelData.name
                        elide: Text.ElideRight
                        font: Kirigami.Theme.smallFont
                    }

                    Label {
                        Layout.fillWidth: true
                        text: (modelData.source_label || modelData.source) + " — " + modelData.reason
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                        wrapMode: Text.Wrap
                    }
                }
            }

            Label {
                Layout.fillWidth: true
                Layout.topMargin: Kirigami.Units.largeSpacing
                text: qsTr("Commands")
                font.bold: true
                visible: root.batchCommand.length > 0
            }

            Repeater {
                model: root.groups

                delegate: Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: groupColumn.implicitHeight + Kirigami.Units.smallSpacing * 2
                    radius: Kirigami.Units.smallSpacing
                    color: Kirigami.Theme.alternateBackgroundColor
                    border.width: 1
                    border.color: Kirigami.ColorUtils.linearInterpolation(
                                      Kirigami.Theme.backgroundColor,
                                      Kirigami.Theme.textColor, 0.18)

                    ColumnLayout {
                        id: groupColumn
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: Kirigami.Units.smallSpacing
                        spacing: 2

                        Label {
                            text: modelData.label
                            font.bold: true
                            font.pointSize: Kirigami.Theme.smallFont.pointSize
                        }

                        Text {
                            Layout.fillWidth: true
                            text: modelData.command
                            font.family: "monospace"
                            font.pointSize: Kirigami.Theme.smallFont.pointSize
                            color: Kirigami.Theme.textColor
                            wrapMode: Text.WrapAnywhere
                        }
                    }
                }
            }

            Label {
                Layout.fillWidth: true
                text: qsTr("Paste these commands into a terminal. AppRemove will not run them; review them before running.")
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                wrapMode: Text.Wrap
                visible: root.batchCommand.length > 0
            }

            Label {
                Layout.fillWidth: true
                text: qsTr("No removal commands can be generated for the selected applications.")
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                wrapMode: Text.Wrap
                visible: root.batchCommand.length === 0
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.smallSpacing

        Label {
            id: copiedLabel
            Layout.fillWidth: true
            text: qsTr("Copied to clipboard")
            visible: false
            color: Kirigami.Theme.positiveTextColor
        }

        Button {
            text: qsTr("Copy all commands")
            icon.name: "edit-copy"
            enabled: root.batchCommand.length > 0
            onClicked: {
                root.copyAll(root.batchCommand)
                copiedLabel.visible = true
            }
        }

        Button {
            text: qsTr("Close")
            onClicked: root.closeRequested()
        }
    }
}
