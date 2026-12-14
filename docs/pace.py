#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""量測台灣華語短句字速。Python 3.9+ 及 ffmpeg，不需要額外 Python 套件。

python3 pace.py --adi-test     # 僅此選項會下載指定版公開測試集，約 36 MB
python3 pace.py ./sample       # 本機同名例子 001.wav 配 001.txt（UTF-8）
python3 pace.py test-000000.tar

只輸出整體統計。本機音訊與文字不會上傳。此法無法評斷口音或聲調。
"""
import argparse
import array
import concurrent.futures
import hashlib
import io
import json
import math
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import tarfile
from urllib.request import urlopen

DATASET = "adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-zhtw-sample"
REVISION = "ae716234c7188e2b87431b7c1a8a18036819b334"
URL = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/test/test-000000.tar"
SHA256 = "74d5f3463d9b57b4603f7a8bdae7b77282feb01a64e440121fe54d709a0a1aed"
AUDIO = {".wav", ".mp3", ".flac", ".ogg", ".opus"}
MAX_CLIP = 16 * 1024 * 1024


def samples_from_tar(stream):
    # 不解壓到硬碟，僅讀音檔與逐字稿，略過所有個人欄位及中繼資料。
    pending = {}
    with tarfile.open(fileobj=stream, mode="r|*") as archive:
        for member in archive:
            p = Path(member.name)
            ext = p.suffix.lower()
            if not member.isfile() or ext not in AUDIO | {".txt"}:
                continue
            if member.size > MAX_CLIP:
                raise ValueError("單一項目超過 16 MiB，請使用短句素材")
            key = p.with_suffix("")
            pair = pending.setdefault(key, {})
            pair["text" if ext == ".txt" else "audio"] = archive.extractfile(member).read()
            if len(pair) == 2:
                yield pair["text"], pair["audio"]
                del pending[key]


def samples_from_dir(folder):
    for p in folder.rglob("*"):
        if p.suffix.lower() not in AUDIO or not p.is_file() or p.is_symlink():
            continue
        txt = p.with_suffix(".txt")
        if txt.is_file() and not txt.is_symlink():
            if max(p.stat().st_size, txt.stat().st_size) > MAX_CLIP:
                raise ValueError("單一項目超過 16 MiB，請使用短句素材")
            yield txt.read_bytes(), p.read_bytes()


def samples(args):
    if args.adi_test:
        with urlopen(URL, timeout=90) as response:
            raw = response.read(35_594_241)
        if hashlib.sha256(raw).hexdigest() != SHA256:
            raise ValueError("測試集 SHA-256 不符，停止量測")
        yield from samples_from_tar(io.BytesIO(raw))
    elif args.source.is_dir():
        yield from samples_from_dir(args.source)
    else:
        with args.source.open("rb") as stream:
            yield from samples_from_tar(stream)


def measure(pair):
    text, audio = pair
    text = text.decode("utf-8-sig").strip()
    if not re.fullmatch(r"[一-鿿]{6,24}", text):
        return "filtered"
    command = ["ffmpeg", "-threads", "1", "-nostdin", "-v", "error",
               "-protocol_whitelist", "pipe", "-i", "pipe:0",
               "-f", "s16le", "-ar", "16000", "-ac", "1", "-"]
    try:
        data = array.array("h", subprocess.check_output(
            command, input=audio, timeout=30, stderr=subprocess.DEVNULL))
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return "failed"
    if sys.byteorder != "little":
        data.byteswap()
    # 16 kHz × 20 ms = 320 samples。首末發聲框之間保留句內停頓。
    rms = [math.sqrt(sum(s*s for s in data[i:i+320]) / 320)
           for i in range(0, len(data), 320)]
    threshold = max(rms, default=0) * 0.04
    active = [i for i, value in enumerate(rms) if value > threshold]
    if not active:
        return "failed"
    seconds = (active[-1] - active[0] + 1) * 0.02
    return len(text) / seconds


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, nargs="?", help="本機樣本目錄或 TAR")
    parser.add_argument("--adi-test", action="store_true", help="下載數產署指定版國語測試集")
    parser.add_argument("--jobs", type=int, default=4, help="同時解碼的音檔數，預設 4")
    args = parser.parse_args()
    if bool(args.source) == args.adi_test:
        parser.error("請擇一指定本機路徑或 --adi-test")
    if args.jobs < 1 or not shutil.which("ffmpeg"):
        parser.error("需要 ffmpeg，且 --jobs 須為正整數")
    outcomes = []
    try:
        with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
            batch = []
            for pair in samples(args):
                batch.append(pair)
                if len(batch) >= args.jobs * 4:
                    outcomes.extend(pool.map(measure, batch))
                    batch.clear()
            outcomes.extend(pool.map(measure, batch))
    except (OSError, ValueError, tarfile.TarError) as exc:
        parser.error(str(exc))
    values = [v for v in outcomes if isinstance(v, float)]
    result = dict(source=DATASET + "@" + REVISION if args.adi_test else "local",
                  pairs=len(outcomes), filtered=outcomes.count("filtered"),
                  failed=outcomes.count("failed"), measured=len(values), unit="漢字/秒")
    result["median"] = round(statistics.median(values), 4) if values else None
    if len(values) >= 4:
        q1, _, q3 = statistics.quantiles(values, n=4, method="exclusive")
        result.update(q1=round(q1, 4), q3=round(q3, 4))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not values:
        parser.exit(1, "無有效短句，請檢查音檔與同名逐字稿（6 至 24 個純漢字）。\n")


if __name__ == "__main__":
    main()
