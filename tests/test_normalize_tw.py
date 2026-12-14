# SPDX-License-Identifier: MIT
"""Offline tests for Taiwan Mandarin spoken text and ambiguous numeric strings."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/tw-voice/scripts'))
from normalize_tw import normalize


class NormalizeTWTests(unittest.TestCase):
    def check(self, source, spoken):
        self.assertEqual(normalize(source), (spoken, []))
        self.assertEqual(normalize(spoken), (spoken, []))

    def test_tour(self):
        self.check('2026年12月14日，14:30從台中出發。\n2小時後抵達[臺北]{ㄊㄞˊ ㄅㄟˇ}。',
                   '二零二六年十二月十四日，十四點三十分從台中出發。\n兩小時後抵達[臺北]{ㄊㄞˊ ㄅㄟˇ}。')

    def test_calendar(self):
        self.check('民國 113 年 2 月 29 日，2024-02-29，2024/02/29。',
                   '民國一百一十三年二月二十九日，二零二四年二月二十九日，二零二四年二月二十九日。')
        self.check('3月12號09:05集合，12:00解散。', '三月十二號九點零五分集合，十二點整解散。')
        self.check('2年3個月', '兩年三個月')

    def test_ordinals_and_clocks(self):
        self.check('第2站、第2步、第2年，下午2點半上車，16時05分下車。',
                   '第二站、第二步、第二年，下午兩點半上車，十六時零五分下車。')

    def test_financial(self):
        self.check('NT$1,250，NT$ 2,000 元，3.05%，２０．０１％。',
                   '新臺幣一千兩百五十元，新臺幣兩千元，百分之三點零五，百分之二十點零一。')
        self.check('100,001元和10,010元', '十萬零一元和一萬零一十元')

    def test_units(self):
        self.check('2人、12位、2公里10公尺、3.5 km、500 mL、22°C、100ms。',
                   '兩人、十二位、兩公里十公尺、三點五公里、五百毫升、攝氏二十二度、一百毫秒。')
        self.check('NT$1,250 3.05% 2分鐘', '新臺幣一千兩百五十元 百分之三點零五 兩分鐘')

    def test_phone(self):
        for number in ('0900-000-000', '0900 000 000', '0900000000'):
            self.check(number, '零九零零零零零零零零')

    def test_do_not_guess(self):
        for source in ('台北101', '比例1:20', '比分2:10', 'v1.2.3', 'A-12', '100-200元',
                       '2 到 3人', '3~5公里', '3.0.1公斤', '3/4', '-2°C', '4.5:1',
                       '200KB', 'A3kg', '003張', 'NT$12.5萬', '$500元', '2026年2月29日',
                       '民國112年2月29日', '2026-13-14', '00月03日', '24:00',
                       '12555年', '11:60', '12345678901234人', '09XX-XXX-XXX'):
            with self.subTest(source=source):
                copy, warnings = normalize(source)
                self.assertEqual(copy, source)
                self.assertTrue(warnings)
                self.assertNotIn(source, ' '.join(warnings))

    def test_untouched_text(self):
        self.check('繁體中文配音，語音啟動！\n[重新]{ㄔㄨㄥˊ ㄒㄧㄣ}啟動，`NT$123`，GitHub。',
                   '繁體中文配音，語音啟動！\n[重新]{ㄔㄨㄥˊ ㄒㄧㄣ}啟動，`NT$123`，GitHub。')
        copy, warnings = normalize('試試版本1.2.3，停2秒。')
        self.assertEqual(copy, '試試版本1.2.3，停兩秒。')
        self.assertEqual(len(warnings), 1)


if __name__ == '__main__':
    unittest.main()
