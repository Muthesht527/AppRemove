import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Settings content for the global drawer. Plain layout, no Page wrapper.
Item {
    id: root

    property var settings: null

    implicitWidth: Kirigami.Units.gridUnit * 18
    implicitHeight: content.implicitHeight + Kirigami.Units.largeSpacing * 2
    Layout.fillHeight: true

    ColumnLayout {
        id: content
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.smallSpacing

        component SectionHeading: Label {
            Layout.fillWidth: true
            Layout.topMargin: Kirigami.Units.smallSpacing
            font.bold: true
            horizontalAlignment: Text.AlignLeft
        }

        Label {
            Layout.fillWidth: true
            Layout.topMargin: Kirigami.Units.smallSpacing
            text: qsTr("Settings")
            font.bold: true
            font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.2
            horizontalAlignment: Text.AlignLeft
        }

        // Theme
        SectionHeading {
            text: qsTr("Theme")
        }

        ComboBox {
            id: themeCombo
            Layout.fillWidth: true
            textRole: "name"
            valueRole: "value"
            model: [
                { name: qsTr("System"), value: "system" },
                { name: qsTr("Light"), value: "light" },
                { name: qsTr("Dark"), value: "dark" }
            ]
            Component.onCompleted: currentIndex = indexOfValue(root.settings ? root.settings.theme : "system")
            onActivated: if (root.settings) root.settings.theme = currentValue
        }

        // Default source filter
        SectionHeading {
            text: qsTr("Default source filter")
        }

        ComboBox {
            id: sourceFilterCombo
            Layout.fillWidth: true
            textRole: "name"
            valueRole: "value"
            model: [
                { name: qsTr("All"), value: "all" },
                { name: qsTr("RPM"), value: "rpm" },
                { name: qsTr("APT / DEB"), value: "deb" },
                { name: qsTr("Pacman"), value: "pacman" },
                { name: qsTr("Flatpak"), value: "flatpak" },
                { name: qsTr("Snap"), value: "snap" },
                { name: qsTr("AppImage"), value: "appimage" },
                { name: qsTr("Local"), value: "local" }
            ]
            Component.onCompleted: currentIndex = indexOfValue(root.settings ? root.settings.defaultSourceFilter : "all")
            onActivated: if (root.settings) root.settings.defaultSourceFilter = currentValue
        }

        // Display options
        SectionHeading {
            text: qsTr("Display options")
        }

        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: qsTr("Show version")
                horizontalAlignment: Text.AlignLeft
            }
            Switch {
                checked: root.settings ? root.settings.showVersion : true
                onToggled: if (root.settings) root.settings.showVersion = checked
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: qsTr("Show size")
                horizontalAlignment: Text.AlignLeft
            }
            Switch {
                checked: root.settings ? root.settings.showSize : true
                onToggled: if (root.settings) root.settings.showSize = checked
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: qsTr("Show source")
                horizontalAlignment: Text.AlignLeft
            }
            Switch {
                checked: root.settings ? root.settings.showSource : true
                onToggled: if (root.settings) root.settings.showSource = checked
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: qsTr("Show install date")
                horizontalAlignment: Text.AlignLeft
            }
            Switch {
                checked: root.settings ? root.settings.showInstallDate : true
                onToggled: if (root.settings) root.settings.showInstallDate = checked
            }
        }

        // Behavior
        SectionHeading {
            text: qsTr("Behavior")
        }

        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: qsTr("Auto-refresh after uninstall")
                horizontalAlignment: Text.AlignLeft
            }
            Switch {
                checked: root.settings ? root.settings.autoRefreshAfterUninstall : false
                onToggled: if (root.settings) root.settings.autoRefreshAfterUninstall = checked
            }
        }

        // Maintenance
        SectionHeading {
            text: qsTr("Maintenance")
        }

        Button {
            Layout.fillWidth: true
            text: qsTr("Clean up stale AppImage entries")
            icon.name: "user-trash"
            onClicked: {
                root.settings && root.settings.cleanupStaleAppImages()
            }
            ToolTip.visible: true
            ToolTip.text: qsTr("Find and remove .desktop files pointing to deleted AppImages")
        }

        // About
        SectionHeading {
            text: qsTr("About")
        }

        Label {
            Layout.fillWidth: true
            text: qsTr("AppRemove %1").arg(Qt.application.version)
            horizontalAlignment: Text.AlignLeft
        }

        Label {
            Layout.fillWidth: true
            text: qsTr("Linux application manager & intelligent uninstaller")
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
            wrapMode: Text.Wrap
            horizontalAlignment: Text.AlignLeft
        }

        Item { Layout.fillHeight: true }
    }
}
