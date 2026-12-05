# GoreeCloud Index

**Find what's yours. Keep it local.**

**Linux UI framework compliance: migration required.** This functional GTK4/libadwaita preview does **not** yet satisfy the founder's mandatory [Qt Quick 6.12.0 / Flutter Linux Desktop / Slint-only standard](https://drive.google.com/file/d/1L-93POcFZE12F-vYxbSc9XquQ-KWOa6f/view), applicable to all existing apps without grandfathering. [Migration plan](docs/LINUX_UI_MIGRATION.md) · [machine-readable status](docs/linux-ui-framework-status.json). Existing privacy, search and windowing tests remain regression baselines, not proof of framework compliance.

**Linux-first, local-first desktop search and action palette.**
**Status: v0.1.0 development preview — not Stable, not a published installer.**

GoreeCloud Index is a first-party native GTK4/libadwaita desktop application for
discovering installed applications, searching explicitly selected folders, opening
results, performing safe calculations, and refreshing a private local search index.
No GoreeCloud account, telemetry, server, or external search provider is required.

## Opt-in Qt Quick 6.12.0 migration preview

Before starting the preview, run `goreecloud-index qt-doctor --json` in the
intended Python environment. It checks importable Qt bindings, exact native
Qt 6.12.0 and both bundled QML files without constructing a GUI, opening the
Index database, enumerating apps, or accessing the desktop portal. Exit 0
means only that this narrow preflight passed; exit 1 means a missing or
incompatible prerequisite. It is not a display, package, security, license
or release acceptance test. Missing QML also blocks GUI startup before
Index data initialization. The default GTK interface is unchanged.


A **separate, non-default** Qt Quick/QML window now exercises local search,
installed-app discovery/launch, offline calculations, clipboard copying,
metadata-only folder grants, explicit text opt-in/revocation, explicit
subfolder exclusion/reallow controls with manual reindexing, manual rescans,
appearance settings, and the existing inode-pinned portal handoff. Run in a
disposable XDG data environment when evaluating it:

```bash
python3 -m venv --system-site-packages .venv-qt
.venv-qt/bin/pip install -e '.[qtquick]'
XDG_DATA_HOME="$(mktemp -d)" .venv-qt/bin/goreecloud-index gui-qt
```

The `gui-qt` entry point rejects any Qt runtime other than **6.12.0**
before creating the QML window or opening the local Index store. A mismatched
Qt version receives an explicit error while the legacy GTK entry point remains
available. This startup version guard is not a Qt dependency installation,
redistribution or Stable release qualification.

The Qt window starts normally (not maximized) and uses the same conservative
logical-monitor sizing contract as GTK: a preferred 660×488 footprint, a
390×300 minimum, and approximately 10% margins when small/mixed monitors
require it. [Synthetic 640×360 monitor geometry test](docs/screenshots/linux-qtquick-compact-synthetic.png)
shows a 576×324 Qt window, not physical small-display hardware acceptance.
Hosted CI also runs the actual Qt 6.12.0 QML window against a **private
Weston headless Wayland compositor** configured as a 640×360 logical display.
The unprivileged Ubuntu 24.04-only test checks normal 576×324 startup,
QAccessible search naming, synthetic calculator search and 390×300 layout
containment. Its shell refuses non-hosted environments, isolates XDG
HOME/data/config/runtime, and never connects to the founder's display,
personal Index, real portal, or installed apps. Its D-Bus config contains
**no standard service-activation directories**: an initial main CI run
rendered the Qt window successfully but allowed an xdg-document-portal
FUSE mount to appear and failed during temporary directory cleanup. The
repair checks the bus's activatable names, prohibits portal autoactivation,
and refuses to traverse unexpected mount paths at cleanup. This qualifies
compositor startup in CI. A second **hosted-only** case exercises an
independent 3840×2160 Weston output with Qt `QT_SCALE_FACTOR=4` (400%
display scale, **960×540 logical resolution**), checks the expected
660×486 normal QML window, Qt screen device-pixel ratio, accessible search,
safe synthetic calculation and declared minimum-window controls.
This is simulated compositor **display scaling**, **not** 400% enlarged
text/fonts, real GNOME/KDE, Orca, physical mixed-DPI hardware or a signed
Stable release.

The Qt preview now responds to the Qt application's accessible font point
size rather than ignoring a 400% text preference via hard-coded pixel text.
The measured Qt 9pt → 36pt font change increases the search field from
17px to 68px and makes compact 390×300 content vertically scrollable
without hiding the search, results, status or appearance controls.
The local appearance dialog itself also has a bounded, scrollable
content region at 400% text so Reset to Light remains reachable.
This preserves native result and keyboard semantics at normal text size.
It is **automated text-enlargement evidence only**: actual GNOME/KDE
accessibility preference propagation, 400% screen-reader interaction,
Orca/AT-SPI and real-device acceptance remain release blockers.

The Qt preview also now reflows its header and four search modes at the
**390×300 minimum**: the folders and appearance controls, local search,
mode buttons and results stay inside the window. [Synthetic minimum-viewport
capture](docs/screenshots/linux-qtquick-minimum-390x300.png) shows the
actual offscreen QML renderer, not physical-device or 400%-font acceptance.

An independent, required **Qt package-lifecycle CI job** now installs, upgrades,
downgrades, removes, reinstalls, and purges the unsigned Debian development
candidate on a disposable hosted Ubuntu 24.04 runner. At each installed phase
it verifies the **actual installed Qt QML source** with a separately provisioned,
hash-pinned Qt 6.12.0 interpreter, while checking that a synthetic private
XDG data marker and permissions remain intact through all package operations.
This is package-lifecycle evidence, **not** a Qt-dependent default UI,
full Qt runtime distribution/rollback, a signed release, or legal clearance.

Hosted CI now also **installs the real unsigned Debian development candidate on a disposable Ubuntu 24.04 runner**, verifies Debian's installed package status, and launches the opt-in Qt 6.12.0 GUI through the **actual installed Python module** with a separately hash-pinned Qt interpreter, disposable SQLite fixture, offscreen renderer and auto-quit. This is stronger evidence than extracting a .deb, but still does not make the installed `/usr/bin/goreecloud-index` (system Python) automatically resolve Qt 6.12.0 or change the GTK desktop default. Actual Qt distribution dependencies, license obligations, release signing, installed Qt launcher convenience and rollback remain separate release gates.

The rootless development Debian package now includes the exact first-party
`qtquick_app.py`, palette service and QML source assets as an **opt-in**
interface. It continues to launch GTK by default, and **does not install,
bundle or declare a version-qualified Qt Quick runtime**. To evaluate Qt from
that package, the tester must separately provision a licensed and compatible
Qt 6.12.0/PySide6 Essentials environment. Native QtDBus handles the file portal. The Qt application registry uses a first-party **isolated system-Python Gio helper** so Qt's virtualenv does not need to import `gi`; this still requires the distro's existing `python3-gi` package and does not install Qt runtimes.
CI verifies the extracted package Qt view using a synthetic offscreen fixture.
The extracted Qt test now explicitly destroys its QML engine before the
Python bridge, and a subprocess regression **rejects QML null-context
TypeErrors on shutdown**. This closes a reproduced false-green smoke that
previously printed 16 QML errors after reporting success. It remains only
package-payload and source parity, not production Qt dependency resolution,
a signed release, installed desktop launcher migration or Stable.

The temporary data directory above is deliberately user-managed; remove it
only when certain it contains no information to retain. The `gui` entry point
continues to use legacy GTK until the Qt replacement passes feature parity,
file-portal backend, real desktop, packaging and rollback checks. The QML
preview is **not the default primary Linux GUI and not framework compliant
as a released application**. Qt Python Essentials and shiboken6 have separate
LGPL/GPL/commercial obligations; no Qt binaries are bundled in this repo.
The exact 6.12.0 wheel metadata now has a read-only CI drift gate; see
[Qt runtime and licensing release blockers](docs/QT_RUNTIME_RELEASE_LICENSE_GATE.md).
Passing this metadata check **does not** constitute license compliance or
approval to distribute a Qt-dependent primary Linux package.
[Current migration gates](docs/LINUX_UI_MIGRATION.md). Synthetic [100% Wayland](docs/screenshots/linux-qtquick-wayland-100.png) and [200% Wayland](docs/screenshots/linux-qtquick-wayland-200.png) captures are preliminary native-runtime visual evidence, not real user data or Stable/design acceptance.

An isolated offscreen QML keyboard regression checks native Up/Down navigation,
Ctrl+4 mode switching, Enter activation of a **synthetic calculator-copy**
result, and Escape clear/close behavior while preserving search focus.
It never sends global shortcuts, starts applications or opens real files.
The opt-in launcher now explicitly tears down its QML engine **before** the
Python Index bridge is released on application exit, avoiding null-context
binding errors. An isolated child-process regression covers normal startup
and quit with only a disposable database; a native Zorin/GNOME Wayland
start/quit smoke also passed. This is lifecycle reliability evidence, not
real portal-handler, Orca, Qt package or Stable acceptance.
Physical keyboard, focus behavior under actual GNOME/KDE compositors and
Orca remain separate acceptance items.

The opt-in Qt Quick **folder permission confirmation** is now designed
to remain inside a 390×300 window even for unusually long local paths:
the explanation scrolls while OK/Cancel stay accessible. This is source
and isolated Qt offscreen evidence only; physical GNOME/KDE/Orca
acceptance and the default GTK migration remain pending.

The Qt appearance preferences now include the same **Reset to Light** behavior
as the GTK interface. Reset deletes the stored preference, restores the
first-run Light default and leaves GNOME/system appearance unchanged; failed
SQLite writes retain the previous visual choice. A real QAccessible Press
regression confirms this from the 390×300 QML appearance dialog on an isolated
SQLite fixture. This is parity for a single preference, not complete UI migration.

The Qt QML result list now exposes actual accessible List/ListItem roles,
selected-state changes and a Press action through Qt's accessibility API.
An isolated QAccessible test uses only a disposable calculator-copy fixture;
no app launches or file opens are performed by the test. Real Orca/AT-SPI
and interaction acceptance remain pending.

The opt-in Qt UI detects database changes through SQLite's
`PRAGMA data_version` on a single persistent, transaction-free GUI-thread
connection. Committed external writes—including a same-count reindex **or
an edit preserving the original scan generation**—invalidate cached search
results. This replaces a full-index COUNT/MAX aggregate on each timer tick
with a cheap revision check. It neither migrates the schema nor reads
source-file contents. Root/exclusion checks remain independently verified;
large-index responsiveness still needs physical-device benchmarking.

The opt-in Qt UI also periodically rechecks selected-root identity, content
consent, subfolder exclusions and local SQLite changes while its window is
visible. If another Index CLI/process revokes or downgrades access, deletes
index entries, or changes exclusions, cached file-result metadata is reloaded
without waiting for a new keystroke. An unavailable local permission check
fails closed and hides cached file hits. This is a **best-effort, 1.2-second
poll**, not instantaneous cross-process notification or proof that already
opened third-party file descriptors can be revoked; file activation retains
its independent inode-pinned authorization check.

The opt-in Qt rescan worker now cooperatively checks for app shutdown between
bounded directory/file entries and before final index reconciliation. A
cancel-request raises a dedicated scan exception inside the SQLite write
transaction so all partial indexed changes roll back; original files remain
untouched. During normal GUI quit, the bridge signals cancellation and waits
up to five seconds before its QML engine is destroyed. A filesystem stall may
outlive that bounded wait, so cancellation is **best effort**, not a process
kill guarantee. Existing CLI/GTK scans retain their previous behavior.

The opt-in **Qt Quick** file-open handoff now uses **Qt 6.12 QtDBus**, not
PyGObject/GLib. It passes an already-authorized inode-pinned FD via
`QDBusUnixFileDescriptor`, consumes the source FD on all paths and tracks
asynchronous `OpenFile`/portal response with finite timeout and best-effort
Request.Close. This removes a real failure mode for isolated hash-pinned Qt
virtual environments that have no `gi` module. Existing legacy GTK portal
support still uses the system Gio bindings. Six private-bus fake portal
scenarios verify accepted, canceled, rejected, error, invalid-handle and
alternate-handle outcomes. No real external handler or OS portal was invoked.

The portal tests operate only on a private fake D-Bus service, not on a real
GNOME/KDE portal or a third-party handler. There is no pathname fallback.
Qt's installed-app discovery/launch now crosses a strict **first-party
system-Python Gio helper** boundary. The Qt 6.12 virtualenv does not import
`gi` or execute desktop `Exec` strings. It invokes `/usr/bin/python3 -I`
with a reviewed module root, a fixed argv-only operation and bounded JSON,
revalidates the desktop ID through native Gio at activation, and never
invokes a shell. Tests use a private synthetic XDG application registry:
one test actually launches **only the trusted /usr/bin/touch utility** to
create a disposable marker, removes the temporary desktop entry, and
verifies that its stale ID cannot launch again. It runs under a D-Bus
session with **no host portal service activation**, never opens a user's
installed app, and performs no network or personal-file access. The Debian
candidate already requires system `python3-gi`, but this does not qualify
Qt distro runtime provisioning, real third-party application launches,
KDE, or Stable release.

## Implemented today

- **Spotlight-inspired floating GTK4/libadwaita search palette:** a compact,
  undecorated rounded panel with a large search field, subtle semantic
  translucency, inline icon filters (All / Apps / Files / Actions), and
  a clean scrollable results list with installed applications' native icons.
  Distinct Preferences and indexed-folder permission controls keep cosmetic
  settings separate from privacy consent; refresh and close remain explicit.
  It does not include Apple assets or a global system shortcut.
  **Normal window by default:** the GTK palette starts as a resizable,
  non-maximized, non-full-screen desktop window, normally 660×448.
  On smaller displays it scales down to 90% of the smallest valid logical
  monitor dimensions across all attached displays, with a tested 390×300
  compact-layout floor. Monitor enumeration order does not decide the size.
  GDK4 monitor geometry is not guaranteed to exclude desktop panels, and
  the compositor retains final placement control. This is not universal
  GNOME/KDE/device acceptance. Native GTK smoke tests check the startup
  policy under isolated Xvfb and hosted private Weston Wayland.
- Up/Down selects results without losing search focus; Enter opens the
  selected result. Result rows and selection/status feedback expose
  accessible names and roles. Clipboard history remains off.
- Native Preferences window with **Light by default** on a first launch,
  explicit saved Dark or Auto/Follow system modes, and Reset to Light. The
  choice is retained only in the existing private Index SQLite database;
  selecting Auto is optional and does not change host-wide desktop settings.
- Application listing and launching through Gio/freedesktop app registry.
- Shared relevance ordering in both GTK and Qt palettes: exact app names, prefixes, word starts, name substrings and then description matches. Rank before the 25-app cap; keep the same substring match set for nonempty queries and exact registry-ID activation. No history, fuzzy matching or new dependencies.
- Identity-bound consent for each authorized root (filesystem device + inode);
  stored search hits are hidden if a root is replaced or unbound.
- Before returning an in-flight file search, Index rechecks the root's
  stored consent and metadata, returned items and folder exclusions. Detected
  mid-query revocation, content downgrade, exclusion or clearing suppresses
  stale results rather than exposing cached filenames or text snippets.
- Explicit reauthorization in GTK or CLI resets the root to metadata-only and
  clears the old index/exclusions, without touching original files.
- Indexed files and folders are pinned to their own device/inode. Regular
  files additionally record Linux ctime, mtime, and size at scan time. If a
  file is edited or replaced in place, opening it is refused until a manual
  rescan refreshes the approved metadata. These secondary checks mitigate rare
  inode reuse, but do not cryptographically prove filesystem identity. Legacy
  database rows missing ctime stay hidden until rescanned. Source files are
  never changed by Index.
- Selected indexed files are opened through verified Linux `O_PATH`
  descriptors and freedesktop `OpenURI.OpenFile` over the session D-Bus.
  Passing the pinned FD instead of a pathname prevents Index's earlier
  pathname-substitution race. The system portal and its backend are required;
  failures never trigger an insecure pathname-URI fallback. Real portal
  backend and third-party handler FD semantics remain a Stable-release gate.
- File results that are executable, `.desktop` launchers, or common script/
  program formats remain searchable but will **not** launch from Index: use
  the file manager to inspect them intentionally. This prevents automatic
  handoff to a potentially executing file handler, without reading content,
  modifying original files, or disabling normal installed-app launching.
  It is defense in depth, not a guarantee about every custom file handler.
- Consent-based indexing of named local directories with SQLite FTS5.
- Native indexed-folder manager that shows approved roots and their content
  access level, with confirmation before revoking access and deleting index data.
- Per-folder text indexing consent can be enabled or changed back to metadata-only
  in the GTK interface or CLI; a downgrade immediately purges retained text.
- Approved roots can exclude individual subfolders from indexing, managed through
  GTK or CLI. Adding an exclusion immediately deletes matching local index
  results without touching source files; removing it requires a manual rescan.
- New folders added through the GTK picker start **metadata-only**; enabling
  file-content indexing requires a second explicit per-root confirmation in
  Manage indexed folders. Optional text extraction remains bounded to supported
  small UTF-8-ish source and document formats.
- Search terms and conjunctive `kind:`, `ext:`, `path:`, `name:`, `min-size:`, `max-size:`, `modified-from:` and `modified-before:` filters. Filename matching is literal substring (SQLite LIKE ASCII case-insensitive); size bounds are inclusive decimal bytes, exclude directories, and use last indexed metadata rather than live size. Modification dates use strict `YYYY-MM-DD` UTC calendar boundaries against indexed file/folder modification timestamps, not live timestamps: `modified-from:` is inclusive at midnight; `modified-before:` is exclusive at midnight. Example: `modified-from:2024-02-01 modified-before:2024-03-01`. Empty/reversed ranges and dates outside SQLite's signed nanosecond range are rejected. In All mode recognized file filters restrict results to files/folders, not apps or actions. Example: `goreecloud-index search 'name:"Quarterly Report" min-size:1024 max-size:1048576'`. Recognized filters reject blank, overlong, repeated or unsupported values; searches with more than 12 words return an error instead of silently ignoring constraints.
- Sandboxed arithmetic, percentages, temperature and offline unit conversions.
- Submit indexed file/folder descriptors to the user-mediated desktop
  portal, with no local shell or insecure pathname-based fallback.
- Manual rescans with final root-inode verification before stale-entry reconciliation, revocation-aware scan permissions,
  privacy-oriented exclusions, descriptor-anchored Linux file traversal with
  inode checks against mid-scan symlink swaps, owner-only data-directory
  permissions, and a local CLI.
- Core unit tests and Linux CI gates.
- A local CLI `doctor` command checks SQLite quick-check consistency and
  whether selected roots still match their authorized filesystem identities;
  `--json` provides machine-readable health status. The diagnostic is not a
  full FTS, filesystem, security or release-readiness audit, and it neither
  rescans nor expands indexing permissions.
- Reproducible, rootlessly assembled Debian/Ubuntu .deb development package.
- Offline disposable-container dpkg install/upgrade/rollback/purge lifecycle validation
  (dependency checks intentionally bypassed; not distro acceptance).
- GitHub-hosted disposable Ubuntu 24.04 apt acceptance gate for a real
  dependency-checked install, installed GTK smoke, upgrade, downgrade and purge;
  it never installs the package on the owner's laptop.
- Index database symlink and hard-link protections, plus database inode checks on subsequent SQLite connections; these are conservative preflight checks, not a race-free SQLite filesystem sandbox. Overlapping search roots are prohibited.

Not yet implemented: PDF/OCR extraction, file monitoring, content provider
plugins, remote/cloud search, AI, Quick Keys, global hotkeys, clipboard capture
or history, advanced workflows, and Windows application support.

## Keyboard controls and accessibility

Use **↑ / ↓** while typing in the search field to move through matching
results without losing typing focus; the highlighted item scrolls into view
when the list is laid out. Typing updates matches immediately. **Enter** opens the highlighted result;
**Ctrl+1–4** switches search modes; **Escape** clears the query, or closes
the window when the search is empty. GTK SearchEntry's native `stop-search`
signal is handled explicitly, so Escape works even when the search field
consumes the key event before the window controller.

The floating palette has compact icon-only mode buttons with accessible
names and tooltips. Use Preferences to change the local appearance and
Manage indexed folders to edit explicit filesystem consent; refresh and close
buttons remain keyboard accessible. The window is draggable through its native
GTK handle. The first-launch **Light** scheme overrides the OS preference;
user-saved Dark stays dark, while **Auto** follows the desktop preference. True compositor background blur, global Spotlight-style invocation,
window placement across Wayland compositors and Apple feature parity are **not**
claimed.

Native GTK CI checks now cover real isolated X11 key delivery, keyboard
selection, accessible result roles and dynamic **100% / 200% / 400% GTK system
text scaling** at compact 390/440 px widths. Native font-relative typography
and a reflowing filter strip keep the floating palette from expanding
horizontally. At large text sizes, nonessential captions and repeated result
details collapse while the full accessible result description remains.
The palette tracks libadwaita's high-contrast preference to replace
translucency with a solid semantic surface and stronger selected-state contrast.

These automated checks do **not** establish real Orca screen-reader, Wayland,
KDE, system high-contrast, WCAG, or founder visual/GC UI acceptance.
See [Linux accessibility acceptance](docs/ACCESSIBILITY-ACCEPTANCE.md).

## Native appearance preferences and GC UI adoption

Index starts in **Light** when there is no saved appearance choice, even if
Linux is currently using dark colors. The **Preferences** button offers Light,
Dark and optional **Auto · Follow system** modes, switching immediately and
storing the explicit choice locally in the owner-only SQLite index. **Reset to
Light** removes the saved mode. No operating-system, account, cloud, tracking,
clipboard or other application's settings are changed. This is a per-device
preference; its database persists across normal package upgrades and purges.

The floating panel, search results and compact controls now use the verified
large/small/extra-small **GC UI v1 reference radii** (26/12/6 px) from
[GoreeCloud UI token contract](https://github.com/GoreeCloud/gc-ui/blob/7f33289f52ef1aea82e1372df7e81d7b9d08789c/tokens/gc.v1.tokens.json).
These are first-party numerical geometry alignments. GTK/libadwaita still
supplies semantic platform colors and high-contrast behavior, avoiding a
fabricated compulsory brand hue. This is **not complete GC UI component or
Foundations package adoption**, or independent full visual/contrast approval.

## Spotlight-inspired Linux desktop previews

These first-party X11/Xvfb screenshots use **only synthetic application data**
and show the compact floating search palette in platform-semantic light/dark
themes (both now available from Preferences). The result is visually inspired by macOS Spotlight, while remaining
an original Linux GTK interface without Apple's artwork or proprietary code.
The images are **not** proof of real-desktop, Orca, Wayland, or Stable acceptance.

| Light appearance | Dark appearance |
| --- | --- |
| ![GoreeCloud Index compact light screenshot](docs/screenshots/linux-compact-light.png) | ![GoreeCloud Index compact dark screenshot](docs/screenshots/linux-compact-dark.png) |

The checked-in 660×448 screenshots are generated from actual private-Xvfb
GTK windows, never Apple artwork or a user's app/file list. Recreate them
only on a disposable Xvfb display, with `xwd` and `ffmpeg` already installed:

```bash
for appearance in light dark; do
  GOREECLOUD_INDEX_SYNTHETIC_CAPTURE=1 GDK_BACKEND=x11 PYTHONPATH=src \
    xvfb-run -a -s '-screen 0 960x740x24' /usr/bin/python3 \
      tools/render_screenshots_gtk.py --appearance "$appearance"
done
```

The search panel reflows at compact widths and uses vertically scrollable
results when larger fonts or short displays require additional room. The
automated GTK CI checks include 390/440 px width, 100%/200%/400% text,
semantic high-contrast class behavior, and isolated real X11 keyboard events.
See [accessibility acceptance](docs/ACCESSIBILITY-ACCEPTANCE.md) for limits.

## Run on Ubuntu / Debian

Required: Python 3.11+, SQLite with FTS5, PyGObject (GTK4) and libadwaita.
On Debian-family distributions, install system dependencies:

```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
```

Run from a checkout without an installer:

```bash
PYTHONPATH=src python3 -m goreecloud_index gui
PYTHONPATH=src python3 -m goreecloud_index add ~/Documents
PYTHONPATH=src python3 -m goreecloud_index search "ext:md meeting"
PYTHONPATH=src python3 -m goreecloud_index calc "12% of 75"
PYTHONPATH=src python3 -m goreecloud_index status
PYTHONPATH=src python3 -m goreecloud_index doctor --json
```

Alternatively, create a virtual environment with access to the system's
PyGObject packages and install the entry point:

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -e .
.venv/bin/goreecloud-index gui
```

## Debian package candidate

Build a local package without installing it:

    python3 tools/build_deb.py --output-dir dist

To create a separate Debian packaging revision of the same source:

    python3 tools/build_deb.py --output-dir dist --revision 2

To generate a bounded unsigned inventory of the allowlisted package files,
permissions, per-file SHA-256 digests and runtime dependencies:

    python3 -m tools.package_manifest dist/goreecloud-index_0.1.0-1_all.deb \
      --compare-payload dist/goreecloud-index_0.1.0-2_all.deb \
      --output dist/goreecloud-index-package-inventory.json

The inventory is **not** a cryptographically signed provenance statement,
formal SBOM or proof of the trustworthiness of dependencies.

To validate package-manager lifecycle inside a disposable rootless, network-disabled
container (only if the pinned Python image is already present in Podman):

    python3 tools/verify_deb_lifecycle.py --engine podman \
      --image docker.io/library/python@sha256:1148dbb014615300fa7e713b2f94f550c0d1c69780c0805f84f093ceee34dd0b

See [Linux packaging and acceptance limitations](docs/LINUX-PACKAGING.md).
The package is not signed or released as Stable, and the build performs no
system-wide installation.

## CLI

```text
goreecloud-index gui             Native desktop interface
goreecloud-index add DIR         Index chosen directory (metadata only)
goreecloud-index add DIR --content  Opt in to bounded text indexing
goreecloud-index list            Show roots and identity verification status
goreecloud-index reauthorize DIR --yes  Rebind a root with metadata-only reset
goreecloud-index consent DIR --content       Opt in to bounded text and rescan
goreecloud-index consent DIR --metadata-only Purge stored text without rescan
goreecloud-index exclude ROOT SUBDIR         Exclude and purge a subfolder
goreecloud-index exclusions ROOT             List excluded subfolders
goreecloud-index unexclude ROOT SUBDIR       Allow again; then rescan
goreecloud-index scan            Manually rescan all chosen roots
goreecloud-index scan --json     Local machine-readable per-root scan results
# Empty root registries return exit status 1 (JSON: {"status": "empty", "roots": []}).
# Partial/truncated scans also return exit status 1.
goreecloud-index search TERMS    Search local files
goreecloud-index search --json TERMS
goreecloud-index calc EXPRESSION Offline calculation / conversion
goreecloud-index remove DIR      Remove root and indexed entries, not files
goreecloud-index clear --yes     Clear indexed entries, not original files
goreecloud-index status          Indexed count, root count, DB location
```

A previously approved top-level directory is bound to its device/inode identity.
On first launch after upgrading older unbound database records, or after a
directory is replaced, it will be shown as **Reauthorization required**.
The old root is not scanned and its cached search entries are hidden. To
resume, explicitly review the folder and use the GTK Reauthorize control or
`goreecloud-index reauthorize DIR --yes`. Reauthorization resets indexing to
**metadata only** and clears the old index and exclusion rules. The original
files are never changed. Restore any desired subfolder exclusions before
enabling content indexing. It does not authorize an unrelated directory
automatically.

Filesystem data is indexed **only after explicit selection**. Hidden files,
credential folders, symlink targets and different filesystem devices are never
traversed by default. Content extraction is separately opt-in, bounded and not
a guarantee of detecting every secret. There is no background monitoring.

## Test

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m compileall -q src
```

## Product ownership and next platforms

GoreeCloud Index owns the Linux local search and desktop command interface.
GoreeCloud Search owns the separate broader web/connected-source service.
GoreeShield governs privacy, Wardveil cybersecurity, GoreeCloud Mesh
integration, and GoreeCloud UI design. Current desktop styling follows user
system appearance and uses semantic GTK/libadwaita presentation without a
hard-coded GoreeCloud color palette.

Windows comes **after** Linux; see [the Windows roadmap](docs/WINDOWS-ROADMAP.md).
See [security and privacy boundaries](docs/SECURITY.md) before enabling content
indexing. Source license: [MIT](LICENSE), selected for this original first-party
application without bundled external source dependencies. GTK/libadwaita remain
separately licensed system dependencies.

### Disposable search baseline benchmark

From the source checkout, run `PYTHONPATH=src python3 -m tools.benchmark_index --files 1000 --runs 15`. Bounds are 100–5000 synthetic files and 5–50 measured calls per query. It creates its own temporary metadata-only root and database, reports full initial/unchanged/one-edit/one-deletion scan timings and warm search median/nearest-rank p95 in milliseconds, verifies stale deletion and in-flight exclusion/root revocation, and removes only its own fixture. No user folders, network, extra dependencies or installation. This is a manual full-scan baseline, not an incremental indexing implementation, cold-cache measurement, UI latency or release acceptance. Equal-ranked file hits use a binary path tie-break before the result limit.

### Write-efficient manual rescans

Manual refresh still walks the approved directory and validates every accepted entry, including bounded re-extraction of opted-in text. The scanner compares all stored metadata, identity and content fields using null-safe equality and only writes inserted/changed rows; unchanged rows retain their existing generation and do not trigger FTS updates. A bounded connection-local memory-only seen-path table tracks traversal independently, so stale rows are removed only after a complete, error-free, identity-verified scan. Truncation and cancellation retain their existing safety semantics. No persistent schema migration, timestamp-only cache, filesystem watcher or new dependency. The existing CLI and scan report remain compatible; `indexed` counts accepted entries, not database writes.

### Selected-root reconciliation

`goreecloud-index scan --root /absolute/approved/root --json` refreshes only the named existing root. Repeat `--root` up to 16 times for an explicit batch, processed in request order. Paths are lexically normalized (not resolved through symlinks); every selector must match a stored grant before any root is scanned. Unknown, empty or duplicate selectors fail with exit 2, without broadening to all roots. A selected revoked, replaced or inaccessible root during execution is a partial scan (exit 1) and other selected roots may proceed. No grant is created, no consent is expanded, and the existing JSON report is unchanged. Omitting `--root` preserves the all-root manual refresh. This is a bounded root-level reconciliation primitive for future event routing, not a filesystem watcher or subtree-only traversal.

### Dirty-root scheduling foundation (internal only)

The in-memory `DirtyRootQueue` accepts exact root identifiers from a future local event adapter, within a fixed explicit session scope of 1–16 roots. It retains no event filenames or payloads. Default quiet period 0.5 s, maximum coalescing delay 2 s (when no active batch/cooldown blocks dispatch), and completion cooldown 1 s. Duplicate notifications coalesce, overflow marks only the session scope dirty, and events during an active lease remain pending. Explicit retries are restricted to that lease. It is single-owner-thread, not a watcher, service or public CLI. A caller must independently revalidate current grants and use the existing scanner; hints never authorize access. No unattended process, database change or additional dependency.

### Native Linux root-event adapter (internal preview)

`RootEventAdapter` uses libc inotify with nonblocking close-on-exec descriptors for 1–16 explicitly selected existing grants. It pins each approved directory using the existing no-follow root opener and `/proc/self/fd`, validates grant and inode identity on admission and before/after each bounded 64 KiB drain, discards event names/cookies, and returns only dirty-root identifiers or an overflow hint. A lost watch, invalid event record, grant change or replaced root closes the session; a caller must explicitly re-establish coverage. Only the root and immediate child events are covered; nested edits, periodic recovery, automatic dispatch and UI/background lifecycle are not implemented. This is not a recursive watcher or immediate revocation notification. A future caller must recheck grants before scanning. No service, dependency, new CLI or permission expansion.

### Explicit foreground watch preview

`goreecloud-index watch --root /absolute/approved/root --seconds 60 --reconcile-seconds 60 --json` runs a finite foreground session over 1–16 exact canonical existing roots (repeat `--root`). No implicit all-root watch or autostart. Initial reconciliation, native direct-child hints, scoped overflow recovery, and periodic full-root scans cover missed/nested events eventually. Duration 2–3600 seconds, periodic interval 15–3600 seconds; 250 ms polling with existing coalescing/cooldown. Strict admitted root/content/identity snapshot checked inside each scanner transaction, current exclusions applied. A changed grant/root or partial scan stops the session. Ctrl+C/SIGTERM requests cooperative cancellation, rolling back the active root, not previously committed roots. Duration is cooperative, not a hard bound on blocking filesystem/SQLite calls. JSON contains aggregate counts only; exit 0 elapsed (not a freshness guarantee), 1 partial/invalidated/deadline-during-scan, 2 invalid configuration/runtime failure, 130/143 signal interruption. No recursive watcher, system service, new dependency or persistent permission change. Run only against intended authorized roots; do not schedule unattended yet.

### Qt palette refinement

The installed Qt preview presents the canonical tagline, a single segmented scope track, and compact flat result rows. Only the current selection is highlighted; other rows remain transparent with subtle separators. Generic pseudo-application icons are removed rather than representing every app with the same inaccurate glyph. Existing keyboard selection, accessible result actions, permissions and Lagoon accent remain unchanged. Actual app-specific themed icons remain a separate integration.

### Native application icons

Qt application results use bounded named Gio theme identifiers, resolved by the native Qt icon theme to small in-memory PNGs. File-backed icons and arbitrary paths/URLs are ignored; missing icons remain text-only. No icon cache is persisted, no remote fetch is performed, and application activation still uses the existing exact desktop ID. The session cache is capped at 128 entries; native theme asset parsing remains part of the local Qt trust boundary.

The result list reserves a fixed leading icon lane even when a themed image is missing or loading. For applications without named icon metadata, Index may resolve a separately installed theme icon whose name exactly equals the validated desktop-ID stem. It never reads the desktop entry's file-backed icon path, guesses an icon from a display name, or fetches a remote asset.

### Refined permission and appearance dialogs

Appearance, folder management and permission confirmation reuse rounded CloudButton controls and existing light/dark semantic roles. Scrollable dialog content accommodates compact work areas and font scaling; explicit close/confirm/cancel actions remain outside scrolling. Folder management explains the zero-grant state and disables rescan when no folder is authorized. No automatic grants, permission semantics or data changes.

### Spotlight-inspired search-first palette

The Qt preview places a large local search field at the top of a single continuous surface, uses a quiet scope strip and flat native-icon results, and moves folder/appearance settings into the footer. The signature tagline remains present. Contextual Enter-key hints reflect the existing selected action; clear search restores focus. Retains native window decorations and existing minimum geometry, keyboard/accessibility and permission semantics. No system-wide hotkey, compositor blur, automatic resizing or file preview is introduced.

### Compact floating palette preview

On displays with at least 520×440 logical startup geometry and text scale at most 150%, Index starts in a rounded frameless compact palette. Typing or explicitly opening suggestions expands it; the empty Enter key reveals suggestions rather than launching an app. Escape or the collapse button returns to the compact state; the close control exits. Drag the search glyph to request a compositor-native window move. Settings dialogs and scans expand to the established work-area height. Constrained displays and larger font preferences retain the decorated expanded layout. No global keyboard hook, forced topmost window, fake compositor blur or new permission. Wayland positioning remains compositor controlled.

### Contextual result groups

On the adaptive palette at 520 logical pixels or wider, contiguous ranked hits share section headings for Calculator, Applications, Files and Actions. These labels are part of the presentation, not selectable results: the original backend order, index, authorization and activation remain unchanged. Repeated kind labels are removed only when contextual grouping is active; compact and large-text layouts retain the existing result labels. No result data is added or persisted.

### Consolidated local settings

The adaptive palette at 520 logical pixels or wider uses one Settings button instead of separate Folders and Appearance controls. Ctrl+, opens a local settings menu even from compact idle. Menu actions lead to the existing permission and appearance dialogs; opening or closing the menu does not grant access, change preferences or alter a query. Small-display and large-text fallback retain the direct controls. No global shortcut or new permission.

### Compact search scope

The adaptive palette replaces the persistent category strip with a single scope selector in the results header. Ctrl+Shift+F opens the local scope dialog even from compact idle. Choose All, Applications, Files or Actions without changing the query; existing Ctrl+1–4 shortcuts remain. The dialog includes inert examples of the existing conjunctive file filters. Constrained layouts retain the direct scope buttons. No new parsing rules, grants or persistence.

### Optional selected-result preview

On eligible adaptive layouts at least 620 logical pixels wide with text scaling up to 125%, Preview (Ctrl+Shift+P) opens a side pane using only existing result metadata and registered application icons. Arrow keys or a single click select; double click, Enter or the pane action explicitly activates. Without the preview, existing single-click activation remains. No file contents, thumbnails, new filesystem access, persistent history or network. Preview clears when no matching result remains and hides on constrained layouts. Opaque surfaces remain until compositor blur support is independently qualified.

### Session-only recent applications

Settings > Session suggestions lets you explicitly enable a memory-only list of up to 12 distinct registered application IDs, newest accepted Index launch request first. Default off on every start; clear or disable immediately discards the list. It changes only empty All/Applications suggestions at the next refresh, never nonempty lexical ranking or current selection at launch time. No timestamps, queries, files, clipboard, external activity monitoring, disk history, network or persistent preference. Fallback layouts retain direct controls and an accessible settings entry. A successful launch request is not proof an app opened or was used.

### Optional frequency ordering

After enabling session recents, separately choose Enable frequency order. Switching ordering modes clears the previous session list; counts are never inferred retrospectively. Frequency mode ranks the same at-most-12 retained IDs by accepted request count (saturating at 255), newest first on ties. Only empty suggestions change; repeated requests are grouped as Frequently requested. Counts are discarded on eviction, clear, disable, mode change or process exit. No persistent preference, raw counts in results, timestamps, file/query logging or external activity monitoring. Requests do not prove actual app usage.
