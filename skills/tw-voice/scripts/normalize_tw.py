# SPDX-License-Identifier: MIT
"""Conservative number expansion for a separate Taiwan Mandarin spoken script."""
import re
from datetime import date, time
from unicodedata import normalize as unicode_normalize

_DIGITS = '零一二三四五六七八九'
_UNITS = {
    'km': '公里', 'cm': '公分', 'mm': '毫米', 'kg': '公斤', 'mL': '毫升',
    'm': '公尺', 'g': '公克', 'L': '公升', 'px': '像素', 'ms': '毫秒',
}
_COUNTERS = (
    '公斤 公克 公里 公尺 公分 公升 毫米 毫升 毫秒 小時 分鐘 秒鐘 星期 '
    '公頃 平方公尺 個 位 人 天 次 份 本 張 輛 杯 件 台 臺 頁 步 秒 '
    '週 歲 站 片 顆 支 隻 組 堂 間 套 班 筆 條 段'
).split()
_SUFFIX = '|'.join(sorted(set(_COUNTERS) | _UNITS.keys() | {'元', '%', '％', '°C', '℃'},
                          key=len, reverse=True))
# Match compound numbers as a whole so the tail of 1.2.3 or 2–5 is never spoken alone.
_TOKEN = re.compile(
    r'(?P<protected>\[[^\]\n]*\]\{[^}\n]*\}|`[^`\n]*`)'
    r'|(?P<date>(?:民國[ \t]*)?\d+[ \t]*年(?:[ \t]*\d+[ \t]*月(?:[ \t]*\d+[ \t]*[日號])?)?'
    r'|\d+[ \t]*月(?:[ \t]*\d+[ \t]*[日號])?)'
    r'|(?P<clock>\d+[ \t]*[時點](?:[ \t]*\d+[ \t]*分)?)'
    r'|(?P<phone>09\d{2}(?P<sep>[- ])\d{3}(?P=sep)\d{3})'
    r'|(?P<currency>NT\$[ \t]*)?'
    r'(?P<number>\d+(?:[.,．/／:：]\d+|[ \t]*[-－~～–—×至到][ \t]*\d+)*)'
    rf'(?P<unit>[ \t]*(?:{_SUFFIX}))?'
)


def _digits(s):
    return ''.join(_DIGITS[int(c)] for c in s)


def _integer(n, counter=False):
    """Read up to eight digits, retaining interior zeros and natural 兩 for counts."""
    if not 0 <= n < 100_000_000:
        raise ValueError
    if n < 10:
        return '兩' if counter and n == 2 else _DIGITS[n]
    result = ''
    for magnitude, word in ((10000, '萬'), (1000, '千'), (100, '百'), (10, '十'), (1, '')):
        count, n = divmod(n, magnitude)
        if not count:
            continue
        if not (magnitude == 10 and count == 1 and not result):
            result += _integer(count, magnitude >= 100)
        result += word
        if 0 < n < magnitude // 10:
            result += '零'
    return result


def _calendar(s, ordinal=False):
    parts = re.fullmatch(
        r'(?:民國)?(?:(\d{1,4})年)?(?:(\d{1,2})月)?(?:(\d{1,2})[日號])?', s
    )
    if not parts:
        raise ValueError
    year, month, day = parts.groups()
    roc = s.startswith('民國')
    y = int(year) if year else 2000  # Without a year, allow Feb. 29.
    if not y or (roc and not year):
        raise ValueError
    date(y + (1911 if roc else 0), int(month or 1), int(day or 1))
    result = ''
    if year:
        if roc:
            result = '民國' + _integer(y) + '年'
        elif len(year) == 4:
            result = _digits(year) + '年'
        elif not month and not year.startswith('0'):
            result = _integer(y, not ordinal) + '年'
        else:
            raise ValueError
    if month:
        result += _integer(int(month)) + '月'
    if day:
        result += _integer(int(day)) + s[-1]
    return result


def _expand(match, ordinal):
    raw = unicode_normalize('NFKC', match[0])
    compact = re.sub(r'[ \t]', '', raw)
    if match['date']:
        return _calendar(compact, ordinal)
    if match['phone'] or re.fullmatch(r'09\d{8}', compact):
        return _digits(compact.replace('-', ''))
    iso = re.fullmatch(r'(\d{4})([-/])(\d{2})\2(\d{2})', raw)
    if iso:
        return _calendar(f'{iso[1]}年{iso[3]}月{iso[4]}日')
    clock = re.fullmatch(r'(\d{1,2}):(\d{2})|(\d{1,2})([時點])(?:(\d{1,2})分)?', compact)
    if clock:
        hour, minute = int(clock[1] or clock[3]), int(clock[2] or clock[5] or 0)
        time(hour, minute)
        rest = '整' if clock[2] or clock[5] else ''
        if minute:
            rest = ('零' if minute < 10 else '') + _integer(minute) + '分'
        return _integer(hour, not ordinal) + (clock[4] or '點') + rest
    unit = unicode_normalize('NFKC', (match['unit'] or '').strip())
    if (match['currency'] and unit not in ('', '元')) or (not unit and not match['currency']):
        raise ValueError
    number = unicode_normalize('NFKC', match['number'])
    if not re.fullmatch(r'(?:0|[1-9]\d*|[1-9]\d{0,2}(?:,\d{3})+)(?:\.\d+)?', number):
        raise ValueError
    whole, _, fraction = number.replace(',', '').partition('.')
    spoken = _integer(int(whole), not ordinal and not fraction and unit not in ('%', '°C'))
    if fraction:
        spoken += '點' + _digits(fraction)
    if match['currency']:
        return '新臺幣' + spoken + '元'
    if unit == '%':
        return '百分之' + spoken
    if unit == '°C':
        return '攝氏' + spoken + '度'
    return spoken + _UNITS.get(unit, unit)


def normalize(text: str) -> tuple[str, list[str]]:
    """Return a spoken copy and review warnings. Keep unresolved tokens verbatim."""
    warnings = []

    def replace(match):
        if match['protected']:
            return match[0]
        before = text[max(0, match.start() - 24):match.start()]
        after = text[match.end():]
        try:
            if (re.search(r'[a-zA-Z0-9＿_.]$', before)
                    or re.search(r'[＃#$－+\-～~−／/–—×]$|(?:比分|比數|比例|編號|版本|型號|代碼|帳號)$', before.rstrip())
                    or re.match(r'[A-Za-z_]|[ \t]*[-－～~–—×/／]\d', after)
                    or ((match['phone'] or match['clock']) and after[:1].isdigit())
                    or (match['currency'] and after.lstrip().startswith(('萬', '億', '千', '百')))
                    or (match[0].endswith(('台', '臺')) and after.startswith(('中', '北', '南', '東', '灣')))):
                raise ValueError
            return _expand(match, before.rstrip().endswith('第'))
        except ValueError:
            warnings.append(f'原稿位置 {match.start()} 的數字、日期或代碼請確認讀法，已保留原文。')
            return match[0]

    return _TOKEN.sub(replace, text), warnings
