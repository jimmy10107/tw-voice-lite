# SPDX-License-Identifier: MIT
"""Small Taiwanese Mandarin phrase hints. Manual annotations take precedence."""
import re

HINTS = {
    "接著": "ㄐㄧㄝ ˙ㄓㄜ", "跟著": "ㄍㄣ ˙ㄓㄜ",
    "播放": "ㄅㄛˋ ㄈㄤˋ", "一段": "ㄧˊ ㄉㄨㄢˋ",
    "音量": "ㄧㄣ ㄌㄧㄤˋ", "睡著": "ㄕㄨㄟˋ ㄓㄠˊ",
    "銀行行長": "ㄧㄣˊ ㄏㄤˊ ㄏㄤˊ ㄓㄤˇ", "銀行": "ㄧㄣˊ ㄏㄤˊ",
    "行動": "ㄒㄧㄥˊ ㄉㄨㄥˋ", "行程": "ㄒㄧㄥˊ ㄔㄥˊ",
    "一行人": "ㄧˋ ㄒㄧㄥˊ ㄖㄣˊ", "一行字": "ㄧˋ ㄏㄤˊ ㄗˋ",
    "重點": "ㄓㄨㄥˋ ㄉㄧㄢˇ", "重複": "ㄔㄨㄥˊ ㄈㄨˋ",
    "重新": "ㄔㄨㄥˊ ㄒㄧㄣ", "重量": "ㄓㄨㄥˋ ㄌㄧㄤˋ",
    "重播": "ㄔㄨㄥˊ ㄅㄛˋ", "重要": "ㄓㄨㄥˋ ㄧㄠˋ",
    "調整": "ㄊㄧㄠˊ ㄓㄥˇ", "聲調": "ㄕㄥ ㄉㄧㄠˋ",
    "調高": "ㄊㄧㄠˊ ㄍㄠ", "音調": "ㄧㄣ ㄉㄧㄠˋ",
    "音樂": "ㄧㄣ ㄩㄝˋ", "快樂": "ㄎㄨㄞˋ ㄌㄜˋ",
    "樂器": "ㄩㄝˋ ㄑㄧˋ", "配樂": "ㄆㄟˋ ㄩㄝˋ",
    "還沒": "ㄏㄞˊ ㄇㄟˊ", "還錢": "ㄏㄨㄢˊ ㄑㄧㄢˊ",
    "還書": "ㄏㄨㄢˊ ㄕㄨ", "校長": "ㄒㄧㄠˋ ㄓㄤˇ",
    "校對": "ㄐㄧㄠˋ ㄉㄨㄟˋ", "學校": "ㄒㄩㄝˊ ㄒㄧㄠˋ",
    "啟動": "ㄑㄧˇ ㄉㄨㄥˋ", "認識": "ㄖㄣˋ ㄕˋ",
    "垃圾": "ㄌㄜˋ ㄙㄜˋ", "星期": "ㄒㄧㄥ ㄑㄧˊ",
    "角色": "ㄐㄩㄝˊ ㄙㄜˋ", "影片": "ㄧㄥˇ ㄆㄧㄢˋ",
    "研究": "ㄧㄢˊ ㄐㄧㄡˋ", "檔案": "ㄉㄤˇ ㄢˋ",
    "軟體": "ㄖㄨㄢˇ ㄊㄧˇ", "會計": "ㄎㄨㄞˋ ㄐㄧˋ",
    "調低": "ㄊㄧㄠˊ ㄉㄧ", "訊息": "ㄒㄩㄣˋ ㄒㄧˊ",
}
WORD = re.compile(r"\[([㐀-䶿一-鿿𠀀-𲎯]+)\]\{([^{}\n]+)\}")
SYLLABLE = re.compile(r"(?:˙[ㄅ-ㄩ]{1,3}|[ㄅ-ㄩ]{1,3}[ˉˊˇˋ˙]?)")
BRACKETS = set("[]{}")
KEYS = sorted(HINTS, key=len, reverse=True)


def annotate(script):
    """Return plain text, per-character overrides and a compact review list."""
    text, readings, review = [], [], []
    i = 0
    while i < len(script):
        manual = WORD.match(script, i)
        if manual:
            word, pronunciation = manual.groups()
            i = manual.end()
        else:
            if script[i] in BRACKETS:
                raise ValueError("注音格式範例 [同行]{ㄊㄨㄥˊ ㄏㄤˊ}")
            word = next((w for w in KEYS if script.startswith(w, i)), None)
            if word is None:
                text.append(script[i])
                readings.append(None)
                i += 1
                continue
            pronunciation = HINTS[word]
            i += len(word)
        parts = pronunciation.split()
        if len(parts) != len(word) or not all(SYLLABLE.fullmatch(z) for z in parts):
            raise ValueError(f"請逐字檢查「{word}」的注音，每字一個音節，以空格隔開")
        review.append({"start": len(text), "word": word, "zhuyin": " ".join(parts),
                       "source": "manual" if manual else "hint"})
        text.extend(word)
        readings.extend(parts)
    return {"text": "".join(text), "readings": readings, "review": review}
