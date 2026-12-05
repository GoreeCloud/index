# Index development roadmap

I prioritize Linux native daily-use readiness, not feature count. Current phase: development preview, Qt migration required ([#43](https://github.com/GoreeCloud/index/issues/43), [#27](https://github.com/GoreeCloud/index/issues/27)). OpenCloud GoreeCloud/Projects/Index/ROADMAP.md is the canonical strategic plan; Plane INDEX and Vikunja track execution.

1. Native foundation: Qt 6.12.0 parity, diagnostics, real portal, Orca, licensing and installed default rollback. Current GTK fallback remains until qualified replacement.
2. Universal search: app relevance ranking (initial shared ranking implemented); incremental indexing, advanced queries, fuzzy matching, previews, bounded extractors and measured performance.
3. Desktop productivity: global shortcut support, clipboard opt-in and safe desktop actions, platform capability detection.
4. Extensibility: versioned SDK, browser bridge, isolated plugins and approved workflows.
5. Ecosystem: permissioned service and MIPS contracts, source attribution, offline and failure behavior.
6. Intelligence: optional local semantic search, privacy-preserving ranking and explicit action approval.
7. Release: exact-source tests, real desktop/Orca, UI design acceptance, dependency and license review, signed multi-distribution package lifecycle and rollback. Windows later.

No calendar deadline or Stable status is implied. [Migration gates](LINUX_UI_MIGRATION.md), [Qt licensing gate](QT_RUNTIME_RELEASE_LICENSE_GATE.md).

Initial advanced metadata filters (literal filename, inclusive byte ranges and UTC modification dates) implemented. Bounded synthetic full-scan benchmark and deterministic file-result ties establish a repeatable baseline; incremental indexing, fuzzy retrieval and extraction remain open.

Write-efficient manual rescans are the first incremental-write foundation; event-driven incremental traversal, overflow recovery and background scheduling remain open.

Selected-root reconciliation is available as a bounded core/CLI primitive for a future dirty-root scheduler. Event source, coalescing, overflow fallback, background scheduling and true subtree-level incremental traversal remain open.

Internal dirty-root scheduling/coalescing and scoped overflow hints implemented; native event adapter, session authorization lifecycle, actual dispatch, periodic missed-event recovery and battery-aware background operation remain open.

Native nonrecursive root-event adapter is available for explicit caller-owned sessions. Next: lifecycle and permission-aware dispatch, recursive coverage with bounded watch counts, periodic missed-event recovery, and battery-aware background scheduling.

Finite foreground root-watch sessions and periodic reconciliation implemented; recursive watch coverage, hard resource/power qualification, installed GUI/session lifecycle, system service and subtree-only traversal remain open.
