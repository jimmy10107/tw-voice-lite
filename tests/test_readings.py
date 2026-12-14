# SPDX-License-Identifier: MIT
"""Taiwan Mandarin pronunciation tests, independent of any synthesis backend."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/tw-voice/scripts"))
from readings import HINTS, SYLLABLE, annotate


class TaiwanReadingsTests(unittest.TestCase):
    def assertPhrase(self, script, expected):
        self.assertEqual(annotate(script)["readings"], expected.split())

    def test_taiwan_names_and_original_spelling(self):
        self.assertPhrase("台中大甲日南", "ㄊㄞˊ ㄓㄨㄥ ㄉㄚˋ ㄐㄧㄚˇ ㄖˋ ㄋㄢˊ")
        self.assertPhrase("臺北北投", "ㄊㄞˊ ㄅㄟˇ ㄅㄟˇ ㄊㄡˊ")
        self.assertPhrase("行天宮大稻埕", "ㄒㄧㄥˊ ㄊㄧㄢ ㄍㄨㄥ ㄉㄚˋ ㄉㄠˋ ㄔㄥˊ")
        for text in ("從臺北，搭高鐵到台中。", "從台北，搭高鐵到臺中。"):
            plan = annotate(text)
            self.assertEqual(plan["text"], text)
            self.assertEqual(len(plan["readings"]), len(text))
            self.assertEqual(plan["warnings"], [])
            self.assertIsNone(plan["readings"][3])

    def test_phrase_boundaries(self):
        self.assertPhrase("重看重點", "ㄔㄨㄥˊ ㄎㄢˋ ㄓㄨㄥˋ ㄉㄧㄢˇ")
        self.assertPhrase("調音量", "ㄊㄧㄠˊ ㄧㄣ ㄌㄧㄤˋ")
        self.assertPhrase("調整色調", "ㄊㄧㄠˊ ㄓㄥˇ ㄙㄜˋ ㄉㄧㄠˋ")
        self.assertPhrase("跟著接著睡著", "ㄍㄣ ˙ㄓㄜ ㄐㄧㄝ ˙ㄓㄜ ㄕㄨㄟˋ ㄓㄠˊ")
        self.assertPhrase("著作著火著手", "ㄓㄨˋ ㄗㄨㄛˋ ㄓㄠˊ ㄏㄨㄛˇ ㄓㄨㄛˊ ㄕㄡˇ")
        self.assertPhrase("還沒還書", "ㄏㄞˊ ㄇㄟˊ ㄏㄨㄢˊ ㄕㄨ")
        self.assertPhrase("長大後長大衣", "ㄓㄤˇ ㄉㄚˋ ㄏㄡˋ ㄔㄤˊ ㄉㄚˋ ㄧ")
        self.assertPhrase("兩位同行一起同行", "ㄌㄧㄤˇ ㄨㄟˋ ㄊㄨㄥˊ ㄏㄤˊ ㄧˋ ㄑㄧˇ ㄊㄨㄥˊ ㄒㄧㄥˊ")

    def test_counted_rows(self):
        plan = annotate("五行文字，陰陽五行")
        self.assertEqual([z for c, z in zip(plan["text"], plan["readings"]) if c == "行"],
                         ["ㄏㄤˊ", "ㄒㄧㄥˊ"])
        self.assertPhrase("一行人一行字", "ㄧˋ ㄒㄧㄥˊ ㄖㄣˊ ㄧˋ ㄏㄤˊ ㄗˋ")
        self.assertEqual(annotate("第十一行程式碼")["readings"][3], "ㄏㄤˊ")
        self.assertEqual(annotate("兩行字幕")["readings"][1], "ㄏㄤˊ")
        self.assertEqual(annotate("第一行政區")["readings"][2], "ㄒㄧㄥˊ")

    def test_local_sandhi_only(self):
        self.assertPhrase("一次一天一起", "ㄧˊ ㄘˋ ㄧˋ ㄊㄧㄢ ㄧˋ ㄑㄧˇ")
        self.assertPhrase("不要不行", "ㄅㄨˊ ㄧㄠˋ ㄅㄨˋ ㄒㄧㄥˊ")
        self.assertPhrase("你好可以", "ㄋㄧˇ ㄏㄠˇ ㄎㄜˇ ㄧˇ")
        self.assertEqual(annotate("第一次")["readings"][1], "ㄧ")
        for text in ("十一點", "第十一段", "零一遍", "〇一個", "一二三一台", "一點五", "三點一個"):
            self.assertNotIn("ㄧˊ", annotate(text)["readings"])
            self.assertNotIn("ㄧˋ", annotate(text)["readings"])

    def test_warn_about_unresolved_readings(self):
        plan = annotate("同行看東西，調。")
        self.assertEqual(plan["readings"], [None] * len(plan["text"]))
        self.assertEqual(len(plan["warnings"]), 3)
        self.assertIn("同行", plan["warnings"][0])
        self.assertIn("東西", plan["warnings"][1])
        self.assertIn("調", plan["warnings"][2])
        self.assertFalse(annotate("[同行]{ㄊㄨㄥˊ ㄒㄧㄥˊ}")["warnings"])

    def test_conflicts_and_review_offsets(self):
        glossary = {"行長": "ㄏㄤˊ ㄔㄤˊ", "行": "ㄒㄧㄥˊ"}
        plan = annotate("銀行[行]{ㄏㄤˊ}長。行長。", glossary)
        self.assertEqual(plan["readings"][:4], ["ㄧㄣˊ", "ㄒㄧㄥˊ", "ㄏㄤˊ", "ㄔㄤˊ"])
        self.assertEqual(plan["readings"][5:7], ["ㄏㄤˊ", "ㄔㄤˊ"])
        self.assertTrue(any("單字" in w for w in plan["warnings"]))
        self.assertEqual(plan["text"], "銀行行長。行長。")
        self.assertEqual([r["source"] for r in plan["review"]],
                         ["hint", "override", "manual", "override", "override"])
        for r in plan["review"]:
            left, right = r["start"], r["start"] + len(r["word"])
            self.assertEqual(plan["text"][left:right], r["word"])
            self.assertEqual(plan["readings"][left:right], r["zhuyin"].split())
        self.assertPhrase("銀行行長", "ㄧㄣˊ ㄏㄤˊ ㄏㄤˊ ㄓㄤˇ")

    def test_validate_even_unused_overrides(self):
        for bad in ([], {"": "ㄧ"}, {"詞": 3}, {"行.": "ㄏㄤˊ ㄏㄤˊ"},
                    {"同行": "ㄏㄤˊ"}, {"行": "xíng"}, {"行": "ㄅㄅˊ"}):
            with self.subTest(override=bad), self.assertRaises(ValueError):
                annotate("台中", bad)
        for term, hint in HINTS.items():
            with self.subTest(term=term):
                self.assertEqual(len(term), len(hint.split()))
                self.assertTrue(all(SYLLABLE.fullmatch(z) for z in hint.split()))


if __name__ == "__main__":
    unittest.main()
