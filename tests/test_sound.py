"""Tests for taptype.sound."""

from __future__ import annotations

import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from taptype import sound


class SoundTests(unittest.TestCase):
    def tearDown(self) -> None:
        sound.set_mute(False)
        sound.shutdown()

    def test_mute_state_helpers(self) -> None:
        sound.set_mute(False)
        self.assertFalse(sound.is_muted())
        self.assertTrue(sound.toggle_mute())
        self.assertTrue(sound.is_muted())
        self.assertFalse(sound.toggle_mute())
        sound.set_mute(True)
        self.assertTrue(sound.is_muted())

    def test_synthesize_click_writes_valid_wav(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            wav_path = Path(tmpdir) / "click.wav"
            self.assertTrue(sound._synthesize_click(wav_path))
            self.assertTrue(wav_path.is_file())
            with wave.open(str(wav_path), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 1)
                self.assertEqual(wf.getsampwidth(), 2)
                self.assertEqual(wf.getframerate(), 44100)
                self.assertGreater(wf.getnframes(), 0)

    def test_play_click_muted_is_noop(self) -> None:
        sound.set_mute(True)
        with patch.object(sound, "ensure_sound") as mock_ensure, patch.object(
            sound, "_ring_bell"
        ) as mock_bell:
            sound.play_click()
            sound.play_error()
            mock_ensure.assert_not_called()
            mock_bell.assert_not_called()

    def test_play_click_falls_back_to_bell_when_no_sound_file(self) -> None:
        sound.set_mute(False)
        with patch.object(sound, "ensure_sound", return_value=None), patch.object(
            sound, "_ring_bell"
        ) as mock_bell:
            sound.play_click()
            mock_bell.assert_called_once()

    def test_linux_fallback_worker_and_shutdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            wav_path = Path(tmpdir) / "click.wav"
            self.assertTrue(sound._synthesize_click(wav_path))

            with patch.object(sound.sys, "platform", "linux"), patch.object(
                sound, "ensure_sound", return_value=str(wav_path)
            ), patch.object(sound, "_play_via_system_sync", return_value=True) as mock_play:
                sound.play_click()
                if sound._queue is not None:
                    sound._queue.join()
                mock_play.assert_called_once_with(str(wav_path))

            sound.shutdown()
            self.assertIsNone(sound._worker_thread)

    def test_macos_afplay_pool_bounds_and_shutdown(self) -> None:
        from unittest.mock import MagicMock

        with tempfile.TemporaryDirectory() as tmpdir:
            wav_path = Path(tmpdir) / "click.wav"
            self.assertTrue(sound._synthesize_click(wav_path))

            procs = []

            def fake_popen(*args, **kwargs):
                p = MagicMock()
                p.poll.return_value = None
                procs.append(p)
                return p

            with patch.object(sound.sys, "platform", "darwin"), patch.object(
                sound, "_MIN_CLICK_INTERVAL_S", 0.0
            ), patch.object(sound, "_aq_play", return_value=False), patch.object(
                sound, "ensure_sound", return_value=str(wav_path)
            ), patch.object(sound, "_resolve_afplay", return_value="/usr/bin/afplay"), patch.object(
                sound.subprocess, "Popen", side_effect=fake_popen
            ):
                for _ in range(sound._MAX_MAC_PROCS + 2):
                    sound.play_click()

                self.assertEqual(len(sound._mac_procs), sound._MAX_MAC_PROCS)
                self.assertEqual(len(procs), sound._MAX_MAC_PROCS)
                for p in procs:
                    p.terminate.assert_not_called()

                sound.shutdown()
                self.assertEqual(len(sound._mac_procs), 0)
                for p in procs:
                    p.terminate.assert_called_once()

    def test_per_key_sound_routing(self) -> None:
        played_paths: list[str] = []
        with patch.object(sound.sys, "platform", "darwin"), patch.object(
            sound, "_MIN_CLICK_INTERVAL_S", 0.0
        ), patch.object(sound, "_aq_play", return_value=False), patch.object(
            sound, "_mac_play", side_effect=lambda p: played_paths.append(p) or True
        ):
            sound.play_click(key=" ")
            sound.play_click(key="backspace")
            sound.play_click(key="ctrl+backspace")
            sound.play_click(key="a")
            sound.play_click(key="z")
            sound.play_error(key="m")

        self.assertEqual(len(played_paths), 6)
        self.assertTrue(played_paths[0].endswith("space.wav"))
        self.assertTrue(played_paths[1].endswith("backspace.wav"))
        self.assertTrue(played_paths[2].endswith("backspace.wav"))
        self.assertTrue(all(Path(p).is_file() for p in played_paths))

    def test_rapid_burst_dispatches_all_clicks(self) -> None:
        played: list[str] = []
        with patch.object(sound.sys, "platform", "darwin"), patch.object(
            sound, "_aq_play", return_value=False
        ), patch.object(
            sound, "_mac_play", side_effect=lambda p: played.append(p) or True
        ):
            for _ in range(4):
                sound.play_click(key="a")

        self.assertEqual(len(played), 4)

    def test_mix_frames_polyphonic_and_clamping(self) -> None:
        from array import array

        with sound._mixer_lock:
            sound._mixer_voices.clear()
            sound._mixer_voices.append([array("h", [20000, -20000]), 0])
            sound._mixer_voices.append([array("h", [20000, -20000]), 0])

        mixed = sound._mix_frames(4)
        self.assertIsNotNone(mixed)
        out = array("h")
        out.frombytes(mixed)
        self.assertEqual(list(out), [32767, -32768, 0, 0])
        self.assertEqual(len(sound._mixer_voices), 0)
        self.assertIsNone(sound._mix_frames(4))

    def test_wheel_bundled_sounds_used_without_synthesis(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            site_packages = Path(tmpdir).resolve() / "site-packages"
            pkg_dir = site_packages / "taptype"
            sounds_dir = pkg_dir / "assets" / "sounds"
            sounds_dir.mkdir(parents=True)
            fake_file = pkg_dir / "sound.py"
            fake_file.write_text("", encoding="utf-8")

            expected_names = ("space", "backspace", "enter", *(f"key_{i}" for i in range(5)))
            for name in expected_names:
                (sounds_dir / f"{name}.wav").write_bytes(b"RIFF" + b"\x00" * 200)

            with patch.object(sound, "__file__", str(fake_file)), patch.object(
                sound, "_initialized", False
            ), patch.object(sound, "_click_path", None), patch.object(
                sound, "_variant_paths", {}
            ), patch.object(
                sound, "_synthesize_click", side_effect=AssertionError("should not synthesize")
            ), patch.object(sound, "_preload_audio_buffers"), patch.object(
                sound, "_aq_init"
            ), patch.object(sound, "_pulse_init"):
                primary = sound.ensure_sound()
                resolved_variants = dict(sound._variant_paths)

            self.assertEqual(primary, str(sounds_dir / "key_0.wav"))
            self.assertEqual(set(resolved_variants.keys()), set(expected_names))
            for name, resolved in resolved_variants.items():
                self.assertEqual(resolved, str(sounds_dir / f"{name}.wav"))
            self.assertFalse((site_packages / "assets").exists())

    def test_missing_variant_falls_back_to_cache_when_bundled_unwritable(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve()
            pkg_dir = root / "site-packages" / "taptype"
            sounds_dir = pkg_dir / "assets" / "sounds"
            cache_dir = root / "cache"
            sounds_dir.mkdir(parents=True)
            fake_file = pkg_dir / "sound.py"
            fake_file.write_text("", encoding="utf-8")
            (sounds_dir / "key_0.wav").write_bytes(b"RIFF" + b"\x00" * 200)

            real_synth = sound._synthesize_click

            def fail_on_bundled(path: Path, **kwargs) -> bool:
                if path.parent == sounds_dir:
                    return False
                return real_synth(path, **kwargs)

            with patch.object(sound, "__file__", str(fake_file)), patch.object(
                sound, "_writable_cache_dir", return_value=cache_dir
            ), patch.object(sound, "_synthesize_click", side_effect=fail_on_bundled):
                variants = sound._ensure_variants(sounds_dir / "key_0.wav")

            self.assertEqual(variants["key_0"], str(sounds_dir / "key_0.wav"))
            self.assertTrue(Path(variants["space"]).is_file())
            self.assertEqual(Path(variants["space"]).parent, cache_dir / "sounds")

    def test_aq_play_falls_back_when_audioqueue_stalls(self) -> None:
        from array import array

        with patch.object(sound, "_aq_ready", True), patch.object(
            sound, "_aq_last_cb_at", 1.0
        ), patch.object(sound.time, "monotonic", return_value=10.0), patch.dict(
            sound._pcm_cache, {"/tmp/fake.wav": array("h", [100, -100])}, clear=True
        ):
            ok = sound._aq_play("/tmp/fake.wav")
            ready_after = sound._aq_ready

        self.assertFalse(ok)
        self.assertFalse(ready_after)

    def test_aq_callback_streams_silence_without_pausing(self) -> None:
        import ctypes
        from unittest.mock import MagicMock

        raw_buf = ctypes.create_string_buffer(sound._AQ_BYTES)
        aq_buf = sound._AudioQueueBuffer()
        aq_buf.mAudioDataBytesCapacity = sound._AQ_BYTES
        aq_buf.mAudioData = ctypes.addressof(raw_buf)
        buf_ptr = ctypes.pointer(aq_buf)

        fake_at = MagicMock()
        fake_at.AudioQueueEnqueueBuffer.return_value = 0

        with patch.object(sound, "_aq_at", fake_at), patch.object(
            sound, "_aq_ready", True
        ), patch.object(sound, "_aq_paused", False), patch.object(
            sound, "_aq_silent_blocks", 0
        ), patch.object(sound, "_mixer_voices", []):
            for _ in range(sound._AQ_IDLE_BLOCKS + 5):
                sound._aq_callback(None, ctypes.c_void_p(1), buf_ptr)
            paused_after = sound._aq_paused

        self.assertFalse(paused_after)
        self.assertEqual(fake_at.AudioQueueEnqueueBuffer.call_count, sound._AQ_IDLE_BLOCKS + 5)
        fake_at.AudioQueuePause.assert_not_called()
