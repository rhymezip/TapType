"""Dojo (LEARN) mode: QWERTY finger map, unlocked curriculum, telemetry, and heatmap."""

from __future__ import annotations

import random
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .packs import DojoPack, DojoStageSpec, get_dojo_pack
from .words import WORDS_5K, WORDS_200

ERROR_FLASH_DURATION_S: float = 0.18
TIMED_DURATION_S: float = 60.0
RUN_MODES: Tuple[str, ...] = ("drill", "timed", "endless")

WARMUP_DURATION_S: float = 60.0
WARMUP_PHASE_SECONDS: float = 15.0
WARMUP_PHASE_FOCUS_KEYS: Tuple[Tuple[str, ...], ...] = ()

LEFT_ROWS: Tuple[Tuple[str, ...], ...] = (
    ("q", "w", "e", "r", "t"),
    ("a", "s", "d", "f", "g"),
    ("z", "x", "c", "v", "b"),
)

RIGHT_ROWS: Tuple[Tuple[str, ...], ...] = (
    ("y", "u", "i", "o", "p"),
    ("h", "j", "k", "l", ";"),
    ("n", "m", ",", ".", "/"),
)

FINGER_ORDER: Tuple[str, ...] = (
    "L_PINKY",
    "L_RING",
    "L_MIDDLE",
    "L_INDEX",
    "THUMB",
    "R_INDEX",
    "R_MIDDLE",
    "R_RING",
    "R_PINKY",
)

FINGER_HEIGHTS: Dict[str, int] = {
    "L_PINKY": 2,
    "L_RING": 3,
    "L_MIDDLE": 4,
    "L_INDEX": 3,
    "THUMB": 1,
    "R_INDEX": 3,
    "R_MIDDLE": 4,
    "R_RING": 3,
    "R_PINKY": 2,
}

FINGER_LABELS: Dict[str, str] = {
    "L_PINKY": "left pinky",
    "L_RING": "left ring",
    "L_MIDDLE": "left middle",
    "L_INDEX": "left index",
    "THUMB": "thumb · space",
    "R_INDEX": "right index",
    "R_MIDDLE": "right middle",
    "R_RING": "right ring",
    "R_PINKY": "right pinky",
}

KEY_TO_FINGER: Dict[str, str] = {
    **{ch: "L_PINKY" for ch in "qaz"},
    **{ch: "L_RING" for ch in "wsx"},
    **{ch: "L_MIDDLE" for ch in "edc"},
    **{ch: "L_INDEX" for ch in "rtfgvb"},
    " ": "THUMB",
    **{ch: "R_INDEX" for ch in "yuhjnm"},
    **{ch: "R_MIDDLE" for ch in "ik,"},
    **{ch: "R_RING" for ch in "ol."},
    **{ch: "R_PINKY" for ch in "p;/"},
}

ALLOWED_DRILL_CHARS: frozenset[str] = frozenset("abcdefghijklmnopqrstuvwxyz; ")

_LEFT_SET: frozenset[str] = frozenset(ch for row in LEFT_ROWS for ch in row)
_RIGHT_SET: frozenset[str] = frozenset(ch for row in RIGHT_ROWS for ch in row)
_HOME_SET: frozenset[str] = frozenset("asdfghjkl;")
_TOP_SET: frozenset[str] = frozenset("qwertyuiop")
_BOTTOM_SET: frozenset[str] = frozenset("zxcvbnm")


def key_finger(ch: str) -> Optional[str]:
    """Return the QWERTY finger ID for `ch`, or None if unmapped."""
    if not ch:
        return None
    return KEY_TO_FINGER.get(ch.lower())


def key_hand(ch: str) -> Optional[str]:
    """Return 'left', 'right', 'thumb', or None for `ch`."""
    if not ch:
        return None
    lower = ch.lower()
    if lower == " ":
        return "thumb"
    if lower in _LEFT_SET:
        return "left"
    if lower in _RIGHT_SET:
        return "right"
    return None


def is_alternating_word(word: str) -> bool:
    """Return True if every adjacent letter pair in `word` alternates left <-> right hand."""
    if len(word) < 2:
        return False
    prev_hand = key_hand(word[0])
    if prev_hand not in ("left", "right"):
        return False
    for ch in word[1:]:
        cur_hand = key_hand(ch)
        if cur_hand not in ("left", "right") or cur_hand == prev_hand:
            return False
        prev_hand = cur_hand
    return True


@dataclass(frozen=True)
class DojoStage:
    """Single unlocked stage in the Dojo curriculum."""

    id: str
    slug: str
    title: str
    subtitle: str
    is_warmup: bool
    duration_s: Optional[float]
    target_chars: int
    focus_keys: Tuple[str, ...]
    adaptive: bool = False


DOJO_STAGES: Tuple[DojoStage, ...] = ()
_STAGE_BY_ID: Dict[str, DojoStage] = {}
_STAGE_SPECS_BY_ID: Dict[str, DojoStageSpec] = {}
_STAGE_ALIASES: Dict[str, str] = {}
_WARMUP_PHASE_LABELS: Tuple[str, ...] = ()
_STAGE_PATTERN_POOLS: Dict[str, Tuple[str, ...]] = {}
_STAGE_WORD_POOLS: Dict[str, Tuple[str, ...]] = {}
_WARMUP_PHASE_POOLS: Dict[int, Tuple[str, ...]] = {}
ACTIVE_DOJO_PACK: Optional[DojoPack] = None


def _dedupe_allowed(words: Sequence[str], *, allow_any_printable: bool = False) -> Tuple[str, ...]:
    seen: set[str] = set()
    out: List[str] = []
    for w in words:
        if not w or w in seen:
            continue
        if allow_any_printable:
            if all(ch.isprintable() and not ch.isspace() for ch in w):
                seen.add(w)
                out.append(w)
        elif all(ch in ALLOWED_DRILL_CHARS and ch != " " for ch in w):
            seen.add(w)
            out.append(w)
    return tuple(out)


_FULL_FLOW_POOL: Tuple[str, ...] = _dedupe_allowed(list(WORDS_200) + list(WORDS_5K))


def _filter_keyset_pool(
    base_words: Sequence[str],
    curated_words: Sequence[str],
    *,
    allowed_keys: str,
    required_any_keys: str = "",
    min_required_keys: str = "",
    min_required_count: int = 0,
    min_len: int = 1,
    max_len: int = 32,
) -> Tuple[str, ...]:
    allowed_set = frozenset(allowed_keys)
    req_any_set = frozenset(required_any_keys)
    min_req_set = frozenset(min_required_keys)
    candidates: List[str] = []
    for w in list(base_words) + list(curated_words):
        if not (min_len <= len(w) <= max_len):
            continue
        if allowed_set and not set(w).issubset(allowed_set):
            continue
        if req_any_set and not any(ch in req_any_set for ch in w):
            continue
        if min_req_set and min_required_count > 0:
            if sum(1 for ch in w if ch in min_req_set) < min_required_count:
                continue
        candidates.append(w)
    allow_any = bool(allowed_set - ALLOWED_DRILL_CHARS)
    return _dedupe_allowed(candidates, allow_any_printable=allow_any)


def reload_dojo(pack_id: str = "default", user_dir: Optional[Path] = None) -> DojoPack:
    """Load a Dojo curriculum pack by ID and rebuild active stage globals."""
    global ACTIVE_DOJO_PACK, DOJO_STAGES, WARMUP_DURATION_S, WARMUP_PHASE_SECONDS
    global WARMUP_PHASE_FOCUS_KEYS, _STAGE_BY_ID, _STAGE_SPECS_BY_ID, _STAGE_ALIASES
    global _WARMUP_PHASE_LABELS, _STAGE_PATTERN_POOLS, _STAGE_WORD_POOLS, _WARMUP_PHASE_POOLS

    pack = get_dojo_pack(pack_id, user_dir=user_dir)
    ACTIVE_DOJO_PACK = pack
    WARMUP_DURATION_S = pack.warmup_duration_s
    WARMUP_PHASE_SECONDS = pack.warmup_phase_seconds

    stages: List[DojoStage] = []
    specs_by_id: Dict[str, DojoStageSpec] = {}
    aliases: Dict[str, str] = {}
    pattern_pools: Dict[str, Tuple[str, ...]] = {}
    word_pools: Dict[str, Tuple[str, ...]] = {}

    for spec in pack.stages:
        stage = DojoStage(
            id=spec.id,
            slug=spec.slug,
            title=spec.title,
            subtitle=spec.subtitle,
            is_warmup=spec.is_warmup,
            duration_s=spec.duration_s,
            target_chars=spec.target_chars,
            focus_keys=spec.focus_keys,
            adaptive=spec.adaptive,
        )
        stages.append(stage)
        specs_by_id[spec.id] = spec
        aliases[spec.slug.lower().replace("-", "_").replace(" ", "_")] = spec.id
        for alias in spec.aliases:
            aliases[alias.replace("-", "_").replace(" ", "_")] = spec.id

        if spec.generator == "pattern_pool":
            pattern_pools[spec.id] = spec.patterns
        elif spec.generator == "keyset_filter":
            word_pools[spec.id] = _filter_keyset_pool(
                WORDS_5K,
                spec.curated_words,
                allowed_keys=spec.allowed_keys,
                required_any_keys=spec.required_any_keys,
                min_required_keys=spec.min_required_keys,
                min_required_count=spec.min_required_count,
                min_len=spec.min_len,
                max_len=spec.max_len,
            )
        elif spec.generator == "alternating":
            word_pools[spec.id] = _dedupe_allowed(
                [
                    w
                    for w in WORDS_5K
                    if spec.min_len <= len(w) <= spec.max_len and is_alternating_word(w)
                ]
            )
        elif spec.generator == "custom_text":
            word_pools[spec.id] = spec.custom_words

    warmup_labels: List[str] = []
    warmup_focus: List[Tuple[str, ...]] = []
    warmup_pools: Dict[int, Tuple[str, ...]] = {}
    for idx, phase in enumerate(pack.warmup_phases):
        warmup_labels.append(phase.label)
        warmup_focus.append(phase.focus_keys)
        if phase.source_stage and phase.source_stage in pattern_pools:
            warmup_pools[idx] = pattern_pools[phase.source_stage]
        elif phase.source_stage and phase.source_stage in word_pools:
            warmup_pools[idx] = word_pools[phase.source_stage]
        elif phase.generator == "keyset_filter":
            pool = _filter_keyset_pool(
                WORDS_5K,
                (),
                allowed_keys=phase.allowed_keys,
                required_any_keys=phase.required_any_keys,
                min_len=phase.min_len,
                max_len=phase.max_len,
            )
            if not pool and phase.fallback_stage:
                pool = word_pools.get(phase.fallback_stage, ())
            warmup_pools[idx] = pool
        elif phase.source_practice:
            warmup_pools[idx] = WORDS_200

    DOJO_STAGES = tuple(stages)
    _STAGE_BY_ID = {s.id: s for s in DOJO_STAGES}
    _STAGE_SPECS_BY_ID = specs_by_id
    _STAGE_ALIASES = aliases
    _WARMUP_PHASE_LABELS = tuple(warmup_labels) or ("1/1 · warmup",)
    WARMUP_PHASE_FOCUS_KEYS = tuple(warmup_focus) or (tuple("asdfghjkl;"),)
    _STAGE_PATTERN_POOLS = pattern_pools
    _STAGE_WORD_POOLS = word_pools
    _WARMUP_PHASE_POOLS = warmup_pools
    return pack


def set_active_dojo_pack(pack_id: str, user_dir: Optional[Path] = None) -> DojoPack:
    """Activate a Dojo curriculum pack by ID."""
    return reload_dojo(pack_id=pack_id, user_dir=user_dir)


reload_dojo("default")


def get_stage(spec: str) -> DojoStage:
    """Resolve a stage ID ('00'..'12', '0'..'12') or slug alias to a DojoStage."""
    norm = spec.strip().lower()
    if not norm:
        raise ValueError("Stage specifier cannot be empty.")
    if norm in _STAGE_BY_ID:
        return _STAGE_BY_ID[norm]
    if norm.isdigit():
        padded = f"{int(norm):02d}"
        if padded in _STAGE_BY_ID:
            return _STAGE_BY_ID[padded]
    alias_id = _STAGE_ALIASES.get(norm.replace("-", "_").replace(" ", "_"))
    if alias_id is not None:
        return _STAGE_BY_ID[alias_id]
    valid = ", ".join(f"{s.id} ({s.slug})" for s in DOJO_STAGES)
    raise ValueError(f"Unknown Dojo stage {spec!r}. Valid stages: {valid}")


def step_stage(stage_id: str, delta: int = 1) -> DojoStage:
    """Step forward or backward through all unlocked Dojo stages with wraparound."""
    current = get_stage(stage_id)
    idx = DOJO_STAGES.index(current)
    return DOJO_STAGES[(idx + delta) % len(DOJO_STAGES)]


def warmup_phase_for_elapsed(elapsed: float) -> Tuple[int, str]:
    """Return (phase_index, label) for a given elapsed time in 00 · WARMUP."""
    count = len(_WARMUP_PHASE_LABELS)
    if count <= 1 or WARMUP_PHASE_SECONDS <= 0:
        return 0, _WARMUP_PHASE_LABELS[0]
    idx = min(count - 1, max(0, int(elapsed // WARMUP_PHASE_SECONDS)))
    return idx, _WARMUP_PHASE_LABELS[idx]


def warmup_focus_keys(phase_idx: int) -> Tuple[str, ...]:
    """Return the active focus keys for warmup phase index."""
    clamped = max(0, min(len(WARMUP_PHASE_FOCUS_KEYS) - 1, phase_idx))
    return WARMUP_PHASE_FOCUS_KEYS[clamped]


def next_run_mode(stage: DojoStage, current_mode: str) -> str:
    """Cycle run mode for `stage`: timed <-> endless for warmup, drill -> timed -> endless."""
    if stage.is_warmup:
        return "endless" if current_mode == "timed" else "timed"
    order = RUN_MODES
    if current_mode not in order:
        return "drill"
    return order[(order.index(current_mode) + 1) % len(order)]


def _generate_tokens_to_length(
    pool: Sequence[str],
    min_chars: int,
    rng: random.Random,
    weights: Optional[Sequence[float]] = None,
) -> str:
    """Build a space-separated string of at least `min_chars` characters from `pool`."""
    if not pool:
        return "fj jf " * max(1, min_chars // 6)
    tokens: List[str] = []
    total = 0
    prev = ""
    while total < min_chars:
        if weights is not None:
            word = rng.choices(pool, weights=weights, k=1)[0]
        else:
            word = rng.choice(pool)
        if len(pool) > 1 and word == prev:
            continue
        tokens.append(word)
        total += len(word) + (1 if len(tokens) > 1 else 0)
        prev = word
    return " ".join(tokens)


def generate_stage_text(
    stage_id: str,
    min_chars: int,
    rng: random.Random,
    *,
    warmup_phase: int = 0,
    weak_keys: Optional[frozenset[str]] = None,
) -> str:
    """Generate clean drill text for `stage_id`."""
    sid = get_stage(stage_id).id
    spec = _STAGE_SPECS_BY_ID[sid]
    if spec.generator == "warmup":
        clamped = max(0, min(max(0, len(_WARMUP_PHASE_LABELS) - 1), warmup_phase))
        pool: Sequence[str] = _WARMUP_PHASE_POOLS.get(clamped, WORDS_200)
        return _generate_tokens_to_length(pool, min_chars, rng)

    if spec.generator == "pattern_pool":
        return _generate_tokens_to_length(_STAGE_PATTERN_POOLS.get(sid, ()), min_chars, rng)

    if spec.generator in ("keyset_filter", "alternating", "custom_text"):
        return _generate_tokens_to_length(_STAGE_WORD_POOLS.get(sid, ()), min_chars, rng)

    # full_flow (supports adaptive weighting toward weak keys)
    pool = _FULL_FLOW_POOL
    if weak_keys:
        weights = [4.0 if any(ch in weak_keys for ch in word) else 1.0 for word in pool]
        return _generate_tokens_to_length(pool, min_chars, rng, weights=weights)
    return _generate_tokens_to_length(pool, min_chars, rng)


# --- Telemetry, Heatmap & Session State --------------------------------------


@dataclass
class KeyStats:
    """Per-key accuracy and latency accumulator within a Dojo session."""

    hits: int = 0
    misses: int = 0
    latencies_ms: List[float] = field(default_factory=list)

    @property
    def attempts(self) -> int:
        return self.hits + self.misses

    @property
    def error_rate(self) -> float:
        total = self.attempts
        return (self.misses / total) if total > 0 else 0.0

    @property
    def avg_latency_ms(self) -> float:
        if not self.latencies_ms:
            return 0.0
        return sum(self.latencies_ms) / len(self.latencies_ms)


@dataclass(frozen=True)
class DojoResult:
    """Final telemetry snapshot for a completed Dojo drill or warmup."""

    stage_id: str
    stage_title: str
    accuracy: float
    wpm: int
    avg_latency_ms: float
    cadence_jitter_ms: float
    left_pct: float
    right_pct: float
    stars: int
    correct_keystrokes: int
    error_keystrokes: int
    elapsed: float
    heatmap: Dict[str, str]
    per_key: Dict[str, Tuple[int, int, float]]


def compute_stars(accuracy: float, wpm: int, correct_keystrokes: int) -> int:
    """Compute 0..3 star rating from accuracy and WPM."""
    if correct_keystrokes <= 0:
        return 0
    if accuracy >= 96.0 and wpm >= 30:
        return 3
    if accuracy >= 90.0 and wpm >= 18:
        return 2
    return 1


@dataclass
class DojoSession:
    """Character-level zero-latency typing drill session."""

    stage_id: str = "00"
    seed: Optional[int] = None
    run_mode: Optional[str] = None
    stage: DojoStage = field(init=False)
    text: str = field(default="", init=False)
    pos: int = field(default=0, init=False)
    history_errors: List[bool] = field(default_factory=list, init=False)
    started: bool = field(default=False, init=False)
    finished: bool = field(default=False, init=False)
    start_time: float = field(default=0.0, init=False)
    elapsed: float = field(default=0.0, init=False)
    remaining: float = field(default=0.0, init=False)
    last_key_time: Optional[float] = field(default=None, init=False)
    total_keystrokes: int = field(default=0, init=False)
    correct_keystrokes: int = field(default=0, init=False)
    error_keystrokes: int = field(default=0, init=False)
    left_hits: int = field(default=0, init=False)
    right_hits: int = field(default=0, init=False)
    all_latencies_ms: List[float] = field(default_factory=list, init=False)
    key_stats: Dict[str, KeyStats] = field(default_factory=dict, init=False)
    last_error_key: Optional[str] = field(default=None, init=False)
    error_flash_until: float = field(default=0.0, init=False)
    warmup_phase: int = field(default=0, init=False)
    _current_pos_had_error: bool = field(default=False, init=False, repr=False)
    _rng: random.Random = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.reset(self.stage_id, seed=self.seed, run_mode=self.run_mode)

    def reset(
        self,
        new_stage_id: Optional[str] = None,
        seed: Optional[int] = None,
        run_mode: Optional[str] = None,
    ) -> None:
        """Reset session state, optionally switching to `new_stage_id` or `run_mode`."""
        if new_stage_id is not None:
            self.stage_id = get_stage(new_stage_id).id
        self.stage = get_stage(self.stage_id)
        if seed is not None:
            self.seed = seed
        self._rng = random.Random(self.seed)

        if run_mode is not None:
            resolved_mode = run_mode
        elif new_stage_id is not None:
            resolved_mode = "timed" if self.stage.is_warmup else "drill"
        elif self.run_mode in RUN_MODES:
            resolved_mode = self.run_mode
        else:
            resolved_mode = "timed" if self.stage.is_warmup else "drill"

        if resolved_mode not in RUN_MODES:
            resolved_mode = "timed" if self.stage.is_warmup else "drill"
        if self.stage.is_warmup and resolved_mode == "drill":
            resolved_mode = "timed"
        self.run_mode = resolved_mode

        self.pos = 0
        self.history_errors = []
        self.started = False
        self.finished = False
        self.start_time = 0.0
        self.elapsed = 0.0
        self.remaining = TIMED_DURATION_S if self.run_mode == "timed" else 0.0
        self.last_key_time = None
        self.total_keystrokes = 0
        self.correct_keystrokes = 0
        self.error_keystrokes = 0
        self.left_hits = 0
        self.right_hits = 0
        self.all_latencies_ms = []
        self.key_stats = {}
        self.last_error_key = None
        self.error_flash_until = 0.0
        self.warmup_phase = 0
        self._current_pos_had_error = False

        if self.stage.is_warmup:
            self.text = generate_stage_text("00", 120, self._rng, warmup_phase=0)
        elif self.run_mode in ("timed", "endless"):
            self.text = generate_stage_text(self.stage.id, 120, self._rng)
        elif self.stage.adaptive:
            self.text = generate_stage_text(self.stage.id, 45, self._rng)
        else:
            self.text = generate_stage_text(self.stage.id, self.stage.target_chars, self._rng)

    @property
    def active_focus_keys(self) -> Tuple[str, ...]:
        """Return the keys that should be visible in masked guide mode."""
        if self.stage.is_warmup:
            return warmup_focus_keys(self.warmup_phase)
        return self.stage.focus_keys

    @property
    def current_char(self) -> Optional[str]:
        """Target character at the active cursor position, or None if finished."""
        if self.finished or self.pos >= len(self.text):
            return None
        return self.text[self.pos]

    @property
    def next_char(self) -> Optional[str]:
        """Lookahead character immediately after the active character."""
        if self.finished or self.pos + 1 >= len(self.text):
            return None
        return self.text[self.pos + 1]

    @property
    def current_finger(self) -> Optional[str]:
        """Finger ID assigned to `current_char`."""
        ch = self.current_char
        return key_finger(ch) if ch is not None else None

    @property
    def next_finger(self) -> Optional[str]:
        """Finger ID assigned to `next_char`."""
        ch = self.next_char
        return key_finger(ch) if ch is not None else None

    @property
    def progress_ratio(self) -> float:
        """Completion ratio in [0.0, 1.0]."""
        if self.finished:
            return 1.0
        if self.run_mode == "timed":
            return min(1.0, max(0.0, self.elapsed / TIMED_DURATION_S))
        if self.run_mode == "endless":
            return 0.0
        denom = max(1, len(self.text))
        return min(1.0, max(0.0, self.pos / denom))

    def start(self, now: float) -> None:
        """Explicitly start the session clock (idempotent)."""
        if not self.started and not self.finished:
            self.started = True
            self.start_time = now
            self.elapsed = 0.0
            if self.run_mode == "timed":
                self.remaining = TIMED_DURATION_S

    def finish_now(self, now: float) -> bool:
        """Finish an active session immediately (used to view results in endless mode)."""
        if not self.started or self.finished:
            return False
        self.elapsed = max(0.1, now - self.start_time)
        self.finished = True
        self.last_error_key = None
        self.error_flash_until = 0.0
        return True

    def _weak_keys(self) -> frozenset[str]:
        """Return keys showing high error rate or slow average latency so far."""
        if not self.all_latencies_ms:
            median = 200.0
        else:
            median = statistics.median(self.all_latencies_ms)
        threshold = max(200.0, median * 1.2)
        weak: set[str] = set()
        for ch, st in self.key_stats.items():
            if ch == " ":
                continue
            if st.misses > 0 or (st.latencies_ms and st.avg_latency_ms > threshold):
                weak.add(ch)
        return frozenset(weak)

    def _maybe_replenish(self) -> None:
        """Top up text buffer for timed, endless, warmup, or adaptive full-flow stages."""
        if self.run_mode in ("timed", "endless") or self.stage.is_warmup:
            if len(self.text) - self.pos < 50:
                weak = self._weak_keys() if self.stage.adaptive else None
                more = generate_stage_text(
                    self.stage.id,
                    80,
                    self._rng,
                    warmup_phase=self.warmup_phase,
                    weak_keys=weak,
                )
                self.text = f"{self.text} {more}"
        elif self.stage.adaptive:
            if len(self.text) < self.stage.target_chars and len(self.text) - self.pos < 25:
                need = min(40, self.stage.target_chars - len(self.text))
                more = generate_stage_text(
                    self.stage.id, max(12, need), self._rng, weak_keys=self._weak_keys()
                )
                self.text = f"{self.text} {more}"

    def type_char(self, ch: str, now: float) -> Tuple[bool, bool]:
        """Process a single character press. Returns (accepted, is_correct)."""
        target = self.current_char
        if self.finished or target is None or not ch or len(ch) != 1:
            return False, False

        self.start(now)
        self.total_keystrokes += 1
        stats = self.key_stats.setdefault(target, KeyStats())

        if ch == target:
            if self.last_key_time is not None:
                delta_ms = max(15.0, min(2000.0, (now - self.last_key_time) * 1000.0))
                self.all_latencies_ms.append(delta_ms)
                stats.latencies_ms.append(delta_ms)
            self.last_key_time = now
            stats.hits += 1
            self.correct_keystrokes += 1

            hand = key_hand(target)
            if hand == "left":
                self.left_hits += 1
            elif hand == "right":
                self.right_hits += 1

            self.last_error_key = None
            self.error_flash_until = 0.0
            self.history_errors.append(self._current_pos_had_error)
            self._current_pos_had_error = False
            self.pos += 1
            self._maybe_replenish()

            if self.run_mode == "drill" and self.pos >= len(self.text):
                self.elapsed = max(0.1, now - self.start_time)
                self.finished = True
            return True, True

        self.error_keystrokes += 1
        stats.misses += 1
        self._current_pos_had_error = True
        self.last_error_key = ch.lower()
        self.error_flash_until = now + ERROR_FLASH_DURATION_S
        return True, False

    def tick(self, now: float) -> bool:
        """Advance clock, warmup phase transitions, and error-flash expiry."""
        changed = False
        if self.error_flash_until > 0.0 and now >= self.error_flash_until:
            self.error_flash_until = 0.0
            self.last_error_key = None
            changed = True

        if not self.started or self.finished:
            return changed

        prev_elapsed_sec = int(self.elapsed)
        self.elapsed = max(0.0, now - self.start_time)

        if self.stage.is_warmup:
            new_phase, _ = warmup_phase_for_elapsed(self.elapsed)
            if new_phase != self.warmup_phase:
                self.warmup_phase = new_phase
                # Splice new phase text right after the current/next word boundary.
                cut = self.text.find(" ", self.pos)
                if cut == -1 or cut - self.pos > 12:
                    cut = min(len(self.text), self.pos + 8)
                prefix = self.text[:cut].rstrip()
                tail = generate_stage_text("00", 100, self._rng, warmup_phase=new_phase)
                self.text = f"{prefix} {tail}" if prefix else tail
                changed = True

        if self.run_mode == "endless":
            if int(self.elapsed) != prev_elapsed_sec:
                changed = True
            return changed

        if self.run_mode != "timed":
            return changed

        prev_sec = max(0, int(self.remaining + 0.999999))
        self.remaining = max(0.0, TIMED_DURATION_S - self.elapsed)
        new_sec = max(0, int(self.remaining + 0.999999))
        if new_sec != prev_sec:
            changed = True

        if self.remaining <= 0.0:
            self.elapsed = TIMED_DURATION_S
            self.remaining = 0.0
            self.finished = True
            changed = True

        return changed

    def live_metrics(self) -> Tuple[float, int, float, float, float, float]:
        """Return (accuracy_pct, wpm, avg_latency_ms, cadence_jitter_ms, left_pct, right_pct)."""
        acc = (
            (self.correct_keystrokes / self.total_keystrokes * 100.0)
            if self.total_keystrokes > 0
            else 100.0
        )
        if self.started and self.correct_keystrokes > 0:
            mins = max(self.elapsed, 0.25) / 60.0
            wpm = max(0, round(self.correct_keystrokes / 5.0 / mins))
        else:
            wpm = 0

        if self.all_latencies_ms:
            avg_lat = sum(self.all_latencies_ms) / len(self.all_latencies_ms)
            jitter = (
                statistics.pstdev(self.all_latencies_ms)
                if len(self.all_latencies_ms) >= 2
                else 0.0
            )
        else:
            avg_lat = 0.0
            jitter = 0.0

        lr_total = self.left_hits + self.right_hits
        if lr_total > 0:
            left_pct = self.left_hits / lr_total * 100.0
            right_pct = 100.0 - left_pct
        else:
            left_pct = 50.0
            right_pct = 50.0

        return (
            round(acc, 1),
            wpm,
            round(avg_lat, 1),
            round(jitter, 1),
            round(left_pct, 1),
            round(right_pct, 1),
        )

    def compute_heatmap(self) -> Dict[str, str]:
        """Classify each practiced key as 'good', 'slow', or 'bad'."""
        median_ms = statistics.median(self.all_latencies_ms) if self.all_latencies_ms else 200.0
        slow_threshold = max(220.0, median_ms * 1.25)
        heatmap: Dict[str, str] = {}
        for ch, st in self.key_stats.items():
            if ch == " " or st.attempts == 0:
                continue
            if st.error_rate > 0.15 or (st.misses >= 2 and st.error_rate > 0.10):
                heatmap[ch] = "bad"
            elif st.latencies_ms and st.avg_latency_ms > slow_threshold:
                heatmap[ch] = "slow"
            else:
                heatmap[ch] = "good"
        return heatmap

    def final_result(self) -> DojoResult:
        """Build an immutable `DojoResult` snapshot for the current session."""
        acc, wpm, avg_lat, jitter, left_pct, right_pct = self.live_metrics()
        stars = compute_stars(acc, wpm, self.correct_keystrokes)
        per_key: Dict[str, Tuple[int, int, float]] = {
            ch: (st.hits, st.misses, round(st.avg_latency_ms, 1))
            for ch, st in self.key_stats.items()
            if ch != " " and st.attempts > 0
        }
        return DojoResult(
            stage_id=self.stage.id,
            stage_title=self.stage.title,
            accuracy=acc,
            wpm=wpm,
            avg_latency_ms=avg_lat,
            cadence_jitter_ms=jitter,
            left_pct=left_pct,
            right_pct=right_pct,
            stars=stars,
            correct_keystrokes=self.correct_keystrokes,
            error_keystrokes=self.error_keystrokes,
            elapsed=round(self.elapsed, 2),
            heatmap=self.compute_heatmap(),
            per_key=per_key,
        )
