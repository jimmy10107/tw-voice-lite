# SPDX-License-Identifier: MIT
"""Exercise speak.py voice design locally with a simulated WAV-writing process."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/tw-voice/scripts"))
import speak

ENGINE = ("--engine", "breeze-tts-2")
SCRIPT = "14:30到[大甲]{ㄉㄚˋ ㄐㄧㄚˇ}。再買2張票。"
SPOKEN = "十四點三十分到大甲。\n再買兩張票。"


def wav_data(rate=24000, channels=1, sample=b"\x00\x10", frames=2400):
    data = io.BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((channels, 2, rate, 0, "NONE", ""))
        wav.writeframes(sample * channels * frames)
    return data.getvalue()


def flag(cmd, name):
    return cmd[cmd.index(name) + 1]


class BreezeTTS2Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="測試 空格 ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.cli, self.gguf = self.root / "breeze-cli", self.root / "model.gguf"
        self.infer, self.model = self.root / "infer.py", self.root / "model"
        self.out, self.take = self.root / "result.wav", self.root / "take"
        self.model.mkdir()
        for path in (self.cli, self.gguf, self.infer, self.model / "config.json"):
            path.touch()
        self.cpu = (*ENGINE, "--breeze-cli", self.cli, "--breeze-model", self.gguf)
        self.gpu = (*ENGINE, "--breeze-infer", self.infer, "--breeze-model", self.model)
        self.audio = wav_data()
        process = patch("subprocess.run", side_effect=self.synthesize)
        self.run_engine = process.start()
        self.addCleanup(process.stop)
        for name in ("speak.assets", "urllib.request.urlopen"):
            blocked = patch(name, side_effect=AssertionError("unexpected asset or network access"))
            blocked.start()
            self.addCleanup(blocked.stop)

    def synthesize(self, cmd, **kwargs):
        self.assertIsInstance(cmd, list)
        self.assertFalse(kwargs.get("shell"))
        output = Path(flag(cmd, "--output"))
        self.assertEqual(output.parent, Path(kwargs["cwd"]).resolve())
        output.write_bytes(self.audio)
        return subprocess.CompletedProcess(cmd, 0)

    def call(self, *args):
        output = io.StringIO()
        with patch.object(sys, "argv", ["speak.py", *map(str, args)]), \
                redirect_stdout(output), redirect_stderr(io.StringIO()):
            speak.main()
        return json.loads(output.getvalue())

    def test_catalog_and_delivery_profiles(self):
        catalog = self.call("--list-voices")
        self.assertEqual(catalog["engine"], "BreezeBlue/Breeze-TTS-2")
        self.assertIn("LICENSE", catalog["license"])
        for style, default in (("natural", "neighbor"), ("lesson", "teacher"), ("story", "storyteller")):
            plan = self.call(*ENGINE, "--text", "早安。", "--style", style)
            self.assertEqual(plan["delivery"]["voice"], default)
            self.assertEqual(plan["delivery"]["backend"], "preview")
            self.assertIn("台中", plan["direction"])
            self.assertIn("台北", plan["direction"])
        for accent, city in (("taichung", "台中"), ("taipei", "台北")):
            plan = self.call(*ENGINE, "--text", "早安。", "--voice", "guide", "--accent", accent)
            self.assertIn(city, plan["direction"])
            self.assertIn(catalog["voices"]["guide"]["description"], plan["direction"])
        self.run_engine.assert_not_called()

    def test_preview_reuses_normalization_and_review_without_synthesizing(self):
        original = self.call("--text", SCRIPT)
        plan = self.call(*self.cpu, "--text", SCRIPT)
        self.assertEqual(plan["source"], SCRIPT)
        self.assertEqual(plan["text"], SPOKEN)
        self.assertEqual(plan["review"], original["review"])
        self.assertTrue(any("breeze2-vits" in warning for warning in plan["warnings"]))
        self.assertNotIn("wav", plan)
        self.run_engine.assert_not_called()

    def test_private_design_is_reusable_and_seed_can_be_overridden(self):
        book = self.root / "voices.json"
        entry = {"name": "導讀", "description": "放鬆、柔和的中音", "seed": 110}
        book.write_text(json.dumps({"reading": entry}), encoding="utf8")
        common = ("--voice-library", book)
        catalog = self.call(*common, "--list-voices")
        self.assertEqual(catalog["voices"]["reading"], entry)
        self.assertNotIn("reading", self.call("--list-voices")["voices"])
        opts = (*ENGINE, *common, "--voice", "reading", "--text", "起點是台北。")
        plan = self.call(*opts)
        self.assertIn(entry["description"], plan["direction"])
        self.assertEqual(plan["delivery"]["seed"], 110)
        self.assertEqual(self.call(*opts, "--seed", 80)["delivery"]["seed"], 80)
        self.run_engine.assert_not_called()

    def test_voice_library_is_only_data(self):
        book = self.root / "voices.json"
        entry = {"name": "教學", "description": "親切女聲"}
        for invalid in ({"teacher": entry}, {"a": {**entry, "seed": True}},
                        {"a": {**entry, "description": "  "}},
                        {"a": {**entry, "command": "run"}}, {"a": {"name": "test"}}, []):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                book.write_text(json.dumps(invalid), encoding="utf8")
                self.call("--voice-library", book, "--list-voices")
        with self.assertRaises(ValueError):
            self.call(*ENGINE, "--voice", "unknown", "--text", "台北")
        self.run_engine.assert_not_called()

    def test_require_explicit_engine_and_compatible_options(self):
        for options in (("--voice", "teacher"), ("--breeze-cli", self.cli), (*ENGINE, "--download"),
                        (*ENGINE, "--speed", "1"), (*ENGINE, "--gap-ms", "0"), (*ENGINE, "--seed", "-1"),
                        (*ENGINE, "--cfg-scale", "nan"), (*ENGINE, "--out", self.out),
                        (*self.cpu, "--breeze-infer", self.infer)):
            with self.subTest(options=options), self.assertRaises((ValueError, SystemExit)):
                self.call("--text", SCRIPT, *options)
        self.assertFalse(self.out.exists())
        self.run_engine.assert_not_called()

    def test_cpu_separates_spoken_text_from_controls_and_preserves_subtitles(self):
        plan = self.call(*self.cpu, "--text", SCRIPT, "--take", self.take, "--voice", "guide")
        self.run_engine.assert_called_once()
        cmd = self.run_engine.call_args.args[0]
        self.assertEqual(cmd[:2], [str(self.cli), str(self.gguf)])
        self.assertIn("--cpu", cmd)
        self.assertEqual(flag(cmd, "--split-chars"), "0")
        self.assertEqual(float(flag(cmd, "--cfg-scale")), 1)
        self.assertEqual(flag(cmd, "--seed"), "42")
        self.assertEqual(flag(cmd, "--text"), SPOKEN)
        self.assertEqual(flag(cmd, "--instruction"), plan["direction"])
        self.assertNotIn("--ref-audio", cmd)
        self.assertNotIn(SCRIPT, cmd)
        self.assertEqual(plan["delivery"]["backend"], "gguf-cpu")
        self.assertEqual((self.take / "voice.wav").read_bytes(), self.audio)
        self.assertEqual(json.loads((self.take / "plan.json").read_text(encoding="utf-8")), plan)
        self.assertEqual(plan["timing"], "whole_take")
        self.assertEqual(len(plan["cues"]), 1)
        self.assertEqual((self.take / "voice.srt").read_text(encoding="utf-8"),
                         "1\n00:00:00,000 --> 00:00:00,100\n14:30到大甲。\n再買2張票。\n")

    def test_cuda_model_directory_and_custom_settings(self):
        for seed, cfg, extra in (("42", 4, ()), ("0", 1.5, ("--seed", "0", "--cfg-scale", "1.5"))):
            path = self.root / f"{seed}.wav"
            plan = self.call(*self.gpu, "--text", SCRIPT, "--out", path, *extra)
            cmd = self.run_engine.call_args.args[0]
            self.assertEqual(cmd[:3], [sys.executable, str(self.infer), str(self.model)])
            self.assertNotIn("--cpu", cmd)
            self.assertEqual(flag(cmd, "--text"), SPOKEN)
            self.assertEqual(flag(cmd, "--seed"), seed)
            self.assertEqual(float(flag(cmd, "--cfg-scale")), cfg)
            self.assertEqual(plan["delivery"]["backend"], "pytorch-cuda")
            self.assertEqual(path.read_bytes(), self.audio)

    def test_existing_destinations_prevent_inference(self):
        self.out.write_bytes(b"keep")
        self.take.mkdir()
        for flag_name, destination in (("--out", self.out), ("--take", self.take)):
            with self.assertRaises(SystemExit):
                self.call(*self.cpu, "--text", SCRIPT, flag_name, destination)
        self.run_engine.assert_not_called()
        self.assertEqual(self.out.read_bytes(), b"keep")
        self.assertFalse(list(self.take.iterdir()))

    def test_failed_process_never_publishes_partial_output(self):
        self.run_engine.side_effect = None
        self.run_engine.return_value = subprocess.CompletedProcess([], 1)
        with self.assertRaises(ValueError):
            self.call(*self.cpu, "--text", SCRIPT, "--out", self.out)
        self.assertFalse(self.out.exists())

    def test_invalid_wav_does_not_create_take(self):
        for self.audio in (b"invalid", wav_data(rate=16000), wav_data(channels=2),
                           wav_data(sample=b"\0\0"), wav_data()[:-8]):
            with self.subTest(size=len(self.audio)), self.assertRaises((ValueError, EOFError, wave.Error)):
                self.call(*self.cpu, "--text", SCRIPT, "--take", self.take)
            self.assertFalse(self.take.exists())
