"""System-Gio application registry helper for the opt-in Qt desktop shell.

Runs only in the trusted distro Python interpreter (which owns PyGObject);
the Qt venv never imports or bundles gi. No shell commands, parsing of Exec
fields, new permissions, file opening, or enumeration outside Gio AppInfo.
"""
from __future__ import annotations

import json
import re
import sys

from .apps import _gio, launch_application, list_applications

MAX_APPS = 1024
MAX_ICON_NAMES = 4
_ICON_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}", re.ASCII)


def valid_icon_name(value: object) -> bool:
    """Only opaque theme identifiers; never file paths, URIs or traversal."""
    return isinstance(value, str) and _ICON_NAME.fullmatch(value) is not None


def themed_icon_names(icon: object) -> list[str]:
    Gio = _gio()
    if not isinstance(icon, Gio.ThemedIcon):
        return []
    return [name for name in icon.get_names() if valid_icon_name(name)][:MAX_ICON_NAMES]


def valid_app_id(app_id: object) -> bool:
    return (
        type(app_id) is str
        and 1 <= len(app_id) <= 512
        and app_id.endswith(".desktop")
        and not any(ord(char) < 32 or char in "/\\"
                    for char in app_id)
    )


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args == ["list"]:
        try:
            _gio()  # Missing system python3-gi must not masquerade as no apps.
            entries = []
            for app in list_applications():
                if not valid_app_id(app.app_id):
                    continue
                entries.append({
                    "app_id": app.app_id,
                    "name": app.name[:256],
                    "description": app.description[:512],
                    "icon_names": themed_icon_names(app.icon),
                })
                if len(entries) >= MAX_APPS:
                    break
            print(json.dumps({"apps": entries}, ensure_ascii=True))
            return 0
        except Exception:
            # Never print desktop Exec strings, user paths or private details.
            print("System desktop application registry unavailable", file=sys.stderr)
            return 1
    if len(args) == 2 and args[0] == "launch" and valid_app_id(args[1]):
        try:
            # This performs a fresh exact-ID, should_show Gio registry lookup.
            # It never interpolates .desktop Exec or invokes a shell.
            launch_application(args[1])
            print('{"ok":true}')
            return 0
        except Exception:
            print("System desktop application launch rejected", file=sys.stderr)
            return 1
    print("Unsupported desktop registry operation", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
