"""Preflight must not create GUI, query user data or silently qualify a release."""
from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from goreecloud_index import qt_runtime
from goreecloud_index.cli import main


class QtPreflightTests(unittest.TestCase):
    def test_success_and_mismatched_runtime(self):
        for version, expected in (("6.12.0", True), ("6.12.1", False)):
            with self.subTest(version=version):
                with patch.object(qt_runtime, "import_module",
                                  return_value=SimpleNamespace(qVersion=lambda: version)):
                    result = qt_runtime.inspect_qt_runtime()
                self.assertEqual(result["preflight_ok"], expected)
                self.assertEqual(result["detected_qt"], version)
                self.assertIn("not GUI", result["scope"])

    def test_missing_import_and_resource_are_reported_without_private_paths(self):
        def load(name):
            if name.endswith("QtDBus"):
                raise ImportError("/private/path")
            return SimpleNamespace(qVersion=lambda: "6.12.0")
        with patch.object(qt_runtime, "import_module", side_effect=load), \
             patch.object(qt_runtime, "qml_entrypoint", side_effect=RuntimeError("/private/path")):
            report = qt_runtime.inspect_qt_runtime()
        self.assertFalse(report["preflight_ok"])
        self.assertEqual(report["issues"], ["QtDBus: unavailable", "Packaged QML resources unavailable"])
        self.assertNotIn("/private/path", json.dumps(report))

    def test_missing_qml_component_fails_before_launch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "qtquick").mkdir()
            (root / "qtquick/Main.qml").touch()
            with patch.object(qt_runtime, "files", return_value=root):
                with self.assertRaisesRegex(RuntimeError, "CloudButton.qml"):
                    qt_runtime.qml_entrypoint()

    def test_cli_never_initializes_store_on_success_or_failure(self):
        for missing in (True, False):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as directory:
                data = Path(directory) / "index-data"
                loader = patch.object(qt_runtime, "import_module",
                                      side_effect=ImportError("missing")) if missing else patch.object(
                                          qt_runtime, "import_module",
                                          return_value=SimpleNamespace(qVersion=lambda: "6.12.0"))
                with patch.dict(os.environ, {"XDG_DATA_HOME": str(data)}), loader, \
                     patch("goreecloud_index.cli.IndexStore") as store, contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(main(["qt-doctor", "--json"]), int(missing))
                    store.assert_not_called()
                self.assertEqual(json.loads(out.getvalue())["preflight_ok"], not missing)
                self.assertFalse(data.exists())
