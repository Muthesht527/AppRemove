import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import AppRemove 1.0

Kirigami.ApplicationWindow {
    id: root
    width: 900
    height: 650
    title: qsTr("AppRemove")

    Component.onCompleted: {
        raise()
        requestActivate()
    }

    ApplicationModel {
        id: appModel
    }

    pageStack.initialPage: Kirigami.Page {
        title: qsTr("Applications")

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Kirigami.SearchField {
                    id: searchField
                    Layout.fillWidth: true
                    placeholderText: qsTr("Search applications...")
                    onTextChanged: appModel.searchText = text
                }

                ComboBox {
                    id: sourceFilter
                    Layout.preferredWidth: 150
                    model: appModel.sources
                    currentIndex: 0
                    onCurrentTextChanged: appModel.sourceFilter = currentText
                }
            }

            Kirigami.Separator {
                Layout.fillWidth: true
            }

            Label {
                Layout.fillWidth: true
                text: qsTr("%1 applications").arg(appModel.count)
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
            }

            ListView {
                id: appList
                Layout.fillWidth: true
                Layout.fillHeight: true
                model: appModel
                clip: true
                spacing: Kirigami.Units.smallSpacing

                delegate: Kirigami.AbstractCard {
                    id: card
                    contentItem: RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: Kirigami.Units.largeSpacing
                        anchors.rightMargin: Kirigami.Units.largeSpacing
                        anchors.topMargin: Kirigami.Units.smallSpacing
                        anchors.bottomMargin: Kirigami.Units.smallSpacing
                        spacing: Kirigami.Units.mediumSpacing

                        Image {
                            Layout.preferredWidth: 48
                            Layout.preferredHeight: 48
                            Layout.alignment: Qt.AlignVCenter
                            source: model.icon.length > 0
                                    ? "image://appicon/" + encodeURIComponent(model.icon)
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
                                    text: model.name
                                    font.bold: true
                                    elide: Text.ElideRight
                                }

                                Label {
                                    text: model.version
                                    font: Kirigami.Theme.smallFont
                                    color: Kirigami.Theme.disabledTextColor
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: Kirigami.Units.smallSpacing

                                Rectangle {
                                    Layout.alignment: Qt.AlignVCenter
                                    width: sourceLabel.implicitWidth + Kirigami.Units.smallSpacing * 2
                                    height: sourceLabel.implicitHeight + 2
                                    radius: height / 2
                                    color: model.source === "rpm"
                                           ? Kirigami.Theme.highlightColor
                                           : model.source === "flatpak"
                                             ? Kirigami.Theme.positiveTextColor
                                             : Kirigami.Theme.neutralTextColor

                                    Label {
                                        id: sourceLabel
                                        anchors.centerIn: parent
                                        text: model.source === "rpm"
                                              ? "RPM"
                                              : model.source === "flatpak" ? "Flatpak" : "Local"
                                        font: Kirigami.Theme.smallFont
                                        color: "white"
                                    }
                                }

                                Label {
                                    Layout.fillWidth: true
                                    text: model.packageId
                                    font: Kirigami.Theme.smallFont
                                    color: Kirigami.Theme.disabledTextColor
                                    elide: Text.ElideRight
                                }
                            }

                            Label {
                                Layout.fillWidth: true
                                text: model.summary
                                font: Kirigami.Theme.smallFont
                                color: Kirigami.Theme.disabledTextColor
                                elide: Text.ElideRight
                                visible: model.summary.length > 0
                            }
                        }

                        Label {
                            Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                            text: model.size > 0 ? formatSize(model.size) : qsTr("Unknown size")
                            font: Kirigami.Theme.smallFont
                            color: Kirigami.Theme.disabledTextColor
                        }
                    }

                    function formatSize(bytes) {
                        if (bytes >= 1024 * 1024 * 1024) {
                            return (bytes / (1024 * 1024 * 1024)).toFixed(1) + " GB"
                        } else if (bytes >= 1024 * 1024) {
                            return (bytes / (1024 * 1024)).toFixed(1) + " MB"
                        } else if (bytes >= 1024) {
                            return (bytes / 1024).toFixed(1) + " KB"
                        }
                        return bytes + " B"
                    }
                }
            }

            Label {
                id: emptyLabel
                Layout.fillWidth: true
                Layout.fillHeight: true
                horizontalAlignment: Qt.AlignHCenter
                verticalAlignment: Qt.AlignVCenter
                text: qsTr("No applications found")
                color: Kirigami.Theme.disabledTextColor
                visible: appModel.count === 0
            }
        }
    }
}
