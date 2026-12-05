# Index changelogs

Status: v0.1.0 development preview; no signed Stable installer or release is represented here. Source history remains authoritative in GitHub pull requests and commits.

## 2026-12-05 — development changes
- PR #74, main 68d7eed: read-only Qt runtime preflight and QML presence checks before private backend initialization. All eight post-merge CI checks passed.
- This change: shared application relevance ranking in both palettes, retaining the nonempty substring match set, 25-result cap and exact registry-ID activation. No new dependencies or data schema changes.
- Added the six mandated repository documentation records; OpenCloud remains the planning authority.

## Earlier development evidence
- PR #73: Qt font enlargement and scrollable accessibility controls; synthetic evidence, not physical screen-reader acceptance.
- See [migration history](LINUX_UI_MIGRATION.md) and [README](../README.md) for prior consent, portal, scan, packaging and GUI milestones. No unsupported version or release dates are inferred.

- Added literal filename and inclusive byte-range metadata filters; explicit file filters scope All results, with strict invalid/conflicting input rejection. No schema or dependency changes.

- Added strict UTC modification-date range filters and synthetic boundary, invalid-input, palette scope, stale metadata and revocation tests; no schema/dependency changes.

- Added bounded synthetic full-scan/search benchmark and deterministic file-result tie-breaking; no schema or dependency changes.

- Manual rescans now avoid persistent writes for fully identical rows, retaining existing identity/content checks and stale reconciliation through a bounded memory-only seen-path table.

- Added bounded explicit root-scoped reconciliation with CLI `scan --root` and strict selection validation. Updated search help to include existing UTC date filters.

- Added internal bounded dirty-root scheduling and overflow reconciliation foundation, virtual-clock and consent integration fixtures; established Index signature tagline in README and CLI help.

- Added native Linux root-directory inotify adapter, bounded event decoding and synthetic real-kernel integration fixtures; no unattended monitoring.

- Connected native root events, dirty-root queue and consent-checked scanner into an explicit finite foreground session, with periodic missed-event reconciliation and signal-aware CLI.
