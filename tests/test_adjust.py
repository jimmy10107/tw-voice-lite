# SPDX-License-Identifier: MIT
"""Tests use a generated 440 Hz tone and never require an actual recording."""
import array
import importlib.util
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave


SCRIPT = Path(__file__).resolve().parents[1] / "skills/tw-voice-lite/scripts/adjust.py"
SPEC = importlib.util.spec_from_file_location("adjust", SCRIPT)
adjust = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(adjust)
FFMPEG = shutil.which("ffmpeg")
RATE = 48000


def tone(path):
    rate = 24000
    samples = array.array("h", (round(15000 * math.sin(2 * math.pi * 440 * t / rate))
                                for t in range(2 * rate)))
    if sys.byteorder != "little":
        samples.byteswap()
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, rate, len(samples), "NONE", "not compressed"))
        output.writeframes(samples.tobytes())


def hz(samples):
    # Measure zero crossings away from the filter's startup and tail.
    mid = samples[len(samples) // 4:3 * len(samples) // 4]
    return sum(a < 0 <= b for a, b in zip(mid, mid[1:])) * RATE / len(mid)


@unittest.skipUnless(FFMPEG, "FFmpeg required")
class AdjustTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.source = self.folder / "語音 [1] & demo.wav"
        self.output = self.folder / "調整.wav"
        tone(self.source)

    def cli(self, *options, ok=True):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.source), str(self.output),
             *map(str, options)], capture_output=True, timeout=20)
        self.assertEqual(result.returncode == 0, ok, result.stderr)

    def read(self):
        with wave.open(str(self.output), "rb") as wav:
            self.assertEqual(wav.getparams()[:3], (1, 2, RATE))
            data = array.array("h", wav.readframes(wav.getnframes()))
            self.assertEqual(wav.getnframes(), len(data))
        if sys.byteorder != "little":
            data.byteswap()
        return data

    def test_speed_and_gain(self):
        self.cli("--speed", 1.25, "--gain", -6)
        data = self.read()
        self.assertAlmostEqual(len(data) / RATE, 1.6, delta=0.05)
        self.assertAlmostEqual(hz(data), 440, delta=3)
        self.assertAlmostEqual(max(data), 7500, delta=200)

    def test_pitch_and_speed(self):
        self.cli("--pitch", 3, "--speed", 0.85)
        data = self.read()
        self.assertAlmostEqual(hz(data), 440 * 2 ** (3 / 12), delta=4)
        self.assertAlmostEqual(len(data) / RATE, 2 / 0.85, delta=0.1)

    def test_pitch_fallback(self):
        effect = adjust.filters(1, -4, 0, False)
        adjust.process(FFMPEG, [self.source], self.output, effect, 0)
        data = self.read()
        self.assertAlmostEqual(hz(data), 440 * 2 ** (-4 / 12), delta=4)
        self.assertAlmostEqual(len(data) / RATE, 2, delta=0.05)

    def test_gaps_and_peak_limiter(self):
        self.cli("--append", self.source, "--append", self.source,
                 "--gain", 12, "--gap-ms", 250)
        data = self.read()
        self.assertEqual(len(data), int(6.5 * RATE))
        self.assertLess(max(map(abs, data)), 32000)
        for start in (2 * RATE, int(4.25 * RATE)):
            self.assertFalse(any(data[start:start + RATE // 4]))
            self.assertGreater(max(data[start + RATE // 4:start + RATE // 2]), 10000)

    def test_no_overwrite(self):
        self.output = self.source
        before = self.source.read_bytes()
        self.cli("--gain", 2, ok=False)
        self.assertEqual(self.source.read_bytes(), before)

    def test_bad_options(self):
        for name, value in (("--speed", "nan"), ("--pitch", "7"), ("--gain", "inf"),
                            ("--gap-ms", "200"), ("--append", "https://invalid.example")):
            with self.subTest(name=name):
                self.cli(name, value, ok=False)
                self.assertFalse(self.output.exists())

    def test_no_partial_output_for_invalid_audio(self):
        bad = self.folder / "bad.wav"
        bad.write_bytes(b"not audio")
        self.cli("--append", bad, ok=False)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
