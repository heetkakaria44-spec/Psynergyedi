"""Pytest configuration and isolated synthetic fixtures for AI test suite."""

from __future__ import annotations

import io
import math
import struct
import sys
import wave
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def build_synthetic_wav_bytes(
    *,
    duration_seconds: float = 0.6,
    sample_rate: int = 16000,
    frequency_hz: float = 440.0,
    amplitude: float = 0.25,
) -> bytes:
    """Create a synthetic PCM WAV audio buffer in memory for testing."""
    num_frames = int(duration_seconds * sample_rate)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(num_frames):
            sample = int(32767 * amplitude * math.sin(2.0 * math.pi * frequency_hz * i / sample_rate))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))
    return buf.getvalue()

