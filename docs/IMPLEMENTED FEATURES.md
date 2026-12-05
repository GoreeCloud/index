# Implemented features — development source

I maintain this source-side inventory separately from planned functionality. Index v0.1.0 is a Linux development preview; GTK remains the default and Qt Quick 6.12.0 is opt-in.

- Floating keyboard-first search window, All/Apps/Files/Actions, accessible selection and local appearance choices.
- Shared application ranking (exact name, name prefix, word start, name substring, description and legacy boundary match); top 25 selected after ranking; activation still revalidates exact desktop ID via Gio. No learning or fuzzy matches.
- Explicit identity-bound folder consent, metadata-first SQLite FTS5, separately enabled bounded text, exclusions, manual rescans, revocation checks and descriptor-pinned portal activation; no indexed script execution or pathname fallback.
- Offline calculator and unit conversions, result copy, local CLI including doctor/JSON and qt-doctor.
- Qt migration preview with QtDBus, isolated system Gio helper, consent/preferences dialogs, compact geometry, synthetic scaling/accessibility and cancellation tests.
- Unsigned development Debian candidate; isolated lifecycle and CI evidence, not qualified Stable release.

Evidence: [README](../README.md), [migration](LINUX_UI_MIGRATION.md), [security](SECURITY.md), [packaging](LINUX-PACKAGING.md), tests/. Physical desktop, actual portal handlers, Orca, installed primary Qt and legal distribution gates remain open. No Windows implementation, clipboard history, live monitoring, OCR, AI or extensions.

- Conjunctive filename, minimum/maximum indexed byte size, kind, extension and path filters; file-only scope in All mode for recognized restrictions. Size excludes folders, and existing root/exclusion revocation checks remain in effect.

- Strict `modified-from:` (inclusive) and `modified-before:` (exclusive) UTC calendar date filters apply to indexed modification timestamps for files/folders, combine with existing filters, and preserve consent checks. No new schema or dependency.

- Equal-ranked file results have deterministic binary-path tie-breaking before the limit. Disposable metadata-only search/scan benchmark measures full-scan baseline and validates edit, deletion, exclusion and revocation; no live indexing claim.

- Write-efficient manual refresh: fully identical rows remain untouched, FTS updates only on changed/new/deleted rows, and memory-only seen-path reconciliation preserves existing complete/partial/canceled scan semantics. Opted-in content is still read; no background monitor or schema migration.

- Explicit selected-root reconciliation (core `scan_selected` and CLI repeatable `scan --root`): validate the complete batch against existing grants before scanning, maximum 16, preserve request order, recheck consent and identity per root, unchanged JSON/exit contract. No background monitoring.

- Internal bounded dirty-root queue: fixed session scope, duplicate coalescing, quiet/max-delay windows, one in-flight lease, cooldown, overflow recovery hint and explicit scoped retry; synthetic integration reuses existing selected-root scanner. No native event adapter or automatic dispatch yet.

- Internal native Linux inotify root-event adapter: explicit existing grant scope, descriptor-pinned admission, nonblocking bounded reads, root-only hints, overflow and fail-closed watch/identity/consent changes. Immediate children only; no automatic dispatch or recursive coverage.

- Finite explicit foreground watch preview (`watch --root`): native event routing, existing coalescing, initial/periodic full-root reconciliation and strict admitted grant snapshot checked inside each scan transaction. Cooperative deadline/signal cancellation, fail-closed partial/invalidated stop, aggregate-only report; no daemon, recursive watch or autostart.

- Qt palette refinement: signature tagline, unified scope selector, transparent nonselected result rows and semantic type labels; existing selected-state color, keyboard controls and consent paths retained. No claim of full visual/accessibility acceptance.

- Qt native themed application icons: validated Gio.ThemedIcon names, bounded Qt-generated in-memory PNG data, text-only fallback, capped session cache; no arbitrary icon path, remote URL, new dependency or persisted icon data.

- Fixed leading icon lane across all result types; exact desktop-ID theme fallback only when named icon metadata is absent. File-backed icon paths remain excluded; no generic or guessed application glyphs.

- Rounded local appearance, folder permission and confirmation dialogs using existing CloudButton, scrollable content and explicit empty-state guidance. Disable rescan at zero grants; existing explicit consent actions retained.

- Spotlight-inspired Qt search-first palette: enlarged search, quiet inline scopes, continuous result list, low-emphasis footer settings, contextual Enter hint and clear search. Existing permissions, local theme, keyboard navigation and native window remain intact.

- Compact frameless Spotlight-style palette on eligible display/font settings; explicit suggestions, query-driven bounded expansion, compact Escape, close and compositor-native move request. Decorated expanded fallback for small displays and large text; no permission or indexing changes.

- Contextual result sections in the adaptive Qt palette: Calculator, Applications, Files and Actions; preserve original ranked hit order and activation indices, with no synthetic selectable headers or backend changes. Compact and large-text layouts retain per-result kind labels.

- Adaptive palette Settings entry and window-local Ctrl+, menu shortcut, using existing rounded controls and explicit permission/appearance dialogs; small-display/large-text direct-control fallback retained. No grant or preference mutation simply by opening the menu.

- Adaptive results-header scope picker and window-local Ctrl+Shift+F shortcut, preserving existing category modes, query, ranked backend and direct-control fallback. Inert examples document existing file filters; no new parser or permissions.

- Opt-in selection-driven metadata preview in the adaptive Qt palette; existing titles/descriptions/paths and native app icons only, explicit activation separate from selection, no file content or new permission. Constrained-display and large-text fallback.

- Opt-in session-only recent application suggestions: maximum 12 distinct exact desktop IDs from accepted Index launches, empty-query ordering only, clear/disable, default off on restart. No persisted history, timestamps, query/file capture, activity monitoring or network.

- Separately opt-in frequency ordering for session suggestions: count accepted Index app requests only, max 12 retained IDs and 255 per ID, recency tie-break, empty-query-only ranking, clear on mode change/eviction/disable/exit. No persistent activity log or raw count projection.
