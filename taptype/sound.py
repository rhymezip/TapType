"""Low-latency mechanical keyboard audio via modal synthesis and per-key variants."""

from __future__ import annotations

import atexit
import ctypes
import math
import os
import queue
import random
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave
from array import array
from pathlib import Path
from typing import Any

_SAMPLE_RATE = 44100
_CLICK_DURATION_S = 0.060
_MIN_VALID_WAV_BYTES = 100
_QUEUE_MAXSIZE = 32
_PLAY_TIMEOUT_S = 1.0
_MAX_MAC_PROCS = 6
_MIN_CLICK_INTERVAL_S = 0.0
_KEY_VARIANT_COUNT = 5
_AQ_FRAMES = 1024
_AQ_BYTES = _AQ_FRAMES * 2
_AQ_BUFFERS = 3
_AQ_MAX_VOICES = 8
_AQ_IDLE_BLOCKS = 10
_AQ_STALL_TIMEOUT_S = 0.5

_state_lock = threading.Lock()
_muted = False
_click_path: str | None = None
_variant_paths: dict[str, str] = {}
_last_variant: str | None = None
_last_click_at: float = 0.0
_initialized = False

# Shared polyphonic PCM mixer state (used by macOS AudioQueue & Linux PulseAudio)
_mixer_lock = threading.Lock()
_pcm_cache: dict[str, array] = {}
_wav_bytes_cache: dict[str, bytes] = {}
_mixer_voices: list[list[Any]] = []  # [[array('h'), offset], ...]

# macOS AudioQueue polyphonic mixer (primary) + afplay pool (fallback)
_mac_lock = threading.Lock()
_aq_inited = False
_aq_ready = False
_aq_paused = False
_aq_silent_blocks = 0
_aq_last_cb_at: float = 0.0
_aq_thread: threading.Thread | None = None
_aq_runloop: Any = None
_aq_cf: Any = None
_aq_at: Any = None
_aq_ref: Any = None
_aq_cb_ref: Any = None
_mac_procs: list[subprocess.Popen[bytes]] = []
_mac_closing: list[subprocess.Popen[bytes]] = []
_afplay_checked = False
_afplay_path: str | None = None

# Linux persistent PulseAudio stream state
_pulse_lock = threading.Lock()
_pulse_inited = False
_pulse_ready = False
_pulse_stop = threading.Event()
_pulse_thread: threading.Thread | None = None

# Fallback queued player state (protected by _worker_lock)
_worker_lock = threading.Lock()
_queue: queue.Queue[str | None] | None = None
_worker_thread: threading.Thread | None = None
_linux_player_checked = False
_linux_player_cmd: list[str] | None = None


class _Biquad:
    """Lightweight Direct Form I biquad filter for modal synthesis."""

    __slots__ = ("b0", "b1", "b2", "a1", "a2", "x1", "x2", "y1", "y2")

    def __init__(self, b0: float, b1: float, b2: float, a0: float, a1: float, a2: float) -> None:
        inv_a0 = 1.0 / a0
        self.b0 = b0 * inv_a0
        self.b1 = b1 * inv_a0
        self.b2 = b2 * inv_a0
        self.a1 = a1 * inv_a0
        self.a2 = a2 * inv_a0
        self.x1 = 0.0
        self.x2 = 0.0
        self.y1 = 0.0
        self.y2 = 0.0

    @classmethod
    def bandpass(cls, fc: float, q: float, sr: int = _SAMPLE_RATE) -> _Biquad:
        """Create a constant-0dB-peak bandpass resonator."""
        w0 = 2.0 * math.pi * fc / sr
        sin_w0 = math.sin(w0)
        cos_w0 = math.cos(w0)
        alpha = sin_w0 / (2.0 * q)
        return cls(alpha, 0.0, -alpha, 1.0 + alpha, -2.0 * cos_w0, 1.0 - alpha)

    @classmethod
    def lowpass(cls, fc: float, q: float = 0.7071, sr: int = _SAMPLE_RATE) -> _Biquad:
        """Create a 2-pole Butterworth-style lowpass filter."""
        w0 = 2.0 * math.pi * fc / sr
        sin_w0 = math.sin(w0)
        cos_w0 = math.cos(w0)
        alpha = sin_w0 / (2.0 * q)
        one_minus_cos = 1.0 - cos_w0
        return cls(
            one_minus_cos * 0.5,
            one_minus_cos,
            one_minus_cos * 0.5,
            1.0 + alpha,
            -2.0 * cos_w0,
            1.0 - alpha,
        )

    def process(self, x: float) -> float:
        """Filter a single sample."""
        y = (
            self.b0 * x
            + self.b1 * self.x1
            + self.b2 * self.x2
            - self.a1 * self.y1
            - self.a2 * self.y2
        )
        self.x2 = self.x1
        self.x1 = x
        self.y2 = self.y1
        self.y1 = y
        return y


def is_muted() -> bool:
    """Return whether audio playback is currently muted."""
    with _state_lock:
        return _muted


def toggle_mute() -> bool:
    """Toggle mute state and return the new mute status."""
    global _muted
    with _state_lock:
        _muted = not _muted
        return _muted


def set_mute(v: bool) -> None:
    """Set mute state explicitly."""
    global _muted
    with _state_lock:
        _muted = bool(v)


def _is_valid_wav(path: Path) -> bool:
    """Return True if ``path`` exists and looks like a non-empty WAV file."""
    try:
        return path.is_file() and path.stat().st_size >= _MIN_VALID_WAV_BYTES
    except OSError:
        return False


def _bundled_sounds_dir() -> Path | None:
    """Return the bundled ``assets/sounds`` directory from wheel or source checkout."""
    pkg_dir = Path(__file__).resolve().parent
    for sounds_dir in (
        pkg_dir / "assets" / "sounds",
        pkg_dir.parent / "assets" / "sounds",
    ):
        try:
            if sounds_dir.is_dir() and any(
                _is_valid_wav(sounds_dir / name)
                for name in ("key_0.wav", "space.wav", "backspace.wav", "enter.wav")
            ):
                return sounds_dir
        except OSError:
            continue
    return None


def _writable_cache_dir() -> Path:
    """Return a writable cache directory for synthesized fallback WAVs."""
    for cache_dir in (
        Path.home() / ".cache" / "taptype",
        Path(tempfile.gettempdir()) / "taptype_sounds",
    ):
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            if os.access(cache_dir, os.W_OK):
                return cache_dir
        except OSError:
            continue
    return Path(tempfile.gettempdir())


def _asset_path() -> Path:
    """Return a readable or writable path for the primary click WAV."""
    bundled = _bundled_sounds_dir()
    if bundled is not None:
        for name in ("key_0.wav", "space.wav", "enter.wav", "backspace.wav"):
            candidate = bundled / name
            if _is_valid_wav(candidate):
                return candidate

    pkg_dir = Path(__file__).resolve().parent
    existing_candidates = (
        pkg_dir / "assets" / "click.wav",
        pkg_dir.parent / "assets" / "click.wav",
        Path.home() / ".cache" / "taptype" / "click.wav",
        Path(tempfile.gettempdir()) / "taptype_click.wav",
    )
    for path in existing_candidates:
        if _is_valid_wav(path):
            return path
    return _writable_cache_dir() / "click.wav"


def _synthesize_click(
    path: Path,
    *,
    seed: int = 101,
    case_hz: float = 280.0,
    body_hz: float = 880.0,
    cap_hz: float = 2050.0,
    lpf_hz: float = 2950.0,
    keyup_s: float = 0.031,
    duration_s: float = _CLICK_DURATION_S,
) -> bool:
    """Synthesize a physically modeled creamy mechanical switch WAV atomically.

    Feeds a short shaped stem-impact excitation into 3 parallel damped bandpass
    resonators (case/plate thock, housing body, PBT keycap), adds a damped
    micro-weight thump and subtle keyup return impulse, attenuates harsh highs
    with a 24dB/oct lowpass, and levels RMS/peak amplitude consistently.
    """
    n_samples = int(_SAMPLE_RATE * duration_s)
    rng = random.Random(seed)

    # 3 parallel modal bandpass resonators
    res_case = _Biquad.bandpass(case_hz, q=5.2)
    res_body = _Biquad.bandpass(body_hz, q=4.5)
    res_cap = _Biquad.bandpass(cap_hz, q=3.8)
    # 24dB/oct lowpass (2 cascaded 2-pole stages) to remove harsh highs
    lpf1 = _Biquad.lowpass(lpf_hz, q=0.7071)
    lpf2 = _Biquad.lowpass(lpf_hz, q=0.7071)

    exc_dur = 0.0030
    keyup_dur = 0.0024
    fade_in_s = 0.0008
    fade_out_s = 0.0050

    buf: list[float] = [0.0] * n_samples
    phase = 0.0
    sq_sum = 0.0
    peak = 0.0

    for i in range(n_samples):
        t = i / _SAMPLE_RATE
        white = rng.uniform(-1.0, 1.0)

        # Stem bottoming-out excitation + quieter keyup top-out impulse
        exc = 0.0
        if t < exc_dur:
            exc = white * math.sin(math.pi * t / exc_dur)
        elif keyup_s <= t < keyup_s + keyup_dur:
            tu = t - keyup_s
            exc = white * math.sin(math.pi * tu / keyup_dur) * 0.23

        # Parallel modal resonators with distinct natural damping
        m_case = res_case.process(exc) * math.exp(-t * 48.0) * 1.35
        m_body = res_body.process(exc) * math.exp(-t * 82.0) * 0.50
        m_cap = res_cap.process(exc) * math.exp(-t * 170.0) * 0.22

        # Micro-weight membrane thump (~260 Hz -> 105 Hz over ~12ms)
        inst_hz = 105.0 + 155.0 * math.exp(-t * 190.0)
        phase += 2.0 * math.pi * inst_hz / _SAMPLE_RATE
        weight = math.sin(phase) * math.exp(-t * 210.0) * 0.18

        raw = m_case + m_body + m_cap + weight
        filtered = lpf2.process(lpf1.process(raw))

        # Smooth fade-in and fade-out
        env_in = min(1.0, t / fade_in_s) if t < fade_in_s else 1.0
        env_out = min(1.0, max(0.0, (duration_s - t) / fade_out_s))
        val = filtered * env_in * env_out

        buf[i] = val
        sq_sum += val * val
        av = abs(val)
        if av > peak:
            peak = av

    # Consistent RMS/peak leveling across all key variants
    rms = math.sqrt(sq_sum / n_samples) if n_samples else 0.0
    gain = 0.085 / rms if rms > 1e-6 else 1.0
    if peak * gain > 0.55:
        gain = 0.55 / peak

    frames = bytearray()
    for val in buf:
        sample = max(-1.0, min(1.0, val * gain))
        frames += struct.pack("<h", int(sample * 32767))

    tmp_path: str | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=str(path.parent),
            prefix=".click_",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = tmp_file.name
        with wave.open(tmp_path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(_SAMPLE_RATE)
            wf.writeframes(bytes(frames))
        os.replace(tmp_path, path)
        return True
    except (OSError, wave.Error):
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        return False


def _ensure_variants(base_path: Path) -> dict[str, str]:
    """Ensure 5 letter variants plus space, backspace, and enter WAVs exist."""
    bundled_dir = _bundled_sounds_dir()
    if bundled_dir is not None:
        sounds_dir = bundled_dir
    elif base_path.parent.name == "sounds":
        sounds_dir = base_path.parent
    else:
        sounds_dir = base_path.parent / "sounds"
    specs: dict[str, dict[str, float | int]] = {
        "space": {
            "seed": 501,
            "case_hz": 165.0,
            "body_hz": 680.0,
            "cap_hz": 1750.0,
            "lpf_hz": 2650.0,
            "keyup_s": 0.034,
            "duration_s": 0.064,
        },
        "backspace": {
            "seed": 502,
            "case_hz": 310.0,
            "body_hz": 960.0,
            "cap_hz": 2200.0,
            "lpf_hz": 3100.0,
            "keyup_s": 0.029,
            "duration_s": 0.058,
        },
        "enter": {
            "seed": 503,
            "case_hz": 270.0,
            "body_hz": 860.0,
            "cap_hz": 2050.0,
            "lpf_hz": 2950.0,
            "keyup_s": 0.030,
            "duration_s": 0.060,
        },
    }
    for idx in range(_KEY_VARIANT_COUNT):
        specs[f"key_{idx}"] = {
            "seed": 600 + idx * 23,
            "case_hz": 240.0 + idx * 9.5,
            "body_hz": 790.0 + (idx % 5) * 55.0,
            "cap_hz": 1880.0 + (idx % 4) * 110.0,
            "lpf_hz": 2850.0 + (idx % 3) * 100.0,
            "keyup_s": 0.028 + (idx % 4) * 0.002,
            "duration_s": 0.060,
        }

    fallback_dir: Path | None = None
    paths: dict[str, str] = {}
    for name, params in specs.items():
        vpath = sounds_dir / f"{name}.wav"
        if _is_valid_wav(vpath):
            paths[name] = str(vpath)
            continue

        target = vpath
        if not _synthesize_click(
            target,
            seed=int(params["seed"]),
            case_hz=float(params["case_hz"]),
            body_hz=float(params["body_hz"]),
            cap_hz=float(params["cap_hz"]),
            lpf_hz=float(params["lpf_hz"]),
            keyup_s=float(params["keyup_s"]),
            duration_s=float(params["duration_s"]),
        ):
            if fallback_dir is None:
                fallback_dir = _writable_cache_dir() / "sounds"
            target = fallback_dir / f"{name}.wav"
            if not _is_valid_wav(target):
                _synthesize_click(
                    target,
                    seed=int(params["seed"]),
                    case_hz=float(params["case_hz"]),
                    body_hz=float(params["body_hz"]),
                    cap_hz=float(params["cap_hz"]),
                    lpf_hz=float(params["lpf_hz"]),
                    keyup_s=float(params["keyup_s"]),
                    duration_s=float(params["duration_s"]),
                )
        if _is_valid_wav(target):
            paths[name] = str(target)
    return paths


def ensure_sound() -> str | None:
    """Ensure the primary click WAV and per-key variants exist, returning the primary path."""
    global _click_path, _variant_paths, _initialized
    with _state_lock:
        if _initialized and _click_path and os.path.exists(_click_path):
            return _click_path
        path = _asset_path()
        try:
            needs_synth = not path.exists() or path.stat().st_size < _MIN_VALID_WAV_BYTES
        except OSError:
            needs_synth = True
        if needs_synth:
            _synthesize_click(path)
        _click_path = str(path) if path.exists() else None
        if _click_path is not None:
            _variant_paths = _ensure_variants(path)
        _initialized = True
        cached_click = _click_path
        cached_variants = dict(_variant_paths)

    all_paths = [cached_click, *cached_variants.values()] if cached_click is not None else []
    if all_paths:
        _preload_audio_buffers(all_paths)
        if sys.platform == "darwin":
            _aq_init(all_paths)
        elif sys.platform.startswith("linux"):
            _pulse_init()
    return cached_click


def _resolve_key_sound(key: str | None, fallback_path: str) -> str:
    """Map a key to its sound variant, avoiding immediate repeats on letter keys."""
    global _last_variant
    if not key:
        return fallback_path
    with _state_lock:
        variants = _variant_paths
        if not variants:
            return fallback_path

        if key == " " or key.lower() == "space":
            _last_variant = "space"
            return variants.get("space", fallback_path)
        if key.lower() in ("backspace", "ctrl+backspace", "ctrl+w"):
            _last_variant = "backspace"
            return variants.get("backspace", fallback_path)
        if key in ("\n", "\r") or key.lower() == "enter":
            _last_variant = "enter"
            return variants.get("enter", fallback_path)

        idx = sum(ord(ch) for ch in key.lower()) % _KEY_VARIANT_COUNT
        name = f"key_{idx}"
        if name == _last_variant:
            idx = (idx + 1) % _KEY_VARIANT_COUNT
            name = f"key_{idx}"
        _last_variant = name
        return variants.get(name, fallback_path)


# ---------- macOS AudioQueue polyphonic mixer + afplay fallback ----------


class _AudioStreamBasicDescription(ctypes.Structure):
    _fields_ = [
        ("mSampleRate", ctypes.c_double),
        ("mFormatID", ctypes.c_uint32),
        ("mFormatFlags", ctypes.c_uint32),
        ("mBytesPerPacket", ctypes.c_uint32),
        ("mFramesPerPacket", ctypes.c_uint32),
        ("mBytesPerFrame", ctypes.c_uint32),
        ("mChannelsPerFrame", ctypes.c_uint32),
        ("mBitsPerChannel", ctypes.c_uint32),
        ("mReserved", ctypes.c_uint32),
    ]


class _AudioQueueBuffer(ctypes.Structure):
    _fields_ = [
        ("mAudioDataBytesCapacity", ctypes.c_uint32),
        ("mAudioData", ctypes.c_void_p),
        ("mAudioDataByteSize", ctypes.c_uint32),
        ("mUserData", ctypes.c_void_p),
        ("mPacketDescriptionCapacity", ctypes.c_uint32),
        ("mPacketDescriptions", ctypes.c_void_p),
        ("mPacketDescriptionCount", ctypes.c_uint32),
    ]


def _load_pcm_int16(wav_path: str) -> array | None:
    """Load a mono 16-bit PCM WAV file into an array('h') buffer."""
    try:
        with wave.open(wav_path, "rb") as wf:
            if wf.getsampwidth() != 2 or wf.getnchannels() != 1:
                return None
            pcm = array("h")
            pcm.frombytes(wf.readframes(wf.getnframes()))
            return pcm
    except (OSError, wave.Error, ValueError):
        return None


def _preload_audio_buffers(paths: list[str]) -> None:
    """Preload mono 16-bit PCM arrays and raw WAV bytes into RAM once."""
    with _mixer_lock:
        for wav_path in paths:
            if not os.path.isfile(wav_path):
                continue
            if wav_path not in _pcm_cache:
                pcm = _load_pcm_int16(wav_path)
                if pcm is not None and len(pcm) > 0:
                    _pcm_cache[wav_path] = pcm
            if sys.platform == "win32" and wav_path not in _wav_bytes_cache:
                try:
                    _wav_bytes_cache[wav_path] = Path(wav_path).read_bytes()
                except OSError:
                    pass


def _mix_frames(n_frames: int) -> bytes | None:
    """Mix active polyphonic voices into n_frames of S16LE PCM; return None if silent."""
    with _mixer_lock:
        if not _mixer_voices:
            return None
        mixed = [0] * n_frames
        still_active: list[list[Any]] = []
        for voice in _mixer_voices:
            pcm: array = voice[0]
            offset: int = voice[1]
            avail = len(pcm) - offset
            if avail <= 0:
                continue
            take = n_frames if avail >= n_frames else avail
            for i in range(take):
                mixed[i] += pcm[offset + i]
            new_off = offset + take
            if new_off < len(pcm):
                voice[1] = new_off
                still_active.append(voice)
        _mixer_voices[:] = still_active
    return array("h", (max(-32768, min(32767, s)) for s in mixed)).tobytes()


def _mixer_enqueue_voice(path: str) -> bool:
    """Append a preloaded PCM voice to the active polyphonic mixer."""
    with _mixer_lock:
        pcm = _pcm_cache.get(path)
        if pcm is None:
            return False
        if len(_mixer_voices) >= _AQ_MAX_VOICES:
            _mixer_voices.pop(0)
        _mixer_voices.append([pcm, 0])
        return True


def _aq_callback(_user_data: Any, aq: Any, buf_ptr: Any) -> None:
    """CoreAudio AudioQueue output callback: mix active voices or stream silence."""
    global _aq_silent_blocks, _aq_last_cb_at, _aq_ready
    try:
        buf = buf_ptr.contents
        data_ptr = buf.mAudioData
        if not data_ptr:
            return

        now = time.monotonic()
        raw = _mix_frames(_AQ_FRAMES)
        if raw is None:
            ctypes.memset(data_ptr, 0, _AQ_BYTES)
            with _mixer_lock:
                _aq_silent_blocks += 1
                _aq_last_cb_at = now
        else:
            ctypes.memmove(data_ptr, raw, _AQ_BYTES)
            with _mixer_lock:
                _aq_silent_blocks = 0
                _aq_last_cb_at = now

        buf.mAudioDataByteSize = _AQ_BYTES
        at = _aq_at
        if at is not None:
            status = at.AudioQueueEnqueueBuffer(aq, buf_ptr, 0, None)
            if status != 0:
                with _mixer_lock:
                    _aq_ready = False
    except Exception:
        with _mixer_lock:
            _aq_ready = False


def _aq_init(paths: list[str]) -> bool:
    """Start the persistent CoreAudio AudioQueue thread using preloaded PCM data."""
    global _aq_inited, _aq_ready, _aq_thread
    with _mixer_lock:
        if _aq_inited:
            return _aq_ready
        _aq_inited = True
        if sys.platform != "darwin" or not _pcm_cache:
            return False

    ready_evt = threading.Event()
    _aq_thread = threading.Thread(
        target=_aq_runloop_worker,
        args=(ready_evt,),
        name="taptype-audioqueue",
        daemon=True,
    )
    _aq_thread.start()
    ready_evt.wait(timeout=1.0)
    return _aq_ready


def _aq_runloop_worker(ready_evt: threading.Event) -> None:
    """Own the CoreAudio AudioQueue and its CFRunLoop on a dedicated daemon thread."""
    global _aq_ready, _aq_runloop, _aq_cf, _aq_at, _aq_ref, _aq_cb_ref, _aq_last_cb_at
    aq = ctypes.c_void_p(0)
    at = None
    try:
        cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        at = ctypes.CDLL("/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox")

        cf.CFRunLoopGetCurrent.argtypes = []
        cf.CFRunLoopGetCurrent.restype = ctypes.c_void_p
        cf.CFRunLoopRun.argtypes = []
        cf.CFRunLoopRun.restype = None
        cf.CFRunLoopStop.argtypes = [ctypes.c_void_p]
        cf.CFRunLoopStop.restype = None

        cb_type = ctypes.CFUNCTYPE(
            None, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(_AudioQueueBuffer)
        )
        cb_ref = cb_type(_aq_callback)

        at.AudioQueueNewOutput.argtypes = [
            ctypes.POINTER(_AudioStreamBasicDescription),
            cb_type,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_void_p),
        ]
        at.AudioQueueNewOutput.restype = ctypes.c_int32
        at.AudioQueueAllocateBuffer.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.POINTER(ctypes.POINTER(_AudioQueueBuffer)),
        ]
        at.AudioQueueAllocateBuffer.restype = ctypes.c_int32
        at.AudioQueueEnqueueBuffer.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(_AudioQueueBuffer),
            ctypes.c_uint32,
            ctypes.c_void_p,
        ]
        at.AudioQueueEnqueueBuffer.restype = ctypes.c_int32
        at.AudioQueueStart.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        at.AudioQueueStart.restype = ctypes.c_int32
        at.AudioQueuePause.argtypes = [ctypes.c_void_p]
        at.AudioQueuePause.restype = ctypes.c_int32
        at.AudioQueueStop.argtypes = [ctypes.c_void_p, ctypes.c_bool]
        at.AudioQueueStop.restype = ctypes.c_int32
        at.AudioQueueDispose.argtypes = [ctypes.c_void_p, ctypes.c_bool]
        at.AudioQueueDispose.restype = ctypes.c_int32

        asbd = _AudioStreamBasicDescription(
            mSampleRate=float(_SAMPLE_RATE),
            mFormatID=0x6C70636D,  # 'lpcm'
            mFormatFlags=12,  # kLinearPCMFormatFlagIsSignedInteger | Packed
            mBytesPerPacket=2,
            mFramesPerPacket=1,
            mBytesPerFrame=2,
            mChannelsPerFrame=1,
            mBitsPerChannel=16,
            mReserved=0,
        )
        runloop = cf.CFRunLoopGetCurrent()
        common_modes = ctypes.c_void_p.in_dll(cf, "kCFRunLoopCommonModes")

        status = at.AudioQueueNewOutput(
            ctypes.byref(asbd), cb_ref, None, runloop, common_modes, 0, ctypes.byref(aq)
        )
        if status != 0 or not aq.value:
            ready_evt.set()
            return

        _aq_cf = cf
        _aq_at = at
        _aq_ref = aq
        _aq_cb_ref = cb_ref
        _aq_runloop = runloop

        for _ in range(_AQ_BUFFERS):
            buf_ptr = ctypes.POINTER(_AudioQueueBuffer)()
            if at.AudioQueueAllocateBuffer(aq, _AQ_BYTES, ctypes.byref(buf_ptr)) != 0:
                at.AudioQueueDispose(aq, True)
                _aq_ref = None
                ready_evt.set()
                return
            ctypes.memset(buf_ptr.contents.mAudioData, 0, _AQ_BYTES)
            buf_ptr.contents.mAudioDataByteSize = _AQ_BYTES
            at.AudioQueueEnqueueBuffer(aq, buf_ptr, 0, None)

        if at.AudioQueueStart(aq, None) != 0:
            at.AudioQueueDispose(aq, True)
            _aq_ref = None
            ready_evt.set()
            return

        _aq_last_cb_at = time.monotonic()
        _aq_ready = True
        ready_evt.set()
        cf.CFRunLoopRun()
    except (OSError, AttributeError, ValueError):
        _aq_ready = False
        ready_evt.set()
    finally:
        _aq_ready = False
        if at is not None and aq.value:
            try:
                at.AudioQueueStop(aq, True)
                at.AudioQueueDispose(aq, True)
            except (OSError, ValueError, TypeError):
                pass
        _aq_ref = None
        _aq_runloop = None
        _aq_cb_ref = None


def _aq_play(path: str) -> bool:
    """Queue a preloaded PCM voice into the active AudioQueue mixer (<0.01ms)."""
    global _aq_ready, _aq_silent_blocks
    now = time.monotonic()
    with _mixer_lock:
        if not _aq_ready:
            return False
        if _aq_last_cb_at > 0.0 and now - _aq_last_cb_at > _AQ_STALL_TIMEOUT_S:
            _aq_ready = False
            return False
    if not _mixer_enqueue_voice(path):
        return False
    with _mixer_lock:
        _aq_silent_blocks = 0
    return True


# ---------- Linux persistent PulseAudio mixer + Windows RAM playback ----------


class _PaSampleSpec(ctypes.Structure):
    _fields_ = [
        ("format", ctypes.c_int),
        ("rate", ctypes.c_uint32),
        ("channels", ctypes.c_uint8),
    ]


def _pulse_init() -> bool:
    """Start a persistent PulseAudio simple stream if libpulse-simple is available."""
    global _pulse_inited, _pulse_ready, _pulse_thread
    with _pulse_lock:
        if _pulse_inited:
            return _pulse_ready
        _pulse_inited = True
        if not sys.platform.startswith("linux") or not _pcm_cache:
            return False
        _pulse_stop.clear()
        ready_evt = threading.Event()
        _pulse_thread = threading.Thread(
            target=_pulse_worker,
            args=(ready_evt,),
            name="taptype-pulse",
            daemon=True,
        )
        _pulse_thread.start()
    ready_evt.wait(timeout=1.0)
    return _pulse_ready


def _pulse_worker(ready_evt: threading.Event) -> None:
    """Write mixed S16LE frames to a persistent libpulse-simple stream."""
    global _pulse_ready
    pa = None
    handle = None
    try:
        from ctypes.util import find_library

        lib_path = find_library("pulse-simple") or "libpulse-simple.so.0"
        pa = ctypes.CDLL(lib_path)
        pa.pa_simple_new.argtypes = [
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.POINTER(_PaSampleSpec),
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_int),
        ]
        pa.pa_simple_new.restype = ctypes.c_void_p
        pa.pa_simple_write.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.POINTER(ctypes.c_int),
        ]
        pa.pa_simple_write.restype = ctypes.c_int
        pa.pa_simple_free.argtypes = [ctypes.c_void_p]
        pa.pa_simple_free.restype = None

        spec = _PaSampleSpec(format=3, rate=_SAMPLE_RATE, channels=1)  # PA_SAMPLE_S16LE = 3
        err = ctypes.c_int(0)
        handle = pa.pa_simple_new(
            None,
            b"taptype",
            1,
            None,
            b"keyclicks",
            ctypes.byref(spec),
            None,
            None,
            ctypes.byref(err),
        )
        if not handle:
            ready_evt.set()
            return

        _pulse_ready = True
        ready_evt.set()
        silence = b"\x00" * _AQ_BYTES
        while not _pulse_stop.is_set():
            raw = _mix_frames(_AQ_FRAMES)
            if raw is None:
                with _mixer_lock:
                    has_voices = bool(_mixer_voices)
                if not has_voices:
                    _pulse_stop.wait(timeout=0.012)
                    continue
                raw = silence
            if pa.pa_simple_write(handle, raw, _AQ_BYTES, ctypes.byref(err)) < 0:
                break
    except (OSError, AttributeError, ValueError):
        _pulse_ready = False
        ready_evt.set()
    finally:
        _pulse_ready = False
        if pa is not None and handle:
            try:
                pa.pa_simple_free(handle)
            except (OSError, ValueError, TypeError):
                pass


def _pulse_play(path: str) -> bool:
    """Queue a preloaded PCM voice into the persistent PulseAudio mixer."""
    if not _pulse_ready:
        return False
    return _mixer_enqueue_voice(path)


def _win_play(path: str) -> bool:
    """Play preloaded WAV bytes directly from RAM on Windows via SND_MEMORY."""
    if sys.platform != "win32":
        return False
    with _mixer_lock:
        wav_bytes = _wav_bytes_cache.get(path)
    if not wav_bytes:
        return False
    try:
        import winsound

        flags = winsound.SND_MEMORY | winsound.SND_ASYNC | winsound.SND_NODEFAULT
        winsound.PlaySound(wav_bytes, flags)
        return True
    except (ImportError, RuntimeError, OSError):
        return False


def _resolve_afplay() -> str | None:
    """Find and cache the macOS afplay binary path."""
    global _afplay_checked, _afplay_path
    if _afplay_checked:
        return _afplay_path
    _afplay_path = shutil.which("afplay")
    if _afplay_path is None and os.access("/usr/bin/afplay", os.X_OK):
        _afplay_path = "/usr/bin/afplay"
    _afplay_checked = True
    return _afplay_path


def _reap_mac_procs_locked() -> None:
    """Remove finished afplay processes from _mac_procs (caller holds _mac_lock)."""
    _mac_procs[:] = [proc for proc in _mac_procs if proc.poll() is None]
    _mac_closing[:] = [proc for proc in _mac_closing if proc.poll() is None]


def _mac_play(path: str) -> bool:
    """Spawn a non-blocking afplay process, bounding concurrency to prevent lag."""
    if is_muted():
        return True
    afplay_bin = _resolve_afplay()
    if afplay_bin is None:
        return False

    with _mac_lock:
        _reap_mac_procs_locked()
        if len(_mac_procs) >= _MAX_MAC_PROCS:
            return True
        try:
            proc = subprocess.Popen(
                [afplay_bin, path],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            _mac_procs.append(proc)
            return True
        except OSError:
            return False


# ---------- fallback queued player for Linux/Windows ----------


def _ring_bell() -> None:
    """Emit terminal bell as a last-resort audio fallback."""
    try:
        sys.stdout.write("\a")
        sys.stdout.flush()
    except (OSError, ValueError):
        pass


def _resolve_linux_player() -> list[str] | None:
    """Find and cache the first available Linux CLI audio player."""
    global _linux_player_checked, _linux_player_cmd
    if _linux_player_checked:
        return _linux_player_cmd
    candidates = [
        ["pw-play"],
        ["paplay"],
        ["aplay", "-q"],
        ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"],
    ]
    for cmd in candidates:
        if shutil.which(cmd[0]):
            _linux_player_cmd = cmd
            break
    _linux_player_checked = True
    return _linux_player_cmd


def _ensure_worker() -> queue.Queue[str | None]:
    """Start the background playback worker thread if not already running."""
    global _queue, _worker_thread
    with _worker_lock:
        if _queue is None:
            _queue = queue.Queue(maxsize=_QUEUE_MAXSIZE)
        if _worker_thread is None or not _worker_thread.is_alive():
            _worker_thread = threading.Thread(
                target=_worker_loop,
                args=(_queue,),
                name="taptype-sound",
                daemon=True,
            )
            _worker_thread.start()
        return _queue


def _worker_loop(q: queue.Queue[str | None]) -> None:
    """Consume queued audio paths and play them sequentially."""
    while True:
        path = q.get()
        try:
            if path is None:
                break
            if not _play_via_system_sync(path):
                _ring_bell()
        finally:
            q.task_done()


def _play_via_system_sync(path: str) -> bool:
    """Play a WAV file synchronously via OS-specific tools."""
    try:
        if sys.platform.startswith("linux"):
            cmd = _resolve_linux_player()
            if cmd is not None:
                subprocess.run(
                    [*cmd, path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=_PLAY_TIMEOUT_S,
                    check=False,
                )
                return True
        elif sys.platform == "win32":
            import winsound

            flags = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
            winsound.PlaySound(path, flags)
            return True
        elif sys.platform == "darwin":
            afplay_bin = _resolve_afplay()
            if afplay_bin is not None:
                subprocess.run(
                    [afplay_bin, path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=_PLAY_TIMEOUT_S,
                    check=False,
                )
                return True
    except (OSError, subprocess.SubprocessError, ImportError, RuntimeError):
        pass
    return False


def play_click(key: str | None = None, error: bool = False) -> None:
    """Play a non-blocking mechanical keystroke click, optionally varied by key."""
    global _last_click_at
    del error  # Reserved for future distinct error tone.
    if is_muted():
        return
    now = time.monotonic()
    with _state_lock:
        if _MIN_CLICK_INTERVAL_S > 0.0 and now - _last_click_at < _MIN_CLICK_INTERVAL_S:
            return
        _last_click_at = now
    base_path = ensure_sound()
    if not base_path or not os.path.exists(base_path):
        _ring_bell()
        return

    path = _resolve_key_sound(key, base_path)
    if sys.platform == "darwin":
        if _aq_play(path) or _mac_play(path):
            return
    elif sys.platform == "win32":
        if _win_play(path):
            return
    elif sys.platform.startswith("linux"):
        if _pulse_play(path):
            return

    q = _ensure_worker()
    try:
        q.put_nowait(path)
    except queue.Full:
        # Drop the oldest queued click so rapid typing never builds up lag.
        try:
            dropped = q.get_nowait()
            q.task_done()
            if dropped is None:
                q.put_nowait(None)
                return
        except queue.Empty:
            pass
        try:
            q.put_nowait(path)
        except queue.Full:
            pass


def play_error(key: str | None = None) -> None:
    """Play a keystroke error sound, optionally varied by key."""
    play_click(key=key, error=True)


def shutdown() -> None:
    """Release audio resources and stop the background playback worker."""
    global _worker_thread, _last_click_at, _aq_inited, _aq_ready, _aq_paused
    global _aq_silent_blocks, _aq_last_cb_at, _aq_thread
    global _pulse_inited, _pulse_ready, _pulse_thread

    with _state_lock:
        _last_click_at = 0.0

    with _mixer_lock:
        _mixer_voices.clear()
        _aq_ready = False
        _aq_paused = False
        _aq_silent_blocks = 0
        _aq_last_cb_at = 0.0
        _pulse_ready = False
        rl = _aq_runloop
        cf = _aq_cf
    if rl is not None and cf is not None:
        try:
            cf.CFRunLoopStop(rl)
        except (OSError, ValueError, TypeError):
            pass
    if _aq_thread is not None and _aq_thread.is_alive():
        _aq_thread.join(timeout=0.3)

    _pulse_stop.set()
    if _pulse_thread is not None and _pulse_thread.is_alive():
        _pulse_thread.join(timeout=0.3)

    with _mixer_lock:
        _aq_thread = None
        _aq_inited = False
        _pulse_thread = None
        _pulse_inited = False
        _pcm_cache.clear()
        _wav_bytes_cache.clear()

    with _worker_lock:
        q = _queue
        thread = _worker_thread
        _worker_thread = None

    if q is not None and thread is not None and thread.is_alive():
        try:
            q.put_nowait(None)
        except queue.Full:
            try:
                q.get_nowait()
                q.task_done()
                q.put_nowait(None)
            except (queue.Empty, queue.Full):
                pass
        thread.join(timeout=0.2)

    if sys.platform == "win32":
        try:
            import winsound

            winsound.PlaySound(None, winsound.SND_PURGE)
        except (ImportError, RuntimeError, OSError):
            pass

    with _mac_lock:
        for proc in (*_mac_procs, *_mac_closing):
            if proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=0.1)
                except (OSError, subprocess.SubprocessError):
                    try:
                        proc.kill()
                    except OSError:
                        pass
        _mac_procs.clear()
        _mac_closing.clear()


_prev_sig_handlers: dict[int, Any] = {}


def _handle_exit_signal(signum: int, frame: Any) -> None:
    """Ensure audio processes are cleaned up on SIGTERM/SIGHUP, chaining prior handlers."""
    shutdown()
    prev = _prev_sig_handlers.get(signum)
    if callable(prev):
        prev(signum, frame)
    elif prev == signal.SIG_DFL:
        signal.signal(signum, signal.SIG_DFL)
        os.kill(os.getpid(), signum)


def _install_signal_handlers() -> None:
    """Register cleanup handlers for termination signals when on the main thread."""
    if threading.current_thread() is not threading.main_thread():
        return
    for sig_name in ("SIGTERM", "SIGHUP"):
        sig = getattr(signal, sig_name, None)
        if sig is None:
            continue
        try:
            prev = signal.getsignal(sig)
            if prev is _handle_exit_signal:
                continue
            _prev_sig_handlers[sig] = prev
            signal.signal(sig, _handle_exit_signal)
        except (OSError, ValueError, RuntimeError):
            pass


atexit.register(shutdown)
_install_signal_handlers()
