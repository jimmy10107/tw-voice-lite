#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""以本機 Whisper base 逐段比對台灣華語口語稿。需 pywhispercpp==1.5.1、NumPy 及 FFmpeg。"""

import argparse
from contextlib import contextmanager
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unicodedata
from urllib.request import urlopen
import wave

MODEL = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin'
SHA256 = '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe'


def verify(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    if h.hexdigest() != SHA256:
        raise ValueError('Whisper base 模型 SHA-256 不符，請核對 ggml-base.bin')


def ensure_model(path, download):
    if not path.exists() and download:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as folder:
            tmp = Path(folder) / 'ggml-base.bin'
            with urlopen(MODEL, timeout=120) as source, tmp.open('xb') as out:
                shutil.copyfileobj(source, out)
            verify(tmp)
            # A concurrent download must never overwrite an existing file.
            path.hardlink_to(tmp)
    verify(path)


def normalized(text):
    # Do not hide a change in sign, decimal point, time, ratio or percentage.
    out = []
    for i, c in enumerate(text):
        numeric = (c in '%％-－' or (c in '.．:：/／' and 0 < i < len(text) - 1
                                 and text[i - 1].isdigit() and text[i + 1].isdigit()))
        if numeric or (not c.isspace() and not unicodedata.category(c).startswith('P')):
            out.append(c)
    return ''.join(out)


def differences(reference, recognized):
    a, b = normalized(reference), normalized(recognized)
    return [{'op': op, 'reference_start': i, 'reference': a[i:j], 'recognized': b[k:l]}
            for op, i, j, k, l in SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
            if op != 'equal']


def intervals(plan, rate, frames):
    """Validate all cues before inference. Tolerate millisecond rounding at EOF."""
    if not isinstance(plan, dict) or not frames:
        raise ValueError('需要 JSON 物件與非空 WAV')
    cues = plan.get('cues', [{'text': plan.get('text'), 'start': 0, 'end': frames / rate}])
    if not isinstance(cues, list) or not cues:
        raise ValueError('cues 必須是非空陣列')
    result = []
    previous = 0
    for n, cue in enumerate(cues, 1):
        if not isinstance(cue, dict) or not isinstance(cue.get('text'), str) or not normalized(cue['text']):
            raise ValueError(f'第 {n} 段缺少口語稿 text')
        times = [cue.get(key) for key in ('start', 'end')]
        if not all(type(x) in (int, float) and 0 <= x <= frames / rate + .0005 for x in times):
            raise ValueError(f'第 {n} 段時間須以秒表示且不可超出音檔')
        start, end = (round(x * rate) for x in times)
        if n == len(cues) and abs(end - frames) <= round(rate / 2000):
            end = frames
        if not previous <= start < end <= frames:
            raise ValueError(f'第 {n} 段時碼有誤，須依序排列且不可重疊')
        if end - start > 30 * rate:
            raise ValueError(f'第 {n} 段超過 30 秒，請依語意分段並提供各段起訖時碼')
        result.append((start, end, cue['text']))
        previous = end
    if 'text' in plan and (not isinstance(plan['text'], str) or
                           normalized(plan['text']) != normalized(''.join(c[-1] for c in result))):
        raise ValueError('分段口語稿與完整 text 不一致，請核對是否缺段')
    return result


@contextmanager
def whisper(model):
    import numpy as np
    import _pywhispercpp as pw

    ctx = pw.whisper_init_from_file_with_params(str(model), pw.whisper_context_default_params())
    try:
        p = pw.whisper_full_default_params(pw.whisper_sampling_strategy.WHISPER_SAMPLING_GREEDY)
        p.language, p.n_threads, p.no_context = 'zh', 3, True
        p.print_progress, p.print_realtime = False, False

        def transcribe(raw, rate):
            if rate != 16000:
                raw = subprocess.check_output([
                    'ffmpeg', '-v', 'error', '-protocol_whitelist', 'pipe', '-f', 's16le',
                    '-ar', str(rate), '-ac', '1', '-i', 'pipe:0', '-ar', '16000',
                    '-f', 's16le', 'pipe:1'], input=raw)
            signal = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768
            if not 0 < len(signal) <= 30 * 16000:
                raise ValueError('重取樣後的音訊必須大於 0 秒且不超過 30 秒')
            if pw.whisper_full(ctx, p, signal, len(signal)) != 0:
                raise RuntimeError('Whisper 辨識失敗')
            return b''.join(pw.whisper_full_get_segment_text(ctx, i)
                            for i in range(pw.whisper_full_n_segments(ctx))).decode().strip()

        yield transcribe
    finally:
        pw.whisper_free(ctx)


def check(wav, cues, transcribe):
    rate = wav.getframerate()
    warnings = ['已忽略空白和一般句讀。繁簡字、同音字及數字可能轉寫不同。'
                '辨識結果無法驗證口音與聲調，請回聽專名、數字與否定詞。']
    results = []

    def check_gap(until):
        start = wav.tell()
        audible = False
        while wav.tell() < until:
            count = min(rate, until - wav.tell())
            raw = wav.readframes(count)
            if len(raw) != count * 2:
                raise ValueError('音檔長度不足')
            audible = audible or any(raw)
        if audible:
            warnings.append(f'{start / rate:.3f} 至 {until / rate:.3f} 秒有未納入時碼的非靜音樣本，請回聽。')

    for start, end, ref in cues:
        check_gap(start)
        raw = wav.readframes(end - start)
        if len(raw) != 2 * (end - start):
            raise ValueError('音檔長度不足')
        actual = transcribe(raw, rate) if any(raw) else ''
        diff = differences(ref, actual)
        notes = []
        if not normalized(actual):
            notes.append('未辨識到文字，請確認聲音與時碼。')
        elif diff:
            notes.append('轉寫與口語稿有差異，請回聽。')
        results.append({'start': start / rate, 'end': end / rate, 'reference': ref,
                        'recognized': actual, 'differences': diff, 'warnings': notes})
    check_gap(wav.getnframes())
    return {'model': 'whisper.cpp base', 'warnings': warnings, 'cues': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('audio', type=Path, help='單聲道 PCM16 WAV')
    parser.add_argument('--plan', required=True, type=Path, help='speak.py 輸出的 JSON，單段最多 30 秒')
    parser.add_argument('--model', default=Path('ggml-base.bin'), type=Path)
    parser.add_argument('--download', action='store_true', help='僅在缺少模型時下載約 148 MB')
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding='utf-8-sig'))
    with wave.open(str(args.audio), 'rb') as wav:
        if wav.getsampwidth() != 2 or wav.getnchannels() != 1 or not 8000 <= wav.getframerate() <= 192000:
            raise ValueError('請使用 8000–192000 Hz 的單聲道 PCM16 WAV')
        cues = intervals(plan, wav.getframerate(), wav.getnframes())
        ensure_model(args.model, args.download)
        with whisper(args.model) as transcribe:
            print(json.dumps(check(wav, cues, transcribe), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, EOFError, wave.Error, ValueError, ImportError, RuntimeError,
            subprocess.CalledProcessError) as error:
        raise SystemExit(str(error) or '無法讀取 WAV 音檔') from None
