import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.AbstractCard {
    id: root
    leftPadding: Kirigami.Units.largeSpacing
    rightPadding: Kirigami.Units.largeSpacing
    topPadding: Kirigami.Units.smallSpacing
    bottomPadding: Kirigami.Units.smallSpacing
    showClickFeedback: true

    property string appName: ""
    property string appVersion: ""
    property string appSource: ""
    property string appSourceLabel: ""
    property string appPackageId: ""
    property string appSummary: ""
    property int appSize: 0
    property string appIcon: ""
    property bool showVersion: true
    property bool showSize: true
    property bool showSource: true
    property bool selectionMode: false
    property bool selected: false
    property var formatSizeFn: (bytes) => bytes + " B"

    checked: root.selectionMode && root.selected

    function sourceColor(source) {
        switch (source) {
        case "rpm":
            return Kirigami.Theme.highlightColor
        case "flatpak":
            return Kirigami.Theme.positiveTextColor
        case "deb":
            return Kirigami.Theme.neutralTextColor
        case "pacman":
            return Kirigami.Theme.linkColor
        case "snap":
            return "#8e44ad"
        case "appimage":
            return "#16a085"
        default:
            return Kirigami.Theme.neutralTextColor
        }
    }

    contentItem: RowLayout {
        width: parent.width
        spacing: Kirigami.Units.mediumSpacing

        Item {
            Layout.preferredWidth: Kirigami.Units.iconSizes.small
            Layout.preferredHeight: Kirigami.Units.iconSizes.small
            Layout.alignment: Qt.AlignVCenter
            visible: root.selectionMode

            Rectangle {
                anchors.fill: parent
                radius: Kirigami.Units.smallSpacing / 2
                color: root.selected ? Kirigami.Theme.highlightColor : "transparent"
                border.width: root.selected ? 0 : 1
                border.color: Kirigami.ColorUtils.linearInterpolation(
                                  Kirigami.Theme.backgroundColor,
                                  Kirigami.Theme.textColor, 0.45)
            }

            Kirigami.Icon {
                anchors.centerIn: parent
                width: parent.width * 0.7
                height: width
                source: "checkmark"
                visible: root.selected
                color: Kirigami.Theme.highlightedTextColor
            }
        }

        Image {
            Layout.preferredWidth: 48
            Layout.preferredHeight: 48
            Layout.alignment: Qt.AlignVCenter
            source: root.appIcon.length > 0
                    ? "image://appicon/" + encodeURIComponent(root.appIcon)
                    : "image://appicon/application-x-executable"
            sourceSize.width: 96
            sourceSize.height: 96
            fillMode: Image.PreserveAspectFit
            smooth: true
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Label {
                    Layout.fillWidth: true
                    text: root.appName
                    font.bold: true
                    elide: Text.ElideRight
                }

                Label {
                    text: root.showVersion ? root.appVersion : ""
                    visible: root.showVersion && root.appVersion.length > 0
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.disabledTextColor
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Rectangle {
                    Layout.alignment: Qt.AlignVCenter
                    visible: root.showSource
                    width: sourceLabel.implicitWidth + Kirigami.Units.smallSpacing * 2
                    height: sourceLabel.implicitHeight + 2
                    radius: height / 2
                    color: root.sourceColor(root.appSource)

                    Label {
                        id: sourceLabel
                        anchors.centerIn: parent
                        text: root.appSourceLabel.length > 0
                              ? root.appSourceLabel
                              : root.appSource
                        font: Kirigami.Theme.smallFont
                        color: "white"
                    }
                }

                Label {
                    text: root.showSource ? root.appPackageId : ""
                    visible: root.showSource && root.appPackageId.length > 0
                    Layout.fillWidth: true
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.disabledTextColor
                    elide: Text.ElideRight
                }
            }

            Label {
                Layout.fillWidth: true
                text: root.appSummary
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                elide: Text.ElideRight
                visible: root.appSummary.length > 0
            }
        }

        Label {
            Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
            text: root.showSize
                  ? (root.appSize > 0 ? root.formatSizeFn(root.appSize) : qsTr("Unknown size"))
                  : ""
            visible: root.showSize
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
        }
    }
}
