"""Read-only Qt preview preflight, independent of Index data and GUI creation."""
from __future__ import annotations

from importlib import import_module
from importlib.resources import files
from pathlib import Path

APPROVED_QT_RUNTIME = "6.12.0"
QT_MODULES = ("QtCore", "QtGui", "QtQml", "QtQuickControls2", "QtDBus")
QML_FILES = ("Main.qml", "CloudButton.qml")


def qml_entrypoint() -> Path:
    """Reject missing bundled QML before opening an Index store."""
    root = Path(str(files("goreecloud_index").joinpath("qtquick")))
    for name in QML_FILES:
        if not (root / name).is_file():
            raise RuntimeError(f"Installed Qt Quick resource unavailable: {name}")
    return root / "Main.qml"


def inspect_qt_runtime() -> dict[str, object]:
    """Check importability, exact Qt version and packaged QML, not release readiness."""
    issues: list[str] = []
    actual = None
    for name in QT_MODULES:
        try:
            module = import_module(f"PySide6.{name}")
            if name == "QtCore":
                actual = module.qVersion()
        except (ImportError, OSError, RuntimeError, AttributeError):
            issues.append(f"{name}: unavailable")
    if actual is not None and actual != APPROVED_QT_RUNTIME:
        issues.append("Qt runtime version mismatch")
    if actual is None and not issues:
        issues.append("Qt runtime version unavailable")
    try:
        qml_entrypoint()
    except (OSError, RuntimeError):
        issues.append("Packaged QML resources unavailable")
    return {
        "preflight_ok": not issues,
        "required_qt": APPROVED_QT_RUNTIME,
        "detected_qt": actual,
        "issues": issues,
        "scope": "Imports, native Qt version and QML file presence only; not GUI, license or release qualification",
    }
