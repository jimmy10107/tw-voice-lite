#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Measure and blend the timing of two user-labelled Mandarin recordings locally."""
import argparse
from array import array
import json
import math
from pathlib import Path
import re
from statistics import median
import wave


HAN = re.compile(r"[〇㐀-䶿一-鿿豈-﫿𠀀-𲎯]")
PUNCTUATION = "，、。！？；：…—「」『』《》〈〉（）“”‘’﹁﹂,.!?;:\"'()"


def timing(samples, rate, channels=1):
    """Return [start, stop) and internal pauses in sample frames, at 10 ms resolution.

    Samples are mono by default or interleaved. Compare mean-square energy across
    channels to avoid phase cancellation. Cast *before* squaring for int16 input.
    """
    if rate < 100 or channels not in (1, 2) or len(samples) % channels:
        raise ValueError("取樣頻率或聲道資料無效")
    n = len(samples) // channels
    # Round absolute window boundaries, avoiding drift at e.g. 22050 Hz.
    edges = [(i * rate + 50) // 100 for i in range((100 * n + rate - 1) // rate)]
    if not edges or edges[-1] < n:
        edges.append(n)
    energy = []
    for left, right in zip(edges, edges[1:]):
        block = samples[left * channels:right * channels]
        energy.append(sum(float(x) ** 2 for x in block) / len(block))
    gate = max(energy, default=0) * 0.04 ** 2
    if not (gate > 0 and math.isfinite(gate)):
        raise ValueError("找不到可量測的聲音")
    active = [i for i, value in enumerate(energy) if value > gate]
    gaps = [edges[b] - edges[a + 1] for a, b in zip(active, active[1:])
            if (b - a - 1) * 10 >= 180]
    return edges[active[0]], edges[active[-1] + 1], gaps


def measure(audio: Path, transcript: Path):
    """Estimate articulation rate from a matching transcript, without speaker data."""
    if not transcript.is_file() or transcript.stat().st_size > 16384:
        raise ValueError("請提供 16 KiB 以內的逐字稿檔案")
    script = transcript.read_text(encoding="utf-8-sig")
    words = "".join(c for c in script if not c.isspace() and c not in PUNCTUATION)
    if not 8 <= len(words) <= 480 or HAN.sub("", words):
        raise ValueError("逐字稿限 8–480 個漢字及常用標點，請將數字與符號寫成實際念法")
    if not audio.is_file():
        raise ValueError("請提供本機 WAV 檔案")
    with wave.open(str(audio), "rb") as wav:
        channels, width, rate, n, compression, _ = wav.getparams()
        if width != 2 or channels not in (1, 2) or compression != "NONE" or not 8000 <= rate <= 96000:
            raise ValueError("請使用單聲道或雙聲道 8–96 kHz、16 位元 PCM WAV")
        if not 2 * rate <= n <= 60 * rate:
            raise ValueError("請提供 2–60 秒的參考音檔")
        raw = wav.readframes(n + 1)
    if len(raw) != n * channels * 2:
        raise ValueError("WAV 資料長度與標頭不符")
    pcm = array("h", raw)
    if max(map(abs, pcm)) < 128 or sum(abs(x) >= 32767 for x in pcm) > 0.01 * len(pcm):
        raise ValueError("參考音檔音量過小、無聲或削波過多")
    start, stop, gaps = timing(pcm, rate, channels)
    seconds = (stop - start - sum(gaps)) / rate
    cps = len(words) / seconds
    if not 1.5 <= cps <= 8 or max(gaps, default=0) > 2 * rate:
        raise ValueError("字速或停頓異常，請核對逐字稿並選用自然連續的清晰人聲")
    return {
        "characters": len(words),
        "speech_seconds": round(seconds, 4),
        "cps": round(cps, 4),
        "pause_count": len(gaps),
        "pause_ms": round(1000 * median(gaps) / rate) if gaps else None,
    }


def blend(taichung, taipei, taipei_weight=0.5):
    if not 0 <= taipei_weight <= 1:
        raise ValueError("台北參考音的權重必須介於 0 與 1 之間")
    selected = [(s, w) for s, w in ((taichung, 1 - taipei_weight), (taipei, taipei_weight)) if w]
    warnings = ["僅估算兩段錄音的節奏。地區由提供者標示，未辨識口音、仿製聲線或驗證逐字稿。"]
    pause = None
    if all(s["pause_ms"] is not None for s, _ in selected):
        pause = round(sum(s["pause_ms"] * w for s, w in selected))
    else:
        warnings.append("部分參考音沒有測到 180 毫秒以上的停頓，句間停頓沿用預設。")
    return {
        "schema": "tw-voice.rhythm.v1",
        "target_cps": round(sum(s["cps"] * w for s, w in selected), 4),
        "pause_ms": pause,
        "taipei_weight": taipei_weight,
        "taichung": taichung,
        "taipei": taipei,
        "warnings": warnings,
    }


def main():
    parser = argparse.ArgumentParser(
        description="用有授權的台中、台北參考錄音和逐字稿估算混合節奏。請選用無配樂的單人清晰錄音。",
        allow_abbrev=False)
    for name in ("taichung", "taipei"):
        parser.add_argument("--" + name, required=True, nargs=2, type=Path, metavar=("WAV", "TXT"))
    parser.add_argument("--taipei-weight", type=float, default=0.5, help="台北錄音權重 0–1，預設各半")
    parser.add_argument("--out", required=True, type=Path, help="新建的節奏 JSON 路徑")
    args = parser.parse_args()
    try:
        if args.out.suffix.lower() != ".json":
            parser.error("輸出檔名請使用 .json")
        profile = blend(measure(*args.taichung), measure(*args.taipei), args.taipei_weight)
        with args.out.open("x", encoding="utf-8") as output:
            json.dump(profile, output, ensure_ascii=False, indent=2, allow_nan=False)
            output.write("\n")
    except FileExistsError:
        parser.error("輸出檔已存在，請指定新檔名")
    except (ValueError, OSError, EOFError, wave.Error) as exc:
        parser.error(str(exc) or "無法解析輸入檔案")


if __name__ == "__main__":
    main()
