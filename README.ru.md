<p align="right">
  <a href="README.md">English</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a>
</p>

<p align="center">
  <img src="assets/hero.svg" alt="taptype — терминальное додзё слепой печати и минималистичный тест скорости" width="820" />
</p>

<p align="center">
  <strong>Терминальное додзё слепой печати и минималистичный тест скорости с нулевой задержкой.</strong><br />
  Развивайте мышечную память левой/правой руки в <code>LEARN</code> или соревнуйтесь в скорости в <code>PRACTICE</code> — 100% офлайн, без лагов браузера и без внешних зависимостей.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.2.0-323437?style=flat-square&labelColor=232528&color=e2b714" alt="Версия 1.2.0" />
  <img src="https://img.shields.io/badge/python-3.8%2B-323437?style=flat-square&labelColor=232528&color=7aa2f7" alt="Python 3.8+" />
  <img src="https://img.shields.io/badge/deps-zero%20(stdlib)-323437?style=flat-square&labelColor=232528&color=87af87" alt="Без зависимостей" />
  <img src="https://img.shields.io/badge/modes-LEARN%20%C2%B7%20PRACTICE-323437?style=flat-square&labelColor=232528&color=e2b714" alt="Режимы: LEARN и PRACTICE" />
  <img src="https://img.shields.io/badge/platform-macOS%20%C2%B7%20Linux%20%C2%B7%20Windows-323437?style=flat-square&labelColor=232528&color=45474b" alt="macOS, Linux, Windows" />
  <img src="https://img.shields.io/badge/license-MIT-323437?style=flat-square&labelColor=232528&color=45474b" alt="Лицензия MIT" />
</p>

<br />

<p align="center">
  <img src="assets/menu-dojo.svg" alt="Стартовое меню taptype в стиле GTA и режим LEARN Dojo" width="840" />
</p>
<p align="center">
  <sub>Стартовое меню в стиле GTA (<code>▶ LEARN ◀</code> / <code>PRACTICE</code>) &nbsp;·&nbsp; Режим <code>LEARN</code> с безрамочной раздельной клавиатурой и маскированием клавиш</sub>
</p>

<p align="center">
  <img src="assets/heatmap.svg" alt="Результаты Dojo: задержка по клавишам, баланс рук и тепловая карта клавиатуры" width="840" />
</p>
<p align="center">
  <sub>Телеметрия после тренировки: WPM, точность, ритм (<code>ms ±jitter</code>), баланс левой/правой руки и тепловая карта</sub>
</p>

<p align="center">
  <img src="assets/screenshots/typing.png" alt="Экран набора taptype PRACTICE" width="49%" />
  <img src="assets/screenshots/results.png" alt="Результаты и график WPM в taptype PRACTICE" width="49%" />
</p>

---

## Возможности

- **Два полноценных режима, один лаунчер** — открывайте `taptype` в стартовом меню (`▶ LEARN ◀` / `PRACTICE`) или запускайте нужный урок/тест напрямую через CLI.
- **Додзё слепой печати `LEARN`** — **полностью разблокированная** программа: **60-секундный 4-фазный `WARMUP`** + **12 целевых тренировок** (`01 f j` → `06 home row` → `07/08 left/right hand` → `11 alternation` → адаптивный `12 full flow`).
- **Чистый TUI без визуального шума** — типографика уровня `PRACTICE` + безрамочная раздельная клавиатура с режимами подсказки (`G`: `masked` / `full` / `blind`), 3 режима запуска (`T`: `drill` / `timed` / `endless`) и однострочная подсказка пальца.
- **Телеметрия и тепловая карта** — задержка по каждой клавише (`ms`), стабильность ритма (`±ms`), баланс рук, 3-звёздный рейтинг и локальное сохранение прогресса (`~/.config/taptype/progress.json`).
- **Тест скорости `PRACTICE`** — `english` (`standard` 200 слов, `5k` 5 186 слов) и `code` (15 языков программирования) с живым графиком WPM.
- **Звук механических свитчей NK Cream** — реальные MIT-семплы в RAM-микшере без задержек и без сторонних пакетов (чистый Python 3.8+ stdlib на macOS/Linux).

---

## Быстрый старт

### Пакетные менеджеры (`uv`, `pipx`, `pip`)

```bash
# uv tool (рекомендуется)
uv tool install taptype

# pipx
pipx install taptype

# pip
pip install taptype

# запуск из любой директории
taptype
```

### Homebrew (macOS)

```bash
brew install rhymezip/tap/taptype
taptype
```

### Из исходного кода (`git clone`)

```bash
git clone https://github.com/rhymezip/TapType.git
cd TapType

python3 -m venv venv
source venv/bin/activate
pip install .
python main.py
```

### Примеры CLI

```bash
python main.py                     # Стартовое меню (LEARN / PRACTICE)
python main.py --learn             # Сразу в LEARN (00 · warmup)
python main.py --learn 01          # Конкретный урок (01..12)
python main.py --learn home        # Переход по псевдониму (warmup, fj, home, left, alt, flow)
python main.py --mode english:5k   # Тест скорости (5 186 английских слов)
python main.py --mode code:python  # Тест скорости по Python
python main.py --help              # Справка и горячие клавиши
```

---

## Обновление, удаление и очистка

### Обновление и удаление

| Способ | Обновление | Удаление |
|---|---|---|
| `uv tool` | `uv tool upgrade taptype` | `uv tool uninstall taptype` |
| `pipx` | `pipx upgrade taptype` | `pipx uninstall taptype` |
| `pip` | `pip install --upgrade taptype` | `pip uninstall taptype` |
| Homebrew | `brew upgrade taptype` | `brew uninstall taptype && brew untap rhymezip/tap` |
| Из исходников | `git pull && make venv` | `make uninstall` *(venv + кэш)* или `make purge` *(+ `~/.config/taptype`)* |

### Очистка кэша и пользовательских данных (`taptype clean`)

Выполните `taptype clean` **перед** удалением, чтобы аккуратно очистить кэш или данные пользователя:

```bash
taptype clean              # Удаляет кэш аудио и временные WAV-файлы (~/.cache/taptype), сохраняя прогресс и пользовательские пакеты
taptype clean --progress   # Также сбрасывает прогресс Dojo (~/.config/taptype/progress.json)
taptype clean --all        # Удаляет кэш и весь каталог ~/.config/taptype (прогресс + пользовательские пакеты)
taptype clean --dry-run    # Показывает, что будет удалено, без фактического удаления
```

Если `taptype` уже удалён, оставшиеся данные и кэш можно удалить одной командой:

```bash
rm -rf ~/.config/taptype ~/.cache/taptype
```

---

## Лицензия

- **Код** — [MIT License](LICENSE)
- **Аудио** — записи свитчей NK Cream в [`assets/sounds/`](assets/sounds/LICENSE) (MIT License)
