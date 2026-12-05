"""Qt Quick 6.12.0 migration preview for GoreeCloud Index.

This is a *separate* opt-in shell: the GTK production-development entry point
remains until parity/packaging gates pass. It reuses the same private backend,
metadata-first consent and inode-pinned desktop portal. No telemetry/network.
"""

from __future__ import annotations

import base64
import os
import sqlite3
from collections import OrderedDict
import sys
import threading

from PySide6.QtCore import QBuffer, QIODevice, Property, QObject, QUrl, Qt, Signal, Slot, qVersion
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from .apps import Application
from .qt_gio import launch_qt_application, list_qt_applications
from .gio_apps_helper import MAX_ICON_NAMES, valid_app_id, valid_icon_name
from .palette import PaletteHit, collect_hits
from .qt_portal import cancel_pending_qt_portals, request_open_qt_fd
from .qt_runtime import APPROVED_QT_RUNTIME, qml_entrypoint
from .scanner import ScanCanceled, scan_all, scan_root
from .storage import IndexStore
from .windowing import palette_startup_size_for_monitors


def _qt_screen_sizes() -> list[tuple[int, int]]:
    """Read ephemeral Qt logical geometries without retaining screen identity."""
    app = QGuiApplication.instance()
    if app is None:
        return []
    return [(screen.geometry().width(), screen.geometry().height())
            for screen in app.screens()]


class IndexBridge(QObject):
    """Limited, explicitly invoked Qt-QML interface to existing Index services."""

    resultsChanged = Signal()
    rootsChanged = Signal()
    statusChanged = Signal()
    busyChanged = Signal()
    appearanceChanged = Signal()
    darkChanged = Signal()
    recentChanged = Signal()
    chooseFolder = Signal()
    _scanDone = Signal(str)

    def __init__(self, store: IndexStore | None = None,
                 applications: list[Application] | None = None) -> None:
        super().__init__()
        self._store = store if store is not None else IndexStore()
        self._startup_size = palette_startup_size_for_monitors(
            _qt_screen_sizes(), preferred_size=(660, 488)
        )
        self._applications = applications if applications is not None else list_qt_applications()
        self._icon_names = {app.app_id: app.icon for app in self._applications}
        self._icon_cache: OrderedDict[tuple, str] = OrderedDict()
        self._results: list[dict[str, str]] = []
        self._roots: list[dict[str, object]] = []
        self._status = "Local only · clipboard history off"
        self._busy = False
        self._appearance = self._store.get_appearance_mode()
        self._query = ""
        self._mode = "all"
        self._portal_running = False
        # Deliberately ephemeral, default-off, bounded exact desktop IDs.
        self._recent_enabled = False
        self._recent_ids: list[str] = []
        self._frequent_enabled = False
        self._launch_counts: dict[str, int] = {}
        self._scanDone.connect(self._finish_scan)
        self._scan_cancel = threading.Event()
        self._scan_thread: threading.Thread | None = None
        app = QGuiApplication.instance()
        if app is not None:
            app.styleHints().colorSchemeChanged.connect(self._update_dark)
        self._reload_roots()
        self.refresh("", "all")
        # PRAGMA data_version only detects OTHER connections' commits when
        # compared on the SAME SQLite connection across calls. Keep this
        # short-lived-reading, autocommit-only connection on the Qt GUI
        # thread; do not hold a transaction or use it in scan workers.
        self._change_connection = self._store.connect()
        try:
            self._index_snapshot = self._current_index_snapshot()
        except BaseException:
            self._change_connection.close()
            raise

    @Property(int, constant=True)
    def startupWidth(self):
        return self._startup_size[0]

    @Property(int, constant=True)
    def startupHeight(self):
        return self._startup_size[1]

    @Property("QVariantList", notify=resultsChanged)
    def results(self):
        return self._results

    @Property("QVariantList", notify=rootsChanged)
    def roots(self):
        return self._roots

    @Property(str, notify=statusChanged)
    def status(self):
        return self._status

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(str, notify=appearanceChanged)
    def appearance(self):
        return self._appearance

    @Property(bool, notify=recentChanged)
    def recentEnabled(self):
        return self._recent_enabled

    @Property(int, notify=recentChanged)
    def recentCount(self):
        return len(self._recent_ids)

    @Slot(bool)
    def setRecentEnabled(self, enabled: bool) -> None:
        if self._recent_enabled == enabled:
            return
        self._recent_enabled = enabled
        self._frequent_enabled = False
        self._recent_ids.clear()
        self._launch_counts.clear()
        self.recentChanged.emit()
        self.refresh(self._query, self._mode)

    @Property(bool, notify=recentChanged)
    def frequentEnabled(self):
        return self._frequent_enabled

    @Slot(bool)
    def setFrequentEnabled(self, enabled: bool) -> None:
        # Separate affirmative choice; no retrospective counts or implicit
        # enabling of recents. Mode changes begin with an empty session list.
        if not self._recent_enabled or self._frequent_enabled == enabled:
            return
        self._frequent_enabled = enabled
        self.clearRecent()

    @Slot()
    def clearRecent(self) -> None:
        self._recent_ids.clear()
        self._launch_counts.clear()
        self.recentChanged.emit()
        self.refresh(self._query, self._mode)

    def _remember_launch(self, app_id: str) -> None:
        if not self._recent_enabled or not valid_app_id(app_id) or app_id not in self._icon_names:
            return
        self._recent_ids = ([app_id] + [old for old in self._recent_ids if old != app_id])[:12]
        if self._frequent_enabled:
            # Retain counts only for the same bounded recent-ID cohort.
            # Saturate rather than retain an unbounded activity counter.
            self._launch_counts = {
                old: self._launch_counts.get(old, 0) for old in self._recent_ids
            }
            self._launch_counts[app_id] = min(255, self._launch_counts[app_id] + 1)
        # Do not reorder the currently selected result at activation time.
        # The next normal refresh/suggestions opening applies recency.
        self.recentChanged.emit()

    @Property(bool, notify=darkChanged)
    def dark(self):
        app = QGuiApplication.instance()
        return self._appearance == "dark" or (
            self._appearance == "auto" and app is not None
            and app.styleHints().colorScheme() == Qt.ColorScheme.Dark
        )

    def _update_dark(self, *_ignored) -> None:
        self.darkChanged.emit()

    def _set_status(self, message: str) -> None:
        self._status = message
        self.statusChanged.emit()

    def _set_busy(self, value: bool) -> None:
        self._busy = value
        self.busyChanged.emit()

    def _reload_roots(self) -> None:
        self._roots = [
            {"path": root.path, "content": root.include_content,
             "current": self._store.root_is_current(root),
             "exclusions": self._store.exclusions(root.path)}
            for root in self._store.roots()
        ]
        self.rootsChanged.emit()

    def _current_index_snapshot(self) -> tuple[object, ...]:
        """Small bounded consent/metadata fingerprint; never read source text.

        Root identity and excluded directories are included because consent
        may be changed from the CLI or another Index process while the Qt
        window is open. Indexed-item count also catches external clear.
        """
        roots = self._store.roots()
        # On one persistent connection, SQLite's read-only data_version
        # changes after ANY OTHER connection commits to this database,
        # including a same-count item replacement with unchanged generation.
        # This is O(1), unlike COUNT(*) + MAX(generation) over every item.
        # roots() above also validates database path/inode on every poll;
        # this monitor is not permission authority and keeps no transaction.
        version = self._change_connection.execute("PRAGMA data_version").fetchone()
        if version is None:
            raise sqlite3.DatabaseError("Could not read local index revision")
        return (
            tuple((root.path, root.include_content, root.device, root.inode,
                   self._store.root_is_current(root),
                   tuple(self._store.exclusions(root.path))) for root in roots),
            int(version[0]),
        )

    @Slot()
    def reconcileExternalChanges(self) -> None:
        """Best-effort GUI cache refresh after external consent/index changes.

        Activated files remain independently checked via an inode-pinned FD.
        This polling pass hides stale visible path metadata within the UI
        cadence; it does not claim instantaneous cross-process invalidation.
        """
        try:
            snapshot = self._current_index_snapshot()
            if snapshot == self._index_snapshot:
                return
            self._index_snapshot = snapshot
            self._reload_roots()
            self.refresh(self._query, self._mode)
            self._set_status("Local index permissions or entries changed externally")
        except (OSError, ValueError, RuntimeError, sqlite3.Error):
            # A broken/locked DB cannot justify retaining cached private
            # local paths/snippets in the visible QML results model.
            previous = len(self._results)
            self._results = [hit for hit in self._results if hit["kind"] != "file"]
            if len(self._results) != previous:
                self.resultsChanged.emit()
            self._set_status("Index permissions unavailable; cached file hits hidden")

    def _app_icon(self, app_id: str) -> str:
        """Resolve only registered theme names to bounded in-memory PNGs.

        No desktop-entry paths, arbitrary image URLs, disk cache, or file
        preview. When named metadata is absent, try only the exact registered
        desktop-ID stem. Native Qt theme loading handles local theme assets.
        """
        if app_id not in self._icon_names:
            return ""
        names = self._icon_names[app_id]
        # Some desktop entries use file-backed artwork. Never open that path;
        # a separately registered theme icon with the exact desktop ID is a
        # safe conventional alternative. No fuzzy names or generic glyphs.
        if names is None and valid_app_id(app_id):
            stem = app_id.removesuffix(".desktop")
            if valid_icon_name(stem):
                names = (stem,)
        if (not isinstance(names, tuple) or not 0 < len(names) <= MAX_ICON_NAMES
                or not all(valid_icon_name(name) for name in names)):
            return ""
        key = (QIcon.themeName(), QIcon.fallbackThemeName(), names)
        if key in self._icon_cache:
            self._icon_cache.move_to_end(key)
            return self._icon_cache[key]
        value = ""
        for name in names:
            if not QIcon.hasThemeIcon(name):
                continue
            pixmap = QIcon.fromTheme(name).pixmap(48, 48)
            if pixmap.isNull() or pixmap.width() > 96 or pixmap.height() > 96:
                continue
            buffer = QBuffer()
            if buffer.open(QIODevice.OpenModeFlag.WriteOnly) and pixmap.save(buffer, "PNG"):
                data = bytes(buffer.data())
                if 0 < len(data) <= 65536:
                    value = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
                    break
        self._icon_cache[key] = value
        if len(self._icon_cache) > 128:
            self._icon_cache.popitem(last=False)
        return value

    @Slot(str, str)
    def refresh(self, query: str, mode: str) -> None:
        self._query, self._mode = query, mode
        try:
            recent = tuple(self._recent_ids) if self._recent_enabled and not query.strip() else ()
            if self._frequent_enabled:
                # Python's stable sort keeps most recent first on equal counts.
                recent = tuple(sorted(recent, key=lambda app_id: -self._launch_counts.get(app_id, 0)))
            self._results = [
                dict(hit.as_dict(), iconData=self._app_icon(hit.value) if hit.kind == "app" else "",
                     recent="yes" if hit.kind == "app" and hit.value in recent else "",
                     frequent="yes" if hit.kind == "app" and hit.value in recent
                     and self._frequent_enabled and self._launch_counts.get(hit.value, 0) >= 2 else "")
                for hit in collect_hits(
                    self._store, query, mode, applications=self._applications, recent_ids=recent
                )
            ]
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
            self._results = []
            self._set_status(f"Search unavailable: {exc}")
        self.resultsChanged.emit()

    @Slot(int)
    def activate(self, index: int) -> None:
        if not 0 <= index < len(self._results) or self._busy:
            return
        hit = self._results[index]
        try:
            if hit["kind"] == "app":
                launch_qt_application(hit["value"])
                self._remember_launch(hit["value"])
                self._set_status("Requested installed application launch")
            elif hit["kind"] == "file":
                if self._portal_running:
                    self._set_status("A file-opening request is already pending")
                    return
                # Check current consent, exclusion and file identity at
                # activation; passing a pathname to the handler is forbidden.
                fd = self._store.open_authorized_result_fd(hit["value"])
                self._portal_running = True
                self._set_status("Waiting for desktop portal response…")
                try:
                    request_open_qt_fd(fd, self._portal_finished)
                except BaseException:
                    self._portal_running = False
                    raise
            elif hit["kind"] == "copy":
                app = QGuiApplication.instance()
                if app is None:
                    raise RuntimeError("Clipboard unavailable")
                app.clipboard().setText(hit["value"])
                self._set_status("Calculation copied to clipboard")
            elif hit["kind"] == "scan":
                self.rescan()
            elif hit["kind"] == "add":
                self.chooseFolder.emit()
        except (OSError, ValueError, RuntimeError, ImportError, sqlite3.Error) as exc:
            self._set_status(f"Action blocked: {exc}")

    def _portal_finished(self, succeeded: bool, message: str) -> None:
        self._portal_running = False
        # A portal success does not attest that an external app opened content.
        self._set_status(message)

    @Slot(str)
    def addFolder(self, url: str) -> None:
        if self._busy:
            return
        path = QUrl(url)
        if not path.isLocalFile() or path.host() not in ("", "localhost"):
            self._set_status("Only local folders can be indexed")
            return
        try:
            root = self._store.add_root(path.toLocalFile(), include_content=False)
            self._reload_roots()
            self._scan_worker(root)
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
            self._set_status(f"Folder not added: {exc}")

    @Slot(str, bool)
    def setContent(self, path: str, enabled: bool) -> None:
        if self._busy:
            return
        try:
            root = self._store.set_root_content(path, enabled)
            self._reload_roots()
            if enabled:
                self._scan_worker(root)
            else:
                self.refresh(self._query, self._mode)
                self._set_status("Indexed text removed; original files unchanged")
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
            self._set_status(f"Consent update blocked: {exc}")

    @Slot(str, str)
    def excludeFolder(self, root_path: str, folder_url: str) -> None:
        """Exclude only a real local child of an already consented root."""
        if self._busy:
            return
        selected = QUrl(folder_url)
        if not selected.isLocalFile() or selected.host() not in ("", "localhost"):
            self._set_status("Only local subfolders may be excluded")
            return
        try:
            excluded = self._store.add_exclusion(root_path, selected.toLocalFile())
            # add_exclusion purges stale metadata immediately; no rescan.
            self._reload_roots()
            self.refresh(self._query, self._mode)
            self._set_status(f"Excluded {excluded}; original files unchanged")
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
            self._set_status(f"Could not exclude subfolder: {exc}")

    @Slot(str, str)
    def unexcludeFolder(self, root_path: str, folder_path: str) -> None:
        """Lift a specific rule without automatically re-indexing the folder."""
        if self._busy:
            return
        try:
            removed = self._store.remove_exclusion(root_path, folder_path)
            self._reload_roots()
            self.refresh(self._query, self._mode)
            self._set_status(
                "Exclusion removed; refresh manually to index again"
                if removed else "Subfolder was not excluded"
            )
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
            self._set_status(f"Could not remove exclusion: {exc}")

    @Slot(str)
    def removeFolder(self, path: str) -> None:
        if self._busy:
            return
        try:
            self._store.remove_root(path)
            self._reload_roots()
            self.refresh(self._query, self._mode)
            self._set_status("Folder permission removed; original files unchanged")
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
            self._set_status(f"Removal blocked: {exc}")

    @Slot(str)
    def reauthorizeFolder(self, path: str) -> None:
        if self._busy:
            return
        try:
            self._store.reauthorize_root(path)
            self._reload_roots()
            self.refresh(self._query, self._mode)
            self._set_status("Root rebound for metadata only; rescan to refresh")
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
            self._set_status(f"Reauthorization blocked: {exc}")

    @Slot()
    def rescan(self) -> None:
        if self._busy:
            return
        self._scan_worker(None)

    def _scan_worker(self, root) -> None:
        if self._scan_cancel.is_set():
            return
        self._set_busy(True)
        self._set_status("Indexing selected local folders…")

        def run() -> None:
            try:
                reports = ([scan_root(self._store, root,
                                      cancel=self._scan_cancel.is_set)]
                           if root is not None else
                           scan_all(self._store, cancel=self._scan_cancel.is_set))
                incomplete = any(r.errors or r.truncated for r in reports) or not reports
                total = sum(r.indexed for r in reports)
                result = f"Indexed {total} entries" + (" · incomplete scan" if incomplete else "")
            except ScanCanceled:
                result = "Index scan canceled; no partial results committed"
            except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
                result = f"Scan failed: {exc}"
            self._scanDone.emit(result)
        worker = threading.Thread(target=run, name="gc-index-qt-scan", daemon=True)
        self._scan_thread = worker
        worker.start()

    def stopScans(self, timeout_seconds: float = 5.0) -> bool:
        """Signal shutdown and wait briefly for the rollback checkpoint.

        This is only called after the UI event loop exits. We do not hold a
        Qt GUI lock while scanning, and we do not join on the scan thread.
        """
        self._scan_cancel.set()
        worker = self._scan_thread
        if worker is not None and worker.is_alive():
            if worker is threading.current_thread():
                return False
            worker.join(timeout_seconds)
        return worker is None or not worker.is_alive()

    @Slot(str)
    def _finish_scan(self, message: str) -> None:
        self._set_busy(False)
        try:
            self._reload_roots()
            self.refresh(self._query, self._mode)
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            message += f" · Could not refresh results: {exc}"
        self._set_status(message)

    @Slot(str)
    def setAppearance(self, mode: str) -> None:
        if mode not in {"light", "dark", "auto"}:
            self._set_status("Unknown appearance setting")
            return
        try:
            self._store.set_appearance_mode(mode)
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            self._set_status(f"Could not save appearance: {exc}")
            return
        self._appearance = mode
        self.appearanceChanged.emit()
        self.darkChanged.emit()
        self._set_status("Appearance preference saved locally")

    @Slot()
    def resetAppearance(self) -> None:
        """Match GTK's Reset to Light without altering the desktop theme."""
        try:
            self._store.reset_appearance_mode()
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            self._set_status(f"Could not reset appearance: {exc}")
            return
        self._appearance = "light"
        self.appearanceChanged.emit()
        self.darkChanged.emit()
        self._set_status("Appearance reset to default Light locally")


def _require_approved_qt_runtime() -> None:
    """Reject incompatible Qt *before* constructing a window or reading a store.

    The founder's Linux framework policy pins Qt Quick to Qt 6.12.0. A
    system-installed PySide6 with a mismatched Qt runtime must fail clearly,
    instead of attempting a partial QML import and leaving ambiguous state.
    """
    actual = qVersion()
    if actual != APPROVED_QT_RUNTIME:
        raise RuntimeError(
            "GoreeCloud Index Qt Quick preview requires Qt "
            f"{APPROVED_QT_RUNTIME}; found Qt {actual}. "
            "The existing GTK GUI remains available."
        )


def launch_qtquick(argv: list[str] | None = None) -> int:
    """Opt-in Qt Quick GUI preview; never silently replace the legacy GTK UI."""
    _require_approved_qt_runtime()
    qml = qml_entrypoint()
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("GoreeCloud Index — Qt Quick Preview")
    bridge = IndexBridge()
    engine = QQmlApplicationEngine()
    try:
        engine.rootContext().setContextProperty("indexBackend", bridge)
        engine.load(QUrl.fromLocalFile(str(qml)))
        if not engine.rootObjects():
            raise RuntimeError("Qt Quick UI could not load")
        return app.exec()
    finally:
        # Portal dialogs must not outlive this GUI request. This is a
        # best-effort, nonblocking Request.Close, never a pathname fallback.
        cancel_pending_qt_portals()
        # Stop and join any running scan before losing the Qt bridge. A
        # cancellation checkpoint rolls back the scan's open transaction.
        # A hung filesystem can outlive the bounded wait; do not claim
        # complete shutdown when join timed out.
        if not bridge.stopScans():
            print("Index scan shutdown still pending", file=sys.stderr)
        # QML's context bindings refer to the Python bridge. Tear down the
        # QML engine while the bridge is still alive, on both startup errors
        # and normal quit. Do not rely on Python frame-local cleanup order.
        del engine
