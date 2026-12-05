"""Optional Qt Quick 6.12 runtime and consent smoke with isolated local data.

These tests skip on baseline GTK-only installations. Dedicated Qt migration CI
installs the reviewed version-pinned Qt for Python Essentials wheels.
"""

from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goreecloud_index.apps import Application
from goreecloud_index.scanner import scan_root
from goreecloud_index.storage import IndexStore

HAS_QT = importlib.util.find_spec("PySide6") is not None


@unittest.skipUnless(HAS_QT, "Qt Quick is an optional migration dependency")
class QtQuickPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ.setdefault("QT_QUICK_BACKEND", "software")
        from PySide6.QtGui import QGuiApplication
        cls.app = QGuiApplication.instance() or QGuiApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="gc-index-qml-")
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.root = base / "selected"
        self.root.mkdir()
        self.store = IndexStore(base / "private" / "index.sqlite3")
        self.fixture = self.root / "report.md"
        self.fixture.write_text("only-opt-in-canary", encoding="utf-8")
        from goreecloud_index.qtquick_app import IndexBridge
        self.bridge = IndexBridge(self.store, applications=[
            Application("synthetic.desktop", "Synthetic Editor", "Local test app"),
        ])

    def test_frequency_order_is_separate_bounded_session_opt_in(self):
        from goreecloud_index.qtquick_app import IndexBridge
        apps = [Application(f"app{i:02d}.desktop", f"App {i:02d}", "Fixture")
                for i in range(35)]
        bridge = IndexBridge(self.store, applications=apps)
        bridge.setFrequentEnabled(True)
        self.assertFalse(bridge.frequentEnabled)
        bridge.setRecentEnabled(True)
        with patch("goreecloud_index.qtquick_app.launch_qt_application") as launch:
            def request(i):
                bridge.refresh(f"App {i:02d}", "apps")
                bridge.activate(0)
            request(30)
            self.assertEqual(bridge._launch_counts, {})
            bridge.setFrequentEnabled(True)
            self.assertEqual(bridge.recentCount, 0)
            request(30)
            request(30)
            request(31)
            request(31)
            request(32)
            bridge.refresh("", "all")
            self.assertEqual([h["value"] for h in bridge.results[:3]],
                             ["app31.desktop", "app30.desktop", "app32.desktop"])
            self.assertEqual([h["frequent"] for h in bridge.results[:3]], ["yes", "yes", ""])
            before = list(bridge.results)
            bridge.activate(2)
            self.assertEqual(bridge.results, before)
            bridge.refresh("App", "apps")
            self.assertEqual(bridge.results[0]["value"], "app00.desktop")
            self.assertFalse(any(h["frequent"] or h["recent"] for h in bridge.results))
            bridge.refresh("App 30", "apps")
            for _ in range(260):
                bridge.activate(0)
            self.assertEqual(bridge._launch_counts["app30.desktop"], 255)
            launch.side_effect = RuntimeError("Rejected")
            bridge.activate(0)
            self.assertEqual(bridge._launch_counts["app30.desktop"], 255)
            launch.side_effect = None
            for i in range(12):
                request(i)
            self.assertEqual(bridge.recentCount, 12)
            self.assertEqual(set(bridge._launch_counts), set(bridge._recent_ids))
            self.assertNotIn("app30.desktop", bridge._launch_counts)
            bridge.clearRecent()
            self.assertTrue(bridge.frequentEnabled)
            self.assertEqual(bridge._launch_counts, {})
            request(1)
            bridge.setFrequentEnabled(False)
            self.assertEqual(bridge.recentCount, 0)
            self.assertEqual(bridge._launch_counts, {})
            request(2)
            self.assertEqual(bridge._launch_counts, {})
            bridge.setFrequentEnabled(True)
            request(3)
            bridge.setRecentEnabled(False)
            self.assertFalse(bridge.frequentEnabled)
            self.assertEqual(bridge._launch_counts, {})
            self.assertEqual(bridge.recentCount, 0)
        restarted = IndexBridge(self.store, applications=apps)
        self.assertFalse(restarted.frequentEnabled)
        self.assertEqual(restarted._launch_counts, {})
        self.assertEqual(self.store.roots(), [])

    def test_session_recent_applications_are_opt_in_bounded_and_ephemeral(self):
        from goreecloud_index.qtquick_app import IndexBridge

        apps = [Application(f"app{i:02d}.desktop", f"App {i:02d}", "Fixture")
                for i in range(35)]
        bridge = IndexBridge(self.store, applications=apps)
        self.assertFalse(bridge.recentEnabled)
        self.assertEqual(bridge.recentCount, 0)
        with patch("goreecloud_index.qtquick_app.launch_qt_application") as launch:
            bridge.activate(0)
            launch.assert_called_once_with("app00.desktop")
            self.assertEqual(bridge.recentCount, 0)
            bridge.setRecentEnabled(True)
            for i in range(22, 35):
                bridge.refresh(f"App {i:02d}", "apps")
                bridge.activate(0)
            self.assertEqual(bridge.recentCount, 12)
            bridge.refresh("App 29", "apps")
            bridge.activate(0)
            self.assertEqual(bridge.recentCount, 12)
            bridge.refresh("", "all")
            self.assertEqual(bridge.results[0]["value"], "app29.desktop")
            self.assertEqual(sum(h["recent"] == "yes" for h in bridge.results), 12)
            self.assertEqual(len([h for h in bridge.results if h["kind"] == "app"]), 25)
            self.assertEqual(bridge.results[1]["value"], "app34.desktop")
            before = list(bridge.results)
            bridge.activate(2)
            self.assertEqual(bridge.results, before)
            bridge.refresh("App 01", "apps")
            self.assertEqual(bridge.results[0]["value"], "app01.desktop")
            self.assertEqual(bridge.results[0]["recent"], "")
            launch.side_effect = RuntimeError("Rejected launch")
            bridge.activate(0)
            bridge.refresh("", "apps")
            self.assertNotIn("app01.desktop", [h["value"] for h in bridge.results if h["recent"] == "yes"])
            self.assertEqual(bridge.recentCount, 12)
            bridge.clearRecent()
            self.assertTrue(bridge.recentEnabled)
            self.assertEqual(bridge.recentCount, 0)
            self.assertEqual(bridge.results[0]["value"], "app00.desktop")
            launch.side_effect = None
            bridge.activate(0)
            self.assertEqual(bridge.recentCount, 1)
            bridge.setRecentEnabled(False)
            self.assertEqual(bridge.recentCount, 0)
            self.assertFalse(any(h["recent"] for h in bridge.results))
        restarted = IndexBridge(self.store, applications=apps)
        self.assertFalse(restarted.recentEnabled)
        self.assertEqual(restarted.recentCount, 0)
        self.assertEqual(self.store.roots(), [])

    def test_recent_settings_controls_and_group_label(self):
        from PySide6.QtCore import QObject, QUrl, QEventLoop, QTimer
        from PySide6.QtGui import QAccessible
        from PySide6.QtQml import QQmlApplicationEngine
        from goreecloud_index.qtquick_app import IndexBridge
        with patch("goreecloud_index.qtquick_app._qt_screen_sizes",
                   return_value=[(1920, 1080)]):
            bridge = IndexBridge(self.store, applications=[
                Application("alpha.desktop", "Alpha", "Fixture"),
                Application("zeta.desktop", "Zeta", "Fixture")])
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", bridge)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1] /
                                         "src/goreecloud_index/qtquick/Main.qml")))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        def settle():
            loop = QEventLoop()
            QTimer.singleShot(100, loop.quit)
            loop.exec()
        def obj(name):
            result = window.findChild(QObject, name)
            self.assertIsNotNone(result, name)
            return result
        def press(name):
            QAccessible.queryAccessibleInterface(obj(name)).actionInterface().doAction("Press")
            settle()
        try:
            window.setProperty("suggestionsRequested", True)
            settle()
            press("indexSettingsButton")
            self.assertFalse(bridge.recentEnabled)
            self.assertFalse(obj("indexRecentClear").property("enabled"))
            press("indexRecentToggle")
            self.assertTrue(bridge.recentEnabled)
            press("indexSettingsClose")
            with patch("goreecloud_index.qtquick_app.launch_qt_application") as launch:
                query = obj("indexSearchField")
                query.setProperty("text", "Zeta")
                settle()
                bridge.activate(0)
                launch.assert_called_once_with("zeta.desktop")
                query.setProperty("text", "")
                settle()
                self.assertEqual(bridge.results[0]["value"], "zeta.desktop")
                row = next(r for r in obj("indexResults").property("contentItem").childItems()
                           if r.objectName() == "indexResultItem0")
                self.assertEqual(row.property("groupLabel"), "Recent applications")
                press("indexSettingsButton")
                self.assertTrue(obj("indexRecentClear").property("enabled"))
                press("indexFrequentToggle")
                self.assertTrue(bridge.frequentEnabled)
                self.assertEqual(bridge.recentCount, 0)
                press("indexSettingsClose")
                query.setProperty("text", "Zeta")
                settle()
                bridge.activate(0)
                bridge.activate(0)
                query.setProperty("text", "")
                settle()
                row = next(r for r in obj("indexResults").property("contentItem").childItems()
                           if r.objectName() == "indexResultItem0")
                self.assertEqual(row.property("groupLabel"), "Frequently requested")
                press("indexSettingsButton")
                press("indexRecentClear")
                self.assertEqual(bridge.recentCount, 0)
                press("indexRecentToggle")
                self.assertFalse(bridge.recentEnabled)
                press("indexSettingsClose")
                self.assertEqual(bridge.results[0]["value"], "alpha.desktop")
            window.setWidth(390)
            settle()
            self.assertTrue(obj("indexSettingsButton").property("visible"))
        finally:
            window.close()
            del engine

    def test_opt_in_preview_uses_only_current_result_metadata(self):
        from PySide6.QtCore import QObject, QUrl, QEventLoop, QTimer, Qt
        from PySide6.QtGui import QAccessible
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtTest import QTest
        from goreecloud_index.qtquick_app import IndexBridge

        root = self.store.add_root(self.root)
        scan_root(self.store, root)
        with patch("goreecloud_index.qtquick_app._qt_screen_sizes",
                   return_value=[(1920, 1080)]):
            bridge = IndexBridge(self.store, applications=[
                Application("report.desktop", "Report Editor", "Synthetic app")])
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", bridge)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1] /
                                         "src/goreecloud_index/qtquick/Main.qml")))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        def settle():
            loop = QEventLoop()
            QTimer.singleShot(100, loop.quit)
            loop.exec()
        def obj(name):
            result = window.findChild(QObject, name)
            self.assertIsNotNone(result, name)
            return result
        def press(name):
            QAccessible.queryAccessibleInterface(obj(name)).actionInterface().doAction("Press")
            settle()
        try:
            query = obj("indexSearchField")
            query.setProperty("text", "report")
            settle()
            self.assertTrue(window.property("previewAvailable"))
            self.assertFalse(obj("indexPreviewPane").property("visible"))
            self.assertEqual([h["kind"] for h in bridge.results], ["app", "file"])
            with patch("goreecloud_index.qtquick_app.launch_qt_application") as launch, patch(
                    "goreecloud_index.qtquick_app.request_open_qt_fd") as portal:
                press("indexPreviewToggle")
                self.assertTrue(obj("indexPreviewPane").property("visible"))
                self.assertEqual(obj("indexPreviewTitle").property("text"), "Report Editor")
                window.setProperty("selected", 1)
                settle()
                self.assertEqual(obj("indexPreviewTitle").property("text"), self.fixture.name)
                self.assertEqual(obj("indexPreviewDetail").property("text"), str(self.fixture))
                self.assertNotIn("only-opt-in-canary", obj("indexPreviewDetail").property("text"))
                launch.assert_not_called()
                portal.assert_not_called()
                query.setProperty("text", "name:report")
                settle()
                self.assertEqual(len(bridge.results), 1)
                self.assertEqual(obj("indexPreviewTitle").property("text"), self.fixture.name)
                query.setProperty("text", "name:report min-size:bad")
                settle()
                self.assertFalse(obj("indexPreviewPane").property("visible"))
                self.assertEqual(obj("indexPreviewTitle").property("text"), "")
                query.setProperty("text", "report")
                settle()
                self.assertEqual(obj("indexPreviewTitle").property("text"), "Report Editor")
                press("indexPreviewActivate")
                launch.assert_called_once_with("report.desktop")
                portal.assert_not_called()
            window.setWidth(390)
            settle()
            self.assertFalse(obj("indexPreviewPane").property("visible"))
            self.assertFalse(obj("indexPreviewToggle").property("visible"))
            self.assertFalse(self.store.roots()[0].include_content)
        finally:
            window.close()
            del engine

    def test_adaptive_scope_picker_preserves_query_and_filters(self):
        from PySide6.QtCore import QObject, QUrl, QEventLoop, QTimer, Qt
        from PySide6.QtGui import QAccessible
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtTest import QTest
        from goreecloud_index.qtquick_app import IndexBridge

        self.store.add_root(self.root)
        scan_root(self.store, self.store.roots()[0])
        with patch("goreecloud_index.qtquick_app._qt_screen_sizes",
                   return_value=[(1920, 1080)]):
            bridge = IndexBridge(self.store, applications=[
                Application("report.desktop", "Report Editor", "Synthetic app")])
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", bridge)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1] /
                                         "src/goreecloud_index/qtquick/Main.qml")))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        def settle():
            loop = QEventLoop()
            QTimer.singleShot(100, loop.quit)
            loop.exec()
        def obj(name):
            result = window.findChild(QObject, name)
            if result is None:
                # Repeater delegates may have only visual parentage.
                dialog = window.findChild(QObject, "indexScopeDialog")
                stack = [dialog.property("contentItem")]
                while stack:
                    item = stack.pop()
                    if item.objectName() == name:
                        result = item
                        break
                    stack.extend(item.childItems())
            self.assertIsNotNone(result, name)
            return result
        def press(name):
            QAccessible.queryAccessibleInterface(obj(name)).actionInterface().doAction("Press")
            settle()
        try:
            settle()
            self.assertTrue(window.property("contextualGroups"))
            self.assertTrue(window.property("compactIdle"))
            query = obj("indexSearchField")
            dialog = obj("indexScopeDialog")
            query.forceActiveFocus()
            window.requestActivate()
            settle()
            QTest.keyClick(window, Qt.Key_F, Qt.ControlModifier | Qt.ShiftModifier)
            settle()
            self.assertTrue(dialog.property("visible"))
            self.assertTrue(obj("indexScopeChoiceall").property("activeFocus"))
            press("indexScopeClose")
            self.assertTrue(window.property("compactIdle"))
            self.assertTrue(query.property("activeFocus"))
            query.setProperty("text", "report")
            settle()
            self.assertEqual([h["kind"] for h in bridge.results], ["app", "file"])
            self.assertFalse(obj("indexScopeTrack").property("visible"))
            self.assertTrue(obj("indexScopeButton").property("visible"))
            press("indexScopeButton")
            press("indexScopeChoicefiles")
            self.assertFalse(dialog.property("visible"))
            self.assertEqual(window.property("mode"), "files")
            self.assertEqual(query.property("text"), "report")
            self.assertEqual([h["kind"] for h in bridge.results], ["file"])
            self.assertIn("Files", obj("indexScopeButton").property("text"))
            self.assertTrue(query.property("activeFocus"))
            QTest.keyClick(window, Qt.Key_2, Qt.ControlModifier)
            settle()
            self.assertEqual(window.property("mode"), "apps")
            self.assertEqual([h["kind"] for h in bridge.results], ["app"])
            press("indexScopeButton")
            press("indexScopeChoiceall")
            query.setProperty("text", "name:report min-size:1")
            settle()
            self.assertEqual([h["kind"] for h in bridge.results], ["file"])
            query.setProperty("text", "name:report min-size:bad")
            settle()
            self.assertEqual(bridge.results, [])
            self.assertFalse(self.store.roots()[0].include_content)
        finally:
            window.close()
            del engine

    def test_consolidated_settings_routes_without_grants_or_query_changes(self):
        from PySide6.QtCore import QObject, QUrl, QEventLoop, QTimer, Qt
        from PySide6.QtGui import QAccessible
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtTest import QTest
        from goreecloud_index.qtquick_app import IndexBridge

        with patch("goreecloud_index.qtquick_app._qt_screen_sizes",
                   return_value=[(1920, 1080)]):
            bridge = IndexBridge(self.store, applications=[
                Application("synthetic.desktop", "Synthetic Editor", "Offline fixture")])
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", bridge)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1] /
                                         "src/goreecloud_index/qtquick/Main.qml")))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        def settle():
            loop = QEventLoop()
            QTimer.singleShot(100, loop.quit)
            loop.exec()
        def obj(name):
            result = window.findChild(QObject, name)
            self.assertIsNotNone(result, name)
            return result
        def press(name):
            action = QAccessible.queryAccessibleInterface(obj(name)).actionInterface()
            self.assertIn("Press", action.actionNames())
            action.doAction("Press")
            settle()
        try:
            settle()
            self.assertTrue(window.property("consolidatedSettings"))
            self.assertTrue(window.property("compactIdle"))
            search = obj("indexSearchField")
            settings = obj("indexSettingsDialog")
            search.forceActiveFocus()
            window.requestActivate()
            settle()
            QTest.keyClick(window, Qt.Key_Comma, Qt.ControlModifier)
            settle()
            self.assertTrue(settings.property("visible"))
            self.assertFalse(window.property("compactIdle"))
            self.assertTrue(obj("indexSettingsFolders").property("activeFocus"))
            press("indexSettingsClose")
            self.assertFalse(settings.property("visible"))
            self.assertTrue(window.property("compactIdle"))
            self.assertTrue(search.property("activeFocus"))
            search.setProperty("text", "Synthetic")
            settle()
            before = list(bridge.results)
            self.assertTrue(obj("indexSettingsButton").property("visible"))
            self.assertFalse(obj("foldersButton").property("visible"))
            self.assertFalse(obj("indexAppearanceButton").property("visible"))
            press("indexSettingsButton")
            self.assertTrue(settings.property("visible"))
            press("indexSettingsFolders")
            self.assertFalse(settings.property("visible"))
            self.assertTrue(obj("indexFoldersDialog").property("visible"))
            self.assertFalse(obj("indexRescanButton").property("enabled"))
            press("indexFoldersClose")
            press("indexSettingsButton")
            press("indexSettingsAppearance")
            self.assertFalse(settings.property("visible"))
            self.assertTrue(obj("indexThemeDialog").property("visible"))
            press("indexThemeClose")
            self.assertEqual(search.property("text"), "Synthetic")
            self.assertEqual(bridge.results, before)
            self.assertEqual(self.store.roots(), [])
            self.assertEqual(bridge.appearance, "light")
        finally:
            window.close()
            del engine

    def test_contextual_groups_preserve_rank_and_activation_indices(self):
        from PySide6.QtCore import QObject, QUrl, QEventLoop, QTimer
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtGui import QAccessible
        from goreecloud_index.qtquick_app import IndexBridge

        self.store.add_root(self.root)
        scan_root(self.store, self.store.roots()[0])
        with patch("goreecloud_index.qtquick_app._qt_screen_sizes",
                   return_value=[(1920, 1080)]):
            bridge = IndexBridge(self.store, applications=[
                Application("first.desktop", "A Editor", "Fixture"),
                Application("second.desktop", "B Editor", "Fixture"),
            ])
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", bridge)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1] /
                                         "src/goreecloud_index/qtquick/Main.qml")))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        window.setProperty("suggestionsRequested", True)
        def settle():
            loop = QEventLoop()
            QTimer.singleShot(100, loop.quit)
            loop.exec()
        try:
            settle()
            self.assertTrue(window.property("contextualGroups"))
            kinds = [hit["kind"] for hit in bridge.results]
            self.assertEqual(kinds, ["app", "app", "file", "scan", "add"])
            results = window.findChild(QObject, "indexResults")
            content = results.property("contentItem")
            rows = {r.objectName(): r for r in content.childItems()}
            for i, expected in enumerate([True, False, True, True, False]):
                row = rows["indexResultItem" + str(i)]
                self.assertEqual(row.property("groupStart"), expected)
                self.assertEqual(row.property("groupLabel"),
                                 ["Applications", "Applications", "Files", "Actions", "Actions"][i])
            second = rows["indexResultItem1"]
            with patch("goreecloud_index.qtquick_app.launch_qt_application") as launch:
                QAccessible.queryAccessibleInterface(second).actionInterface().doAction("Press")
                launch.assert_called_once_with("second.desktop")
            self.assertEqual(window.property("selected"), 1)
            query = window.findChild(QObject, "indexSearchField")
            query.setProperty("text", "2+3")
            settle()
            self.assertEqual(bridge.results[0]["kind"], "copy")
            row = next(r for r in content.childItems() if r.objectName() == "indexResultItem0")
            self.assertEqual(row.property("groupLabel"), "Calculator")
            self.assertTrue(row.property("groupStart"))
        finally:
            window.close()
            del engine

    def test_compact_frameless_palette_expands_and_safe_empty_enter(self):
        from PySide6.QtCore import QObject, QUrl, Qt, QEventLoop, QTimer, QMetaObject
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtGui import QAccessible
        from PySide6.QtTest import QTest
        from goreecloud_index.qtquick_app import IndexBridge
        if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            self.skipTest("Isolated keyboard fixture")
        with patch("goreecloud_index.qtquick_app._qt_screen_sizes",
                   return_value=[(1920, 1080)]):
            bridge = IndexBridge(self.store, applications=[
                Application("synthetic.desktop", "Synthetic Editor", "Offline fixture")])
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", bridge)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1] /
                                         "src/goreecloud_index/qtquick/Main.qml")))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        def settle():
            loop = QEventLoop()
            QTimer.singleShot(100, loop.quit)
            loop.exec()
        try:
            settle()
            search = window.findChild(QObject, "indexSearchField")
            hits = window.findChild(QObject, "indexResults")
            self.assertTrue(window.property("compactIdle"))
            self.assertTrue(window.flags() & Qt.FramelessWindowHint)
            self.assertLess(window.height(), 200)
            self.assertFalse(hits.property("visible"))
            search.forceActiveFocus()
            window.requestActivate()
            settle()
            with patch("goreecloud_index.qtquick_app.launch_qt_application") as launch:
                QTest.keyClick(window, Qt.Key_Return)
                settle()
                launch.assert_not_called()
            self.assertFalse(window.property("compactIdle"))
            self.assertTrue(hits.property("visible"))
            QTest.keyClick(window, Qt.Key_Escape)
            settle()
            self.assertTrue(window.property("compactIdle"))
            search.setProperty("text", "Synthetic")
            settle()
            self.assertFalse(window.property("compactIdle"))
            self.assertGreaterEqual(window.height(), 300)
            self.assertTrue(hits.property("visible"))
            search.setProperty("text", "")
            settle()
            self.assertTrue(window.property("compactIdle"))
            theme = window.findChild(QObject, "indexThemeDialog")
            self.assertTrue(QMetaObject.invokeMethod(theme, "open"))
            settle()
            self.assertFalse(window.property("compactIdle"))
            self.assertEqual(window.height(), bridge.startupHeight)
            self.assertTrue(QMetaObject.invokeMethod(theme, "close"))
            settle()
            self.assertTrue(window.property("compactIdle"))
            close = window.findChild(QObject, "indexClosePalette")
            QAccessible.queryAccessibleInterface(close).actionInterface().doAction("Press")
            settle()
            self.assertFalse(window.isVisible())
        finally:
            window.close()
            del engine

    def test_search_first_palette_and_contextual_action_hint(self):
        from PySide6.QtCore import QObject, QUrl, QPointF, QEventLoop, QTimer
        from PySide6.QtGui import QAccessible
        from PySide6.QtQml import QQmlApplicationEngine

        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", self.bridge)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1] /
                                         "src/goreecloud_index/qtquick/Main.qml")))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        window.setProperty("suggestionsRequested", True)
        window.setWidth(660)
        window.setHeight(488)
        def settle():
            loop = QEventLoop()
            QTimer.singleShot(80, loop.quit)
            loop.exec()
        try:
            settle()
            def obj(name):
                return window.findChild(QObject, name)
            search = obj("indexSearchField")
            results = obj("indexResults")
            settings = obj("indexSettingsButton" if window.property("consolidatedSettings")
                           else "foldersButton")
            self.assertEqual(search.property("font").pixelSize(), 24)
            self.assertLess(search.mapToScene(QPointF(0, 0)).y(), 70)
            self.assertGreater(settings.mapToScene(QPointF(0, 0)).y(),
                               results.mapToScene(QPointF(0, 0)).y())
            window.setProperty("mode", "actions")
            search.setProperty("text", "2+3")
            settle()
            self.assertEqual(obj("indexActionHint").property("text"), "↵ Copy")
            clear = obj("indexClearSearch")
            self.assertTrue(clear.property("visible"))
            QAccessible.queryAccessibleInterface(clear).actionInterface().doAction("Press")
            settle()
            self.assertEqual(search.property("text"), "")
            self.assertFalse(clear.property("visible"))
            self.assertTrue(search.property("activeFocus"))
        finally:
            window.close()
            del engine

    def test_dialogs_use_rounded_controls_and_clear_empty_state(self):
        from PySide6.QtCore import QObject, QMetaObject, QUrl, QEventLoop, QTimer
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtGui import QAccessible

        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", self.bridge)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1] /
                                         "src/goreecloud_index/qtquick/Main.qml")))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        window.setWidth(660)
        window.setHeight(680)
        def settle():
            loop = QEventLoop()
            QTimer.singleShot(100, loop.quit)
            loop.exec()
        try:
            self.bridge.setAppearance("dark")
            theme = window.findChild(QObject, "indexThemeDialog")
            self.assertTrue(QMetaObject.invokeMethod(theme, "open"))
            settle()
            reset = window.findChild(QObject, "indexResetAppearanceButton")
            scroll = window.findChild(QObject, "indexThemeScroll")
            self.assertLessEqual(scroll.property("contentHeight"),
                                 scroll.property("height") + 1)
            self.assertEqual(reset.property("background").property("radius"), 11)
            self.assertEqual(theme.property("background").property("radius"), 20)
            close = window.findChild(QObject, "indexThemeClose")
            self.assertTrue(close.property("visible"))
            QAccessible.queryAccessibleInterface(reset).actionInterface().doAction("Press")
            self.assertEqual(self.bridge.appearance, "light")
            QAccessible.queryAccessibleInterface(close).actionInterface().doAction("Press")
            settle()
            self.assertFalse(theme.property("visible"))
            folders = window.findChild(QObject, "indexFoldersDialog")
            self.assertTrue(QMetaObject.invokeMethod(folders, "open"))
            settle()
            self.assertTrue(window.findChild(QObject, "indexFolderEmpty").property("visible"))
            rescan = window.findChild(QObject, "indexRescanButton")
            self.assertFalse(rescan.property("enabled"))
            self.store.add_root(self.root)
            self.bridge._reload_roots()
            settle()
            self.assertFalse(window.findChild(QObject, "indexFolderEmpty").property("visible"))
            self.assertTrue(rescan.property("enabled"))
            self.assertEqual(folders.property("background").property("radius"), 20)
            self.assertTrue(QMetaObject.invokeMethod(folders, "close"))
            settle()
            consent = window.findChild(QObject, "indexConsentDialog")
            consent.setProperty("path", str(self.root))
            consent.setProperty("action", "enable")
            self.assertTrue(QMetaObject.invokeMethod(consent, "open"))
            settle()
            cancel = window.findChild(QObject, "indexConsentCancel")
            QAccessible.queryAccessibleInterface(cancel).actionInterface().doAction("Press")
            settle()
            self.assertFalse(consent.property("visible"))
            self.assertFalse(self.store.roots()[0].include_content)
        finally:
            window.close()
            del engine

    def test_qml_flat_results_and_signature_tagline(self):
        from PySide6.QtCore import QObject, QUrl
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtQuick import QQuickItem

        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", self.bridge)
        qml = (Path(__file__).resolve().parents[1] /
               "src/goreecloud_index/qtquick/Main.qml")
        engine.load(QUrl.fromLocalFile(str(qml)))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        window.setProperty("suggestionsRequested", True)
        try:
            self.app.processEvents()
            tagline = window.findChild(QObject, "indexTagline")
            self.assertEqual(tagline.property("text"), "Find what's yours. Keep it local.")
            self.assertIsNotNone(window.findChild(QObject, "indexScopeTrack"))
            results = window.findChild(QObject, "indexResults")
            self.assertEqual(results.property("spacing"), 0)
            content = results.property("contentItem")
            rows = {row.objectName(): row for row in content.childItems()
                    if row.objectName().startswith("indexResultItem")}
            first = rows["indexResultItem0"]
            second = rows["indexResultItem1"]
            first_fill = first.findChild(QObject, "indexResultSelection0")
            second_fill = second.findChild(QObject, "indexResultSelection1")
            self.assertGreater(first_fill.property("color").alpha(), 0)
            self.assertEqual(second_fill.property("color").alpha(), 0)
            self.assertLess(first_fill.height(), 64)
            window.setProperty("selected", 1)
            self.app.processEvents()
            self.assertEqual(first_fill.property("color").alpha(), 0)
            self.assertGreater(second_fill.property("color").alpha(), 0)
            self.assertIsInstance(second, QQuickItem)
        finally:
            window.close()
            del engine

    def test_real_themed_icon_renders_without_path_or_network_source(self):
        from PySide6.QtCore import QObject, QUrl
        from PySide6.QtGui import QIcon, QPixmap, QColor
        from PySide6.QtQml import QQmlApplicationEngine
        from goreecloud_index.qtquick_app import IndexBridge

        root = Path(self.tmp.name) / "themes"
        theme = root / "synthetic"
        icons = theme / "48x48" / "apps"
        icons.mkdir(parents=True)
        (theme / "index.theme").write_text(
            "[Icon Theme]\nName=Synthetic\nDirectories=48x48/apps\n"
            "[48x48/apps]\nSize=48\nType=Fixed\nContext=Applications\n",
            encoding="utf-8",
        )
        pixmap = QPixmap(48, 48)
        pixmap.fill(QColor("#31786A"))
        self.assertTrue(pixmap.save(str(icons / "fixture-editor.png"), "PNG"))
        self.assertTrue(pixmap.save(str(icons / "com.goreecloud.fixture.png"), "PNG"))
        previous_name, previous_paths = QIcon.themeName(), QIcon.themeSearchPaths()
        QIcon.setThemeSearchPaths([str(root)])
        QIcon.setThemeName("synthetic")
        engine = None
        window = None
        try:
            bridge = IndexBridge(self.store, applications=[
                Application("valid.desktop", "A Editor", "", ("fixture-editor",)),
                Application("invalid.desktop", "B Invalid", "", ("/tmp/secret.png",)),
                Application("missing.desktop", "C Missing", "", ("fixture-missing-icon",)),
                Application("com.goreecloud.fixture.desktop", "D Registered", "", None),
                Application("unknown.desktop", "E Unregistered", "", None),
            ])
            bridge.refresh("", "apps")
            self.assertTrue(bridge.results[0]["iconData"].startswith("data:image/png;base64,"))
            self.assertEqual(bridge.results[1]["iconData"], "")
            self.assertEqual(bridge.results[2]["iconData"], "")
            self.assertTrue(bridge.results[3]["iconData"].startswith("data:image/png;base64,"))
            self.assertEqual(bridge.results[4]["iconData"], "")
            self.assertEqual(bridge._app_icon("fixture-editor.desktop"), "")
            engine = QQmlApplicationEngine()
            engine.rootContext().setContextProperty("indexBackend", bridge)
            engine.load(QUrl.fromLocalFile(str(
                Path(__file__).resolve().parents[1] / "src/goreecloud_index/qtquick/Main.qml")))
            self.assertTrue(engine.rootObjects())
            window = engine.rootObjects()[0]
            window.setProperty("suggestionsRequested", True)
            self.app.processEvents()
            content = window.findChild(QObject, "indexResults").property("contentItem")
            rows = {r.objectName(): r for r in content.childItems()}
            icon = rows["indexResultItem0"].findChild(QObject, "indexResultIcon0")
            # A data: URL is decoded through Qt's asynchronous image loader.
            # Wait for the real readiness signal, with a bounded deadline.
            from PySide6.QtCore import QEventLoop, QTimer
            loop = QEventLoop()
            timeout = QTimer()
            timeout.setSingleShot(True)
            timeout.timeout.connect(loop.quit)
            icon.iconReadyChanged.connect(loop.quit)
            if not icon.property("iconReady"):
                timeout.start(3000)
                loop.exec()
                timeout.stop()
            self.assertTrue(icon.property("iconReady"))
            self.assertTrue(icon.property("visible"))
            missing = rows["indexResultItem1"].findChild(QObject, "indexResultIcon1")
            self.assertFalse(missing.property("visible"))
            # Every row keeps the same icon lane, even before image readiness
            # and when an icon is rejected or unavailable.
            offsets = []
            for i in range(5):
                row = rows["indexResultItem" + str(i)]
                lane = row.findChild(QObject, "indexIconLane" + str(i))
                title = row.findChild(QObject, "indexResultTitle" + str(i))
                self.assertEqual(lane.width(), 28)
                offsets.append(title.mapToItem(row, 0, 0).x())
            self.assertTrue(all(x == offsets[0] for x in offsets), offsets)
            self.assertLessEqual(len(bridge._icon_cache), 128)
        finally:
            if window is not None:
                window.close()
            del engine
            QIcon.setThemeSearchPaths(previous_paths)
            QIcon.setThemeName(previous_name)

    def test_app_rank_before_cap_and_exact_id(self):
        from goreecloud_index.qtquick_app import IndexBridge
        apps = [Application(f"test-{n}.desktop", f"App {n:03d}", "Editor")
                for n in range(40)]
        apps.append(Application("exact.desktop", "Editor", ""))
        bridge = IndexBridge(self.store, applications=apps)
        bridge.refresh("Editor", "apps")
        self.assertEqual(len(bridge.results), 25)
        self.assertEqual(bridge.results[0]["value"], "exact.desktop")

    def test_all_mode_metadata_filters_do_not_offer_unrelated_actions(self):
        root = self.store.add_root(self.root)
        scan_root(self.store, root)
        self.bridge.refresh("name:report min-size:1", "all")
        self.assertEqual([hit["kind"] for hit in self.bridge.results], ["file"])
        self.bridge.refresh("name:index min-size:bad", "all")
        self.assertEqual(self.bridge.results, [])

    def _wait_scan(self):
        from PySide6.QtCore import QEventLoop, QTimer
        loop = QEventLoop()
        timer = QTimer()
        timer.timeout.connect(lambda: not self.bridge.busy and loop.quit())
        timer.start(20)
        fail = QTimer()
        fail.setSingleShot(True)
        fail.timeout.connect(loop.quit)
        fail.start(5000)
        loop.exec()
        timer.stop()
        fail.stop()
        self.assertFalse(self.bridge.busy, self.bridge.status)

    def test_external_metadata_changes_invalidate_visible_file_hits(self):
        """Other Index processes may revoke consent while this GUI is open."""
        for mutation in ("remove", "exclude", "clear", "content"):
            with self.subTest(mutation=mutation):
                with tempfile.TemporaryDirectory(prefix="gc-external-consent-") as tmp:
                    base = Path(tmp)
                    selected = base / "selected"
                    private = selected / "secret"
                    private.mkdir(parents=True)
                    source = private / "report.md"
                    source.write_text("synthetic-privacy-canary", encoding="utf-8")
                    store = IndexStore(base / "private" / "index.sqlite3")
                    root = store.add_root(selected, include_content=True)
                    scan_root(store, root)
                    from goreecloud_index.qtquick_app import IndexBridge
                    bridge = IndexBridge(store, applications=[])
                    bridge.refresh("synthetic-privacy-canary", "files")
                    self.assertEqual(len(bridge.results), 1)
                    if mutation == "remove":
                        store.remove_root(selected)
                    elif mutation == "exclude":
                        store.add_exclusion(selected, private)
                    elif mutation == "clear":
                        store.clear_items()
                    else:
                        store.set_root_content(selected, False)
                    # Explicitly execute the same method the QML timer calls.
                    bridge.reconcileExternalChanges()
                    self.assertEqual(bridge.results, [], mutation)
                    self.assertTrue(source.is_file(), "No source file is deleted")
                    self.assertIn("changed externally", bridge.status)

    def test_revision_monitor_detects_same_count_same_generation_external_write(self):
        """SQLite changes with unchanged item count/generation still clear stale hits."""
        from goreecloud_index.qtquick_app import IndexBridge

        root = self.store.add_root(self.root, include_content=True)
        scan_root(self.store, root)
        bridge = IndexBridge(self.store, applications=[])
        bridge.refresh("only-opt-in-canary", "files")
        self.assertEqual(len(bridge.results), 1)
        with self.store.connect() as conn:
            before = conn.execute(
                "SELECT COUNT(*) AS n, MAX(generation) AS g FROM items"
            ).fetchone()
        self.fixture.write_text("new-synthetic-canary", encoding="utf-8")
        # Simulate another Index process updating the same row, without
        # changing a generation or the number of indexed paths.
        with self.store.connect() as writer:
            writer.execute("UPDATE items SET content = ? WHERE path = ?",
                           ("new-synthetic-canary", str(self.fixture)))
        with self.store.connect() as conn:
            after = conn.execute(
                "SELECT COUNT(*) AS n, MAX(generation) AS g FROM items"
            ).fetchone()
        self.assertEqual(tuple(before), tuple(after))
        bridge.reconcileExternalChanges()
        self.assertEqual(bridge.results, [])
        self.assertIn("changed externally", bridge.status)
        self.assertTrue(self.fixture.is_file())

    def test_revision_monitor_avoids_full_items_table_aggregate(self):
        """Unchanged UI polls use SQLite's O(1) revision, not COUNT/MAX scan."""
        from goreecloud_index.qtquick_app import IndexBridge

        bridge = IndexBridge(self.store, applications=[])
        statements: list[str] = []
        bridge._change_connection.set_trace_callback(statements.append)
        for _ in range(3):
            bridge.reconcileExternalChanges()
        bridge._change_connection.set_trace_callback(None)
        self.assertGreaterEqual(
            sum("PRAGMA data_version" in sql for sql in statements), 3
        )
        self.assertFalse(any("COUNT(" in sql or "MAX(" in sql
                             for sql in statements))
        self.assertEqual(bridge.status, "Local only · clipboard history off")

    def test_revision_monitor_database_identity_failure_hides_cached_hits(self):
        """An old open SQLite handle must not bypass new file identity checks."""
        from goreecloud_index.qtquick_app import IndexBridge

        root = self.store.add_root(self.root)
        scan_root(self.store, root)
        bridge = IndexBridge(self.store, applications=[])
        bridge.refresh("report", "files")
        self.assertEqual(len(bridge.results), 1)
        # The persistent revision reader points at the old inode, but all
        # root reads still go through IndexStore.connect's identity check.
        self.store.path.unlink()
        bridge.reconcileExternalChanges()
        self.assertEqual(bridge.results, [])
        self.assertIn("cached file hits hidden", bridge.status)
        self.assertTrue(self.fixture.is_file())

    def test_same_count_external_rescan_invalidates_cached_private_hits(self):
        """Replacing an indexed file without changing row count must refresh."""
        for mutation in ("replace-path", "replace-text"):
            with self.subTest(mutation=mutation):
                with tempfile.TemporaryDirectory(prefix="gc-index-same-count-") as tmp:
                    base = Path(tmp)
                    root_dir = base / "selected"
                    root_dir.mkdir()
                    old = root_dir / "old-note.md"
                    old.write_text("obsolete-private-token", encoding="utf-8")
                    store = IndexStore(base / "private" / "index.sqlite3")
                    root = store.add_root(root_dir, include_content=True)
                    scan_root(store, root)
                    from goreecloud_index.qtquick_app import IndexBridge
                    bridge = IndexBridge(store, applications=[])
                    bridge.refresh("obsolete-private-token", "files")
                    self.assertEqual([h["kind"] for h in bridge.results], ["file"])
                    before = store.count()
                    if mutation == "replace-path":
                        old.unlink()
                        (root_dir / "new-note.md").write_text(
                            "new-private-token", encoding="utf-8"
                        )
                    else:
                        old.write_text("new-private-token", encoding="utf-8")
                    scan_root(store, root)
                    self.assertEqual(store.count(), before,
                                     "Regression requires unchanged entry count")
                    bridge.reconcileExternalChanges()
                    self.assertEqual(bridge.results, [],
                                     "Same-count rescans must invalidate stale hits")
                    self.assertIn("changed externally", bridge.status)

    def test_qml_timer_detects_same_count_external_rescan(self):
        """Real QML timer refreshes a same-count replacement without typing."""
        from PySide6.QtCore import QObject, QEventLoop, QTimer, QUrl
        from PySide6.QtQml import QQmlApplicationEngine
        from goreecloud_index.qtquick_app import IndexBridge

        original = self.root / "old-note.md"
        original.write_text("obsolete-private-token", encoding="utf-8")
        root = self.store.add_root(self.root, include_content=True)
        scan_root(self.store, root)
        bridge = IndexBridge(self.store, applications=[])
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", bridge)
        qml = (Path(__file__).resolve().parents[1] /
               "src/goreecloud_index/qtquick/Main.qml")
        engine.load(QUrl.fromLocalFile(str(qml)))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        search = window.findChild(QObject, "indexSearchField")
        self.assertIsNotNone(search)
        search.setProperty("text", "obsolete-private-token")
        self.app.processEvents()
        self.assertEqual(len(bridge.results), 1)
        before = self.store.count()

        original.unlink()
        replacement = self.root / "new-note.md"
        replacement.write_text("new-private-token", encoding="utf-8")
        scan_root(self.store, root)
        self.assertEqual(self.store.count(), before)
        loop = QEventLoop()
        QTimer.singleShot(1950, loop.quit)
        loop.exec()
        self.assertEqual(bridge.results, [])
        self.assertTrue(replacement.is_file())
        self.assertIn("changed externally", bridge.status)
        window.close()

    def test_failed_live_consent_read_hides_cached_local_file_results(self):
        """A locked or unusable local index cannot justify stale private hits."""
        import sqlite3

        root = self.store.add_root(self.root)
        scan_root(self.store, root)
        self.bridge.refresh("report", "files")
        self.assertEqual(len(self.bridge.results), 1)
        with patch.object(self.bridge, "_current_index_snapshot",
                          side_effect=sqlite3.DatabaseError("synthetic failure")):
            self.bridge.reconcileExternalChanges()
        self.assertEqual(self.bridge.results, [])
        self.assertIn("cached file hits hidden", self.bridge.status)
        self.assertTrue(self.fixture.is_file())

    def test_qml_visible_timer_detects_external_consent_revocation(self):
        """Real QML event loop polls external revocation without keystrokes."""
        from PySide6.QtCore import QObject, QEventLoop, QTimer, QUrl
        from PySide6.QtQml import QQmlApplicationEngine
        from goreecloud_index.qtquick_app import IndexBridge

        root = self.store.add_root(self.root, include_content=True)
        scan_root(self.store, root)
        bridge = IndexBridge(self.store, applications=[])
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", bridge)
        qml = (Path(__file__).resolve().parents[1] /
               "src/goreecloud_index/qtquick/Main.qml")
        engine.load(QUrl.fromLocalFile(str(qml)))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        search = window.findChild(QObject, "indexSearchField")
        self.assertIsNotNone(search)
        search.setProperty("text", "only-opt-in-canary")
        self.app.processEvents()
        self.assertEqual(len(bridge.results), 1)

        # A separate Index store connection changes consent after the result
        # has already been rendered. No typing is allowed to refresh it.
        self.store.remove_root(self.root)
        loop = QEventLoop()
        QTimer.singleShot(1900, loop.quit)
        loop.exec()
        self.assertEqual(bridge.results, [])
        self.assertTrue(self.fixture.is_file())
        self.assertIn("changed externally", bridge.status)
        window.close()
    def test_qt_runtime_policy_rejects_mismatch_before_gui_or_store(self):
        """Fail without changing any Index data when installed Qt is not 6.12.0."""
        from goreecloud_index import qtquick_app

        self.assertEqual(qtquick_app.APPROVED_QT_RUNTIME, "6.12.0")
        for version in ("6.11.3", "6.12.1", "6.13.0", "5.15.2"):
            with self.subTest(qt=version):
                with patch.object(qtquick_app, "qVersion", return_value=version):
                    with patch.object(qtquick_app, "QGuiApplication") as app:
                        with self.assertRaisesRegex(RuntimeError, "requires Qt 6.12.0"):
                            qtquick_app.launch_qtquick([])
                        app.assert_not_called()
        with patch.object(qtquick_app, "qVersion", return_value="6.12.0"):
            qtquick_app._require_approved_qt_runtime()

    def test_missing_qml_does_not_initialize_gui_or_private_index(self):
        from goreecloud_index import qtquick_app
        with patch.object(qtquick_app, "qVersion", return_value="6.12.0"), \
             patch.object(qtquick_app, "qml_entrypoint", side_effect=RuntimeError("missing QML")), \
             patch.object(qtquick_app, "QGuiApplication") as app, \
             patch.object(qtquick_app, "IndexBridge") as bridge:
            with self.assertRaisesRegex(RuntimeError, "missing QML"):
                qtquick_app.launch_qtquick([])
            app.assert_not_called()
            bridge.assert_not_called()

    def test_opt_in_launcher_closes_qml_before_releasing_backend(self):
        """A normal Qt quit must not evaluate live QML against null backend."""
        import subprocess
        import sys

        if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            self.skipTest("Qt launch lifecycle smoke requires isolated offscreen QPA")

        # Child process owns its own QGuiApplication and disposable database.
        # Patch only the constructor to close after startup; never enumerate
        # or launch real installed apps, open files or modify desktop settings.
        script = """
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtCore import QTimer
from goreecloud_index import qtquick_app as qt
from goreecloud_index.storage import IndexStore

NativeApplication = qt.QGuiApplication
NativeBridge = qt.IndexBridge
class AutoQuit(NativeApplication):
    def __init__(self, args):
        super().__init__(args)
        QTimer.singleShot(200, self.quit)

with TemporaryDirectory(prefix="gc-index-clean-qml-quit-") as tmp:
    class SyntheticBridge(NativeBridge):
        def __init__(self):
            super().__init__(
                IndexStore(Path(tmp) / "private" / "index.sqlite3"),
                applications=[],
            )
    with patch.object(qt, "QGuiApplication", AutoQuit), \\
         patch.object(qt, "IndexBridge", SyntheticBridge):
        assert qt.launch_qtquick([]) == 0

print("CLEAN_QT_QUIT")
"""
        env = dict(os.environ)
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["QT_QUICK_BACKEND"] = "software"
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        with tempfile.TemporaryDirectory(prefix="gc-index-qml-quit-data-") as tmp:
            env["XDG_DATA_HOME"] = tmp
            completed = subprocess.run(
                [sys.executable, "-c", script], env=env,
                capture_output=True, text=True, timeout=15,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("CLEAN_QT_QUIT", completed.stdout)
        self.assertNotIn("Cannot read property", completed.stderr)
        self.assertNotIn("TypeError:", completed.stderr)

    def test_qt_shutdown_cancels_and_joins_scan_worker(self):
        """An active async scan must observe shutdown and stop before bridge dies."""
        import threading
        import time
        from goreecloud_index import qtquick_app
        from goreecloud_index.scanner import ScanCanceled

        entered = threading.Event()
        exited = threading.Event()

        def synthetic_scan(store, *, cancel=None):
            entered.set()
            for _ in range(300):
                if cancel is not None and cancel():
                    exited.set()
                    raise ScanCanceled("Synthetic cancellation")
                time.sleep(0.005)
            self.fail("Scan did not observe explicit shutdown")

        with patch.object(qtquick_app, "scan_all", side_effect=synthetic_scan):
            self.bridge.rescan()
            self.assertTrue(entered.wait(timeout=2.0))
            self.assertTrue(self.bridge.busy)
            self.assertTrue(self.bridge.stopScans(timeout_seconds=2.0))
            self.assertTrue(exited.is_set())
            self.assertFalse(self.bridge._scan_thread.is_alive())
            self.assertTrue(self.fixture.is_file())
            # A Qt bridge undergoing shutdown must not start another scan.
            with patch.object(qtquick_app, "scan_all") as new_scan:
                self.bridge.rescan()
                new_scan.assert_not_called()

    def test_qt_bridge_discovers_apps_through_system_gio_without_exec(self):
        from goreecloud_index.qtquick_app import IndexBridge
        fake = [Application(
            "com.goreecloud.OfflineFixture.desktop",
            "Private Synthetic Editor",
            "No process launch",
        )]
        with patch("goreecloud_index.qtquick_app.list_qt_applications",
                   return_value=fake) as discovery:
            bridge = IndexBridge(self.store)
            discovery.assert_called_once()
        bridge.refresh("Private Synthetic", "apps")
        self.assertEqual(len(bridge.results), 1)
        self.assertEqual(bridge.results[0]["value"],
                         "com.goreecloud.OfflineFixture.desktop")

    def test_qt_app_action_uses_system_registry_bridge_not_shell(self):
        self.bridge.refresh("Synthetic Editor", "apps")
        self.assertEqual(len(self.bridge.results), 1)
        self.assertEqual(self.bridge.results[0]["kind"], "app")
        with patch("goreecloud_index.qtquick_app.launch_qt_application") as launch:
            self.bridge.activate(0)
            launch.assert_called_once_with("synthetic.desktop")
        self.assertIn("Requested installed application launch", self.bridge.status)

    def test_approved_qml_engine_loads_normal_window(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtQuickControls2 import QQuickStyle
        QQuickStyle.setStyle("Basic")
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", self.bridge)
        qml = Path(__file__).resolve().parents[1] / "src" / "goreecloud_index" / "qtquick" / "Main.qml"
        engine.load(QUrl.fromLocalFile(str(qml)))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        from PySide6.QtGui import QWindow
        self.assertEqual(window.visibility(), QWindow.Visibility.Windowed)
        self.assertLess(window.width(), 1920)
        self.assertLess(window.height(), 1080)
        search = window.findChild(object, "indexSearchField")
        self.assertIsNotNone(search)
        search.setProperty("text", "Synthetic")
        self.assertEqual(self.bridge.results[0]["kind"], "app")
        window.close()

    def test_multi_monitor_qml_startup_uses_smallest_logical_screen(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QWindow
        from PySide6.QtQml import QQmlApplicationEngine
        from goreecloud_index.qtquick_app import IndexBridge

        with patch("goreecloud_index.qtquick_app._qt_screen_sizes",
                   return_value=[(3840, 2160), (640, 360)]):
            limited = IndexBridge(self.store, applications=[])
        self.assertEqual((limited.startupWidth, limited.startupHeight), (576, 324))

        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", limited)
        qml = (Path(__file__).resolve().parents[1] /
               "src/goreecloud_index/qtquick/Main.qml")
        engine.load(QUrl.fromLocalFile(str(qml)))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        self.assertEqual((window.width(), window.height()), (576, 324))
        self.assertEqual(window.visibility(), QWindow.Visibility.Windowed)
        window.close()

    def test_offscreen_keyboard_navigation_shortcut_copy_and_escape(self):
        # No real desktop keyboard or application/file launch is permitted.
        if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            self.skipTest("Qt keyboard smoke requires isolated offscreen QPA")

        from PySide6.QtCore import Qt, QUrl
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtTest import QTest

        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", self.bridge)
        qml = (Path(__file__).resolve().parents[1] /
               "src/goreecloud_index/qtquick/Main.qml")
        engine.load(QUrl.fromLocalFile(str(qml)))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        search = window.findChild(object, "indexSearchField")
        self.assertIsNotNone(search)
        search.forceActiveFocus()
        window.requestActivate()
        self.app.processEvents()
        self.assertTrue(search.property("activeFocus"))

        # Open suggestions explicitly on the compact palette before moving.
        if window.property("compactIdle"):
            QTest.keyClick(window, Qt.Key_Down)
            self.app.processEvents()
            self.assertFalse(window.property("compactIdle"))
            self.assertEqual(window.property("selected"), 0)
        # Search focus remains in the text field during result navigation.
        QTest.keyClick(window, Qt.Key_Down)
        self.app.processEvents()
        self.assertEqual(window.property("selected"), 1)
        self.assertTrue(search.property("activeFocus"))
        QTest.keyClick(window, Qt.Key_Up)
        self.app.processEvents()
        self.assertEqual(window.property("selected"), 0)

        # Switch modes, then use Return only for a harmless synthetic
        # calculation-copy action. Never launch an app or open a source file.
        QTest.keyClick(window, Qt.Key_4, Qt.ControlModifier)
        self.app.processEvents()
        self.assertEqual(window.property("mode"), "actions")
        search.setProperty("text", "2+3")
        self.app.processEvents()
        self.assertEqual(self.bridge.results[0]["kind"], "copy")
        QTest.keyClick(window, Qt.Key_Return)
        self.app.processEvents()
        self.assertEqual(self.app.clipboard().text(), "5")

        # First Escape clears the query; second Escape closes normally.
        QTest.keyClick(window, Qt.Key_Escape)
        self.app.processEvents()
        self.assertEqual(search.property("text"), "")
        QTest.keyClick(window, Qt.Key_Escape)
        self.app.processEvents()
        self.assertFalse(window.isVisible())
        self.app.clipboard().clear()

    def test_minimum_width_qml_keeps_search_modes_and_actions_visible(self):
        """The real Qt layout must fit 390 px, not only request 390 px."""
        from PySide6.QtCore import QObject, QPointF, QEventLoop, QTimer, QUrl
        from PySide6.QtQml import QQmlApplicationEngine
        from goreecloud_index.qtquick_app import IndexBridge

        with patch("goreecloud_index.qtquick_app._qt_screen_sizes",
                   return_value=[(390, 300)]):
            limited = IndexBridge(self.store, applications=[
                Application("synthetic.desktop", "Synthetic App", "Offline fixture")
            ])
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", limited)
        qml = Path(__file__).resolve().parents[1] / (
            "src/goreecloud_index/qtquick/Main.qml")
        engine.load(QUrl.fromLocalFile(str(qml)))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        self.assertEqual((window.width(), window.height()), (390, 300))

        loop = QEventLoop()
        QTimer.singleShot(100, loop.quit)
        loop.exec()

        def find_visual(name):
            # Repeater delegates are parented visually to QQuickItems, not
            # necessarily through the QObject parent chain of QQuickWindow.
            stack = [window.contentItem()]
            while stack:
                item = stack.pop()
                if item.objectName() == name:
                    return item
                stack.extend(item.childItems())
            return None

        for name in ("foldersButton", "indexAppearanceButton",
                     "indexSearchField", "indexResults", "indexModeall",
                     "indexModeapps", "indexModefiles", "indexModeactions"):
            with self.subTest(element=name):
                item = find_visual(name)
                self.assertIsNotNone(item)
                point = item.mapToScene(QPointF(0, 0))
                self.assertGreaterEqual(point.x(), 8)
                self.assertLessEqual(point.x() + item.width(), window.width() - 8)
                self.assertGreaterEqual(point.y(), 8)
                self.assertLessEqual(point.y() + item.height(), window.height() - 8)
        appearance = find_visual("indexAppearanceButton")
        self.assertEqual(appearance.property("text"), "◐")
        mode_apps = find_visual("indexModeapps")
        self.assertEqual(mode_apps.property("text"), "Apps")
        window.close()

    def test_tiny_window_long_path_consent_scrolls_and_cancel_preserves_grants(self):
        """A very long local folder path cannot hide consent buttons.

        This uses a disposable SQLite store and a nonexistent synthetic
        path; it never grants root access, indexes real files, or invokes a
        system directory picker.
        """
        from PySide6.QtCore import QObject, QEventLoop, QMetaObject, QTimer, QUrl
        from PySide6.QtQml import QQmlApplicationEngine
        from goreecloud_index.qtquick_app import IndexBridge

        with patch("goreecloud_index.qtquick_app._qt_screen_sizes",
                   return_value=[(390, 300)]):
            limited = IndexBridge(self.store, applications=[])
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", limited)
        qml = (Path(__file__).resolve().parents[1] /
               "src/goreecloud_index/qtquick/Main.qml")
        engine.load(QUrl.fromLocalFile(str(qml)))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        self.assertEqual((window.width(), window.height()), (390, 300))

        dialog = window.findChild(QObject, "indexConsentDialog")
        scroll = window.findChild(QObject, "indexConsentScroll")
        message = window.findChild(QObject, "indexConsentText")
        self.assertIsNotNone(dialog)
        self.assertIsNotNone(scroll)
        self.assertIsNotNone(message)

        long_path = str(self.root / ("private-subfolder-" * 180))
        self.assertTrue(dialog.setProperty("path", long_path))
        self.assertTrue(dialog.setProperty("action", "enable"))
        self.assertTrue(QMetaObject.invokeMethod(dialog, "open"))
        loop = QEventLoop()
        QTimer.singleShot(100, loop.quit)
        loop.exec()
        self.assertTrue(dialog.property("visible"))
        self.assertLessEqual(dialog.property("width"), window.width() - 24)
        self.assertLessEqual(dialog.property("height"), window.height() - 24)
        self.assertTrue(scroll.property("clip"))
        self.assertIn(long_path, message.property("text"))
        self.assertGreater(
            float(message.property("implicitHeight")),
            float(scroll.property("height")),
            "Long permission explanation should scroll, not expand the dialog",
        )
        # Denial is inert and cannot mutate the local consent store.
        self.assertTrue(QMetaObject.invokeMethod(dialog, "reject"))
        self.app.processEvents()
        self.assertFalse(dialog.property("visible"))
        self.assertEqual(self.store.roots(), [])
        window.close()

    def test_real_qt_accessibility_tree_and_safe_press_action(self):
        """Exercise actual QAccessible interfaces, not text-only source checks.

        The only action under test copies an offline calculator fixture. Never
        launch real apps, handlers or open a file from a screen reader probe.
        """
        if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            self.skipTest("QT accessibility contract requires isolated offscreen QPA")

        from PySide6.QtCore import QObject, QEventLoop, QTimer, QUrl
        from PySide6.QtGui import QAccessible
        from PySide6.QtQml import QQmlApplicationEngine

        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", self.bridge)
        qml = (Path(__file__).resolve().parents[1] /
               "src/goreecloud_index/qtquick/Main.qml")
        engine.load(QUrl.fromLocalFile(str(qml)))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        window.setProperty("suggestionsRequested", True)
        # The ListView instantiates delegates when the offscreen event loop
        # renders its first frame, not synchronously during engine.load.
        loop = QEventLoop()
        QTimer.singleShot(100, loop.quit)
        loop.exec()

        search = window.findChild(QObject, "indexSearchField")
        results = window.findChild(QObject, "indexResults")
        status = window.findChild(QObject, "indexStatusText")
        self.assertIsNotNone(search)
        self.assertIsNotNone(results)
        self.assertIsNotNone(status)
        search_ax = QAccessible.queryAccessibleInterface(search)
        results_ax = QAccessible.queryAccessibleInterface(results)
        self.assertEqual(search_ax.role(), QAccessible.Role.EditableText)
        self.assertEqual(search_ax.text(QAccessible.Text.Name),
                         "Search GoreeCloud Index")
        self.assertEqual(results_ax.role(), QAccessible.Role.List)
        self.assertEqual(results_ax.text(QAccessible.Text.Name),
                         "Local Index search results")
        self.assertGreaterEqual(results_ax.childCount(), 2)
        first = results_ax.child(0)
        second = results_ax.child(1)
        self.assertEqual(first.role(), QAccessible.Role.ListItem)
        self.assertTrue(first.state().selected)
        self.assertFalse(second.state().selected)
        window.setProperty("selected", 1)
        self.app.processEvents()
        self.assertFalse(first.state().selected)
        self.assertTrue(second.state().selected)

        # Accessibility Press must share the click/keyboard backend path.
        # It is never tested on a file or an installed-app result.
        window.setProperty("mode", "actions")
        window.setProperty("selected", 0)
        search.setProperty("text", "2+3")
        self.app.processEvents()
        self.assertEqual(self.bridge.results[0]["kind"], "copy")
        self.app.clipboard().clear()
        copied = QAccessible.queryAccessibleInterface(results).child(0)
        self.assertIn("copy", copied.text(QAccessible.Text.Name))
        action = copied.actionInterface()
        self.assertIsNotNone(action)
        self.assertIn("Press", action.actionNames())
        action.doAction("Press")
        self.app.processEvents()
        self.assertEqual(self.app.clipboard().text(), "5")
        self.assertEqual(
            QAccessible.queryAccessibleInterface(status).text(
                QAccessible.Text.Name), self.bridge.status
        )
        self.app.clipboard().clear()
        window.close()

    def test_local_folder_and_metadata_only_default(self):
        from PySide6.QtCore import QUrl
        self.bridge.addFolder("https://example.org/forbidden")
        self.assertEqual(self.store.roots(), [])
        self.bridge.addFolder(QUrl.fromLocalFile(str(self.root)).toString())
        self._wait_scan()
        self.assertEqual(len(self.store.roots()), 1)
        self.assertFalse(self.store.roots()[0].include_content)
        self.bridge.refresh("canary", "files")
        self.assertEqual(self.bridge.results, [])
        self.bridge.setContent(str(self.root), True)
        self._wait_scan()
        self.bridge.refresh("canary", "files")
        self.assertEqual([r["kind"] for r in self.bridge.results], ["file"])
        self.bridge.setContent(str(self.root), False)
        self.bridge.refresh("canary", "files")
        self.assertEqual(self.bridge.results, [])
        self.assertTrue(self.fixture.exists())
        self.bridge.removeFolder(str(self.root))
        self.assertEqual(self.store.count(), 0)
        self.assertTrue(self.fixture.exists())

    def test_subfolder_exclusion_purges_hits_and_requires_manual_rescan(self):
        from PySide6.QtCore import QUrl

        child = self.root / "private"
        child.mkdir()
        protected_file = child / "private-canary.md"
        protected_file.write_text("synthetic", encoding="utf-8")
        root = self.store.add_root(self.root)
        scan_root(self.store, root)
        self.bridge.refresh("private-canary", "files")
        self.assertEqual(len(self.bridge.results), 1)
        self.bridge.excludeFolder(str(self.root), QUrl.fromLocalFile(str(child)).toString())
        self.assertEqual(self.bridge.results, [])
        self.assertEqual(self.bridge.roots[0]["exclusions"], [str(child)])
        self.assertTrue(protected_file.is_file())
        self.bridge.excludeFolder(str(self.root), "https://example.org/remote")
        self.assertEqual(self.bridge.roots[0]["exclusions"], [str(child)])
        self.bridge.unexcludeFolder(str(self.root), str(child))
        self.assertEqual(self.bridge.roots[0]["exclusions"], [])
        self.assertEqual(self.bridge.results, [], "Removing a rule cannot silently rescan")
        scan_root(self.store, self.store.roots()[0])
        self.bridge.refresh("private-canary", "files")
        self.assertEqual(len(self.bridge.results), 1)
        self.assertTrue(protected_file.is_file())

    def test_pinned_portal_handoff_and_no_pathname_fallback(self):
        root = self.store.add_root(self.root)
        scan_root(self.store, root)
        self.bridge.refresh("report", "files")
        self.assertEqual(len(self.bridge.results), 1)
        def fake_portal(fd, callback):
            import os
            self.assertEqual(os.fstat(fd).st_ino, self.fixture.stat().st_ino)
            os.close(fd)
            callback(True, "Synthetic portal completed")
        with patch("goreecloud_index.qtquick_app.request_open_qt_fd", side_effect=fake_portal) as opener:
            self.bridge.activate(0)
            opener.assert_called_once()
        self.assertIn("Synthetic portal completed", self.bridge.status)
        self.store.remove_root(self.root)
        with patch("goreecloud_index.qtquick_app.request_open_qt_fd") as opener:
            self.bridge.activate(0)
            opener.assert_not_called()

    def test_qt_reset_appearance_matches_gtk_default_and_failure_is_safe(self):
        """Reset must delete saved choice; a failed write preserves UI state."""
        import sqlite3
        self.bridge.setAppearance("dark")
        self.assertEqual(self.bridge.appearance, "dark")
        with self.store.connect() as conn:
            self.assertEqual(conn.execute(
                "SELECT mode FROM appearance_preference WHERE singleton=1"
            ).fetchone()["mode"], "dark")
        with patch.object(
            self.store, "reset_appearance_mode",
            side_effect=sqlite3.OperationalError("synthetic unavailable"),
        ):
            self.bridge.resetAppearance()
        self.assertEqual(self.bridge.appearance, "dark")
        self.assertEqual(self.store.get_appearance_mode(), "dark")
        self.assertIn("Could not reset", self.bridge.status)

        self.bridge.resetAppearance()
        self.assertEqual(self.bridge.appearance, "light")
        self.assertFalse(self.bridge.dark)
        self.assertEqual(self.store.get_appearance_mode(), "light")
        with self.store.connect() as conn:
            self.assertIsNone(conn.execute(
                "SELECT mode FROM appearance_preference WHERE singleton=1"
            ).fetchone())
        self.assertIn("reset to default Light", self.bridge.status)

    def test_qml_reset_appearance_is_an_accessible_control_at_minimum_size(self):
        """Use the real Qt accessibility Press action on a visible QML button."""
        from PySide6.QtCore import QObject, QEventLoop, QMetaObject, QTimer, QUrl
        from PySide6.QtGui import QAccessible
        from PySide6.QtQml import QQmlApplicationEngine
        from goreecloud_index.qtquick_app import IndexBridge

        with patch("goreecloud_index.qtquick_app._qt_screen_sizes",
                   return_value=[(390, 300)]):
            bridge = IndexBridge(self.store, applications=[])
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("indexBackend", bridge)
        qml = (Path(__file__).resolve().parents[1] /
               "src/goreecloud_index/qtquick/Main.qml")
        engine.load(QUrl.fromLocalFile(str(qml)))
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        self.assertEqual((window.width(), window.height()), (390, 300))
        dialog = window.findChild(QObject, "indexThemeDialog")
        self.assertIsNotNone(dialog)
        bridge.setAppearance("dark")
        self.assertTrue(QMetaObject.invokeMethod(dialog, "open"))
        loop = QEventLoop()
        QTimer.singleShot(170, loop.quit)
        loop.exec()
        button = window.findChild(QObject, "indexResetAppearanceButton")
        self.assertIsNotNone(button)
        iface = QAccessible.queryAccessibleInterface(button)
        self.assertEqual(iface.text(QAccessible.Text.Name),
                         "Reset appearance to default Light")
        action = iface.actionInterface()
        self.assertIn("Press", action.actionNames())
        action.doAction("Press")
        self.app.processEvents()
        self.assertEqual(bridge.appearance, "light")
        with self.store.connect() as conn:
            self.assertIsNone(conn.execute(
                "SELECT mode FROM appearance_preference WHERE singleton=1"
            ).fetchone())
        self.assertLessEqual(dialog.property("height"), window.height())
        window.close()

    def test_local_appearance_and_clipboard(self):
        self.bridge.setAppearance("dark")
        self.assertEqual(self.store.get_appearance_mode(), "dark")
        self.assertTrue(self.bridge.dark)
        self.bridge.setAppearance("light")
        self.assertFalse(self.bridge.dark)
        self.bridge.setAppearance("invalid")
        self.assertEqual(self.store.get_appearance_mode(), "light")
        self.bridge.refresh("2+3", "actions")
        self.assertEqual(self.bridge.results[0]["kind"], "copy")
        self.bridge.activate(0)
        self.assertEqual(self.app.clipboard().text(), self.bridge.results[0]["value"])


if __name__ == "__main__":
    unittest.main()
