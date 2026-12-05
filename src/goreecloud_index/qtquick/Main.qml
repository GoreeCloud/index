// Qt Quick 6.12 migration preview. Values from gc-ui/tokens/gc.tokens.json.
// This opt-in view is not yet the default Linux GUI or a Stable release.
import QtQuick 6.12
import QtQuick.Controls 6.12
import QtQuick.Layouts 6.12
import QtQuick.Dialogs

ApplicationWindow {
    id: win
    objectName: "indexQtWindow"
    title: "GoreeCloud Index — Qt Quick preview"
    // Fit the smallest available logical monitor; never request fullscreen.
    // Sizes come from the same pure policy as GTK, with Qt's 660×488 ideal.
    width: indexBackend.startupWidth; height: indexBackend.startupHeight
    minimumWidth: 390; minimumHeight: 300
    visible: true
    flags: Qt.Window

    readonly property bool dark: indexBackend.dark
    readonly property color canvas: dark ? "#0D121D" : "#F6F7FB"
    readonly property color surface: dark ? "#171D2A" : "#FFFFFF"
    readonly property color tonal: dark ? "#252D3D" : "#EEF0F7"
    readonly property color foreground: dark ? "#F2F4FB" : "#1B2030"
    readonly property color secondary: dark ? "#CED5E5" : "#505B70"
    readonly property color outline: dark ? "#505B70" : "#CED3DF"
    readonly property color accent: dark ? "#8BE7F1" : "#00697A"
    readonly property color onAccent: dark ? "#003A42" : "#FFFFFF"
    readonly property color accentSurface: dark ? "#19525B" : "#C4F2F4"
    readonly property color onAccentSurface: dark ? "#D7FAFF" : "#064D58"
    color: canvas

    readonly property bool compact: width < 520
    // Qt's platform theme reports the user's application font point size.
    // Fixed-pixel labels previously ignored a 4x desktop text preference.
    // The observed native Qt baseline is 9pt; never shrink below the
    // existing GoreeCloud UI size. This is a UI-only scale, not system DPI.
    readonly property real textScale: Math.min(4, Math.max(1,
        (Qt.application.font.pointSize > 0 ? Qt.application.font.pointSize : 9) / 9))
    // Recheck local consent and indexed-entry status while a window is
    // visible. The inode-pinned desktop portal path enforces authorization.
    Timer {
        interval: 1200
        running: win.visible
        repeat: true
        onTriggered: indexBackend.reconcileExternalChanges()
    }
    property string mode: "all"
    property int selected: 0
    property string chosenExclusionRoot: ""
    readonly property var modes: [
        {label: "All", value: "all"}, {label: "Applications", value: "apps"},
        {label: "Files", value: "files"}, {label: "Actions", value: "actions"}
    ]
    function switchMode(next) {
        mode = next; selected = 0
        indexBackend.refresh(query.text, mode)
        query.forceActiveFocus()
    }
    function activateSelected() { if (indexBackend.results.length) indexBackend.activate(selected) }
    Shortcut { sequences: ["Ctrl+1"]; onActivated: win.switchMode("all") }
    Shortcut { sequences: ["Ctrl+2"]; onActivated: win.switchMode("apps") }
    Shortcut { sequences: ["Ctrl+3"]; onActivated: win.switchMode("files") }
    Shortcut { sequences: ["Ctrl+4"]; onActivated: win.switchMode("actions") }
    Shortcut { sequences: ["Ctrl+L"]; onActivated: query.forceActiveFocus() }
    Connections {
        target: indexBackend
        function onChooseFolder() { picker.open() }
        function onResultsChanged() {
            if (win.selected >= indexBackend.results.length) win.selected = 0
            if (indexBackend.results.length) hits.positionViewAtIndex(win.selected, ListView.Contain)
        }
    }

    Rectangle {
        anchors.fill: parent; anchors.margins: 10
        radius: 26; color: win.surface; border.color: win.outline
        Flickable {
            id: bodyScroll; objectName: "indexBodyScroll"
            anchors.fill: parent
            anchors.margins: win.height < 400 ? 12 : 20
            clip: true
            contentWidth: width
            contentHeight: bodyColumn.height
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            ColumnLayout {
                id: bodyColumn
                width: bodyScroll.width
                height: Math.max(bodyScroll.height, implicitHeight)
                spacing: win.height < 400 ? 8 : 12
            RowLayout {
                Layout.fillWidth: true; spacing: win.compact ? 6 : 10
                Rectangle {
                    width: win.compact ? 34 : 40
                    height: win.compact ? 34 : 40
                    radius: 13; color: win.accentSurface
                    Text { anchors.centerIn: parent; text: "⌕"; color: win.onAccentSurface; font.pixelSize: win.compact ? 24 : 28 }
                }
                ColumnLayout {
                    Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 1
                    Text {
                        Layout.fillWidth: true; Layout.minimumWidth: 0
                        text: "GoreeCloud Index"; color: win.foreground
                        font.pixelSize: Math.round((win.compact ? 15 : 19) * win.textScale)
                        font.bold: true; textFormat: Text.PlainText; elide: Text.ElideRight
                    }
                    Text {
                        Layout.fillWidth: true; Layout.minimumWidth: 0
                        objectName: "indexTagline"
                        text: "Find what\u0027s yours. Keep it local."
                        font.pixelSize: Math.round((win.compact ? 10 : 11) * win.textScale)
                        color: win.secondary
                        textFormat: Text.PlainText; elide: Text.ElideRight
                    }
                }
                Button {
                    objectName: "foldersButton"; text: "Folders"
                    implicitHeight: Math.max(win.compact ? 34 : 40, 19 * win.textScale + 14)
                    implicitWidth: win.compact ? 69 : 82
                    Accessible.name: "Manage indexing folders"
                    onClicked: foldersDialog.open()
                    background: Rectangle { radius: 12; color: win.tonal; border.color: win.outline }
                    contentItem: Text {
                        text: parent.text; color: win.foreground
                        font.pixelSize: Math.round((12) * win.textScale); font.bold: true
                        verticalAlignment: Text.AlignVCenter
                        horizontalAlignment: Text.AlignHCenter
                        textFormat: Text.PlainText
                    }
                }
                Button {
                    objectName: "indexAppearanceButton"
                    text: win.compact ? "◐" : "Appearance"
                    implicitHeight: Math.max(win.compact ? 34 : 40, 19 * win.textScale + 14)
                    implicitWidth: win.compact ? 34 : 110
                    Accessible.name: "Local appearance preferences"
                    onClicked: themeDialog.open()
                    background: Rectangle { radius: 12; color: win.tonal; border.color: win.outline }
                    contentItem: Text {
                        text: parent.text; color: win.foreground
                        font.pixelSize: Math.round((12) * win.textScale); font.bold: true
                        verticalAlignment: Text.AlignVCenter
                        horizontalAlignment: Text.AlignHCenter
                        textFormat: Text.PlainText
                    }
                }
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.max(win.height < 400 ? 46 : 54,
                    25 * win.textScale + 20)
                radius: 18
                color: win.surface; border.color: query.activeFocus ? win.accent : win.outline
                border.width: query.activeFocus ? 2 : 1
                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 15; anchors.rightMargin: 15
                    Text { text: "⌕"; font.pixelSize: 26; color: win.accent }
                    TextField {
                        id: query; objectName: "indexSearchField"
                        Layout.fillWidth: true; background: null; color: win.foreground
                        font.pixelSize: Math.round((17) * win.textScale); placeholderText: "Search apps, files or calculate…"
                        placeholderTextColor: win.secondary; focus: true
                        Accessible.name: "Search GoreeCloud Index"
                        Accessible.searchEdit: true
                        Accessible.description: "Search local apps, selected files and safe actions"
                        onTextChanged: { win.selected = 0; indexBackend.refresh(text, win.mode) }
                        Keys.onDownPressed: event => {
                            win.selected = Math.max(0, Math.min(indexBackend.results.length - 1, win.selected + 1))
                            hits.positionViewAtIndex(win.selected, ListView.Contain); event.accepted = true
                        }
                        Keys.onUpPressed: event => {
                            win.selected = Math.max(0, win.selected - 1)
                            hits.positionViewAtIndex(win.selected, ListView.Contain); event.accepted = true
                        }
                        Keys.onReturnPressed: event => { win.activateSelected(); event.accepted = true }
                        Keys.onEscapePressed: event => {
                            if (text.length) text = ""; else win.close(); event.accepted = true
                        }
                    }
                    Text { text: "↵"; color: win.secondary; font.pixelSize: 17 }
                }
            }
            Rectangle {
                objectName: "indexScopeTrack"
                Layout.fillWidth: true
                Layout.preferredHeight: Math.max(40, 20 * win.textScale + 20)
                radius: 18; color: win.tonal
                RowLayout {
                    anchors.fill: parent; anchors.margins: 4; spacing: 2
                Repeater {
                    model: win.modes
                    delegate: Button {
                        required property var modelData
                        objectName: "indexMode" + modelData.value
                        Layout.fillWidth: true; Layout.minimumWidth: 0
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: Math.max(28, 20 * win.textScale + 12)
                        Accessible.name: modelData.label
                        text: win.compact && modelData.value === "apps" ? "Apps" : modelData.label
                        checkable: true; checked: win.mode === modelData.value
                        onClicked: win.switchMode(modelData.value)
                        background: Rectangle {
                            radius: 12
                            color: parent.checked ? win.accentSurface : "transparent"
                            border.color: parent.activeFocus ? win.accent : "transparent"
                            border.width: parent.activeFocus ? 2 : 0
                        }
                        contentItem: Text {
                            text: parent.text; horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight
                            color: parent.checked ? win.onAccentSurface : win.foreground
                            font.pixelSize: Math.round((win.compact ? 11 : 12) * win.textScale)
                            font.bold: parent.checked
                            textFormat: Text.PlainText
                        }
                    }
                }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: query.text.length ? "RESULTS" : "SUGGESTIONS"
                    font.pixelSize: Math.round((11) * win.textScale); font.bold: true; font.letterSpacing: 1.5; color: win.secondary
                }
                Item { Layout.fillWidth: true }
                Text { text: indexBackend.results.length + " results"; color: win.secondary; font.pixelSize: Math.round((11) * win.textScale) }
            }
            ListView {
                id: hits; objectName: "indexResults"
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.minimumHeight: Math.max(68, 50 * win.textScale)
                clip: true; spacing: 0
                model: indexBackend.results; ScrollBar.vertical: ScrollBar {}
                Accessible.role: Accessible.List
                Accessible.name: "Local Index search results"
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    objectName: "indexResultItem" + index
                    width: hits.width; height: Math.max(48, 26 * win.textScale + 16)
                    radius: 12
                    color: win.selected === index ? win.accentSurface : "transparent"
                    border.width: win.selected === index ? 1 : 0
                    border.color: win.accent
                    Rectangle {
                        anchors.left: parent.left; anchors.right: parent.right
                        anchors.leftMargin: 12; anchors.rightMargin: 12
                        anchors.bottom: parent.bottom
                        height: 1
                        color: win.outline
                        opacity: 0.45
                        visible: win.selected !== index && index !== hits.count - 1
                    }
                    Accessible.role: Accessible.ListItem
                    Accessible.name: modelData.kind + ": " + modelData.title + ". " + modelData.subtitle
                    Accessible.selectable: true
                    Accessible.selected: win.selected === index
                    Accessible.description: "Activate the selected local result"
                    Accessible.onPressAction: {
                        win.selected = index
                        indexBackend.activate(index)
                    }
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 10
                        Item {
                            objectName: "indexIconLane" + index
                            Layout.minimumWidth: 28
                            Layout.preferredWidth: 28
                            Layout.maximumWidth: 28
                            Layout.preferredHeight: 28
                            Accessible.ignored: true
                            Image {
                                objectName: "indexResultIcon" + index
                                anchors.fill: parent
                                source: modelData.iconData || ""
                                visible: source.toString().length > 0 && status === Image.Ready
                                readonly property bool iconReady: status === Image.Ready
                                fillMode: Image.PreserveAspectFit
                                cache: false
                                Accessible.ignored: true
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; Layout.minimumWidth: 0
                            spacing: 3
                            Text {
                                objectName: "indexResultTitle" + index
                                Layout.fillWidth: true; text: modelData.title
                                textFormat: Text.PlainText; elide: Text.ElideRight
                                color: win.selected === index ? win.onAccentSurface : win.foreground
                                font.pixelSize: Math.round((14) * win.textScale); font.bold: win.selected === index
                            }
                            Text {
                                Layout.fillWidth: true; text: modelData.subtitle
                                textFormat: Text.PlainText; elide: Text.ElideMiddle
                                color: win.selected === index ? win.onAccentSurface : win.secondary
                                font.pixelSize: Math.round((11) * win.textScale)
                            }
                        }
                        Text {
                            text: modelData.kind === "app" ? "APP" : modelData.kind === "file" ? "FILE" : "ACTION"
                            font.pixelSize: Math.round((10) * win.textScale); font.bold: false
                            textFormat: Text.PlainText
                            color: win.selected === index ? win.onAccentSurface : win.secondary
                        }
                    }
                    MouseArea { anchors.fill: parent; onClicked: { win.selected = index; indexBackend.activate(index) } }
                }
            }
            Text {
                visible: !indexBackend.results.length; Layout.fillWidth: true
                text: "No matching local results. Try another search or add a folder."
                textFormat: Text.PlainText; color: win.secondary
                wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter
            }
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                Rectangle { width: 7; height: 7; radius: 4; color: indexBackend.busy ? "#955000" : "#166B4B" }
                Text {
                    objectName: "indexStatusText"
                    Layout.fillWidth: true; text: indexBackend.status; font.pixelSize: Math.round((11) * win.textScale)
                    textFormat: Text.PlainText; elide: Text.ElideRight; color: win.secondary
                    Accessible.role: Accessible.StaticText
                    Accessible.name: indexBackend.status
                }
                BusyIndicator { running: indexBackend.busy; visible: running; Layout.preferredWidth: 22; Layout.preferredHeight: 22 }
            }
            }
        }
    }

    FolderDialog {
        id: picker; title: "Choose a local folder (metadata only)"
        onAccepted: indexBackend.addFolder(selectedFolder.toString())
    }
    FolderDialog {
        id: exclusionPicker
        title: "Exclude a subfolder of the selected indexing root"
        onAccepted: indexBackend.excludeFolder(win.chosenExclusionRoot, selectedFolder.toString())
    }
    Dialog {
        id: foldersDialog; objectName: "indexFoldersDialog"
        modal: true; title: "Folder permissions"
        anchors.centerIn: Overlay.overlay
        width: Math.min(win.width - 24, 610)
        height: Math.min(win.height - 24, indexBackend.roots.length ? 510 : 340)
        padding: 16
        header: null
        background: Rectangle { radius: 20; color: win.surface; border.color: win.outline }
        footer: Item {
            implicitHeight: closeFolders.implicitHeight + 20
            CloudButton {
                id: closeFolders
                objectName: "indexFoldersClose"
                anchors.right: parent.right; anchors.rightMargin: 12
                anchors.bottom: parent.bottom; anchors.bottomMargin: 10
                uiTokens: win; text: "Close"
                onClicked: foldersDialog.close()
            }
        }
        contentItem: ScrollView {
            id: foldersScroll; objectName: "indexFoldersScroll"
            clip: true
            ScrollBar.vertical.policy: ScrollBar.AsNeeded
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ColumnLayout {
                width: foldersScroll.availableWidth; spacing: 12
                Text {
                    Layout.fillWidth: true; text: "Folder permissions"
                    color: win.foreground; font.bold: true
                    font.pixelSize: Math.round(18 * win.textScale)
                    wrapMode: Text.WordWrap
                }
                Text {
                    Layout.fillWidth: true
                    text: "Metadata only by default. Text access requires consent."
                    color: win.secondary; wrapMode: Text.WordWrap
                    font.pixelSize: Math.round(12 * win.textScale)
                }
                Text {
                    objectName: "indexFolderEmpty"
                    Layout.fillWidth: true
                    visible: indexBackend.roots.length === 0
                    text: "No folders connected"
                    color: win.foreground; font.bold: true
                    font.pixelSize: Math.round(15 * win.textScale)
                    wrapMode: Text.WordWrap
                }
                Text {
                    Layout.fillWidth: true
                    visible: indexBackend.roots.length === 0
                    text: "Choose a folder to search its local files. Nothing is indexed until you grant access."
                    color: win.secondary; wrapMode: Text.WordWrap
                    font.pixelSize: Math.round(12 * win.textScale)
                }
                Repeater {
                model: indexBackend.roots
                delegate: Rectangle {
                    id: rootEntry
                    required property var modelData
                    readonly property string rootPath: modelData.path
                    Layout.fillWidth: true
                    implicitHeight: rootContent.implicitHeight + 20
                    radius: 12; color: "transparent"
                    border.color: win.outline
                    ColumnLayout {
                        id: rootContent
                        anchors.left: parent.left; anchors.right: parent.right
                        anchors.top: parent.top; anchors.margins: 10; spacing: 6
                        Text { Layout.fillWidth: true; text: modelData.path; color: win.foreground; elide: Text.ElideMiddle; textFormat: Text.PlainText; font.pixelSize: Math.round((11) * win.textScale) }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Text {
                                Layout.fillWidth: true; wrapMode: Text.WordWrap
                                text: !modelData.current ? "REAUTHORIZE"
                                    : modelData.content ? "Text enabled" : "Metadata only"
                                color: win.secondary; font.pixelSize: Math.round((11) * win.textScale)
                            }
                            CloudButton {
                                Layout.fillWidth: true
                                uiTokens: win
                                text: !modelData.current ? "Reauthorize" : modelData.content ? "Disable text" : "Enable text"
                                enabled: !indexBackend.busy
                                onClicked: {
                                    consentDialog.path = modelData.path
                                    consentDialog.action = !modelData.current ? "reauthorize" : modelData.content ? "disable" : "enable"
                                    consentDialog.open()
                                }
                            }
                            CloudButton {
                                uiTokens: win
                                Layout.fillWidth: true
                                text: "Remove"; enabled: !indexBackend.busy
                                onClicked: { consentDialog.path = modelData.path; consentDialog.action = "remove"; consentDialog.open() }
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            CloudButton {
                                Layout.fillWidth: true
                                uiTokens: win
                                text: "Exclude subfolder…"
                                enabled: !indexBackend.busy && modelData.current
                                Accessible.name: "Exclude a subfolder inside " + rootEntry.rootPath
                                onClicked: {
                                    win.chosenExclusionRoot = rootEntry.rootPath
                                    exclusionPicker.open()
                                }
                            }
                            Text {
                                Layout.fillWidth: true; wrapMode: Text.WordWrap
                                text: modelData.exclusions.length + " exclusions"
                                color: win.secondary; font.pixelSize: Math.round((10) * win.textScale)
                                textFormat: Text.PlainText
                            }
                        }
                        Repeater {
                            model: modelData.exclusions
                            delegate: ColumnLayout {
                                required property string modelData
                                Layout.fillWidth: true
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData; color: win.secondary
                                    textFormat: Text.PlainText; elide: Text.ElideMiddle
                                    font.pixelSize: Math.round((10) * win.textScale)
                                }
                                CloudButton {
                                    Layout.fillWidth: true
                                    uiTokens: win
                                    text: "Allow"
                                    enabled: !indexBackend.busy
                                    Accessible.name: "Remove exclusion for " + modelData
                                    onClicked: indexBackend.unexcludeFolder(rootEntry.rootPath, modelData)
                                }
                            }
                        }
                    }
                }
            }
                CloudButton {
                    objectName: "indexAddFolderButton"
                    Layout.fillWidth: true; uiTokens: win
                    text: "Add folder…"; enabled: !indexBackend.busy; onClicked: picker.open()
                }
                CloudButton {
                    objectName: "indexRescanButton"
                    Layout.fillWidth: true; uiTokens: win
                    text: "Rescan"; enabled: !indexBackend.busy && indexBackend.roots.length > 0
                    onClicked: indexBackend.rescan()
                }
            }
        }
    }
    Dialog {
        id: consentDialog; objectName: "indexConsentDialog"
        property string path: ""; property string action: ""
        title: "Confirm folder permission"; modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(win.width - 30, 490)
        // Long local paths must never push the consent/deny controls
        // outside a compact work area. The explanation scrolls instead.
        height: Math.min(win.height - 30, 330)
        padding: 16
        header: null
        background: Rectangle { radius: 20; color: win.surface; border.color: win.outline }
        footer: Item {
            implicitHeight: Math.max(confirmPermission.implicitHeight, cancelPermission.implicitHeight) + 20
            RowLayout {
                anchors.fill: parent; anchors.margins: 10; spacing: 8
                CloudButton {
                    id: cancelPermission; objectName: "indexConsentCancel"
                    Layout.fillWidth: true; uiTokens: win
                    text: "Cancel"; onClicked: consentDialog.reject()
                }
                CloudButton {
                    id: confirmPermission; objectName: "indexConsentConfirm"
                    Layout.fillWidth: true; uiTokens: win
                    text: "Confirm"; onClicked: consentDialog.accept()
                }
            }
        }
        contentItem: ScrollView {
            id: consentScroll; objectName: "indexConsentScroll"
            clip: true
            ScrollBar.vertical.policy: ScrollBar.AsNeeded
            Text {
                id: consentText; objectName: "indexConsentText"
                width: consentScroll.availableWidth
            font.pixelSize: Math.round(12 * win.textScale)
            text: consentDialog.action === "enable"
                ? "Confirm folder permission\n\nIndex bounded local text? Private content could appear in local results. No upload.\n\n" + consentDialog.path
                : consentDialog.action === "disable"
                ? "Confirm folder permission\n\nRemove indexed text now? Keep metadata and original files.\n\n" + consentDialog.path
                : consentDialog.action === "reauthorize"
                ? "Confirm folder permission\n\nRebind the current directory and clear old indexed data? Text access resets to off.\n\n" + consentDialog.path
                : "Confirm folder permission\n\nRemove indexing permission and cached rows? Original files remain.\n\n" + consentDialog.path
                color: win.foreground
                wrapMode: Text.WrapAnywhere
                textFormat: Text.PlainText
                Accessible.role: Accessible.StaticText
                Accessible.name: text
            }
        }
        onAccepted: {
            if (action === "enable") indexBackend.setContent(path, true)
            else if (action === "disable") indexBackend.setContent(path, false)
            else if (action === "remove") indexBackend.removeFolder(path)
            else if (action === "reauthorize") indexBackend.reauthorizeFolder(path)
        }
    }
    Dialog {
        id: themeDialog; objectName: "indexThemeDialog"
        modal: true; title: "Local appearance"
        anchors.centerIn: Overlay.overlay
        width: Math.min(win.width - 24, 420)
        height: Math.min(win.height - 24, 410)
        padding: 16
        header: null
        background: Rectangle { radius: 20; color: win.surface; border.color: win.outline }
        footer: Item {
            implicitHeight: closeTheme.implicitHeight + 20
            CloudButton {
                id: closeTheme
                objectName: "indexThemeClose"
                anchors.right: parent.right; anchors.rightMargin: 12
                anchors.bottom: parent.bottom; anchors.bottomMargin: 10
                uiTokens: win; text: "Close"
                onClicked: themeDialog.close()
            }
        }
        // At 4x text size the appearance actions are taller than the
        // window. Scroll their content; never hide Reset below a dialog.
        contentItem: ScrollView {
            id: themeScroll; objectName: "indexThemeScroll"
            clip: true
            ScrollBar.vertical.policy: ScrollBar.AsNeeded
            ColumnLayout {
                width: themeScroll.availableWidth; spacing: 8
                Text {
                    Layout.fillWidth: true
                    text: "Local appearance"
                    color: win.foreground; font.bold: true
                    font.pixelSize: Math.round(18 * win.textScale)
                    wrapMode: Text.WordWrap
                }
                Text {
                    Layout.fillWidth: true
                    text: "Your choice stays on this device."
                    color: win.secondary; wrapMode: Text.WordWrap
                    font.pixelSize: Math.round(12 * win.textScale)
                }
                Repeater {
                    model: ["light", "dark", "auto"]
                    delegate: CloudButton {
                        required property string modelData
                        objectName: "indexAppearanceMode" + modelData
                        Layout.fillWidth: true
                        uiTokens: win
                        text: modelData.charAt(0).toUpperCase() + modelData.slice(1)
                            + (indexBackend.appearance === modelData ? " ✓" : "")
                        Accessible.name: "Appearance: " + modelData
                        Accessible.description: indexBackend.appearance === modelData ? "Current choice" : "Choose this appearance"
                        onClicked: indexBackend.setAppearance(modelData)
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: "Reset removes the saved preference; default is Light."
                    wrapMode: Text.WordWrap; textFormat: Text.PlainText
                    color: win.secondary; font.pixelSize: Math.round(11 * win.textScale)
                }
                CloudButton {
                    objectName: "indexResetAppearanceButton"
                    uiTokens: win
                    Layout.fillWidth: true
                    text: "Reset to Light"
                    Accessible.name: "Reset appearance to default Light"
                    onClicked: indexBackend.resetAppearance()
                }
            }
        }
    }
    Component.onCompleted: query.forceActiveFocus()
}
