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
    width: indexBackend.startupWidth
    // Use the established full layout on constrained displays and at larger
    // text preferences. No compositor-specific positioning or global hooks.
    readonly property bool adaptivePalette: indexBackend.startupWidth >= 520
        && indexBackend.startupHeight >= 440 && textScale <= 1.5
    property bool suggestionsRequested: false
    readonly property bool dialogOpen: foldersDialog.visible || themeDialog.visible
        || consentDialog.visible || picker.visible || exclusionPicker.visible
        || settingsDialog.visible || scopeDialog.visible
    readonly property bool compactIdle: adaptivePalette && !suggestionsRequested
        && query.text.length === 0 && mode === "all" && !dialogOpen && !indexBackend.busy
    readonly property real resultRowHeight: Math.max(48, 26 * textScale + 16)
    // Keep the existing ranked model and its activation indices intact.
    // A section is a contiguous run of related hits, never an extra result.
    readonly property bool contextualGroups: adaptivePalette && width >= 520
    readonly property bool consolidatedSettings: adaptivePalette && width >= 520
    property bool previewRequested: false
    readonly property bool previewAvailable: adaptivePalette && width >= 620
        && textScale <= 1.25 && !compactIdle
    readonly property bool previewVisible: previewAvailable && previewRequested
        && !indexBackend.busy && indexBackend.results.length > 0
    // Inert result metadata only. No new file access, content reads, thumbnail
    // generation, network request, clipboard action, or persistent history.
    readonly property var previewHit: previewVisible && selected >= 0
        && selected < indexBackend.results.length ? indexBackend.results[selected] : null
    function togglePreview() {
        if (previewAvailable && indexBackend.results.length && !indexBackend.busy) {
            previewRequested = !previewRequested
            query.forceActiveFocus()
        }
    }
    function resultGroup(kind) {
        if (kind === "copy") return "Calculator"
        if (kind === "app") return "Applications"
        if (kind === "file") return "Files"
        return "Actions"
    }
    function groupForHit(hit) {
        if (hit.kind === "app" && hit.frequent === "yes") return "Frequently requested"
        return hit.kind === "app" && hit.recent === "yes"
            ? "Recent applications" : resultGroup(hit.kind)
    }
    function startsGroup(i, hit) {
        return i === 0 || groupForHit(indexBackend.results[i - 1]) !== groupForHit(hit)
    }
    height: !adaptivePalette || dialogOpen || indexBackend.busy ? indexBackend.startupHeight
        : compactIdle ? Math.max(128, Math.round(118 * textScale))
        : Math.min(indexBackend.startupHeight,
            Math.max(300, 240 + Math.min(6, indexBackend.results.length) * resultRowHeight))
    minimumWidth: 390
    minimumHeight: adaptivePalette ? 112 : 300
    visible: true
    flags: adaptivePalette ? Qt.Window | Qt.FramelessWindowHint : Qt.Window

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
    color: adaptivePalette ? "transparent" : canvas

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
    function scopeLabel(value) {
        for (let i = 0; i < modes.length; ++i)
            if (modes[i].value === value) return modes[i].label
        return "All"
    }
    function showSuggestions() {
        suggestionsRequested = true; selected = 0
        indexBackend.refresh(query.text, mode)
        query.forceActiveFocus()
    }
    function collapsePalette() {
        suggestionsRequested = false; selected = 0; mode = "all"
        previewRequested = false
        query.clear()
        indexBackend.refresh(query.text, mode)
        query.forceActiveFocus()
    }
    function switchMode(next) {
        suggestionsRequested = true; mode = next; selected = 0
        indexBackend.refresh(query.text, mode)
        query.forceActiveFocus()
    }
    function activateSelected() {
        if (compactIdle) { showSuggestions(); return }
        if (indexBackend.results.length) indexBackend.activate(selected)
    }
    Shortcut { sequences: ["Ctrl+1"]; onActivated: win.switchMode("all") }
    Shortcut { sequences: ["Ctrl+2"]; onActivated: win.switchMode("apps") }
    Shortcut { sequences: ["Ctrl+3"]; onActivated: win.switchMode("files") }
    Shortcut { sequences: ["Ctrl+4"]; onActivated: win.switchMode("actions") }
    Shortcut { sequences: ["Ctrl+L"]; onActivated: query.forceActiveFocus() }
    Shortcut {
        sequences: ["Ctrl+,"]
        enabled: !win.dialogOpen
        onActivated: settingsDialog.open()
    }
    Shortcut {
        sequences: ["Ctrl+Shift+F"]
        enabled: win.contextualGroups && !win.dialogOpen
        onActivated: scopeDialog.open()
    }
    Shortcut {
        sequences: ["Ctrl+Shift+P"]
        enabled: win.previewAvailable && !win.dialogOpen
        onActivated: win.togglePreview()
    }
    Connections {
        target: indexBackend
        function onChooseFolder() { picker.open() }
        function onResultsChanged() {
            if (win.selected >= indexBackend.results.length) win.selected = 0
            if (indexBackend.results.length) hits.positionViewAtIndex(win.selected, ListView.Contain)
        }
    }

    Rectangle {
        anchors.fill: parent; anchors.margins: win.adaptivePalette ? 0 : 10
        radius: win.adaptivePalette ? 22 : 26
        color: win.surface; border.color: win.outline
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
                spacing: win.height < 400 ? 6 : 9
            Rectangle {
                Layout.fillWidth: true
                objectName: "indexSearchSurface"
                Layout.preferredHeight: Math.max(win.compact ? 52 : 68,
                    30 * win.textScale + 22)
                radius: 18
                color: win.surface
                // One continuous search surface, rather than a field inside a dashboard.
                Rectangle {
                    anchors.bottom: parent.bottom
                    anchors.left: parent.left; anchors.right: parent.right
                    anchors.leftMargin: 4; anchors.rightMargin: 4
                    visible: !win.compactIdle
                    height: query.activeFocus ? 2 : 1
                    radius: 1
                    color: query.activeFocus ? win.accent : win.outline
                }
                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 6
                    spacing: 14
                    Item {
                        Layout.preferredWidth: 30; Layout.preferredHeight: 30
                        Accessible.ignored: true
                        DragHandler {
                            enabled: win.adaptivePalette
                            target: null
                            onActiveChanged: if (active) win.startSystemMove()
                        }
                        Rectangle {
                            x: 2; y: 2; width: 20; height: 20; radius: 10
                            color: "transparent"; border.width: 2.5
                            border.color: win.accent
                        }
                        Rectangle {
                            x: 19; y: 19; width: 11; height: 3; radius: 1.5
                            transformOrigin: Item.Left; rotation: 45
                            color: win.accent
                        }
                    }
                    TextField {
                        id: query; objectName: "indexSearchField"
                        Layout.fillWidth: true; background: null; color: win.foreground
                        font.pixelSize: Math.round((win.compact ? 20 : 24) * win.textScale)
                        placeholderText: win.compact ? "Search Index…" : "Search anything local…"
                        placeholderTextColor: win.secondary; focus: true
                        Accessible.name: "Search GoreeCloud Index"
                        Accessible.searchEdit: true
                        Accessible.description: "Search local apps, selected files and safe actions"
                        onTextChanged: { win.selected = 0; indexBackend.refresh(text, win.mode) }
                        Keys.onDownPressed: event => {
                            if (win.compactIdle) {
                                win.showSuggestions(); event.accepted = true; return
                            }
                            win.selected = Math.max(0, Math.min(indexBackend.results.length - 1, win.selected + 1))
                            hits.positionViewAtIndex(win.selected, ListView.Contain); event.accepted = true
                        }
                        Keys.onUpPressed: event => {
                            if (win.compactIdle) {
                                win.showSuggestions(); event.accepted = true; return
                            }
                            win.selected = Math.max(0, win.selected - 1)
                            hits.positionViewAtIndex(win.selected, ListView.Contain); event.accepted = true
                        }
                        Keys.onReturnPressed: event => { win.activateSelected(); event.accepted = true }
                        Keys.onEscapePressed: event => {
                            if (win.adaptivePalette && !win.compactIdle && !indexBackend.busy) {
                                win.collapsePalette()
                            } else if (text.length) text = ""; else win.close()
                            event.accepted = true
                        }
                    }
                    Item {
                        Layout.preferredWidth: 34; Layout.preferredHeight: 34
                        CloudButton {
                            objectName: "indexClearSearch"
                            anchors.fill: parent
                            uiTokens: win
                            text: "×"; visible: query.text.length > 0
                            Accessible.name: "Clear search"
                            onClicked: {
                                if (win.adaptivePalette) win.collapsePalette()
                                else { query.clear(); query.forceActiveFocus() }
                            }
                        }
                    }
                    CloudButton {
                        objectName: "indexToggleSuggestions"
                        visible: win.adaptivePalette
                        Layout.preferredWidth: 34
                        uiTokens: win; text: win.compactIdle ? "…" : "⌃"
                        Accessible.name: win.compactIdle ? "Show suggestions and settings" : "Collapse search"
                        enabled: !indexBackend.busy
                        onClicked: win.compactIdle ? win.showSuggestions() : win.collapsePalette()
                    }
                    CloudButton {
                        objectName: "indexClosePalette"
                        visible: win.adaptivePalette
                        Layout.preferredWidth: 34
                        uiTokens: win; text: "×"
                        Accessible.name: "Close GoreeCloud Index"
                        onClicked: win.close()
                    }
                }
            }
            Rectangle {
                objectName: "indexScopeTrack"
                visible: !win.compactIdle && !win.contextualGroups
                Layout.fillWidth: true
                Layout.preferredHeight: Math.max(32, 18 * win.textScale + 14)
                radius: 16; color: "transparent"
                RowLayout {
                    anchors.fill: parent; anchors.margins: 2; spacing: 4
                Repeater {
                    model: win.modes
                    delegate: Button {
                        required property var modelData
                        objectName: "indexMode" + modelData.value
                        Layout.fillWidth: true; Layout.minimumWidth: 0
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: Math.max(28, 18 * win.textScale + 10)
                        Accessible.name: modelData.label
                        text: win.compact && modelData.value === "apps" ? "Apps" : modelData.label
                        checkable: true; checked: win.mode === modelData.value
                        onClicked: win.switchMode(modelData.value)
                        background: Rectangle {
                            radius: 12
                            color: parent.checked ? win.tonal : "transparent"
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
                visible: !win.compactIdle
                Layout.fillWidth: true
                Text {
                    text: query.text.length ? "Results" : "Suggestions"
                    font.pixelSize: Math.round(12 * win.textScale); font.bold: true; color: win.secondary
                }
                Item { Layout.fillWidth: true }
                CloudButton {
                    objectName: "indexScopeButton"
                    visible: win.contextualGroups
                    uiTokens: win
                    text: win.scopeLabel(win.mode) + " ▾"
                    Accessible.name: "Search scope: " + win.scopeLabel(win.mode)
                    Accessible.description: "Choose a result category. Control Shift F."
                    onClicked: scopeDialog.open()
                    Layout.preferredWidth: Math.max(88, implicitWidth)
                }
                Text { text: indexBackend.results.length + " results"; color: win.secondary; font.pixelSize: Math.round((11) * win.textScale) }
            }
            RowLayout {
                visible: !win.compactIdle
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.minimumHeight: Math.max(68, 50 * win.textScale)
                spacing: 12
            ListView {
                id: hits; objectName: "indexResults"
                visible: !win.compactIdle
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.minimumHeight: Math.max(68, 50 * win.textScale)
                clip: true; spacing: 0
                model: indexBackend.results; ScrollBar.vertical: ScrollBar {}
                Accessible.role: Accessible.List
                Accessible.name: "Local Index search results"
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    id: resultEntry
                    objectName: "indexResultItem" + index
                    readonly property string groupLabel: win.groupForHit(modelData)
                    readonly property bool groupStart: win.contextualGroups
                        && index >= 0 && index < indexBackend.results.length
                        && win.startsGroup(index, modelData)
                    readonly property real groupHeight: groupStart
                        ? Math.round(18 * win.textScale + 10) : 0
                    width: hits.width; height: win.resultRowHeight + groupHeight
                    color: "transparent"
                    Text {
                        objectName: "indexResultGroup" + index
                        visible: resultEntry.groupStart
                        x: 12; y: 3
                        width: Math.max(0, parent.width - 24)
                        height: resultEntry.groupHeight - 6
                        verticalAlignment: Text.AlignVCenter
                        text: resultEntry.groupLabel
                        color: win.secondary
                        font.pixelSize: Math.round(12 * win.textScale)
                        font.bold: true
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        Accessible.ignored: true
                    }
                    Rectangle {
                        objectName: "indexResultSelection" + index
                        x: 0; y: resultEntry.groupHeight
                        width: parent.width; height: win.resultRowHeight
                        radius: 12
                        color: win.selected === index ? win.accentSurface : "transparent"
                    }
                    Accessible.role: Accessible.ListItem
                    Accessible.name: (resultEntry.groupStart ? resultEntry.groupLabel + ". " : "")
                        + modelData.kind + ": " + modelData.title + ". " + modelData.subtitle
                    Accessible.selectable: true
                    Accessible.selected: win.selected === index
                    Accessible.description: "Activate the selected local result"
                    Accessible.onPressAction: {
                        win.selected = index
                        indexBackend.activate(index)
                    }
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12
                        anchors.topMargin: resultEntry.groupHeight; spacing: 10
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
                            visible: !win.contextualGroups
                            text: modelData.kind === "app" ? (modelData.frequent === "yes" ? "Frequent" : modelData.recent === "yes" ? "Recent" : "Application")
                                : modelData.kind === "file" ? "File" : "Action"
                            font.pixelSize: Math.round((10) * win.textScale); font.bold: false
                            textFormat: Text.PlainText
                            color: win.selected === index ? win.onAccentSurface : win.secondary
                        }
                    }
                    MouseArea {
                        anchors.fill: parent
                        anchors.topMargin: resultEntry.groupHeight
                        onClicked: {
                            win.selected = index
                            if (!win.previewVisible) indexBackend.activate(index)
                            else query.forceActiveFocus()
                        }
                        onDoubleClicked: if (win.previewVisible) indexBackend.activate(index)
                    }
                }
            }
                Rectangle {
                    visible: win.previewVisible
                    Layout.fillHeight: true; Layout.preferredWidth: 1
                    color: win.outline
                }
                ScrollView {
                    objectName: "indexPreviewPane"
                    visible: win.previewVisible
                    Layout.fillHeight: true
                    Layout.preferredWidth: Math.round(bodyScroll.width * 0.35)
                    Layout.minimumWidth: 180
                    Layout.maximumWidth: 240
                    clip: true
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    ScrollBar.vertical.policy: ScrollBar.AsNeeded
                    id: previewScroll
                    ColumnLayout {
                        width: previewScroll.availableWidth
                        spacing: 8
                        Text {
                            Layout.fillWidth: true
                            text: "Selected result"
                            color: win.secondary; font.bold: true
                            font.pixelSize: Math.round(11 * win.textScale)
                        }
                        Image {
                            objectName: "indexPreviewIcon"
                            Layout.alignment: Qt.AlignHCenter
                            Layout.preferredWidth: 52; Layout.preferredHeight: 52
                            source: win.previewHit && win.previewHit.kind === "app"
                                ? win.previewHit.iconData || "" : ""
                            visible: status === Image.Ready
                            fillMode: Image.PreserveAspectFit; cache: false
                            Accessible.ignored: true
                        }
                        Text {
                            objectName: "indexPreviewTitle"
                            Layout.fillWidth: true
                            text: win.previewHit ? win.previewHit.title : ""
                            textFormat: Text.PlainText; wrapMode: Text.Wrap
                            color: win.foreground; font.bold: true
                            font.pixelSize: Math.round(17 * win.textScale)
                        }
                        Text {
                            objectName: "indexPreviewKind"
                            Layout.fillWidth: true
                            text: win.previewHit ? win.resultGroup(win.previewHit.kind) : ""
                            color: win.accent; font.pixelSize: Math.round(11 * win.textScale)
                        }
                        Text {
                            objectName: "indexPreviewDetail"
                            Layout.fillWidth: true
                            text: win.previewHit ? win.previewHit.subtitle : ""
                            textFormat: Text.PlainText; wrapMode: Text.Wrap
                            color: win.secondary; font.pixelSize: Math.round(12 * win.textScale)
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Metadata only. No file content opened."
                            visible: win.previewHit && win.previewHit.kind === "file"
                            textFormat: Text.PlainText; wrapMode: Text.WordWrap
                            color: win.secondary; font.pixelSize: Math.round(11 * win.textScale)
                        }
                        CloudButton {
                            objectName: "indexPreviewActivate"
                            Layout.fillWidth: true; uiTokens: win
                            text: !win.previewHit ? "Open" : win.previewHit.kind === "copy" ? "Copy"
                                : win.previewHit.kind === "scan" ? "Rescan"
                                : win.previewHit.kind === "add" ? "Choose folder" : "Open"
                            enabled: win.previewHit !== null && !indexBackend.busy
                            onClicked: win.activateSelected()
                        }
                    }
                }
            }
            Text {
                visible: !win.compactIdle && !indexBackend.results.length; Layout.fillWidth: true
                text: "No matching local results. Try another search or add a folder."
                textFormat: Text.PlainText; color: win.secondary
                wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter
            }
            Rectangle {
                visible: !win.compactIdle
                Layout.fillWidth: true; Layout.preferredHeight: 1
                color: win.outline; opacity: 0.65
            }
            RowLayout {
                visible: !win.compactIdle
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
                CloudButton {
                    objectName: "foldersButton"
                    visible: !win.consolidatedSettings
                    uiTokens: win; text: "Folders"
                    Accessible.name: "Manage indexing folders"
                    onClicked: foldersDialog.open()
                    Layout.preferredWidth: win.compact ? 68 : 84
                }
                CloudButton {
                    objectName: "indexAppearanceButton"
                    visible: !win.consolidatedSettings
                    uiTokens: win; text: win.compact ? "◐" : "Appearance"
                    Accessible.name: "Local appearance preferences"
                    onClicked: themeDialog.open()
                    Layout.preferredWidth: win.compact ? 34 : 100
                }
                CloudButton {
                    objectName: "indexPreviewToggle"
                    visible: win.previewAvailable && indexBackend.results.length > 0
                    enabled: !indexBackend.busy
                    uiTokens: win; text: win.previewVisible ? "Hide preview" : "Preview"
                    Accessible.name: text
                    Accessible.description: "Show selected result metadata. Control Shift P."
                    onClicked: win.togglePreview()
                }
                CloudButton {
                    objectName: "indexSettingsButton"
                    uiTokens: win; text: win.consolidatedSettings ? "Settings" : "…"
                    Accessible.name: "Index settings"
                    Accessible.description: "Folder permissions, appearance and session suggestions. Control plus comma."
                    onClicked: settingsDialog.open()
                    Layout.preferredWidth: win.consolidatedSettings ? Math.max(88, implicitWidth) : 34
                }
            }
            RowLayout {
                Layout.fillWidth: true; spacing: 6
                Text {
                    objectName: "indexTagline"
                    Layout.fillWidth: true; Layout.minimumWidth: 0
                    text: "Find what's yours. Keep it local."
                    color: win.secondary; textFormat: Text.PlainText
                    font.pixelSize: Math.round(11 * win.textScale)
                    elide: Text.ElideRight
                }
                Text {
                    objectName: "indexActionHint"
                    visible: !win.compactIdle && indexBackend.results.length > 0 && !indexBackend.busy
                    readonly property string kind: indexBackend.results.length > win.selected
                        ? indexBackend.results[win.selected].kind : ""
                    text: kind === "copy" ? "↵ Copy" : kind === "scan" ? "↵ Rescan"
                        : kind === "add" ? "↵ Choose folder" : kind ? "↵ Open" : ""
                    color: win.accent; font.pixelSize: Math.round(11 * win.textScale)
                    font.bold: true; textFormat: Text.PlainText
                    Layout.maximumWidth: bodyScroll.width * 0.48
                    elide: Text.ElideRight
                }
            }
            }
        }
    }

    // Scope choices use the same validated backend modes as the direct
    // controls. Filter examples are inert guidance, not query mutations.
    Dialog {
        id: scopeDialog; objectName: "indexScopeDialog"
        modal: true; focus: true; title: "Search scope"
        anchors.centerIn: Overlay.overlay
        width: Math.min(win.width - 24, 420)
        height: Math.min(win.height - 24, Math.round(425 * win.textScale))
        padding: 16; header: null
        background: Rectangle { radius: 20; color: win.surface; border.color: win.outline }
        onOpened: scopeChoices.itemAt(0).forceActiveFocus()
        onClosed: if (!win.dialogOpen) query.forceActiveFocus()
        footer: Item {
            implicitHeight: closeScope.implicitHeight + 20
            CloudButton {
                id: closeScope; objectName: "indexScopeClose"
                anchors.right: parent.right; anchors.rightMargin: 12
                anchors.bottom: parent.bottom; anchors.bottomMargin: 10
                uiTokens: win; text: "Close"
                onClicked: scopeDialog.close()
            }
        }
        contentItem: ScrollView {
            id: scopeScroll; objectName: "indexScopeScroll"
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded
            ColumnLayout {
                width: scopeScroll.availableWidth; spacing: 8
                Text {
                    Layout.fillWidth: true
                    text: "Search scope"
                    color: win.foreground; font.bold: true
                    font.pixelSize: Math.round(18 * win.textScale)
                    wrapMode: Text.WordWrap
                }
                Repeater {
                    id: scopeChoices
                    model: win.modes
                    delegate: CloudButton {
                        required property var modelData
                        objectName: "indexScopeChoice" + modelData.value
                        Layout.fillWidth: true; uiTokens: win
                        text: modelData.label + (win.mode === modelData.value ? " ✓" : "")
                        Accessible.name: modelData.label
                        Accessible.description: win.mode === modelData.value ? "Current scope" : "Choose search scope"
                        onClicked: {
                            // Preserve query text and use the existing ranked model.
                            win.switchMode(modelData.value)
                            scopeDialog.close()
                        }
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: "File filter examples"
                    font.bold: true; font.pixelSize: Math.round(12 * win.textScale)
                    color: win.foreground; wrapMode: Text.WordWrap
                }
                Text {
                    objectName: "indexFileFilterExamples"
                    Layout.fillWidth: true
                    text: "kind:pdf · ext:txt · name:report\nmin-size:1024 (bytes)\nmodified-from:2026-01-01 (UTC)\nCombine filters to narrow your authorized files."
                    font.pixelSize: Math.round(11 * win.textScale)
                    color: win.secondary; textFormat: Text.PlainText; wrapMode: Text.WordWrap
                }
            }
        }
    }

    // A local-only menu: route into the existing permission and theme
    // dialogs; never grant a folder or change a preference merely by opening it.
    Dialog {
        id: settingsDialog; objectName: "indexSettingsDialog"
        modal: true; focus: true; title: "Index settings"
        anchors.centerIn: Overlay.overlay
        width: Math.min(win.width - 24, 360)
        height: Math.min(win.height - 24, Math.round(410 * win.textScale))
        padding: 16
        header: null
        background: Rectangle { radius: 20; color: win.surface; border.color: win.outline }
        onOpened: settingsFolders.forceActiveFocus()
        onClosed: if (!win.dialogOpen) query.forceActiveFocus()
        footer: Item {
            implicitHeight: closeSettings.implicitHeight + 20
            CloudButton {
                id: closeSettings
                objectName: "indexSettingsClose"
                anchors.right: parent.right; anchors.rightMargin: 12
                anchors.bottom: parent.bottom; anchors.bottomMargin: 10
                uiTokens: win; text: "Close"
                onClicked: settingsDialog.close()
            }
        }
        contentItem: ScrollView {
            id: settingsScroll; objectName: "indexSettingsScroll"
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded
            ColumnLayout {
                width: settingsScroll.availableWidth; spacing: 10
                Text {
                    Layout.fillWidth: true
                    text: "Index settings"
                    color: win.foreground; font.bold: true
                    font.pixelSize: Math.round(18 * win.textScale)
                    wrapMode: Text.WordWrap
                }
                Text {
                    Layout.fillWidth: true
                    text: "Search stays on this device."
                    color: win.secondary; wrapMode: Text.WordWrap
                    font.pixelSize: Math.round(12 * win.textScale)
                }
                CloudButton {
                    id: settingsFolders; objectName: "indexSettingsFolders"
                    Layout.fillWidth: true; uiTokens: win
                    text: "Folder permissions"
                    Accessible.description: "Manage explicitly authorized local search folders"
                    onClicked: { foldersDialog.open(); settingsDialog.close() }
                }
                CloudButton {
                    objectName: "indexSettingsAppearance"
                    Layout.fillWidth: true; uiTokens: win
                    text: "Appearance"
                    Accessible.description: "Choose local Light, Dark or Auto appearance"
                    onClicked: { themeDialog.open(); settingsDialog.close() }
                }
                Text {
                    Layout.fillWidth: true
                    text: "Session suggestions"
                    font.bold: true; font.pixelSize: Math.round(13 * win.textScale)
                    color: win.foreground; wrapMode: Text.WordWrap
                }
                Text {
                    Layout.fillWidth: true
                    text: "Off by default. Remember up to 12 distinct apps requested through Index until it closes. No queries, files, timestamps or disk history."
                    color: win.secondary; wrapMode: Text.WordWrap; textFormat: Text.PlainText
                    font.pixelSize: Math.round(12 * win.textScale)
                }
                CloudButton {
                    objectName: "indexRecentToggle"
                    Layout.fillWidth: true; uiTokens: win
                    text: indexBackend.recentEnabled ? "Turn off recent apps" : "Enable recent apps"
                    Accessible.description: indexBackend.recentEnabled ? "Turn off and clear session recent applications" : "Opt in to session-only recent applications"
                    onClicked: {
                        win.selected = 0
                        indexBackend.setRecentEnabled(!indexBackend.recentEnabled)
                    }
                }
                Text {
                    Layout.fillWidth: true
                    visible: indexBackend.recentEnabled
                    text: "Optional frequency ordering counts accepted launch requests (up to 255 per app). Changing modes clears session suggestions."
                    textFormat: Text.PlainText; wrapMode: Text.WordWrap
                    color: win.secondary; font.pixelSize: Math.round(12 * win.textScale)
                }
                CloudButton {
                    objectName: "indexFrequentToggle"
                    visible: indexBackend.recentEnabled
                    Layout.fillWidth: true; uiTokens: win
                    text: indexBackend.frequentEnabled ? "Use recent order" : "Enable frequency order"
                    Accessible.description: "Change session ordering and clear existing suggestions"
                    onClicked: {
                        win.selected = 0
                        indexBackend.setFrequentEnabled(!indexBackend.frequentEnabled)
                    }
                }
                CloudButton {
                    objectName: "indexRecentClear"
                    Layout.fillWidth: true; uiTokens: win
                    text: "Clear recent apps (" + indexBackend.recentCount + ")"
                    enabled: indexBackend.recentCount > 0
                    onClicked: { win.selected = 0; indexBackend.clearRecent() }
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
