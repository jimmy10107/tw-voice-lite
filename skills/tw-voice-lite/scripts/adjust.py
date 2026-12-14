#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""調整本機語音片段，另存 48 kHz 單聲道 PCM16 WAV。需 FFmpeg 5.1+。"""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave


RATE = 48_000
FORMATS = "wav,mp3,flac,ogg,aac,mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,aiff"


def filters(speed, pitch, gain, rubberband):
    """Pitch and speed are independent. Limit peaks without auto-normalizing."""
    chain = [f"aformat=sample_rates={RATE}:sample_fmts=fltp:channel_layouts=mono"]
    ratio = 2 ** (pitch / 12)
    if pitch and rubberband:
        chain.append(f"rubberband=tempo={speed:.9f}:pitch={ratio:.9f}"
                     ":formant=preserved:pitchq=quality")
    else:
        if pitch:
            shifted = round(RATE * ratio)
            chain.extend([f"asetrate={shifted}", f"aresample={RATE}"])
            speed *= RATE / shifted
        # Avoid atempo dropping samples above 2x or rejecting factors below 0.5.
        if speed != 1:
            n = 1 if 0.5 <= speed <= 2 else 2
            chain.extend([f"atempo={speed ** (1 / n):.9f}"] * n)
    chain.extend([f"volume={gain:.6f}dB", "alimiter=limit=0.94:level=0:latency=1"])
    return ",".join(chain)


def process(ffmpeg, paths, output, effect, gap_ms):
    # Render into temporary storage before creating the destination. No playlists,
    # remote protocols, command shell or embedded metadata in the exported WAV.
    gap = bytes(RATE * gap_ms // 1000 * 2)
    with tempfile.TemporaryFile() as pcm:
        for i, source in enumerate(paths):
            if i:
                pcm.write(gap)
            pcm.flush()
            start = pcm.tell()
            subprocess.run([
                ffmpeg, "-nostdin", "-v", "error", "-xerror",
                "-protocol_whitelist", "file", "-format_whitelist", FORMATS,
                "-i", str(source.resolve()), "-map", "0:a:0", "-af", effect,
                "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le",
                "-f", "s16le", "pipe:1",
            ], stdout=pcm, check=True)
            size = pcm.seek(0, os.SEEK_END)
            if size <= start or (size - start) % 2:
                raise ValueError(f"第 {i + 1} 段沒有可用音訊，請檢查來源或調整參數")
            if size > 0xffffffff - 36:
                raise ValueError("超過 WAV 容量，請分批輸出")
        pcm.seek(0)
        with output.open("xb") as file, wave.open(file, "wb") as wav:
            wav.setparams((1, 2, RATE, size // 2, "NONE", "not compressed"))
            while block := pcm.read(1024 * 1024):
                wav.writeframesraw(block)
        return size / (2 * RATE)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("input", type=Path, help="第一段本機音檔")
    parser.add_argument("output", type=Path, help="尚未存在的 .wav 路徑")
    parser.add_argument("--append", type=Path, action="append", default=[],
                        help="追加一段本機音檔，可以重複")
    parser.add_argument("--speed", type=float, default=1, help="播放速率 0.5 至 2，預設 1")
    parser.add_argument("--pitch", type=float, default=0, help="音高 -6 至 6 半音，預設 0")
    parser.add_argument("--gain", type=float, default=0, help="增益 -36 至 12 dB，預設 0")
    parser.add_argument("--gap-ms", type=int, default=0, help="段間留白 0 至 10000 毫秒，預設 0")
    args = parser.parse_args()
    for key, value, low, high in [
        ("speed", args.speed, 0.5, 2), ("pitch", args.pitch, -6, 6),
        ("gain", args.gain, -36, 12), ("gap-ms", args.gap_ms, 0, 10000),
    ]:
        if not low <= value <= high:
            parser.error(f"--{key} 請指定 {low} 至 {high}")
    if args.gap_ms and not args.append:
        parser.error("--gap-ms 請搭配 --append 使用")
    paths = [args.input, *args.append]
    if not all(path.is_file() for path in paths):
        parser.error("輸入須為可讀的本機檔案")
    if args.output.suffix.lower() != ".wav" or not args.output.parent.is_dir():
        parser.error("請指定現有目錄中的 .wav 檔名")
    if os.path.lexists(args.output):
        parser.error("輸出路徑已存在，請另選新檔名")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        parser.error("請先安裝 FFmpeg 5.1 或更新版本")
    try:
        use_rb = False
        if args.pitch:
            available = subprocess.check_output([ffmpeg, "-hide_banner", "-filters"])
            use_rb = b" rubberband " in available
            if not use_rb:
                print("無 rubberband，改用重取樣與速度補償，音色可能改變。")
        effect = filters(args.speed, args.pitch, args.gain, use_rb)
        duration = process(ffmpeg, paths, args.output, effect, args.gap_ms)
    except subprocess.CalledProcessError:
        parser.error("FFmpeg 處理失敗，請檢查格式、音軌及濾鏡支援")
    except (ValueError, OSError, wave.Error) as exc:
        parser.error(str(exc))
    print(f"{args.output}  {duration:.3f} 秒  {RATE} Hz  PCM16  單聲道")


if __name__ == "__main__":
    main()
