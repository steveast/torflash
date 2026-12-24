# Changelog

All notable changes to TorFlash are documented here.

## [1.11.3] — 2026-12-24
Smaller fixes from the same review as 1.11.2.

Search
- The magnet link found on the page of an NNM-Club or RuTracker torrent is
  remembered: the "Hash" field used to stay empty, "Magnet" re-read the page on
  every press and "Open in KTorrent" started KTorrent with no link at all.
- The poster and screenshots always belong to the selected torrent: images of
  a torrent you had already moved away from could arrive late and replace the
  current ones. Details are loaded after a short pause and cached, so browsing
  the list no longer sends a page request and up to 13 image requests per row.
- Rutor: a `/` in the query (`AC/DC`) no longer cuts it to the last word, and
  dates are shown as `2026-05-16`, so the date column sorts chronologically.
- RuTracker: an expired session is renewed and the search repeated. It used to
  show "Found: 0"; a rejected login is now an error, and a captcha is named.

Library and downloads
- Removing a torrent asks first — the "Remove" and "Remove + files" buttons,
  the context menu and the Delete key all acted at once.
- The "…" button works: the folder chosen with it is where finished downloads
  are copied (it used to change nothing but the text field). It is remembered
  with the torrent, so the copy also happens after a restart; a folder that is
  not there at that moment is waited for, never recreated on the system disk.
  Files are split at 3.9 GiB only if that folder is on FAT32.
- Torrent states (downloading, seeding, …) are translated in the English
  interface.
- A damaged resume file no longer loses the torrent: it is restored from the
  saved `.torrent`, then from the magnet link. Resume files are written
  atomically.
- Quitting does not wait five seconds every time: it ends as soon as every
  torrent has saved its state. Cancelling a download and quitting no longer
  wait for a sleeping download thread.

Updates and autostart
- The AppImage updates itself: it downloads the new AppImage and replaces its
  own file. It used to download the bare binary and try to write it into the
  read-only mounted image.
- Installed from a package (AUR `torflash-bin`, any read-only location), the
  app says a new version is out and that the package manager installs it,
  instead of failing on a download into `/usr/bin`.
- Autostart from an AppImage points at the AppImage file, not at its temporary
  mount point, which is gone after a reboot. An existing broken entry is
  repaired on start. Paths with spaces are quoted in the entry.

Build
- `appimagetool` and the AppImage runtime are pinned to fixed releases and
  checked against SHA-256 hashes before use; they were downloaded from a moving
  `continuous` tag in the job that holds the signing key.
- The release signing key is given only to tag builds, not to pull-request
  builds.

## [1.11.2] — 2026-12-24
Bugfixes from a full review of the app.

**Updating from 1.11.1 with the built-in updater:** restart TorFlash once more
by hand after it relaunches. Until then the new version runs on the unpacked
libraries of the old one (the fix for that is in this release, so later updates
restart cleanly).

Flash drive
- **Format** works on Linux: it called `udisksctl format`, a command that does
  not exist, so the drive was unmounted and left that way. Formatting now goes
  through the UDisks2 D-Bus API (`Block.Format`); if it fails, the volume is
  mounted back. The volume label is reduced to what FAT32 accepts.
- **Safe eject** no longer fails after a large copy. The copier now flushes data
  to the drive as it goes (progress reflects what is really written), and eject
  and format run in the background with generous timeouts instead of freezing
  the window behind a 15-second `sync`.
- Drives are also found under `/media/$USER` (Ubuntu, Debian, Mint), and only
  removable or hot-plugged devices count: an internal disk mounted from the
  file manager is no longer treated as "the flash drive".
- Files are split at 3.9 GiB only on FAT32; exFAT and NTFS drives get them whole.
- The automatic copy from the library no longer restarts every two seconds
  after "Cancel" or an error such as a full drive, and a finished download can
  no longer start two copy threads for the same torrent. A failed copy is
  retried when the drive is re-plugged, space is freed, or "To flash drive" is
  pressed again. Cancelling leaves no half-written file behind.
- If the drive was ejected while the download was running, nothing is "copied"
  into `~/Storage`; the copy waits for the drive.

Downloads
- **Pause** stays paused (libtorrent's queue manager used to resume the torrent
  within 30 seconds) and works on libtorrent 2.1; it survives a restart.
- A disk error (full disk, no write permission) stops the download with a
  message instead of leaving it spinning forever; "Resume" continues it.
- SOCKS proxies work: PySocks is now bundled (`socks5://…` used to fail every
  request with "Missing dependencies for SOCKS support").

Interface
- Errors and confirmation hints are shown above the tabs. They used to live in
  the result card of the Search tab, so nothing was visible from the Flash tab
  or when a search returned no results. Click the banner to dismiss it.
- Without a system tray (GNOME), closing the window quits the app instead of
  leaving an invisible process that blocked the next start, and an available
  update no longer crashes its own notification. Settings gained a
  "Check for update / Install update" button; with "minimize to tray" switched
  off, closing the window now quits.

Platform
- Windows: `library.json` is read as UTF-8 (a Cyrillic title could prevent
  the app from starting), and the update helper no longer breaks on a
  non-ASCII install path.
- Self-update restarts cleanly on Linux: the restarted binary no longer runs
  on the previous version's unpacked libraries until the next manual restart.
  The same PyInstaller environment reset is applied to the Windows helper.
- System tools started by the Linux binary (`udisksctl`, `mkvmerge`,
  `xdg-open`, `notify-send`) no longer inherit the bundle's library path, which
  could make them fail to start on a distribution newer than the build host.
- `--selftest` also checks SOCKS support and, on Linux, QtDBus.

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
