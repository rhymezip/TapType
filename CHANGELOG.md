# Changelog

All notable changes to `taptype` are documented in this file.

## [1.2.1] - 2026-12-09

### Added
- Runtime Python version guard in `taptype/__init__.py` to fail cleanly on Python versions older than 3.8.

### Changed
- Rewrote Homebrew formula (`taptype.rb`) to install pure-Python package + bundled NK Cream sounds directly into `libexec` with a dynamic Python 3.8+ runtime launcher and PyPI `livecheck` — eliminating `python@3.12` source builds (`make`), `venv`/`pip` overhead, and broken symlinks on Python upgrades.
- Expanded GitHub Actions CI matrix (`.github/workflows/ci.yml`) and `pyproject.toml` classifiers to cover Python 3.10 through 3.14.

### Fixed
- Fixed macOS CoreAudio AudioQueue sound cutoff after brief typing pauses by removing unsafe mid-callback `AudioQueuePause` calls and adding a heartbeat stall watchdog with automatic `afplay` fallback in `taptype/sound.py`.

## [1.2.0] - 2026-12-05

### Added
- JSON content pack architecture (taptype/packs.py) separating Practice vocabularies and Dojo curricula from Python code, with built-in packs under taptype/data/ and automatic user pack discovery/override in ~/.config/taptype/packs/ (overridable via TAPTYPE_PACKS_DIR).
- Pack Builder CLI (taptype/pack_builder.py) with taptype pack create, validate, list, and init subcommands to generate and verify custom Practice or Dojo JSON packs from text files, inline text, or templates.
- Support for --learn-pack <ID> CLI option to launch LEARN mode with a custom Dojo curriculum pack.
- Sequential passage mode (flow: sequential) in TypingSession for typing ordered texts without shuffling.
- Unicode and printable symbol typing support via charset-aware token cleaning (ascii_alpha, unicode_alpha, printable) and get_wch()-based key reading (read_key) that avoids collisions with curses special keys.
- Comprehensive test coverage in tests/test_packs.py and tests/test_pack_builder.py.
- Console script entry point (taptype = taptype.cli:main) in pyproject.toml for direct CLI installation via pip, Homebrew, and AUR.
- Homebrew formula (taptype.rb) and Arch Linux AUR packaging files (PKGBUILD and .SRCINFO) in the project root.
- Automated GitHub Actions release workflow (.github/workflows/release.yml) for version verification, wheel/sdist builds, GitHub Releases, PyPI publishing (Trusted Publishing OIDC), Homebrew tap updates, and a ready-to-enable AUR publish job (disabled by default while AUR membership is pending).
- `taptype clean` subcommand (`--dry-run`, `--progress`, `--all`) for cleaning runtime audio cache, Dojo progress, or full user data (`~/.config/taptype` and `~/.cache/taptype`).

### Changed
- Updated .github/workflows/ci.yml with console script smoke checks and wheel/sdist build verification, and guarded Windows-only winsound calls in taptype/sound.py for clean cross-platform mypy checks.
- Moved showcase SVG visuals and screenshots from docs/ into assets/ and updated image paths across README.md, README.tr.md, and README.ru.md.
- Refactored taptype/words.py, taptype/modes.py, and taptype/dojo.py to load built-in content from taptype/data/ JSON packs while preserving existing public APIs.
- Extracted shared curses/TUI utilities into taptype/ui_common.py and CLI argument/subcommand routing into taptype/cli.py.
- Added complete Install, Upgrade, Uninstall, and Cleanup documentation across `README.md`, `README.tr.md`, and `README.ru.md`.
- Cleaned up lint and import formatting across taptype/ and tests/ for zero ruff warnings.

### Fixed
- Wheel-safe bundled NK Cream audio lookup in `taptype/sound.py` with read-only cache fallback.
- Strict pack ID and mode validation in `taptype/pack_builder.py`.
- Locale initialization (`locale.setlocale`) before curses startup for reliable Unicode input.

### Removed
- Removed the redundant taptype/code_words.py compatibility wrapper after migrating test references directly to taptype/modes.py and taptype/packs.py.

## [1.1.0] - 2026-12-04

### Added
- **GTA-style opening launcher (`menu`):** Instant `▶ LEARN ◀` / `PRACTICE` selector on launch (`--mode` / `--learn` CLI flags skip the menu for direct entry).
- **`LEARN` Typing Dojo (`taptype/dojo.py`, `taptype/dojo_ui.py`):**
  - **Unlocked curriculum:** `00 · warmup` (60s 4-phase progressive hand warmer) + `01–12` focused drills (`f j`, `d k`, `s l`, `a ;`, `g h`, `home row`, `left hand`, `right hand`, `top row`, `bottom row`, `alternation`, and adaptive `full flow`).
  - **Clean `PRACTICE`-grade typography:** Multi-line word-wrapped text with muted gray untyped chars, bright bold white correct chars, coral red errors, and steady caret.
  - **Borderless split keyboard & progressive key masking (`G`):** Cycle between `masked` (only active drill/warmup-phase keys shown, others as faint `·`), `full`, and `blind` modes, with a single-line finger label (`left index`, `right middle`, `thumb · space`).
  - **3 run modes (`T`):** `drill` (fixed length), `timed` (60s), and `endless` (`∞`).
  - **Post-drill telemetry & keyboard heatmap:** WPM, accuracy, mean key latency (`ms`), rhythm stability (`±ms`), Left/Right hand balance, 3-star rating, and green/yellow/red per-key heatmap.
- **Local progress persistence (`taptype/progress.py`):** Stores per-stage best accuracy, WPM, and star ratings in `~/.config/taptype/progress.json` with graceful in-memory fallback.
- **CLI `--learn [STAGE]` flag:** Jump directly into `warmup`, `01..12`, or stage aliases (`fj`, `home`, `left`, `alt`, `flow`).
- **Showcase SVG visuals (`docs/hero.svg`, `docs/menu-dojo.svg`, `docs/heatmap.svg`)** and updated multilingual docs (`README.md`, `README.tr.md`, `README.ru.md`).
- **Comprehensive tests (`tests/test_dojo.py`, `tests/test_progress.py`):** Full coverage for curriculum, warmup phases, finger mapping, latency/heatmap/balance telemetry, headless layout rendering (`50×16` to `120×36`), CLI flags, and progress persistence.

## [1.0.0] - 2026-11-30

### Added
- Minimal Serika Dark 256-color terminal typing test (`PRACTICE`) with `english` (`standard`, `5k`) and `code` (15 programming languages) modes.
- Polyphonic RAM-mixed NK Cream mechanical switch audio (`AudioQueue`, PulseAudio/CLI, `winsound`).
- Live scaled WPM history graph, zero external runtime dependencies on macOS/Linux, and cross-platform CI.
