import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "components"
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
        appModel.sourceFilter = appSettings.defaultSourceFilter
    }

    // Left drawer with the hamburger handle in the page header.
    globalDrawer: Kirigami.GlobalDrawer {
        id: globalDrawer
        SettingsDrawer {
            settings: appSettings
        }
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
            detailSheet.clearCopyFeedback()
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
            detailSheet.clearCopyFeedback()
        }

        function jumpToLetter(letter) {
            const row = appModel.findFirstByLetter(letter)
            if (row >= 0) {
                appList.positionViewAtIndex(row, ListView.Beginning)
            }
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.smallSpacing

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Kirigami.SearchField {
                    id: searchField
                    Layout.fillWidth: true
                    placeholderText: qsTr("Search applications...")
                    onTextChanged: appModel.searchText = text
                }

                ToolButton {
                    icon.name: "view-refresh"
                    enabled: !appModel.loading
                    onClicked: appModel.refresh()
                    ToolTip.text: qsTr("Refresh list")
                    ToolTip.visible: hovered
                }
            }

            // Filter pills
            FilterPills {
                id: filterPills
                Layout.fillWidth: true
                filters: appModel.sourceFilters
                currentFilter: appModel.sourceFilter
                enabled: !appModel.loading
                onFilterChanged: (filter) => {
                    appModel.sourceFilter = filter
                }
            }

            Kirigami.Separator {
                Layout.fillWidth: true
                Layout.topMargin: Kirigami.Units.smallSpacing
            }

            RowLayout {
                Layout.fillWidth: true
                Label {
                    Layout.fillWidth: true
                    text: appModel.loading ? qsTr("Loading applications...") : qsTr("%1 applications").arg(appModel.count)
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.disabledTextColor
                }
                BusyIndicator {
                    visible: appModel.loading
                    running: appModel.loading
                    Layout.preferredWidth: Kirigami.Units.iconSizes.small
                    Layout.preferredHeight: Kirigami.Units.iconSizes.small
                }
            }

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                ListView {
                    id: appList
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.right: alphabetIndex.visible
                                 ? alphabetIndex.left
                                 : parent.right
                    anchors.rightMargin: alphabetIndex.visible
                                         ? Kirigami.Units.smallSpacing
                                         : 0
                    model: appModel
                    clip: true
                    spacing: Kirigami.Units.smallSpacing

                    delegate: AppCard {
                        width: ListView.view.width
                        appName: model.name
                        appVersion: model.version
                        appSource: model.source
                        appSourceLabel: model.sourceLabel
                        appPackageId: model.packageId
                        appSummary: model.summary
                        appSize: model.size
                        appIcon: model.icon
                        showVersion: appSettings.showVersion
                        showSize: appSettings.showSize
                        showSource: appSettings.showSource
                        formatSizeFn: appPage.formatSize
                        onClicked: appPage.openDetails(index)
                    }
                }

                Label {
                    anchors.centerIn: parent
                    text: qsTr("No applications found")
                    color: Kirigami.Theme.disabledTextColor
                    visible: !appModel.loading && appModel.count === 0
                }

                AlphabetIndex {
                    id: alphabetIndex
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.right: parent.right
                    width: implicitWidth
                    visible: appModel.count > 0 && !appModel.loading
                    onJumpTo: (letter) => appPage.jumpToLetter(letter)
                }
            }
        }

        Kirigami.Dialog {
            id: detailsDialog
            title: appPage.selectedApp.name || qsTr("Application")
            preferredWidth: Kirigami.Units.gridUnit * 34
            padding: Kirigami.Units.largeSpacing

            DetailSheet {
                id: detailSheet
                selectedApp: appPage.selectedApp
                selectedRelated: appPage.selectedRelated
                selectedExtras: appPage.selectedExtras
                selectedRow: appPage.selectedRow
                selectedCommand: appPage.selectedCommand
                appModel: appModel
                appSettings: appSettings
                formatSizeFn: appPage.formatSize
                formatDateFn: appPage.formatDate

                onToggleRelated: (name, checked) => appPage.toggleRelated(name, checked)
                onCopyCommand: (cmd) => appModel.copyText(cmd)
                onRefreshRequested: {
                    appModel.refresh()
                    detailsDialog.close()
                }
            }
        }

        // Keep the filter pill highlight in sync when settings change is irrelevant,
        // but make sure the pills reflect model state after reloads.
        Connections {
            target: appModel
            onSourceFilterChanged: filterPills.currentFilter = appModel.sourceFilter
        }
    }
}
