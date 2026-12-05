# Changelog

All notable changes to SmartDL are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [3.20.0] - 2026-11-21

### Added
- UTF-8 console guard at package import time: `python smart_dl.py` / `python -m smart_dl` no longer crash with `UnicodeEncodeError` on legacy Windows consoles (cp1252 English, cp1256 Persian) — the frozen EXE already had a local guard; it is now shared (`smart_dl/ui/stdio.py`) and covers every entry point
- Protocol-aware auto-detection of a running localhost proxy (SOCKS5 greeting / HTTP CONNECT reply) at startup; a plain web server on a candidate port is never mistaken for a proxy. Generic 8080/1080 ports are manual-only
- Cookie settings menu v2: numbered options for browser source, Netscape `cookies.txt` path, export guide, and clear-all; `session_with_browser_cookies` falls back to the configured `cookies.txt` when browser extraction fails (domain filter applies to both sources)
- `--subscribe URL --auto-dl` — per-subscription auto-download was documented but unreachable from the CLI
- Web GUI queue processing: «Start Queue» runs the real queue in a background thread with status feedback
- CI startup smoke on legacy consoles (real code page 437 on Windows runners, forced cp1252 on Linux)

### Changed
- **Smart Mode is live again:** saved preferences (quality, container, audio, embeds, SponsorBlock) are now applied to every CLI/queue/web download. Before, prefs were saved but never reached yt-dlp (dead `apply_smart_mode`)
- `--schedule start --once` now downloads the due jobs and exits (the documented nightly Task Scheduler flow). Before it only enqueued them, so nothing was ever downloaded
- `process_due` keeps each scheduled job's stored format/audio instead of discarding them
- `--queue add` stores the `-q` quality token and `--audio-only` flag; `--queue start` honors `-o`; the queue routes YouTube/Aparat playlists and torrent/gallery URLs to their dedicated handlers (Aparat playlists in a queue always failed before)
- YouTube playlists in CLI/queue runs no longer open interactive menus (EOFError crash on closed stdin); the given quality is applied to every video
- SponsorBlock actually cuts sponsor segments: wired through the `SponsorBlock` + `ModifyChapters` postprocessors (the old `sponsorblock_mark`/`remove_sponsorblock` options are CLI-only in yt-dlp and were silently ignored on the Python API)
- Podcast downloads: bounded retry (same 30-minute budget as the rest of the app, was an unbounded loop), honest success counting (a cancelled/failed batch no longer reports «Downloaded N/N»), stale `podcast_raw*` files from earlier failed runs are cleared before a new download
- `--history re-download ID` routes through the extractor registry (was YouTube-only), honors `-o`/portable defaults (was hard-coded `~/Downloads/SmartDL`), reuses the stored audio flag, and exits 1 on failure
- `--history list` honors the documented `--sort`/`--filter` flags (they were parsed but ignored)
- `streamlit` web extra pinned to `>=1.36` (the `use_container_width` API was removed upstream)
- Web GUI playlists: pasted playlist URLs now list their videos and download the whole playlist (audio-only toggle) — before, `noplaylist` meant only the first video was analyzed/downloaded
- Settings, Smart Mode, YouTube-fix, installer, and queue menus localized (EN+FA); coverage floor raised 35 → 45 (measured ~50%)

### Changed (consolidation)
- One download options builder: `engine.build_yt_opts` and `downloader.build_download_opts` were two drifted copies; consolidated on `build_download_opts` (`engine.download_single` and `download_with_features` both use it, retries capped identically). `--quiet` now means no UI output (no progress bar)

### Fixed
- `--cookies-file` validates before persisting — a typo no longer poisons `config.json`; zero-cookie files are rejected with a hint
- Corrupt `config.json` is quarantined to `config.json.corrupt-<timestamp>` with a warning instead of being silently overwritten by the next save
- DNS "giving up" panel names the failing host again (hard-coded `www.youtube.com` regressed the v2.5.3 fix)
- Generic-fallback `HEAD` probe uses the active proxy (it failed on every censored network and hid the podcast fallback)
- `parallel_download_results`: one `requests.Session` per item (two concurrent items shared a non-thread-safe session)
- `--default-quality`/`--default-format` without `--smart-mode` warn instead of being silently ignored
- `set_cookie_browser`/`clear_cookie_browser`/cookie-menu saves surface config-save failures instead of printing success
- Coursera live test skips when `coursera.org` is unreachable (was a 4-minute hard failure)
- Removed dead code: duplicated CLI URL loop (consolidated in `commands.downloads.process_urls`), `WINDOWS_TASK_SNIPPET`, `cookie_keeping` key
- Removed local scratch files (`rel_315..318.md`, `diag_proxy.py`)
- README_fa synced with README (license, honest platform table, wave 1–4 features); fixed «اسپانсор» typo

## [3.19.0] - 2026-09-22

### Added
- **Fully self-contained Windows onefile EXE**: `SmartDL-v*-win-x64-onefile.exe` embeds the Python runtime, yt-dlp, all modules **and the external tools** (ffmpeg, Node.js, aria2c) so it runs on a machine with nothing pre-installed. Bundled tools are resolved via a `PATH` shim in `packaging/windows/entry.py`; `fetch_vendor.py` downloads them at build time.
- `smart_dl.commands` package: subscriptions / queue / history / diagnose / smart-mode handlers extracted from `cli.py`
- Night download scheduler (R5): `--schedule add|list|clear|remove|start`
- Automation helper (R6): `--subs-check` for Task Scheduler / cron
- aria2 JSON-RPC optional mode (R11): `--aria2-rpc URL...` via config `aria2_rpc_url`
- Local HTTP control API (R10): `--api` on `127.0.0.1` with optional `api_token`
- CLI i18n keys + EN↔FA parity helper (`language_key_parity`)
- `--update-ytdlp` and `SMARTDL_UPDATE_YTDLP=1` for opt-in yt-dlp upgrades
- `--set-cookie-browser` to persist Firefox/Edge/Chrome cookie source
- `--export-config` / `--import-config` portable settings (secrets never exported)
- `--watch-clipboard` link grabber with queue enqueue
- Telegram notify: `--set-telegram-token`, `--set-telegram-chat`, `--notify-test`; fires on `record_download`
- CI quality gates: `mypy smart_dl` and pytest coverage (`fail_under=35`) now run on every push/PR
- `pytest-cov` added to the `dev` extra
- Extractor routing registry (`smart_dl.extractors.registry`) + shared CLI/queue dispatch module
- `--limit-rate 500K|2M` (yt-dlp `ratelimit`) for fair use on shared links
- README capability matrix (native / partial / yt-dlp passthrough)
- Subscription auto-download honors per-subscription `auto_download` flag (in addition to `SMARTDL_SUBS_AUTODL=1`)
- Manager history messages use language keys when available
- PyInstaller spec collects all `smart_dl` submodules

### Changed
- Official Python support floor is **3.9+** (matches CI matrix and runtime typing); dropped untested 3.8 claims from `pyproject.toml`, README badges, and tool targets
- CI matrix now includes Python 3.10 on Ubuntu and Windows
- `python smart_dl.py` now delegates to `smart_dl.__main__.main` (single bootstrap path)
- ROADMAP marks cookies.txt / partial FA i18n / partial channel autodownload as done-or-partial

### Fixed
- CI type gate: pinned the `dev` extra to `mypy>=1.0,<2` so the mypy check is deterministic at the major version the code was developed against. mypy 2.x added stricter error codes (`import-untyped`, `no-any-return`, platform-gated `winreg` stubs) that broke the gate on Linux/older-Python runners
- mypy cleanups for the new gate: `str()` cast in `get_yt_dlp_version` (no-any-return) and `# type: ignore[attr-defined]` on the platform-guarded `winreg` reads in `lang` and `core.proxy`
- Frozen-correctness: `installer.build_relaunch_argv` no longer emits `python -m smart_dl` under PyInstaller (the onefile exe has no `smart_dl` module path); relaunch uses the bare executable
- `--update-ytdlp` under a frozen build now explains that yt-dlp is bundled and cannot be pip-updated, and points users to a new release instead of failing
- History cleanup safety: `cleanup_downloads` now queries production status `completed` via `HistoryStatus` instead of the non-existent synonym `success`, so files that were re-downloaded successfully are not deleted
- Cleanup removed dead code after `return`; success message now prints when files are removed
- History status vocabulary centralized in `HistoryStatus` (`completed` / `failed`); recorder, stats, and manager use the same values
- Cleanup tests rewritten against a real SQLite history DB with production status strings (regression guard for the synonym bug)
- Persian README version badge aligned with package version
- Type safety: subscription history recording uses `video_title=` (was calling a non-existent `title=` kwarg)
- Playlist download path no longer references unbound `fmt`/`is_audio` when using shared quality; returns explicit success/failure
- Podcast non-interactive downloads accept default original format when no quality tuple is provided
- Broad mypy cleanup: consistent `t()` fallback signatures, explicit returns, and safer dict/None handling
- Documented `is_http_url` contract (accepts http/https/ftp) with unit tests
- `.gitignore` covers local scratch dirs (`.tmp_pytest/`, `.tmp_*.py`)

---

## [3.18.0] - 2026-09-11

### Added
- Comprehensive test coverage for CLI smoke invocations (`--version`, `--help`, `--diagnose`, unrecognized flags)
- Complete Persian (fa) localization keys covering 100% of English strings (164/164 keys aligned)
- Multi-OS CI testing matrix supporting both `ubuntu-latest` and `windows-latest` across Python 3.9 through 3.14

### Changed
- Refactored legacy test files (`test_v391_fixes.py` -> `test_queue_noninteractive.py`, `test_v392.py` -> `test_cli_exit_codes.py`)
- Clarified documentation in README regarding native extractors vs yt-dlp supported sites

---

## [3.17.0] - 2026-09-11

### Added
- Python 3.13 and Python 3.14 support added to CI matrix and classifiers
- `smart_dl.core.engine` module consolidating yt-dlp instance creation, format extraction, and single-item downloads
- Dedicated package structure for education platform extractors (`smart_dl.extractors.education/` with `maktabkhooneh`, `faradars`, `coursera`, and `common`)

### Fixed
- CI / Test suite: extracted `best_thumbnail` from `smart_dl.web` into `smart_dl.utils` to prevent missing `streamlit` dependency from breaking test runs on bare environments
- Coursera syllabus: fixed `parse_course_outline` to correctly resolve public syllabus modules when HTML contains no lecture anchor tags
- Removed stray version files accidentally generated at repository root and added `.gitignore` protection

---

## [3.16.0] - 2026-09-11

### Fixed
- Config: handle corrupted JSON config files without crashing (`load_config`)
- Config: preserve Persian Unicode characters in config file using `ensure_ascii=False`
- Utils: `fmt_dur(0)` now returns `"00:00:00"` instead of `"?"`
- Utils: `safe_filename` checks filename stems against Windows reserved device names (e.g. `nul.txt` -> `_nul.txt`)
- Retry: skip retrying non-transient file access errors (`PermissionError`, `NotADirectoryError`, `FileExistsError`)

---

## [3.15.0] - 2026-09-11

### Added
- Complete quality presets for `worst`, `4k`, `8k`, `2160`, `1440`, `1080`, `720`, `480`, `360` in `utils.quality_to_format()`

### Fixed
- Queue: `queue_download_item` now routes items through specialized extractors (education, podcast, Aparat) instead of forcing all through `download_yt`
- Playlists: pass `audio_only`, `quality`, and `audio_format` CLI options to `handle_playlist()`
- CLI: pass `geo_bypass`, `impersonate`, and `output_template` flags in the generic fallback download path
- CLI: fix `--thumbnail` workflow to download thumbnail and skip video download
- CLI: remove dead `--dubbed-langs` option from parser

---

## [3.14.2] - 2026-09-11

### Fixed
- Parallel downloads: set `decode_content=True` on response stream to prevent saving raw compressed HTTP streams
- Parallel downloads: use thread-isolated `requests.Session` instances to prevent connection pool corruption
- Cleanup: prevent `cleanup_downloads` from deleting files that were successfully re-downloaded
- Queue: reset active items to `pending` status upon `KeyboardInterrupt` (Ctrl+C)
- Web UI: safely handle `None` values for thumbnail width and height in `_best_thumbnail`

---

## [3.14.1] - 2026-09-11

### Fixed
- Proxy: use `socks5h://` for SOCKS proxies to route DNS requests through proxy (prevents DNS poisoning in censored networks)
- Proxy: localhost port menu now generates correct protocol (`socks5h://` for SOCKS ports like 10808/7891)
- Education: `_fetch_html()` now passes saved browser cookies for authenticated course landing pages (Maktabkhooneh paid courses)
- Windows EXE: keep console window open on errors so tracebacks can be read, and skip pip dependency checks in frozen builds
- Windows EXE: update PyInstaller spec with all missing core and extractor submodules

---

## [3.14.0] - 2026-09-10

### Changed
- License: **Apache-2.0** (patent grant; easier embedding than GPL-3.0)

### Added
- Netscape `cookies.txt` support: `--cookies-file`, config `cookies_file`, yt-dlp `cookiefile`
- `--diagnose` shows cookies.txt path

---

## [3.13.0] - 2026-09-10

### Changed
- License: **MIT → GPL-3.0-only** (keeps forks free software)

### Added
- `ROADMAP.md` — prioritized plan vs common downloaders (cookies.txt, speed limit, scheduler, clipboard grabber, …)

---

## [3.12.1] - 2026-09-10

### Added
- `--diagnose` reports cookie browser status and per-domain cookie counts
  (YouTube, Maktabkhooneh, Faradars, Coursera, Aparat)

---

## [3.12.0] - 2026-09-10

### Added
- Faradars Next.js helpers (`buildId` + page JSON title)
- Persian strings: lesson count, login hint, RSS found, all episodes
- README: authenticated course cookie workflow

### Notes
- Faradars still does not expose public per-lesson APIs; use a course URL after login.

---

## [3.11.0] - 2026-09-10

### Added
- Castbox.fm channel support: extract original RSS (`rss_url`), episode paths, and direct mp3 URLs
- Prefer Castbox RSS or embedded mp3s over episode page URLs for downloads

### Verified
- Live parse of `https://castbox.fm/channel/id2386830` (Madarane): RSS + 20 episodes + 20 mp3 URLs

---

## [3.10.0] - 2026-09-10

### Added
- Podcast platform detection (SoundCloud, Anchor, Spotify, Castbox, Podbean, …)
- RSS episode listing and batch download (`--all-episodes`, `--max-episodes`)
- Interactive RSS picker: `a` downloads every episode
- Discover RSS from platform pages (`link rel=alternate`)
- Live-tested against a public NPR podcast feed

---

## [3.9.2] - 2026-09-10

### Fixed
- CLI exit code 1 for failed playlist / Aparat / podcast downloads
- `handle_playlist`, `download_aparat`, `handle_aparat_playlist`, `handle_podcast` return `bool`

### Added
- Faradars course-path extraction (`/fv*`, `/how-to-learn/*`, `/courses/*`) for SPA outlines

---

## [3.9.1] - 2026-09-10

### Fixed
- `--queue start` no longer opens the interactive quality menu (uses best format)
- `--all` now actually lifts the default education lesson cap (default cap: 20)
- Education course landing pages skip the wasted yt-dlp probe
- Interactive education bulk download asks how many lessons before starting
- Removed dead CLI branches and unused imports in queue start

---

## [3.9.0] - 2026-09-10

### Added
- CLI `--all` and `--max-lessons` for education course downloads
- Faradars Next.js (`__NEXT_DATA__`) title fallback
- Skip outline-only lesson placeholders (no wasted yt-dlp calls)

### Changed
- Education bulk download reports clearly when only weekly modules are available

---

## [3.8.0] - 2026-09-10

### Added
- Browser-cookie `requests.Session` helper (`core/browser_cookies.py`)
- Coursera lecture URL builder and authenticated module-item fetch
- Expand weekly modules into `/learn/{slug}/lecture/{itemId}` when cookies exist

### Changed
- Live Coursera outline tries cookie expansion after the public syllabus API

---

## [3.7.0] - 2026-09-10

### Added
- Coursera support (`coursera.org` course and lecture URLs)
- Public syllabus API (`courses.v1` + `onDemandCourseMaterials.v2`) for course title and weekly modules
- Lecture href parsing for `/learn/.../lecture/...` pages
- Live unit test against the public Machine Learning course API

### Notes
- Full video downloads on Coursera require an enrolled/logged-in session (cookies).
- Anonymous API returns course name and week modules only.

---

## [3.6.0] - 2026-09-10

### Added
- Maktabkhooneh / Faradars education extractors (`extractors/education.py`)
- Course outline parsing: HTML lesson hrefs + Maktabkhooneh Nuxt SSR slugs
- Free-preview `mp4`/`m3u8` URL extraction from course pages
- Interactive and CLI routing for education URLs (cookie auth for paid lessons)

### Notes
- Paid course lessons still require a logged-in browser session (`C` cookie settings).
- Live check on a public course page: 38 lesson URLs + 2 preview media URLs parsed.

---

## [3.5.0] - 2026-09-10

### Added
- Persian quick-guide strings in `lang`
- `parallel_download_results` with per-item error reporting
- README_fa Windows EXE instructions

### Changed
- Parallel downloads write to `.part` then rename (no partial final files)
- One `requests.Session` per worker (thread-safe)
- Platform support table is honest about course platforms (metadata only)

### Fixed
- Parallel cancel no longer leaves destination files behind

---

## [3.4.0] - 2026-09-10

### Added
- Windows **onedir** PyInstaller spec (`packaging/windows/SmartDL.spec`)
- GitHub Actions workflow `release-windows.yml` (zip + `SHA256SUMS.txt` on Release)
- `smart_dl.core.packaging_utils` — artifact naming and checksum helpers
- README section for the portable EXE and SmartScreen guidance

### Notes
- Builds are **not code-signed** (no certificate). Users may need
  SmartScreen **More info → Run anyway**. Prefer pip when possible.

---

## [3.3.0] - 2026-09-10

### Added
- Interactive UI strings use `lang.t()` (guide, prompts, errors, output folder)
- Persian translations for output-folder prompts
- `build_relaunch_argv()` for testable WT relaunch
- Integration-style queue processing test

### Changed
- Web GUI downloads through `download_with_features` (shared engine + history)

### Fixed
- Windows Terminal relaunch starts `python -m smart_dl` instead of `installer.py`

---

## [3.2.0] - 2026-09-10

### Added
- `smart_dl.core.sub_updates` — detect new uploads on subscribed channels
- `--check-updates` lists new videos (opt-in auto-download with `SMARTDL_SUBS_AUTODL=1`)
- Subscription helpers: `get_subscription_by_id`, `get_subscription_video_ids`
- Tests for subscription detection and platform mapping

### Changed
- Platform detection is host-aware and no longer matches lookalike domains
- `--geo-bypass` maps to yt-dlp `geo_bypass` / `geo_bypass_country`

### Fixed
- Removed junk entries from the platform map (`trello.com`, `vidio.com`, `aion.iran`, …)

---

## [3.1.0] - 2026-09-10

### Added
- `smart_dl.core.paths` — single data directory for config, SQLite DBs, and portable mode
- `smart_dl.core.net_utils` — host-aware URL matching (rejects `evil-youtube.com.attacker.net`)
- `smart_dl.core.recorder` — writes completed/failed downloads into history
- Queue processor: `process_queue`, `pause_queue`, `resume_queue`
- CLI: `--queue start|pause|resume` actually drain/pause the queue
- CLI: `--log` wires to `setup_logging`
- CLI: quality presets `worst`, `4k`, `8k` (plus numeric heights)
- Atomic config writes (`tempfile` + `os.replace`)
- Download settings (`max_retries`, `fragments`) persist across restarts
- `RetryGaveUp` so terminal retry outcomes cannot look like success

### Changed
- `download_yt` / `download_with_features` return `bool` and print success only on success
- Outer `retry_with_backoff` is the retry authority (yt-dlp internal retries capped at 3)
- Import of `smart_dl` no longer runs pip; auto-install only with `SMARTDL_AUTO_DEPS=1`
- Portable mode redirects config **and** all SQLite databases
- History/queue/subscriptions use the unified data directory
- Isolated unit tests (no writes to the developer's real home data dir)
- CI uses `python -m compileall` instead of a hard-coded file list

### Fixed
- Failed downloads no longer print "Download complete!"
- DNS / duration-cap give-ups raise `RetryGaveUp` instead of returning `None`
- `--thumbnail` is honored when a URL is provided
- YouTube/Aparat URL detection is host-based, not substring-based
- Podcast quality menu cancel returns `None` (was a 2-tuple crash)
- Podcast original-file extension when the suffix is empty
- `safe_filename` neutralizes Windows reserved device names
- `fmt_size` for exact byte counts (`500 B`, not `500.0 B`)

### Removed
- Import-time dependency auto-install side effect
- Hard-coded CI `py_compile` checklist

---

## [3.0.0] - 2026-08-09

### Added
- Complete rewrite from single-file monolith (1979 lines) to modular package (33 modules)
- SQLite-backed download queue, history, and channel subscriptions
- Video clipping (`--clip START-END`)
- SponsorBlock integration
- Smart Mode (save default preferences)
- Download queue with SQLite persistence
- Download history with search/filter/export
- Channel subscriptions (auto-download new uploads)
- Subtitle download/embed (50+ languages)
- Thumbnail download/embed
- Metadata embedding
- Audio extraction (MP3/M4A/Opus/FLAC/WAV)
- Multiple output formats (MP4/MKV/WebM/AVI)
- Image gallery support (Pixiv/DeviantArt/ArtStation/Flickr/Imgur)
- Torrent/magnet download (aria2c/transmission/qBittorrent)
- Portable mode (USB stick)
- 12 CLI themes (Dracula, Catppuccin, Nord, etc.)
- Geo-bypass and browser impersonation
- Quiet mode with file logging
- 40+ CLI flags for full automation
- Persian platform extractors: Filimo, Namasha, Radio Javan
- Online course download support (Udemy, Hotmart, Kiwify, Teachable, and 15+ platforms)
- Streamlit web GUI
- `--diagnose` CLI flag for environment self-diagnosis
- Parallel downloads via `core/parallel.py` (per-thread direct-to-disk)
- CI pipeline with GitHub Actions (Python 3.8/3.10/3.12, ruff, pytest)
- PyPI publish workflow

### Changed
- Split `smart_dl.py` into `smart_dl/` package with `core/`, `extractors/`, `ui/`, `lang/`
- Proper `pyproject.toml` packaging with setuptools backend
- Retry duration cap (30min vs infinite loop)
- `signal.SIGTERM` crash on Windows fixed
- Shell injection in PATH modification fixed
- `_save_config` error handling improved
- `fmt_size(0)` returning `?` instead of `0 B` fixed
- Variable shadowing built-in `info()` fixed
- Proxy detection: prefer SOCKS over HTTP/HTTPS in Windows registry parse
- Read `ALL_PROXY`, `SOCKS5_PROXY`, `socks_proxy`, `SOCKS_PROXY`, `SOCKS4_PROXY` env vars
- Split proxy read from write: `peek_current_proxy()` is read-only
- `apply_proxy()` validates URL and rejects malformed input
- Collapse nested `make_progress()` in youtube.py into single outer progress
- Replace global `_no_internet_shown` with per-host set
- Honor `SMARTDL_NO_DEPS` in `__init__.py` so tests skip auto-install
- Drop broken `__import__('os')` duplicates of `is_magnet_link` and `is_torrent_file`
- Fix pre-existing F821 (undefined names) and F601 (duplicate dict key)
- ruff --fix cleans up unsorted imports

### Fixed
- SOCKS5 proxy detection bug: old code returned malformed URL like `http://socks=127.0.0.1:10808`
- Frozen spinner symptom in downloads
- `no internet` panel now fires once per host, not once globally

---

## [2.5.3] - 2026-04-16

### Fixed
- Non-YouTube playlist URLs (e.g. Aparat) now return a clean "Unsupported URL"
  error instead of crashing with an unhandled exception
- Connection Error panel now shows the actual failing host from the URL
  instead of always displaying `www.youtube.com`
- Playlist fetch timeout/network errors correctly identify the target host
  in the error panel

---

## [2.5.2] - 2026-04-16

### Added
- `c` shortcut at URL prompt — opens Cookie Settings menu directly
- Cookie Settings menu — view, keep, or clear the saved browser cookie source
- Node.js detection in bot-detection flow — if cookies are valid but Node.js
  is missing, user is prompted to install it via `_fix_youtube_deps()`
- "Almost there!" panel after Node.js installation with clear next-steps

### Changed
- Bot-detection flow now distinguishes between "not logged in" and
  "cookies OK but JS challenge failed" — surfaces the right fix each time
- `YTLogger.warning()` now suppresses additional noisy yt-dlp messages:
  impersonation notices, XML parse errors, generic extractor fallback

### Fixed
- `WinError 10061` proxy-unreachable error in `_download_yt()` — now offers
  clear-and-retry instead of showing a raw traceback
- `_get_yt_formats()` proxy-unreachable path now also clears proxy and retries

---

## [2.5.1] - 2026-04-15

### Added
- `_handle_bot_detection()` — full browser cookie auth flow when YouTube
  triggers a sign-in or bot check
- Auto-scans installed browsers (Firefox, Edge, Chrome, Chromium, Brave)
  for a logged-in YouTube session — no extension or export needed
- Saves working browser as `cookie_browser` in config for future downloads
- Manual sign-in flow: opens browser, waits for user, then re-reads cookies
- `_try_browser_cookies()` — isolated test function that validates cookies
  without affecting the main download options

### Changed
- `_get_yt_formats()` now calls `_handle_bot_detection()` on sign-in wall
  instead of returning None silently

---

## [2.5.0] - 2026-04-14

### Added
- YouTube playlist support — `_handle_playlist()` with full entry enumeration
- Playlist mode selector: apply one quality to all, or pick per-video
- Skipped videos panel with retry option after playlist completes
- `_is_playlist_url()` — detects YouTube and generic `/playlist/` URLs
- `_fix_youtube_deps()` — combined yt-dlp updater + Node.js installer
- Install menu option 3: "Fix YouTube bot detection"
- `_has_nodejs()` — checks for Node.js presence via `shutil.which`
- Windows Terminal install + relaunch flow (`_install_wt`, `_relaunch_in_wt`)
- `_settings_menu()` — accessible via `s` at URL prompt (was inline before)

### Changed
- Install menu restructured: ffmpeg / Windows Terminal / YouTube fix
- Version bumped to 2.5.0

---

## [2.4.0] - 2026-04-12

### Added
- `_handle_bot_detection()` — full browser cookie auth flow for YouTube
  sign-in walls and bot-check errors
- Auto-scan for installed browsers (Firefox, Edge, Chrome, Chromium, Brave)
  to find a logged-in YouTube session — no extension or manual export needed
- `_try_browser_cookies()` — isolated cookie validation without affecting
  main download flow
- Saves working browser as `cookie_browser` in config for future sessions
- Manual sign-in fallback: opens browser, waits for user, then re-reads cookies
- `cookie_settings_menu()` — view, keep, or clear the saved browser cookie source
- `c` shortcut at URL prompt — opens Cookie Settings menu directly
- `_has_nodejs()` — checks Node.js presence via `shutil.which`
- `_fix_youtube_deps()` — combined yt-dlp updater + Node.js installer
- Install menu option 3: "Fix YouTube bot detection"
- Node.js detection in bot-detection flow — prompts install if cookies valid
  but JS challenge fails
- "Almost there!" guidance panel after Node.js installation

### Changed
- `_get_yt_formats()` now calls `_handle_bot_detection()` on sign-in wall
  instead of returning `None` silently
- Bot-detection flow distinguishes between "not logged in" and
  "cookies OK but JS challenge failed"
- `YTLogger.warning()` suppresses additional noisy yt-dlp messages:
  impersonation notices, XML parse errors, generic extractor fallback
- `WinError 10061` proxy-unreachable error now offers clear-and-retry
  in both `_get_yt_formats()` and `_download_yt()`
- Install menu restructured: ffmpeg / Windows Terminal / Fix YouTube

---

## [2.3.1] - 2026-04-10

### Fixed
- Proxy detection: add lowercase env var checks (https_proxy, http_proxy) for Linux/Mac
- Call `_apply_proxy()` after reading Windows registry proxy so env vars
  are set for the current session and config is persisted
- Wrap `_pick_output_folder()` + `_proxy_step()` in try/except in `main()`
- URL prompt already had protection; "Download another?" now also wrapped
- All exit paths consistently call `_bye()` instead of inline prints
- Remove duplicate `if again in ("", "y", "n")` block in "Download another?"
- Fix `_is_rss()` false positive: replace loose "rss"/"feed"/"channel"
  substring checks with tag-based "<rss" / "<feed" checks to avoid
  misidentifying regular HTML pages as RSS feeds
- Remove `_parse_v2ray_link()` (unused)
- Remove duplicate `_has_ffmpeg()` definition
- Remove duplicate `print_section()` definition

---

## [2.3.0] - 2026-04-10

### Added
- `_show_yt_info()` — video info panel (title, channel, duration, views) before quality picker
- `retry_with_backoff()` — exponential backoff (5s → 300s) with graceful Ctrl+C
- `YTLogger` — suppresses noisy yt-dlp warnings, surfaces real errors
- `_diagnose_error()` + `ERROR_HINTS` — human-readable hints for 15+ error types
- `_warn_no_ffmpeg()` panel with install instructions
- `_progress_ctx` + `yt_hook` replacing the old `Hook` class
- `make_progress()` reusable progress bar factory

### Changed
- Quality menu now lists all available formats:
  combined (video+audio), Video HD (per resolution), Audio Only (up to 4), Auto rows
- `_yt_quality_menu()` returns `(fmt, is_audio)` tuple
- `_download_yt()` accepts `is_audio` param, uses `YTLogger`, `yt_hook`, `retry_with_backoff`

### Fixed
- importlib: use `from importlib.util import find_spec` (Python 3.8+ safe)
- Proxy env vars: now checks both UPPERCASE and lowercase variants
- Registry proxy: was read but `_apply_proxy()` was never called → fixed
- Removed duplicate `_has_ffmpeg()` definition

---

## [2.2.0] - 2026-04-09

### Added
- Download settings menu (`s` at URL prompt) — configure max retries and fragment thread count at runtime
- Smart error diagnosis — human-readable explanations and fix hints for common errors
  (ffmpeg missing, private video, geo-block, age-restriction, etc.)
- `_FATAL_ERRORS` list in retry logic — permanent errors now fail immediately
  instead of retrying forever
- Warning suppression for noisy yt-dlp messages (JS runtime warning, DASH container notice)
- "Continue downloading?" prompt after each completed download
- Output folder suggestion with default path (`~/Downloads/SmartDL`) shown before prompt
- Author credit (`by Hellch!ef`) displayed in CLI header

### Changed
- ASCII art header with hacker-style box added to source file
- `retry_with_backoff` now distinguishes fatal vs. network errors

### Fixed
- Raw audio formats (m4a, opus) were incorrectly blocked by the ffmpeg check —
  now only MP3 conversion and video merge require ffmpeg
- ffmpeg check now also applies to `bestvideo+bestaudio` merge formats, not just MP3
- Progress bar was rendering twice after download completion — fixed by moving
  success message outside the Rich `Progress` context
- Proxy menu prompt showed empty `()` — replaced with `(Enter / p)` for clarity

---

## [2.1.0] - 2026-04-09

### Added
- ffmpeg presence check before attempting MP3 or merge downloads
- `_has_ffmpeg()` helper using `shutil.which`
- Warning panel when ffmpeg is missing with install instructions
- Auto-install ffmpeg via winget on Windows (with user confirmation)
- Proxy persistence across sessions — saved to config.json
- DRM error message with clear explanation
- Proxy prompt validation (reject empty/invalid input)
- Windows registry proxy detection (winreg)

---

## [1.0.0] - 2026-04-09

### Added
- Initial release
