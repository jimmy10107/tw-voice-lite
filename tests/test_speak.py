# SPDX-License-Identifier: MIT
"""Pronunciation tests use a minimal synthetic lexicon, no weights or network."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/tw-voice-lite/scripts"
sys.path.insert(0, str(SCRIPTS))
from readings import annotate, HINTS
from speak import phonemes, split


class SpeakTests(unittest.TestCase):
    def test_each_phrase(self):
        for word, hint in HINTS.items():
            with self.subTest(word=word):
                result = annotate(word)
                self.assertEqual(result["text"], word)
                self.assertEqual(result["readings"], hint.split())

    def test_context(self):
        source = "兩位[同行]{ㄊㄨㄥˊ ㄏㄤˊ}一起[同行]{ㄊㄨㄥˊ ㄒㄧㄥˊ}。"
        doc = annotate(source)
        self.assertEqual(doc["text"], "兩位同行一起同行。")
        self.assertEqual(doc["readings"][3], "ㄏㄤˊ")
        self.assertEqual(doc["readings"][7], "ㄒㄧㄥˊ")
        self.assertEqual(annotate("同行")["readings"], [None, None])

    def test_override_beats_phrase(self):
        self.assertEqual(annotate("[角色]{ㄐㄧㄠˇ ㄙㄜˋ}")["readings"][0], "ㄐㄧㄠˇ")
        self.assertEqual(annotate("銀行行長")["readings"], "ㄧㄣˊ ㄏㄤˊ ㄏㄤˊ ㄓㄤˇ".split())

    def test_reject_malformed(self):
        for bad in ("[行]", "[行]{hang}", "[行]{ㄏㄤˊ ㄗˋ}", "[行動]{ㄒㄧㄥˊ}"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                annotate(bad)

    def test_actual_phonemes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "lexicon.txt").write_text("著 ㄓ ㄨ ˋ\n接 ㄐ ㄧ ㄝ ˉ\n", encoding="utf8")
            seq, aligned = phonemes(annotate("接著播放。睡著。"), root)
            self.assertEqual(aligned[1], "ㄓㄜ˙")
            self.assertEqual(aligned[2], "ㄅㄛˋ")
            self.assertEqual(aligned[6], "ㄓㄠˊ")
            self.assertEqual(len(list(split(seq))), 2)
            with self.assertRaises(ValueError):
                phonemes(annotate("接著123"), root)

    def test_no_model_by_default(self):
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run(
                [sys.executable, str(SCRIPTS / "speak.py"), "--text", "重新啟動。"],
                cwd=folder, check=True, capture_output=True, timeout=10)
            self.assertEqual(json.loads(result.stdout)["review"][0]["zhuyin"], "ㄔㄨㄥˊ ㄒㄧㄣ")
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_reject_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "existing.wav"
            output.write_bytes(b"original")
            result = subprocess.run(
                [sys.executable, str(SCRIPTS / "speak.py"), "--text", "音樂", "--out", str(output)],
                capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(output.read_bytes(), b"original")


if __name__ == "__main__":
    unittest.main()
