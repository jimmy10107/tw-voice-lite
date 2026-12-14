# SPDX-License-Identifier: MIT
"""Traditional Chinese script planning. Timing presets are creative choices."""
import json
from pathlib import Path
import re

from normalize_tw import normalize
from readings import annotate

DIRECTION = (
    "請用台灣華語朗讀繁體中文。自然融合台中與台北日常對話的口音與語調，"
    "像和身旁一個人說話。全程維持同一聲線，語組內自然連讀，轉折換氣，句尾收住。"
    "地名、數字和否定詞要清楚，保留台灣的字音和自然輕重，避免播報腔、誇張捲舌或刻意消去捲舌。"
    "只念提供的文字，不要自行加語助詞、開場白或解說。"
)
# speed, target pause between phrases in ms (not added on top of model rests), direction
STYLES = {
    "natural": (0.89, 345, "語氣放鬆，重點落在動作和對象，問句留一點回應的空間。"),
    "lesson": (0.84, 475, "像在旁邊示範操作，動作講清楚，每一步之間留時間跟上。"),
    "story": (0.87, 395, "像在分享剛發生的事，轉場稍停，情緒隨內容自然起伏。"),
}
# Only unambiguous disyllabic units in the local phoneme renderer.
PAIRS = set("你好 可以 很好 請你 請選 點選 改版 手寫 了解 瞭解 早起 鼓掌 "
            "老闆 所以 影響 語法 管理 永遠 水果 總統 講解 展覽 旅館 口語 走走 轉角 整理 處理 北海 北美 早點 北港 想找 等你 哪裡".split())
BOUNDARY = re.compile(r'(?:[。？！?!；;]+[」』”’）】》]*|\r?\n)+')
MARKUP = re.compile(r'\[([^\[\]]+)\]\{[^{}]+\}')


def read_json(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("請提供 JSON 物件")
    return data


def profile(style, rhythm=None, speed=None, gap_ms=None):
    rate, pause, instruction = STYLES[style]
    result = dict(style=style, speed=rate if speed is None else speed, pause_ms=pause,
                  extra_ms=gap_ms, target_cps=None, direction=DIRECTION + instruction)
    if rhythm is not None:
        data = read_json(rhythm)
        if data.get("schema") != "tw-voice.rhythm.v1":
            raise ValueError("請提供 calibrate.py 的節奏檔")
        for key, low, high in (("target_cps", 1.5, 8), ("pause_ms", 180, 2000), ("taipei_weight", 0, 1)):
            value = data.get(key)
            if key == "pause_ms" and value is None:
                continue
            if type(value) not in (int, float) or not low <= value <= high:
                raise ValueError(f"節奏檔的 {key} 無效")
        if speed is None:
            result["target_cps"] = data["target_cps"]
        result["reference_weight_taipei"] = data["taipei_weight"]
        result["reference_pause_ms"] = data.get("pause_ms")
    return result


def target_pause(part, config):
    if config.get("reference_pause_ms") is not None:
        return config["reference_pause_ms"]
    end = part.rstrip('」』”’）】》')
    if end.endswith(("，", ",", "；", ";", "：", ":")):
        return 180
    return config["pause_ms"] + (120 if end.endswith(("？", "?")) else 0)


def chunks(script):
    """Keep quoted punctuation, number groups, names and explicit overrides intact."""
    start = 0
    for stop in [m.end() for m in BOUNDARY.finditer(script)] + [len(script)]:
        sentence = script[start:stop].strip()
        start = stop
        if not sentence or not sentence.strip("，。、！？!?；;：…— \t"):
            continue
        # Prefer existing breath boundaries over splitting a long unpunctuated word.
        buf = ""
        for phrase in re.split(r"(?<=，)|(?<=[,：])(?!\d)", sentence):
            if buf and len(MARKUP.sub(r"\1", buf + phrase)) > 40:
                yield buf
                buf = ""
            buf += phrase
        if buf:
            yield buf


def prepare(script, config, overrides=None, numbers=True):
    parts, alerts = [], []
    for number, chunk in enumerate(chunks(script), 1):
        spoken, warnings = normalize(chunk) if numbers else (chunk, [])
        plan = annotate(spoken, overrides)
        plan["display"] = MARKUP.sub(r"\1", chunk)
        if re.search("[a-zA-Z]", plan["text"]):
            warnings.append("英文、型號與縮寫請先確認讀法，本機注音引擎需另備口語稿。")
        alerts.extend(f"第 {number} 段　{msg}" for msg in warnings + plan.get("warnings", []))
        parts.append(plan)
    if not parts:
        raise ValueError("請提供有文字的稿件")
    text = "\n".join(p["text"] for p in parts)
    review, pos = [], 0
    for p in parts:
        review.extend({**item, "start": item["start"] + pos} for item in p["review"])
        pos += len(p["text"]) + 1
    if "reference_weight_taipei" in config and config["reference_pause_ms"] is None:
        alerts.append("參考音未能量測句間停頓，沿用原有停頓設定。")
    return parts, dict(text=text, source=script, direction=config["direction"],
                       delivery={k: v for k, v in config.items() if k != "direction"},
                       review=review, warnings=alerts)


def connected(plan, readings):
    """Apply 3+3 -> 2+3 only inside known pairs. Explicit readings remain exact."""
    fixed = set()
    for item in plan["review"]:
        if item["source"] in ("manual", "override"):
            fixed.update(range(item["start"], item["start"] + len(item["word"])))
    changes = []
    for i in range(len(readings) - 1):
        word = plan["text"][i:i+2]
        if ((word in PAIRS or (word == "起走" and i and plan["text"][i-1] == "一"))
                and not fixed.intersection((i, i+1))
                and all((r or "").endswith("ˇ") for r in readings[i:i+2])):
            # Longer low-tone chains depend on phrasing. Leave them for review.
            if (i > 0 and (readings[i-1] or "").endswith("ˇ") and word != "可以") or (
                    i+2 < len(readings) and (readings[i+2] or "").endswith("ˇ")):
                continue
            changes.append({"word": word, "index": i, "from": readings[i], "to": readings[i][:-1] + "ˊ"})
    return changes


def subtitles(cues):
    def stamp(time):
        seconds, ms = divmod(round(time * 1000), 1000)
        minutes, sec = divmod(seconds, 60)
        hour, minute = divmod(minutes, 60)
        return f"{hour:02d}:{minute:02d}:{sec:02d},{ms:03d}"
    return "\n\n".join(f"{i}\n{stamp(p['start'])} --> {stamp(p['end'])}\n{p['display']}"
                       for i, p in enumerate(cues, 1)) + "\n"
