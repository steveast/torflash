# Changelog

All notable changes to TorFlash are documented here.

## [1.11.1] — 2026-12-23
Bugfix: the Linux release binaries could not start.
- The Linux binaries published for v1.8.0–v1.11.0 — the bare `TorFlash`, the
  AppImage, and the AUR `torflash-bin` package built from it — were assembled
  without PyQt5 and libtorrent and exited silently on launch. CI installed both
  from apt for the system Python while building with a different interpreter,
  and PyInstaller only warns about a missing module. The Linux build now uses
  the same pinned pip wheels as Windows and macOS (PyQt5 5.15.11, libtorrent
  2.0.13), so the binary is self-contained again (about 75 MB instead of 28 MB).
  **If you have one of the affected builds, download this release by hand** — a
  binary that cannot start cannot update itself.
- New `--selftest` flag: imports PyQt5, libtorrent and the application modules,
  creates a `QApplication` and a libtorrent session, checks the bundled icons
  and exits non-zero if anything is missing, without touching user data or the
  network. CI now runs it on every built artifact (Linux binary and AppImage,
  Windows `.exe`, macOS `.app`) before the release is published.
- Running from source: icons are found again (`ASSETS_DIR` pointed at a
  non-existent `src/assets`).

## [1.11.0] — 2026-06-29
Save the .torrent file to disk from the detail page.
- The detail panel gained a **Save .torrent** button alongside Magnet /
  KTorrent / Page / Download. It fetches the `.torrent` from the source's
  `torrent_url` — through the configured proxy, and with session cookies for
  authorized trackers (RuTracker) — on a background thread and writes it to a
  location you choose. The last-used directory is remembered, and a sanity
  check rejects HTML login pages returned in place of a real bencoded torrent.

## [1.10.1] — 2026-06-24
Bugfix: detail-page images for forum trackers.
- NoNaMe-Club / RuTracker detail pages were parsed with the rutor-specific
  scraper, which scooped up forum chrome — the RSS button as the "poster", the
  seasonal "1 апреля" banner and smilies as "screenshots" — and the post
  author column ("Стаж …") into the description. These phpBB forums lazy-load
  the real poster and screenshots via `<var class="postImg">` tags, so meta
  fetching now dispatches to a dedicated phpBB parser (`torflash.meta_phpbb`)
  per provider; the rutor path is unchanged. The full-size screenshot view also
  resolves imageban thumbnails to their originals.

## [1.10.0] — 2026-06-18
Cross-platform support — Windows and macOS.
- New OS abstraction layer (`torflash/platform/`): flash-drive detection,
  FAT32 format, safe eject, "open in file manager", autostart and self-update
  install are now routed through a `PlatformBackend` with `linux`/`windows`/
  `macos` implementations. Linux behaviour is unchanged (still udisks2/udisksctl
  + XDG autostart).
- Windows backend: removable-drive enumeration and eject via Win32 (`ctypes`,
  no extra deps), FAT32 format via PowerShell `Format-Volume`, autostart via the
  `HKCU\…\Run` registry key, and a deferred `.bat` helper for self-update
  (a running `.exe` can't replace itself in place).
- macOS backend (experimental): `diskutil` for detection/format/eject, a
  LaunchAgent for autostart. Unsigned builds are blocked by Gatekeeper — see
  `docs/cross-platform.md` for signing/notarization.
- Per-OS data dir: `%LOCALAPPDATA%\TorFlash` (Windows),
  `~/Library/Application Support/TorFlash` (macOS), `$XDG_DATA_HOME` (Linux).
- Auto-updater selects the right release asset per platform; notifications fall
  back to the system tray where `notify-send` is absent.
- CI builds Windows (`.exe`) and macOS (`.app.zip`) alongside Linux; PyInstaller
  spec gained per-OS icon and a macOS `.app` bundle.
- Windows run-from-source/build fixes: import `libtorrent` before PyQt5 to avoid
  an OpenSSL DLL clash (`0xC0000005`), strip the bundled MSVC runtime from the
  PyInstaller build so it uses the system one, read HTML test fixtures as UTF-8,
  and a `run.ps1` launcher.
- Listen-port fallback: if 6881 is taken (e.g. another torrent client), bind the
  first free port in 6881–6900, else let the OS pick an ephemeral one, with a
  status-bar warning instead of a silent "listening on 0". Noisy
  `udp_error_alert` log spam from NATed uTP peers is suppressed.

## [1.9.2] — 2026-06-14
Security: signed releases.
- Releases are now signed with minisign (Ed25519). The auto-updater verifies
  the `.minisig` signature against the public key embedded in the app before
  installing — a tampered or forged release (even one replacing the binary and
  its SHA-256) is rejected. SHA-256 remains as the first check.
- AUR PKGBUILD: pinned `sha256sums` (no more `SKIP`).

## [1.9.1] — 2026-06-14
Bugfix release.
- Fix crash when clicking through search results on a slow network — a
  background poster/metadata thread could be garbage-collected while still
  running ("QThread: Destroyed while thread is still running" → abort). All
  background fetchers are now held until they finish.
- Fix "magnet sometimes doesn't copy": NNM/RuTracker listings carry no magnet
  (it lives on the detail page) — copy now fetches it on demand and reports
  honestly when unavailable, and writes both the clipboard and the X11 PRIMARY
  selection.
- Internal: source reorganized into a proper `torflash/` package (one class
  per file); no behaviour change.

## [1.9.0] — 2026-06-14
Security and stability release (post-review hardening).
- Verified auto-update: the downloaded binary is now checked against the
  release SHA-256 before install; mismatch or missing checksum aborts the
  update (CI publishes `.sha256` for the binary and AppImage)
- Path-traversal protection: malicious torrent file names can no longer write
  or delete outside the target folder (copy-to-flash, library remove, CLI)
- Thread-safe seeding session — shared library/handles/stats guarded by a lock
- Atomic `library.json` / `stats.json` writes (temp file + rename) — no more
  corrupted state on crash or full disk
- Clean shutdown waits for in-flight downloads/copies; quitting mid-download no
  longer leaves half-written files or deletes partial downloads
- Safe eject hardening: subprocess timeouts (no UI hang), correct parent-device
  resolution for NVMe/eMMC, re-entrancy guard
- RuTracker credentials file restricted to 0600
- Fixed the headless CLI (`torflash_cli.py`), broken by the multi-provider refactor
- Expanded test suite (28 → 51 tests)

## [1.8.0] — 2026-05-26
- Single-instance guard — prevents launching multiple copies
- KDE Plasma 6 font fix — explicit Noto Sans to avoid Qt5/Qt6 format mismatch
- Issue templates, GitHub Pages landing page
- CI: tests in GitHub Actions, PyQt5 mocking for headless environments
- AUR package, AppImage build, .desktop file, contributing guide

## [1.7.0] — 2026-05-25
- Global proxy support for all providers
- Eject status feedback (shows which process holds the device)
- i18n — Russian/English with language switcher in settings

## [1.6.0] — 2026-05-25
- RuTracker provider (login + proxy support)
- Poster screenshots gallery (click to enlarge)
- Live download/upload speed graph
- Daily stats — today's and all-time totals (90-day retention)
- Expanded test suite

## [1.5.0] — 2026-05-24
- Parallel downloads
- File selection within torrents
- Incremental copy (resume interrupted transfers)
- Download/upload statistics
- Keyboard shortcuts
- Desktop notifications on completion

## [1.4.0] — 2026-05-24
- Flash drive management tab (contents, per-file delete, open in FM)
- NoNaMe-Club search provider
- Download queue fixes

## [1.3.0] — 2026-05-24
- Posters and descriptions in detail panel
- Category filter (movies, series, games, music, etc.)
- Search history with autocomplete
- Download queue
- Mediainfo in detail panel (codec, resolution, audio)
- Light / Dark / Auto themes
- CLI mode (`torflash_cli.py`)

## [1.2.0] — 2026-05-23
- Library detail view
- MKV-aware splitting via `mkvmerge`
- Themed icons
- Logging to `~/.local/share/TorFlash/torflash.log`

## [1.1.0] — 2026-05-23
- Persistent seeding — library stays and seeds while app is open
- Library tab
- Settings tab (autostart, rate limits)
- Autostart at login

## [1.0.0] — 2026-05-23
- Initial release
- Search torrents on rutor.info (mirror fallback)
- Download via libtorrent
- Auto-detect USB flash drive
- Smart splitting for FAT32 (MKV via mkvmerge, byte-split fallback)
- Safe eject (udisksctl)
