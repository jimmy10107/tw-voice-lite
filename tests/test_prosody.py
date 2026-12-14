# SPDX-License-Identifier: MIT
import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/tw-voice/scripts"
sys.path.insert(0, str(SCRIPTS))
from prosody import profile, prepare, subtitles, target_pause, chunks
from speak import local_sequences, paced


class DeliveryTests(unittest.TestCase):
    def test_spoken_and_written_are_distinct(self):
        script = "14:30到[大甲]{ㄉㄚˋ ㄐㄧㄚˇ}。\n再買2張票！"
        parts, report = prepare(script, profile("natural"))
        self.assertEqual(report["source"], script)
        self.assertEqual(report["text"], "十四點三十分到大甲。\n再買兩張票！")
        self.assertEqual(parts[0]["display"], "14:30到大甲。")
        self.assertIn("台中", report["direction"])
        self.assertIn("台北", report["direction"])
        for row in report["review"]:
            self.assertEqual(report["text"][row["start"]:][:len(row["word"])], row["word"])
        parts, _ = prepare(script, profile("natural"), numbers=False)
        self.assertEqual(parts[0]["text"], "14:30到大甲。")

    def test_srt_and_quoted_boundaries(self):
        script = "她問：「可以嗎？」\r\n明天見。"
        self.assertEqual(list(chunks(script)), ["她問：「可以嗎？」", "明天見。"])
        part = {"display": "下午2點", "start": 59.9999, "end": 3605.19}
        self.assertEqual(subtitles([part]), "1\n00:01:00,000 --> 01:00:05,190\n下午2點\n")

    def test_local_sandhi_respects_confirmed_readings(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "lexicon.txt").write_text("你 ㄋ ㄧ ˇ\n", encoding="utf8")
            parts, _ = prepare("你好。你[好]{ㄏㄠˇ}。可以。", profile("natural"),
                               overrides={"可以": "ㄎㄜˇ ㄧˇ"})
            cues = local_sequences(parts, folder, True)
            self.assertEqual(cues[0]["phones"], "ㄋㄧˊㄏㄠˇ。")
            self.assertEqual(cues[1]["phones"], "ㄋㄧˇㄏㄠˇ。")
            self.assertEqual(cues[2]["phones"], "ㄎㄜˇㄧˇ。")
            self.assertEqual(local_sequences(parts, folder, False)[0]["phones"], "ㄋㄧˇㄏㄠˇ。")
            self.assertEqual(parts[0]["readings"][0], "ㄋㄧˇ")

    def test_invalid_script_and_unresolved_acronym(self):
        with self.assertRaises(ValueError):
            prepare("？！", profile("natural"))
        self.assertTrue(prepare("請看 API。", profile("natural"))[1]["warnings"])

    def test_pause_priority(self):
        natural, lesson = profile("natural"), profile("lesson")
        self.assertGreater(target_pause("好嗎？」", natural), target_pause("好。", natural))
        self.assertGreater(target_pause("好。", lesson), target_pause("好。", natural))
        self.assertLess(target_pause("接著，", lesson), target_pause("接著。", lesson))

    def test_rhythm_constraints_and_manual_priority(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, "p.json")
            data = dict(schema="tw-voice.rhythm.v1", target_cps=4, pause_ms=380, taipei_weight=.5)
            path.write_text(json.dumps(data))
            config = profile("lesson", path)
            self.assertEqual(target_pause("好？", config), 380)
            self.assertEqual(config["target_cps"], 4)
            manual = profile("lesson", path, speed=1.04, gap_ms=0)
            self.assertIsNone(manual["target_cps"])
            self.assertEqual((manual["speed"], manual["extra_ms"]), (1.04, 0))
            for key, bad in (("target_cps", 0), ("target_cps", float("nan")),
                             ("pause_ms", -1), ("taipei_weight", True), ("schema", "x")):
                path.write_text(json.dumps({**data, key: bad}))
                with self.assertRaises(ValueError):
                    profile("natural", path)

    def test_measured_rate_and_nearest_retry(self):
        def synth(phones, speed):
            return [1000] * round(2000 / speed)
        cfg = profile("natural", speed=1)
        cfg["target_cps"] = 5
        error, audio, _, _, speed, cps = paced({"phones": "test", "count": 8}, cfg, 1000, synth)
        self.assertAlmostEqual(speed, 1.25)
        self.assertEqual((cps, error, len(audio)), (5, 0, 1600))


if __name__ == "__main__":
    unittest.main()
