<p align="right">
  <a href="README.md">English</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a>
</p>

<p align="center">
  <img src="assets/hero.svg" alt="taptype — terminal typing dojo & minimal speed test" width="820" />
</p>

<p align="center">
  <strong>Zero-latency terminal typing dojo &amp; minimal speed test.</strong><br />
  Train left/right hand muscle memory in <code>LEARN</code> or chase pure WPM flow in <code>PRACTICE</code> — 100% offline, zero browser lag, zero runtime bloat.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.2.0-323437?style=flat-square&labelColor=232528&color=e2b714" alt="Version 1.2.0" />
  <img src="https://img.shields.io/badge/python-3.8%2B-323437?style=flat-square&labelColor=232528&color=7aa2f7" alt="Python 3.8+" />
  <img src="https://img.shields.io/badge/deps-zero%20(stdlib)-323437?style=flat-square&labelColor=232528&color=87af87" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/modes-LEARN%20%C2%B7%20PRACTICE-323437?style=flat-square&labelColor=232528&color=e2b714" alt="Modes: LEARN and PRACTICE" />
  <img src="https://img.shields.io/badge/platform-macOS%20%C2%B7%20Linux%20%C2%B7%20Windows-323437?style=flat-square&labelColor=232528&color=45474b" alt="macOS, Linux, Windows" />
  <img src="https://img.shields.io/badge/license-MIT-323437?style=flat-square&labelColor=232528&color=45474b" alt="MIT License" />
</p>

<br />

<p align="center">
  <img src="assets/menu-dojo.svg" alt="taptype GTA-style main menu and borderless LEARN Dojo view" width="840" />
</p>
<p align="center">
  <sub>GTA-style opening launcher (<code>▶ LEARN ◀</code> / <code>PRACTICE</code>) &nbsp;·&nbsp; Borderless split-keyboard <code>LEARN</code> dojo with progressive key masking</sub>
</p>

<p align="center">
  <img src="assets/heatmap.svg" alt="taptype Dojo results with per-key latency, hand balance, and keyboard heatmap" width="840" />
</p>
<p align="center">
  <sub>Post-drill Dojo telemetry: WPM, accuracy, key cadence (<code>ms ±jitter</code>), Left/Right hand balance &amp; per-key heatmap</sub>
</p>

<p align="center">
  <img src="assets/screenshots/typing.png" alt="taptype PRACTICE typing view" width="49%" />
  <img src="assets/screenshots/results.png" alt="taptype PRACTICE results and WPM history graph" width="49%" />
</p>
<p align="center">
  <sub><code>PRACTICE</code> live speed test with steady amber caret &nbsp;·&nbsp; Results summary &amp; scaled WPM history graph</sub>
</p>

---

## Why `taptype`?

- **Two complete experiences, one launcher** — open `taptype` into a crisp GTA-style menu (`▶ LEARN ◀` / `PRACTICE`), or jump straight into any drill or speed mode via CLI flags.
- **Zero-latency `LEARN` Typing Dojo** — unlocked curriculum starting with a **60s 4-phase `WARMUP`** plus **12 focused drills** (`f j` → `d k` → `home row` → `left/right hand` → `alternation` → adaptive `full flow`).
- **Science-backed, clutter-free TUI** — airy `PRACTICE`-grade typography (muted gray untyped, bright bold white correct, coral red errors) paired with a **borderless split keyboard**, **progressive key masking** (`G`: `masked` / `full` / `blind`), and a single-line finger cue (`left index`, `right middle`, `thumb · space`).
- **Deep motor telemetry & keyboard heatmap** — tracks per-key latency (`ms`), rhythm stability (`±ms`), Left vs. Right hand balance, 3-star mastery, and renders a color-coded **keyboard heatmap** after every drill.
- **2-level `PRACTICE` speed test** — switch cleanly between `english` (`standard` 200-word flow, `5k` 5,186-word pool) and `code` (`all` across 15 languages, or drill into any individual language).
- **NK Cream mechanical switch audio** — real MIT-licensed samples (`assets/sounds/`) mixed in RAM (`AudioQueue` on macOS, `libpulse-simple` / CLI fallback on Linux, `winsound` on Windows) for instant, lag-free acoustic feedback.
- **Zero runtime bloat** — pure Python 3.8+ standard library on macOS and Linux (`windows-curses` installed automatically on Windows), scaling smoothly down to `50×16` terminals.

---

## `LEARN` — Typing Dojo

Every stage is **unlocked from day one** — warm up cold hands in 60 seconds with `00 · warmup`, follow the full 10-finger progression from `01` to `12`, or jump straight to a weak hand or row.

### Curriculum (`00` Warmup + `01–12` Focused Drills)

| Stage | Alias | Focus | Description | CLI Example |
|---|---|---|---|---|
| `00 · warmup` | `warmup` | 4-phase auto | 60s progressive hand warmer (`f j d k` → home row → reaches → full flow) | `--learn warmup` |
| `01 · f j` | `fj` | Index anchors | Tactile bump orientation & index alternation | `--learn 01` |
| `02 · d k` | `dk` | Middle fingers | Middle finger anchors & rhythm | `--learn 02` |
| `03 · s l` | `sl` | Ring fingers | Ring finger independence & control | `--learn 03` |
| `04 · a ;` | `a;` | Pinky fingers | Pinky anchors & full home row | `--learn 04` |
| `05 · g h` | `gh` | Inner reach | Index finger inner-column reaches | `--learn 05` |
| `06 · home row` | `home` | `asdfghjkl` | Real English words built purely on the home row | `--learn home` |
| `07 · left hand` | `left` | Left half | Left-hand isolation & finger strength | `--learn left` |
| `08 · right hand` | `right` | Right half | Right-hand isolation & finger strength | `--learn right` |
| `09 · top row` | `top` | `qwertyuiop` | Top-row reaches linked with home-row anchors | `--learn top` |
| `10 · bottom row` | `bottom` | `zxcvbnm` | Bottom-row reaches linked with home-row anchors | `--learn bottom` |
| `11 · alternation` | `alt` | Left ↔ Right | Cross-hand alternating words for peak rhythm | `--learn alt` |
| `12 · full flow` | `flow` | Adaptive `a–z` | Full-keyboard fluency that adapts to slow/error-prone keys | `--learn flow` |

### Dojo Features
- **3 Guide Modes (`G`):** `masked` *(default — hides inactive keys as faint `·` to eliminate visual clutter)* → `full` *(all keys visible)* → `blind` *(keyboard hidden for pure muscle memory)*.
- **3 Run Modes (`T`):** `drill` *(fixed target length)* → `timed` *(60s countdown)* → `endless` *(∞ continuous flow; press `Enter` anytime to finish & view heatmap)*.
- **Local Progress Persistence:** Best accuracy, WPM, and 3-star ratings are saved locally to `~/.config/taptype/progress.json` (gracefully degrades to in-memory if unwritable).

---

## `PRACTICE` — Speed Test Modes

`PRACTICE` organizes vocabularies into **Main Modes** (`english`, `code`) and **Sub-modes**, remembering your last active sub-mode per main mode.

| Main Mode | Sub-mode | Narrow | Pool | Description | CLI Flag |
|---|---|---|---:|---|---|
| `english` | `standard` | `eng·std` | 200 | High-frequency English words (default) | `--mode english:standard` |
| `english` | `5k` | `eng·5k` | 5,186 | Expanded lowercase English vocabulary | `--mode english:5k` |
| `code` | `all` | `code·all` | 581 | Core everyday tokens across all 15 languages | `--mode code` |
| `code` | `<lang>` | `code·<id>` | 99–140 | Deep per-language vocabulary (core + extended) | `--mode code:<lang>` |

<details>
<summary><strong>All 15 programming language sub-modes</strong> (pure lowercase ASCII <code>a–z</code>, 99–140 tokens each)</summary>

| Language | Sub-mode ID | Narrow | Core | Extended | Total | CLI Example |
|---|---|---|---:|---:|---:|---|
| Python | `python` | `code·py` | 76 | 63 | 139 | `--mode code:python` |
| JavaScript | `javascript` | `code·js` | 67 | 61 | 128 | `--mode code:javascript` |
| TypeScript | `typescript` | `code·ts` | 50 | 49 | 99 | `--mode code:typescript` |
| C++ | `cpp` | `code·c++` | 64 | 54 | 118 | `--mode code:cpp` |
| C | `c` | `code·c` | 60 | 65 | 125 | `--mode code:c` |
| C# | `csharp` | `code·c#` | 64 | 56 | 120 | `--mode code:csharp` |
| Java | `java` | `code·java` | 65 | 56 | 121 | `--mode code:java` |
| Swift | `swift` | `code·swift` | 73 | 53 | 126 | `--mode code:swift` |
| Kotlin | `kotlin` | `code·kt` | 76 | 58 | 134 | `--mode code:kotlin` |
| React Native | `react_native` | `code·rn` | 52 | 53 | 105 | `--mode code:react_native` |
| HTML | `html` | `code·html` | 62 | 63 | 125 | `--mode code:html` |
| CSS | `css` | `code·css` | 74 | 66 | 140 | `--mode code:css` |
| Go | `go` | `code·go` | 57 | 56 | 113 | `--mode code:go` |
| Rust | `rust` | `code·rs` | 71 | 60 | 131 | `--mode code:rust` |
| SQL | `sql` | `code·sql` | 70 | 69 | 139 | `--mode code:sql` |

> Friendly aliases supported on CLI: `c++` → `cpp`, `c#` → `csharp`, `react-native` → `react_native`, plus legacy mode aliases `normal` → `english:standard` and `english5k` → `english:5k`.

</details>

---

## Quick Start

Requires **Python 3.8+** and a 256-color terminal (`xterm-256color`, iTerm2, Kitty, Alacritty, Ghostty, or Windows Terminal).

### Package Managers (`uv`, `pipx`, `pip`)

```bash
# uv tool (recommended)
uv tool install taptype

# pipx
pipx install taptype

# pip
pip install taptype

# run anywhere
taptype
```

### Homebrew (macOS)

```bash
brew install rhymezip/tap/taptype
taptype
```

### From Source (macOS / Linux)

```bash
git clone https://github.com/rhymezip/TapType.git
cd TapType

python3 -m venv venv
source venv/bin/activate
pip install .
python main.py
```

Or via `make`:

```bash
make venv
source venv/bin/activate
python main.py
```

### Windows

<details>
<summary>PowerShell &amp; Command Prompt</summary>

**PowerShell:**

```powershell
git clone https://github.com/rhymezip/TapType.git
cd TapType

python -m venv venv
venv\Scripts\Activate.ps1
pip install .
python main.py
```

**Command Prompt:**

```cmd
git clone https://github.com/rhymezip/TapType.git
cd TapType

python -m venv venv
venv\Scripts\activate.bat
pip install .
python main.py
```

> `pip install .` automatically installs `windows-curses` on Windows and requires zero external packages on macOS or Linux.

</details>

### CLI Usage

```bash
python main.py                     # Open GTA-style launcher (LEARN / PRACTICE)
python -m taptype                  # Run as a Python module
python main.py --learn             # Jump straight into LEARN (00 · warmup)
python main.py --learn 01          # Jump straight into a specific drill (01..12)
python main.py --learn home        # Jump using stage aliases (warmup, fj, home, left, alt, flow)
python main.py --mode english:5k   # Skip menu → 5,186-word English speed test
python main.py --mode code         # Skip menu → code · all (581 core tokens)
python main.py --mode code:python  # Inline mode:submode selector
python main.py -m code -s swift    # Separate --mode and --submode flags
python main.py --help              # Show options and keybindings
python main.py --version           # Print version
```

---

## Upgrade, Uninstall & Cleanup

### Upgrade or Uninstall

| Method | Upgrade | Uninstall |
|---|---|---|
| `uv tool` | `uv tool upgrade taptype` | `uv tool uninstall taptype` |
| `pipx` | `pipx upgrade taptype` | `pipx uninstall taptype` |
| `pip` | `pip install --upgrade taptype` | `pip uninstall taptype` |
| Homebrew | `brew upgrade taptype` | `brew uninstall taptype && brew untap rhymezip/tap` |
| From source | `git pull && make venv` | `make uninstall` *(venv + cache)* or `make purge` *(+ `~/.config/taptype`)* |

### Clean Runtime Cache & User Data (`taptype clean`)

Run `taptype clean` **before** uninstalling to remove cached audio or user data cleanly:

```bash
taptype clean              # Remove runtime audio cache & temp WAVs (~/.cache/taptype); keeps progress & custom packs
taptype clean --progress   # Also reset Dojo progress (~/.config/taptype/progress.json)
taptype clean --all        # Remove cache + full ~/.config/taptype directory (progress + custom packs)
taptype clean --dry-run    # Preview what would be removed without deleting anything
```

Already uninstalled `taptype`? Remove remaining user data and cache in one line:

```bash
rm -rf ~/.config/taptype ~/.cache/taptype
```

---

## Controls

### Main Menu
| Key | Action |
|---|---|
| <kbd>←</kbd> / <kbd>→</kbd> / <kbd>↑</kbd> / <kbd>↓</kbd> / <kbd>Tab</kbd> | Switch between `LEARN` and `PRACTICE` |
| <kbd>Enter</kbd> / <kbd>Space</kbd> | Launch selected mode |
| <kbd>M</kbd> | Toggle NK Cream audio |
| <kbd>Q</kbd> / <kbd>Esc</kbd> / <kbd>Ctrl</kbd>+<kbd>C</kbd> | Quit |

### `LEARN` (Typing Dojo)
| Key | Action |
|---|---|
| `a`–`z`, `;`, <kbd>Space</kbd> | Start drill on first keystroke and type |
| <kbd>←</kbd> / <kbd>→</kbd> | Switch between `00 · warmup` and `01–12` drills |
| <kbd>G</kbd> | Cycle keyboard guide (`masked` → `full` → `blind`) |
| <kbd>T</kbd> | Cycle run mode (`drill` → `timed` 60s → `endless` ∞) |
| <kbd>Tab</kbd> | Restart current drill (<kbd>Enter</kbd> / <kbd>R</kbd> retry on results) |
| <kbd>Enter</kbd> | Start drill / finish `endless` session & open heatmap |
| <kbd>M</kbd> | Toggle NK Cream audio |
| <kbd>Esc</kbd> | Return to main menu |
| <kbd>Q</kbd> / <kbd>Ctrl</kbd>+<kbd>C</kbd> | Quit (`q` types normally mid-drill) |

### `PRACTICE` (Speed Test)
| Key | Action |
|---|---|
| `a`–`z` | Start timer on first keystroke and type |
| <kbd>Space</kbd> | Commit current word and advance |
| <kbd>Backspace</kbd> | Delete character in current word |
| <kbd>Ctrl</kbd>+<kbd>Backspace</kbd> / <kbd>Ctrl</kbd>+<kbd>W</kbd> | Clear current word |
| <kbd>Tab</kbd> | Restart test (<kbd>Enter</kbd> / <kbd>R</kbd> also restart on results) |
| <kbd>1</kbd> / <kbd>2</kbd> | Switch test duration (`30s` / `50s`) |
| <kbd>C</kbd> / <kbd>Shift</kbd>+<kbd>Tab</kbd> | Cycle main mode (`english` ↔ `code`; `c` also works on results) |
| <kbd>←</kbd> / <kbd>→</kbd> / <kbd>S</kbd> | Step sub-mode backward / forward (`s` also works on results) |
| <kbd>M</kbd> | Toggle NK Cream audio (`m` types normally mid-test; works on results) |
| <kbd>Esc</kbd> | Return to main menu |
| <kbd>Q</kbd> / <kbd>Ctrl</kbd>+<kbd>C</kbd> | Quit (`q` always types as input) |

> **Typing safety:** Single-key shortcuts (`G`, `T`, `C`, `S`, `M`, `Q`) use uppercase or non-word keys so lowercase typing is never intercepted mid-session.

### Scoring
- **WPM** — `(correct_chars + correct_spaces) / 5 / minutes`
- **Raw WPM** — `raw_chars / 5 / minutes` *(correct, incorrect, extra, missed, and spaces)*
- **Accuracy** — `correct_chars / total_typed_chars * 100`
- **Cadence (Dojo)** — mean inter-key latency (`ms`) and standard deviation (`±ms`)

---

## Architecture

```text
taptype/
├── .github/workflows/
│   ├── ci.yml                 # Cross-platform CI (Linux, macOS, Windows)
│   └── release.yml            # PyPI, GitHub Release, Homebrew & AUR automation
├── assets/
│   ├── hero.svg               # Serika Dark README hero banner
│   ├── menu-dojo.svg          # Launcher & borderless LEARN Dojo preview
│   ├── heatmap.svg            # Dojo results & keyboard heatmap preview
│   ├── screenshots/           # PRACTICE typing & results screenshots
│   └── sounds/                # NK Cream mechanical switch WAVs + LICENSE
├── taptype/
│   ├── __init__.py            # Package version (1.2.0)
│   ├── __main__.py            # python -m taptype entry point
│   ├── data/                  # Built-in JSON packs (practice/ & dojo/default.json)
│   ├── app.py                 # Curses TUI PRACTICE loop & WPM graph
│   ├── cli.py                 # CLI argument parser & pack subcommand router
│   ├── dojo.py                # QWERTY finger map, JSON curriculum loader, DojoSession & heatmap
│   ├── dojo_ui.py             # GTA-style menu, LEARN renderer, borderless split keyboard
│   ├── ui_common.py           # Shared curses helpers (safe_addstr, read_key, resize, small screen)
│   ├── pack_builder.py        # CLI helpers to create, validate, init, and list JSON packs
│   ├── packs.py               # JSON pack discovery, schema validation & user overrides
│   ├── progress.py            # Local JSON progress & mastery persistence
│   ├── engine.py              # TypingSession, line wrapping, scoring, mode memory
│   ├── modes.py               # 2-level TypingMode / SubMode registry & parser
│   ├── sound.py               # Polyphonic RAM mixer & platform audio backends
│   ├── theme.py               # Serika Dark 256-color palette, finger & heatmap pairs
│   └── words.py               # English pools & sequence generator (from JSON)
├── ├── tests/                     # Comprehensive unit, Dojo, progress, theme & CLI tests
├── CHANGELOG.md               # Release history
├── LICENSE                    # MIT License
├── Makefile                   # venv, dev, test, lint, typecheck, check, clean, uninstall, purge
├── PKGBUILD                   # Arch Linux AUR package recipe
├── .SRCINFO                   # Arch Linux AUR metadata
├── taptype.rb                 # Homebrew formula
├── main.py                    # Entry point (python main.py)
└── pyproject.toml             # Package metadata & tool configuration
```

---

## Custom Packs & Pack Builder

Practice vocabularies, ordered passages, and Dojo curricula are stored as JSON packs. User packs placed in `~/.config/taptype/packs/` (overridable via `TAPTYPE_PACKS_DIR`) are discovered automatically and can extend or override built-in packs.

```bash
# Build a sequential Turkish/Unicode passage pack from a .txt file
python main.py pack create notes.txt --id my_notes --mode custom --flow sequential --charset unicode_alpha

# Launch your custom practice pack directly
python main.py --mode custom:my_notes

# Generate starter templates (practice or dojo), validate, and list packs
python main.py pack init --kind dojo --id my_dojo
python main.py pack validate ~/.config/taptype/packs/dojo/my_dojo.json
python main.py pack list

# Launch a custom Dojo curriculum pack
python main.py --learn-pack my_dojo
```

---

## Development

```bash
make dev                                 # editable install with pytest, ruff, mypy
make test                                # run pytest
python -m unittest discover -s tests -v  # run stdlib unittest suite
make lint                                # run ruff
make typecheck                           # run mypy
make check                               # compile check + pytest
make clean                               # remove caches and build artifacts
```

---

## Troubleshooting

- **No sound** — Press <kbd>M</kbd> to unmute. On Linux, ensure `libpulse` (`paplay` / `pw-play`) or `aplay` is installed.
- **Lowercase `q`, `m`, `g`, `t`, `c`, or `s` types instead of triggering a shortcut** — By design, lowercase letters go straight into the active drill/word; use <kbd>Shift</kbd> (`Q`, `M`, `G`, `T`, `C`, `S`), <kbd>Esc</kbd>, or <kbd>←</kbd> / <kbd>→</kbd>.
- **Muted colors** — Check that `echo $TERM` reports a 256-color terminal (such as `xterm-256color`).
- **Terminal too small** — Resize to at least `50×16`, or press <kbd>Q</kbd> to exit.

---

## License & Attribution

- **Code** — [MIT License](LICENSE)
- **Audio** — NK Cream mechanical switch recordings in [`assets/sounds/`](assets/sounds/LICENSE) (MIT License)
