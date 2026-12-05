"""Freedesktop application discovery via system Gio, without shell execution."""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Iterable
from heapq import nsmallest

from .config import MAX_QUERY_CHARS


@dataclass(frozen=True)
class Application:
    app_id: str
    name: str
    description: str
    icon: object | None = None


def rank_applications(
    applications: Iterable[Application], query: str, limit: int = 25,
    *, recent_ids: tuple[str, ...] = (),
) -> list[Application]:
    """Rank local registry metadata, retaining the existing substring match set.

    Exact names outrank name prefixes, name word starts, name substrings,
    description matches, and legacy matches spanning name and description.
    An explicitly supplied bounded session-only ID list may order empty
    suggestions. Nonempty queries always retain lexical relevance.
    No filesystem reads, shell execution or network access.
    """
    if not 1 <= limit <= 25:
        raise ValueError("Application result limit must be between 1 and 25")
    if len(query) > MAX_QUERY_CHARS:
        return []
    needle = query.strip().casefold()
    if len(recent_ids) > 12:
        raise ValueError("Too many recent application IDs")
    recent_order = {app_id: i for i, app_id in enumerate(recent_ids)} if not needle else {}

    def candidates():
        for app in applications:
            name = app.name.casefold()
            description = app.description.casefold()
            if not needle or name == needle:
                tier = 0
            elif name.startswith(needle):
                tier = 1
            elif needle in name:
                tier = 2 if any(
                    name.startswith(needle, i) and not name[i - 1].isalnum()
                    for i in range(1, len(name))
                ) else 3
            elif needle in description:
                tier = 4
            elif needle in name + " " + description:
                tier = 5
            else:
                continue
            yield (tier, recent_order.get(app.app_id, 12), name, app.app_id), app

    # Bound intermediate ranking storage by the result limit. The registry
    # order is not a relevance signal; a late exact match must still win.
    return [app for _, app in nsmallest(limit, candidates(), key=lambda item: item[0])]


def _gio():
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio
    return Gio


def list_applications() -> list[Application]:
    try:
        Gio = _gio()
    except (ImportError, ValueError):
        return []
    apps: dict[str, Application] = {}
    for app in Gio.AppInfo.get_all():
        if not app.should_show():
            continue
        name = app.get_display_name() or app.get_name()
        app_id = app.get_id()
        if not name or not app_id:
            continue
        apps[app_id] = Application(
            app_id, name, app.get_description() or "", app.get_icon(),
        )
    return sorted(apps.values(), key=lambda a: a.name.casefold())


def launch_application(app_id: str) -> None:
    """Launch only an exact application ID returned by the desktop registry."""
    Gio = _gio()
    app = next((a for a in Gio.AppInfo.get_all()
                if a.get_id() == app_id and a.should_show()), None)
    if app is None:
        raise ValueError("Application unavailable")
    if not app.launch([], None):
        raise RuntimeError("Desktop launcher did not open the application")
