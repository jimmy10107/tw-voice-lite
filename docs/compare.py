#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""只改「接著」一條讀音提示，比較詞典、調整後音節與兩份 WAV。

在儲存庫根目錄執行，先備妥 speak.py 的依賴和本機模型檔。
python3 docs/compare.py --model-dir breeze2-assets --out comparison
"""

import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch
import wave


TEXT = "請重新啟動。接著調整音量，播放一段音樂。"
WORD = "接著"
SPEED = 0.9
GAP_MS = 250


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True, help="本機 Breeze2-VITS 模型目錄")
    parser.add_argument("--out", type=Path, required=True, help="尚未建立的輸出目錄")
    args = parser.parse_args()
    scripts = Path("skills/tw-voice-lite/scripts")
    if not (scripts / "speak.py").is_file():
        parser.error("請在儲存庫根目錄執行")
    sys.path.insert(0, str(scripts.resolve()))
    import readings
    import speak

    speak.assets(args.model_dir)
    # 暫時更換記憶體中的詞表和排序索引，結束後自動還原。
    without = readings.HINTS.copy()
    del without[WORD]
    with patch.object(readings, "HINTS", without), patch.object(
        readings, "KEYS", sorted(without, key=len, reverse=True)
    ):
        a = readings.annotate(TEXT)
    b = readings.annotate(TEXT)
    left = TEXT.index(WORD)
    right = left + len(WORD)
    if a["text"] != TEXT or b["text"] != TEXT:
        raise ValueError("原文已改變")
    if any(a["readings"][left:right]) or not all(b["readings"][left:right]):
        raise ValueError("請檢查兩組是否正確切換詞組提示")

    reports = {}
    args.out.mkdir(parents=True, exist_ok=False)
    for label, plan in (("A", a), ("B", b)):
        seq, aligned = speak.phonemes(plan, args.model_dir)
        wav = args.out / f"{label}.wav"
        speak.render(seq, args.model_dir, SPEED, GAP_MS, wav)
        with wave.open(str(wav), "rb") as audio:
            frames, rate = audio.getnframes(), audio.getframerate()
        reports[label] = {
            "word_input": aligned[left:right],
            "aligned": aligned,
            "segments": list(speak.split(seq)),
            "frames": frames, "sample_rate": rate, "seconds": frames / rate,
        }
    changed = [i for i, (x, y) in enumerate(zip(reports["A"]["aligned"], reports["B"]["aligned"]))
               if x != y]
    if any(not left <= i < right for i in changed):
        raise ValueError("目標詞之外還有讀音差異")
    result = {
        "text": TEXT, "word": WORD, "speed": SPEED, "gap_ms": GAP_MS,
        "model_revision": speak.REV, "changed_indices": changed, **reports,
    }
    report = json.dumps(result, ensure_ascii=False, indent=2)
    (args.out / "report.json").write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
