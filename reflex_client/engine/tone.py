"""ToneGenerator: synthesises sine-wave beeps and plays them without blocking.

Backends are tried in order of latency:
  1. sounddevice (PortAudio, optional: ``pip install sounddevice numpy``)
  2. winsound (Windows, standard library)
  3. afplay (macOS) / paplay or aplay (Linux) on pre-generated WAV files
If none works the tone falls back to the system bell, and the UI warns that
audio timing is unreliable.
"""
from __future__ import annotations

import io
import logging
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Callable

log = logging.getLogger("reflex.client.tone")

SAMPLE_RATE = 44_100


def synth_pcm16(freq_hz: float, duration_ms: int, volume: float = 0.6, fade_ms: float = 5.0) -> bytes:
    """Mono 16-bit PCM sine with short fades (avoids clicks)."""
    n = int(SAMPLE_RATE * duration_ms / 1000)
    fade = max(1, int(SAMPLE_RATE * fade_ms / 1000))
    out = bytearray()
    for i in range(n):
        env = min(1.0, i / fade, (n - 1 - i) / fade)
        sample = int(32767 * volume * env * math.sin(2 * math.pi * freq_hz * i / SAMPLE_RATE))
        out += struct.pack("<h", sample)
    return bytes(out)


def wav_bytes(freq_hz: float, duration_ms: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(synth_pcm16(freq_hz, duration_ms))
    return buf.getvalue()


class ToneGenerator:
    def __init__(self, enabled: bool = True, bell: Callable[[], None] | None = None,
                 cache_dir: Path | None = None):
        self._bell = bell
        self._cache_dir = Path(cache_dir or tempfile.mkdtemp(prefix="reflex-tones-"))
        self._cache: dict[tuple[float, int], object] = {}
        self.backend = "none"
        self._play: Callable[[float, int], None] = self._play_bell
        if enabled:
            self._choose_backend()

    @property
    def reliable(self) -> bool:
        return self.backend in ("sounddevice", "winsound", "afplay", "paplay", "aplay")

    def preload(self, freqs: list[float], duration_ms: int) -> None:
        """Generate the tones before a session so the first trial has no delay."""
        for f in freqs:
            try:
                self._get(f, duration_ms)
            except Exception as e:  # pragma: no cover - device specific
                log.warning("tone preload failed: %s", e)

    def play(self, freq_hz: float, duration_ms: int) -> None:
        try:
            self._play(freq_hz, duration_ms)
        except Exception as e:  # pragma: no cover - device specific
            log.warning("tone playback failed (%s), using bell", e)
            self._play_bell(freq_hz, duration_ms)

    # ------------------------------------------------------------------ backends
    def _choose_backend(self) -> None:
        try:
            import numpy as np  # noqa: F401
            import sounddevice as sd
            sd.query_devices(kind="output")
            self.backend, self._play = "sounddevice", self._play_sounddevice
            return
        except Exception:
            pass
        if sys.platform.startswith("win"):
            self.backend, self._play = "winsound", self._play_winsound
            return
        for cmd in ("afplay", "paplay", "aplay"):
            if shutil.which(cmd):
                self.backend, self._play = cmd, self._play_subprocess
                return
        log.warning("No audio backend found; audio stimuli will use the system bell")

    def _get(self, freq: float, dur: int):
        key = (round(freq, 1), int(dur))
        if key in self._cache:
            return self._cache[key]
        if self.backend == "sounddevice":
            import numpy as np
            obj = np.frombuffer(synth_pcm16(freq, dur), dtype=np.int16)
        else:
            path = self._cache_dir / f"tone_{key[0]:.0f}_{key[1]}.wav"
            path.write_bytes(wav_bytes(freq, dur))
            obj = path
        self._cache[key] = obj
        return obj

    def _play_sounddevice(self, freq, dur):
        import sounddevice as sd
        sd.play(self._get(freq, dur), SAMPLE_RATE, blocking=False)

    def _play_winsound(self, freq, dur):  # pragma: no cover - Windows only
        import winsound
        winsound.PlaySound(str(self._get(freq, dur)), winsound.SND_FILENAME | winsound.SND_ASYNC)

    def _play_subprocess(self, freq, dur):
        args = [self.backend, str(self._get(freq, dur))]
        if self.backend == "aplay":
            args.insert(1, "-q")
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         close_fds=os.name != "nt")

    def _play_bell(self, freq, dur):
        if self._bell is not None:
            self._bell()
