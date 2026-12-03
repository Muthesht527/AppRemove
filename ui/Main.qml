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

    ApplicationModel {
        id: appModel
    }

    Component.onCompleted: {
        raise()
        requestActivate()
    }

    pageStack.initialPage: Kirigami.Page {
        id: appPage
        title: qsTr("Applications")

        property var selectedApp: ({})
        property var selectedRelated: []
        property var selectedExtras: []
        property int selectedRow: -1
        property string selectedCommand: ""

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

        function formatDate(timestamp) {
            if (!timestamp || timestamp <= 0) {
                return qsTr("Unknown")
            }
            return Qt.formatDateTime(new Date(timestamp * 1000), Qt.DefaultLocaleShortDate)
        }

        function openDetails(row) {
            const app = appModel.getApplication(row)
            if (!app || Object.keys(app).length === 0) {
                return
            }
            selectedApp = app
            selectedRow = row
            selectedRelated = appModel.relatedPackages(row)
            selectedExtras = []
            selectedCommand = appModel.uninstallCommand(row)
            copiedLabel.visible = false
            detailsDialog.open()
        }

        function toggleRelated(name, checked) {
            let extras = appPage.selectedExtras.slice()
            const index = extras.indexOf(name)
            if (checked && index === -1) {
                extras.push(name)
            } else if (!checked && index !== -1) {
                extras.splice(index, 1)
            }
            appPage.selectedExtras = extras
            appPage.selectedCommand = appModel.uninstallCommandWith(appPage.selectedRow, extras)
        }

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
                    leftPadding: Kirigami.Units.largeSpacing
                    rightPadding: Kirigami.Units.largeSpacing
                    topPadding: Kirigami.Units.smallSpacing
                    bottomPadding: Kirigami.Units.smallSpacing
                    showClickFeedback: true
                    onClicked: appPage.openDetails(index)

                    contentItem: RowLayout {
                        width: parent.width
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
                            text: model.size > 0 ? appPage.formatSize(model.size) : qsTr("Unknown size")
                            font: Kirigami.Theme.smallFont
                            color: Kirigami.Theme.disabledTextColor
                        }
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

        Kirigami.Dialog {
            id: detailsDialog
            title: appPage.selectedApp.name || qsTr("Application")
            preferredWidth: Kirigami.Units.gridUnit * 34
            padding: Kirigami.Units.largeSpacing

            ColumnLayout {
                spacing: Kirigami.Units.smallSpacing

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.largeSpacing

                    Image {
                        Layout.preferredWidth: 64
                        Layout.preferredHeight: 64
                        source: (appPage.selectedApp.icon || "").length > 0
                                ? "image://appicon/" + encodeURIComponent(appPage.selectedApp.icon)
                                : "image://appicon/application-x-executable"
                        sourceSize.width: 128
                        sourceSize.height: 128
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2

                        Label {
                            Layout.fillWidth: true
                            text: appPage.selectedApp.summary || ""
                            elide: Text.ElideRight
                            visible: text.length > 0
                        }

                        Label {
                            Layout.fillWidth: true
                            text: appPage.selectedApp.packageId || ""
                            font: Kirigami.Theme.smallFont
                            color: Kirigami.Theme.disabledTextColor
                            elide: Text.ElideRight
                        }
                    }
                }

                Kirigami.Separator {
                    Layout.fillWidth: true
                    Layout.topMargin: Kirigami.Units.smallSpacing
                    Layout.bottomMargin: Kirigami.Units.smallSpacing
                }

                GridLayout {
                    Layout.fillWidth: true
                    columns: 2
                    columnSpacing: Kirigami.Units.largeSpacing
                    rowSpacing: Kirigami.Units.smallSpacing

                    Label {
                        text: qsTr("Version")
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                    }
                    Label {
                        Layout.fillWidth: true
                        text: appPage.selectedApp.version || qsTr("Unknown")
                        elide: Text.ElideRight
                    }

                    Label {
                        text: qsTr("Source")
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                    }
                    Label {
                        Layout.fillWidth: true
                        text: appPage.selectedApp.source === "rpm"
                              ? qsTr("RPM package")
                              : appPage.selectedApp.source === "flatpak" ? qsTr("Flatpak") : qsTr("Local entry")
                        elide: Text.ElideRight
                    }

                    Label {
                        text: qsTr("Size")
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                    }
                    Label {
                        Layout.fillWidth: true
                        text: (appPage.selectedApp.size || 0) > 0
                              ? appPage.formatSize(appPage.selectedApp.size)
                              : qsTr("Unknown")
                        elide: Text.ElideRight
                    }

                    Label {
                        text: qsTr("Installed")
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                    }
                    Label {
                        Layout.fillWidth: true
                        text: appPage.formatDate(appPage.selectedApp.install_time)
                        elide: Text.ElideRight
                    }

                    Label {
                        text: qsTr("Architecture")
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                        visible: (appPage.selectedApp.arch || "").length > 0
                    }
                    Label {
                        Layout.fillWidth: true
                        text: appPage.selectedApp.arch || ""
                        elide: Text.ElideRight
                        visible: (appPage.selectedApp.arch || "").length > 0
                    }

                    Label {
                        text: qsTr("Vendor")
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                        visible: (appPage.selectedApp.vendor || "").length > 0
                    }
                    Label {
                        Layout.fillWidth: true
                        text: appPage.selectedApp.vendor || ""
                        elide: Text.ElideRight
                        visible: (appPage.selectedApp.vendor || "").length > 0
                    }

                    Label {
                        text: qsTr("Desktop file")
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                    }
                    Label {
                        Layout.fillWidth: true
                        text: appPage.selectedApp.desktop_file || ""
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                        elide: Text.ElideMiddle
                    }
                }

                Label {
                    Layout.fillWidth: true
                    Layout.topMargin: Kirigami.Units.largeSpacing
                    text: qsTr("Also installed from the same source")
                    font.bold: true
                    visible: appPage.selectedRelated.length > 0
                }

                Repeater {
                    model: appPage.selectedRelated

                    delegate: CheckBox {
                        text: modelData.name
                        onToggled: appPage.toggleRelated(modelData.name, checked)
                    }
                }

                Label {
                    Layout.fillWidth: true
                    text: qsTr("Optional: these are separate applications built from the same source package. Check any you also want removed.")
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.disabledTextColor
                    visible: appPage.selectedRelated.length > 0
                }

                Label {
                    Layout.fillWidth: true
                    Layout.topMargin: Kirigami.Units.largeSpacing
                    text: qsTr("Uninstall command")
                    font.bold: true
                    visible: appPage.selectedCommand.length > 0
                }

                TextArea {
                    Layout.fillWidth: true
                    text: appPage.selectedCommand
                    visible: appPage.selectedCommand.length > 0
                    readOnly: true
                    selectByMouse: true
                    wrapMode: TextArea.Wrap
                    font.family: "monospace"
                }

                Label {
                    Layout.fillWidth: true
                    text: qsTr("Copy this into a terminal. AppRemove will not run it: dnf shows the transaction and asks for confirmation first.")
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.disabledTextColor
                    visible: appPage.selectedCommand.length > 0
                }

                Label {
                    Layout.fillWidth: true
                    Layout.topMargin: Kirigami.Units.largeSpacing
                    text: qsTr("This entry is not managed by a package manager, so AppRemove cannot generate a removal command for it.")
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.disabledTextColor
                    visible: appPage.selectedCommand.length === 0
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
                        text: qsTr("Copy command")
                        icon.name: "edit-copy"
                        enabled: appPage.selectedCommand.length > 0
                        onClicked: {
                            appModel.copyText(appPage.selectedCommand)
                            copiedLabel.visible = true
                        }
                    }

                    Button {
                        text: qsTr("Refresh list")
                        icon.name: "view-refresh"
                        onClicked: {
                            appModel.refresh()
                            detailsDialog.close()
                        }
                    }
                }
            }
        }
    }
}
