# SPDX-License-Identifier: MIT
"""Offline timing tests use synthetic tones, not recordings of speakers."""
from array import array
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import wave

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/tw-voice/scripts"
sys.path.insert(0, str(SCRIPTS))
from calibrate import measure, blend, timing


def recording(path, parts, channels=1, level=14000):
    """Positive durations play a 500 Hz tone, negative durations insert silence."""
    tone = array("h", (round(level * math.sin(i * math.pi / 8)) for i in range(16)))
    if channels == 2:
        tone = array("h", (x for y in tone for x in (y, -y)))
    with wave.open(str(path), "wb") as out:
        out.setparams((channels, 2, 8000, 0, "NONE", "not compressed"))
        for ms in parts:
            data = tone * (ms // 2) if ms > 0 else array("h", [0]) * (-ms * 8 * channels)
            out.writeframes(data.tobytes())


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.a, self.b, self.text, self.out = [
            self.folder / file for file in ("私有甲.wav", "私有乙.wav", "逐字稿.txt", "節奏.json")]
        self.text.write_text("台中火車站，\n台北火車站。", encoding="utf-8-sig")
        recording(self.a, [-220, 1250, -300, 1250, -320])
        recording(self.b, [1000, -700, 1000], channels=2)

    def run_cli(self, *extra, ok=True):
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "calibrate.py"), "--taichung", self.a, self.text,
             "--taipei", self.b, self.text, "--out", self.out, *extra],
            capture_output=True, timeout=10)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)

    def test_mix_and_privacy(self):
        self.run_cli("--taipei-weight", "0.25")
        raw = self.out.read_text(encoding="utf-8")
        profile = json.loads(raw)
        for private in ("台中火車站", str(self.folder), "私有", "逐字稿.txt"):
            self.assertNotIn(private, raw)
        self.assertEqual(profile["schema"], "tw-voice.rhythm.v1")
        self.assertEqual(profile["taipei_weight"], 0.25)
        self.assertEqual(profile["taichung"]["characters"], 10)
        self.assertEqual(profile["taichung"]["speech_seconds"], 2.5)
        self.assertEqual(profile["taichung"]["cps"], 4)
        self.assertEqual(profile["taipei"]["cps"], 5)
        self.assertEqual(profile["target_cps"], 4.25)
        self.assertEqual(profile["pause_ms"], 400)
        self.assertTrue(profile["warnings"])

    def test_default_median_and_missing_pause(self):
        recording(self.b, [500, -200, 500, -800, 500, -600, 500])
        a, b = measure(self.a, self.text), measure(self.b, self.text)
        self.assertEqual(b["pause_count"], 3)
        self.assertEqual(blend(a, b)["pause_ms"], 450)
        self.assertEqual(blend(a, b)["target_cps"], 4.5)
        recording(self.b, [2000])
        b = measure(self.b, self.text)
        self.assertIsNone(blend(a, b)["pause_ms"])
        self.assertEqual(blend(a, b, 0)["pause_ms"], 300)
        self.assertEqual(blend(a, b, 1)["target_cps"], 5)

    def test_short_sounds_and_gap_threshold(self):
        self.assertEqual(timing([30000], 22050), (0, 1, []))
        tone = [-30000, 30000] * 40
        data = tone + [0] * 1360 + tone + [0] * 1440 + tone
        self.assertEqual(timing(data, 8000), (0, len(data), [1440]))
        with self.assertRaises(ValueError):
            timing([0] * 1000, 22050)

    def test_bad_quality_and_duration(self):
        for parts in ([-3200], [900], [61000], [10000], [1000, -3000, 1000]):
            with self.subTest(parts=parts), self.assertRaises(ValueError):
                recording(self.a, parts)
                measure(self.a, self.text)
        recording(self.a, [2000], level=32767)
        with self.assertRaises(ValueError):
            measure(self.a, self.text)
        self.a.write_bytes(b"bad file")
        self.run_cli(ok=False)
        self.assertFalse(self.out.exists())

    def test_invalid_transcripts_and_weights(self):
        for weight in (1.2, -0.5, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                blend({}, {}, weight)
        for script in ("", "漢字太少", "台北車站有三百台 AI 機器", "台中火車站有 12 班車到站"):
            self.text.write_text(script, encoding="utf-8")
            with self.assertRaises(ValueError):
                measure(self.a, self.text)

    def test_output_must_be_new(self):
        self.out.write_text("keep", encoding="utf-8")
        self.run_cli(ok=False)
        self.assertEqual(self.out.read_text(encoding="utf-8"), "keep")
        self.out = self.folder / "missing" / "settings.json"
        self.run_cli(ok=False)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
