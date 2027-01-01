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
        property var batchPreview: ({})
        property var cleanupPreview: ({})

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

        function handleAppClicked(row) {
            if (appModel.selectionMode) {
                appModel.toggleSelectionRow(row)
            } else {
                openDetails(row)
            }
        }

        function toggleSelectionMode() {
            if (appModel.selectionMode) {
                appModel.exitSelectionMode()
            } else {
                appModel.enterSelectionMode()
            }
        }

        function openBatchRemoval() {
            if (appModel.selectedCount === 0) {
                return
            }
            appPage.batchPreview = appModel.batchRemovalPreview()
            batchSheet.clearCopyFeedback()
            batchDialog.open()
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

                Button {
                    text: appModel.selectionMode ? qsTr("Cancel") : qsTr("Select")
                    icon.name: appModel.selectionMode ? "dialog-cancel" : "edit-select"
                    onClicked: appPage.toggleSelectionMode()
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
                        selectionMode: appModel.selectionMode
                        selected: model.selected
                        formatSizeFn: appPage.formatSize
                        onClicked: appPage.handleAppClicked(index)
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

            Rectangle {
                Layout.fillWidth: true
                visible: appModel.selectionMode
                implicitHeight: selectionBar.implicitHeight + Kirigami.Units.smallSpacing * 2
                radius: Kirigami.Units.cornerRadius
                color: Kirigami.Theme.alternateBackgroundColor
                border.width: 1
                border.color: Kirigami.ColorUtils.linearInterpolation(
                                  Kirigami.Theme.backgroundColor,
                                  Kirigami.Theme.textColor, 0.18)

                RowLayout {
                    id: selectionBar
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.leftMargin: Kirigami.Units.largeSpacing
                    anchors.rightMargin: Kirigami.Units.largeSpacing
                    anchors.topMargin: Kirigami.Units.smallSpacing
                    spacing: Kirigami.Units.smallSpacing

                    Label {
                        Layout.fillWidth: true
                        text: appModel.selectedCount === 1
                              ? qsTr("1 selected")
                              : qsTr("%1 selected").arg(appModel.selectedCount)
                        font.bold: true
                    }

                    Button {
                        text: qsTr("Select all")
                        icon.name: "edit-select-all"
                        enabled: appModel.count > 0
                        onClicked: appModel.selectAllVisible()
                    }

                    Button {
                        text: qsTr("Clear")
                        icon.name: "edit-clear"
                        enabled: appModel.selectedCount > 0
                        onClicked: appModel.clearSelection()
                    }

                    Button {
                        text: qsTr("Remove…")
                        icon.name: "edit-delete"
                        enabled: appModel.selectedCount > 0
                        onClicked: appPage.openBatchRemoval()
                    }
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

        Kirigami.Dialog {
            id: batchDialog
            title: qsTr("Remove selected applications")
            preferredWidth: Kirigami.Units.gridUnit * 36
            padding: Kirigami.Units.largeSpacing

            BatchRemovalSheet {
                id: batchSheet
                preview: appPage.batchPreview
                onCopyAll: (text) => appModel.copyText(text)
                onCloseRequested: batchDialog.close()
            }
        }

        Kirigami.Dialog {
            id: cleanupDialog
            title: qsTr("Clean up stale AppImage entries")
            preferredWidth: Kirigami.Units.gridUnit * 36
            padding: Kirigami.Units.largeSpacing

            BatchRemovalSheet {
                id: cleanupSheet
                preview: appPage.cleanupPreview
                onCopyAll: (text) => appModel.copyText(text)
                onCloseRequested: cleanupDialog.close()
            }
        }

        // Keep the filter pill highlight in sync when settings change is irrelevant,
        // but make sure the pills reflect model state after reloads.
        Connections {
            target: appModel

            function onSourceFilterChanged() {
                filterPills.currentFilter = appModel.sourceFilter
            }

            function onSelectionModeChanged() {
                if (!appModel.selectionMode) {
                    batchDialog.close()
                }
            }
        }

        Connections {
            target: appSettings

            function onCleanupStaleAppImagesRequested() {
                appPage.cleanupPreview = appModel.cleanupStaleAppImagesPreview()
                cleanupSheet.clearCopyFeedback()
                cleanupDialog.open()
            }
        }
    }
}
