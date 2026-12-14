# SPDX-License-Identifier: MIT
"""Check timing, audio extraction and text comparisons without a model or network."""

from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/tw-voice/scripts'))
import check_asr as asr


def audio(raw, rate=16000):
    stream = BytesIO()
    with wave.open(stream, 'wb') as wav:
        wav.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
        wav.writeframes(raw)
    stream.seek(0)
    return wave.open(stream, 'rb')


class CheckASRTests(unittest.TestCase):
    def test_each_cue_has_its_own_limit(self):
        rate = 22050
        plan = {'text': '台中。台北。', 'cues': [
            {'start': 0, 'end': 30, 'text': '台中'},
            {'start': 31, 'end': 40, 'text': '台北'}]}
        cues = asr.intervals(plan, rate, 40 * rate)
        a, b = b'\x01\0' * (30 * rate), b'\x02\0' * (9 * rate)
        recognize = Mock(side_effect=['台中。', '台北'])
        with audio(a + bytes(rate * 2) + b, rate) as source:
            report = asr.check(source, cues, recognize)
        self.assertEqual([c.args for c in recognize.call_args_list], [(a, rate), (b, rate)])
        self.assertEqual([c['differences'] for c in report['cues']], [[], []])
        for bad in [{'text': '台中'}, {'cues': [{'start': 0, 'end': 31, 'text': '台中'}]}]:
            with self.assertRaisesRegex(ValueError, '30 秒'):
                asr.intervals(bad, rate, 40 * rate)

    def test_no_silent_truncation_at_30_seconds(self):
        with self.assertRaisesRegex(ValueError, '30 秒'):
            asr.intervals({'text': '北投'}, 16000, 480001)
        cues = [{'start': 0, 'end': 6.595, 'text': '重新啟動'}]
        self.assertEqual(asr.intervals({'cues': cues}, 22050, 145424)[0][1], 145424)

    def test_bad_cues(self):
        cue = {'text': '大甲', 'start': 0, 'end': 1}
        for case in [None, {}, {'text': '。'}, {'cues': []}, {'cues': [cue, cue]},
                     {'cues': [cue], 'text': '大甲車站'}, {'cues': [{'text': '大甲'}]},
                     *[{'cues': [dict(cue, end=x)]} for x in (True, '1', 0, -1, 2, float('nan'))]]:
            with self.subTest(case=case), self.assertRaises(ValueError):
                asr.intervals(case, 16000, 16000)

    def test_silence_and_uncovered_audio(self):
        recognize = Mock()
        with audio(bytes(32000) + b'\x01\0' * 16000) as source:
            report = asr.check(source, [(0, 16000, '重新啟動')], recognize)
        recognize.assert_not_called()
        self.assertTrue(report['cues'][0]['warnings'])
        self.assertIn('未納入', report['warnings'][-1])
        self.assertEqual(report['cues'][0]['differences'][0]['op'], 'delete')

    def test_diff_preserves_words_numbers_and_negation(self):
        self.assertEqual(asr.differences('下一站，北投。', '下一站 北投'), [])
        self.assertEqual(asr.differences('請不要跳過', '請要跳過')[0]['reference'], '不')
        self.assertEqual(asr.differences('第3次', '第4次')[0]['recognized'], '4')
        self.assertEqual(asr.differences('調整音量', '調整營亮')[0]['op'], 'replace')
        for number in ('-35', '3.5', '35%', '3:5'):
            with self.subTest(number=number):
                self.assertTrue(asr.differences(number, '35'))

    def test_never_download_implicitly_or_overwrite(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(asr, 'urlopen') as fetch:
            path = Path(folder) / 'model.bin'
            with self.assertRaises(FileNotFoundError):
                asr.ensure_model(path, False)
            path.write_bytes(b'wrong model')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                asr.ensure_model(path, True)
            self.assertEqual(path.read_bytes(), b'wrong model')
            fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
