import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Content for the application details dialog.
ColumnLayout {
    id: root

    property var selectedApp: ({})
    property var selectedRelated: []
    property var selectedExtras: []
    property int selectedRow: -1
    property string selectedCommand: ""
    property var appModel: null
    property var appSettings: null
    property var formatSizeFn: (bytes) => bytes + " B"
    property var formatDateFn: (ts) => "Unknown"

    signal copyCommand(string command)
    signal refreshRequested()
    signal toggleRelated(string name, bool checked)

    function clearCopyFeedback() {
        copiedLabel.visible = false
    }

    spacing: Kirigami.Units.smallSpacing

    RowLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        Image {
            Layout.preferredWidth: 64
            Layout.preferredHeight: 64
            source: (root.selectedApp.icon || "").length > 0
                    ? "image://appicon/" + encodeURIComponent(root.selectedApp.icon)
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
                text: root.selectedApp.summary || ""
                elide: Text.ElideRight
                visible: text.length > 0
            }

            Label {
                Layout.fillWidth: true
                text: root.selectedApp.packageId || ""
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
            visible: root.appSettings ? root.appSettings.showVersion : true
        }
        Label {
            Layout.fillWidth: true
            text: root.selectedApp.version || qsTr("Unknown")
            elide: Text.ElideRight
            visible: root.appSettings ? root.appSettings.showVersion : true
        }

        Label {
            text: qsTr("Source")
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
            visible: root.appSettings ? root.appSettings.showSource : true
        }
        Label {
            Layout.fillWidth: true
            text: root.selectedApp.source === "local"
                  ? qsTr("Local entry")
                  : (root.selectedApp.source_label || root.selectedApp.source || "")
            elide: Text.ElideRight
            visible: root.appSettings ? root.appSettings.showSource : true
        }

        Label {
            text: qsTr("Size")
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
            visible: root.appSettings ? root.appSettings.showSize : true
        }
        Label {
            Layout.fillWidth: true
            text: (root.selectedApp.size || 0) > 0
                  ? root.formatSizeFn(root.selectedApp.size)
                  : qsTr("Unknown")
            elide: Text.ElideRight
            visible: root.appSettings ? root.appSettings.showSize : true
        }

        Label {
            text: qsTr("Installed")
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
            visible: root.appSettings ? root.appSettings.showInstallDate : true
        }
        Label {
            Layout.fillWidth: true
            text: root.formatDateFn(root.selectedApp.install_time)
            elide: Text.ElideRight
            visible: root.appSettings ? root.appSettings.showInstallDate : true
        }

        Label {
            text: qsTr("Architecture")
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
            visible: (root.selectedApp.arch || "").length > 0
        }
        Label {
            Layout.fillWidth: true
            text: root.selectedApp.arch || ""
            elide: Text.ElideRight
            visible: (root.selectedApp.arch || "").length > 0
        }

        Label {
            text: qsTr("Vendor")
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
            visible: (root.selectedApp.vendor || "").length > 0
        }
        Label {
            Layout.fillWidth: true
            text: root.selectedApp.vendor || ""
            elide: Text.ElideRight
            visible: (root.selectedApp.vendor || "").length > 0
        }

        Label {
            text: qsTr("Desktop file")
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
        }
        Label {
            Layout.fillWidth: true
            text: root.selectedApp.desktop_file || ""
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
            elide: Text.ElideMiddle
        }

        Label {
            text: qsTr("Location")
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
            visible: (root.selectedApp.location || "").length > 0
        }
        Label {
            Layout.fillWidth: true
            text: root.selectedApp.location || ""
            font: Kirigami.Theme.smallFont
            elide: Text.ElideMiddle
            visible: (root.selectedApp.location || "").length > 0
        }
    }

    Label {
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.largeSpacing
        text: qsTr("Also installed from the same source")
        font.bold: true
        visible: root.selectedRelated.length > 0
    }

    Repeater {
        model: root.selectedRelated

        delegate: CheckBox {
            text: modelData.name
            onToggled: root.toggleRelated(modelData.name, checked)
        }
    }

    Label {
        Layout.fillWidth: true
        text: qsTr("Optional: these are separate applications built from the same source package. Check any you also want removed.")
        font: Kirigami.Theme.smallFont
        color: Kirigami.Theme.disabledTextColor
        visible: root.selectedRelated.length > 0
    }

    Label {
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.largeSpacing
        text: qsTr("Uninstall command")
        font.bold: true
        visible: root.selectedCommand.length > 0
    }

    TextArea {
        Layout.fillWidth: true
        text: root.selectedCommand
        visible: root.selectedCommand.length > 0
        readOnly: true
        selectByMouse: true
        wrapMode: TextArea.Wrap
        font.family: "monospace"
    }

    Label {
        Layout.fillWidth: true
        text: qsTr("Copy this into a terminal. AppRemove will not run it; review the command before running.")
        font: Kirigami.Theme.smallFont
        color: Kirigami.Theme.disabledTextColor
        visible: root.selectedCommand.length > 0
    }

    Label {
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.largeSpacing
        text: qsTr("This entry is not managed by a package manager, so AppRemove cannot generate a removal command for it.")
        font: Kirigami.Theme.smallFont
        color: Kirigami.Theme.disabledTextColor
        visible: root.selectedCommand.length === 0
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
            enabled: root.selectedCommand.length > 0
            onClicked: {
                root.copyCommand(root.selectedCommand)
                copiedLabel.visible = true
            }
        }

        Button {
            text: qsTr("Refresh list")
            icon.name: "view-refresh"
            onClicked: root.refreshRequested()
        }
    }
}
