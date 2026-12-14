#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Render an aligned Bopomofo plan on CPU with MediaTek Research Breeze2-VITS.
Use --download to fetch the three pinned upstream assets. No text is uploaded.
Check rights separately for redistribution and commercial deployment.
"""
import argparse
import hashlib
import json
import re
import shutil
import tempfile
import urllib.request
import wave
from readings import annotate
from pathlib import Path

REV = '4592eb1dc4222707c7a6482d3df4bc263c441041'
BASE = 'https://huggingface.co/MediaTek-Research/Breeze2-VITS-onnx/resolve/' + REV + '/'
FILES = {
    'breeze2-vits.onnx': '13c5d190f911e8ab78db460749b5216663ea0b9497d4d4a2f35800b86fa4d6cf',
    'lexicon.txt': 'fee63cb838fd0fb295292df8e42fcf5470204b4ced1f4fea8a9a01ef6cc1255e',
    'tokens.txt': '34b035b9aeb070df6188b022f29c00e0e142c7ade9f25611ced65db5e9cc8402',
}
MARK = str.maketrans({c: '，' for c in '、；：,;:'} | {'.': '。', '?': '？', '!': '！', '\n': '。'})
PUNCT = '，。！？—…'
IGNORED = '「」『』“”‘’《》〈〉（）()【】"'
TONE = 'ˉˊˇˋ˙'


def digest(path):
    with path.open('rb') as f:
        h = hashlib.sha256()
        for data in iter(lambda: f.read(1 << 20), b''):
            h.update(data)
        return h.hexdigest()


def assets(directory, download=False):
    for filename, expected in FILES.items():
        path = directory / filename
        if not path.exists():
            if not download:
                raise FileNotFoundError(f'缺少 {path}，請指定 --download 或提供模型目錄')
            directory.mkdir(exist_ok=True, parents=True)
            with tempfile.TemporaryDirectory(dir=directory) as d:
                tmp = Path(d) / filename
                with urllib.request.urlopen(BASE + filename, timeout=120) as source, tmp.open('wb') as dest:
                    shutil.copyfileobj(source, dest)
                if digest(tmp) != expected:
                    raise ValueError(f'下載檔案校驗失敗 {filename}')
                tmp.replace(path)
        if digest(path) != expected:
            raise ValueError(f'本機檔案校驗失敗 {path}')


def syllable(reading):
    if not isinstance(reading, str):
        raise ValueError(f'注音必須為字串 {reading!r}')
    if reading.startswith('˙'):
        reading = reading[1:] + '˙'
    if reading and reading[-1] not in TONE:
        reading += 'ˉ'
    if not re.fullmatch(r'[ㄅ-ㄩ]{1,3}[ˉˊˇˋ˙]', reading):
        raise ValueError(f'不支援的單字注音 {reading!r}')
    return reading


def phonemes(plan, directory):
    text = plan['text']
    overrides = plan['readings']
    if not isinstance(text, str) or not isinstance(overrides, list) or len(text) != len(overrides):
        raise ValueError('text 和 readings 必須逐字對齊，標點也要保留 null')
    lex = {}
    with (directory / 'lexicon.txt').open(encoding='utf8') as f:
        for line in f:
            word, *phones = line.split()
            lex[word] = re.findall(r'[ㄅ-ㄩ]+[ˉˊˇˋ˙]', ''.join(phones))
    longest = max(map(len, lex))
    result, aligned = [], [None] * len(text)
    i = 0
    while i < len(text):
        ch = text[i].translate(MARK)
        if ch in PUNCT or ch in IGNORED or ch.isspace():
            if overrides[i] is not None:
                raise ValueError(f'位置 {i} 的標點或空白不應指定讀音')
            if ch in PUNCT and result:
                if result[-1] not in PUNCT:
                    result.append(ch)
                elif result[-1] == '，':
                    result[-1] = ch
            i += 1
            continue
        word = next((text[i:j] for j in range(min(i + longest, len(text)), i, -1)
                     if text[i:j] in lex), None)
        if word is None:
            if overrides[i] is None or not re.fullmatch('[㐀-䶿一-鿿𠀀-𲎯]', ch):
                raise ValueError(f'位置 {i} 無法朗讀 {ch!r}，請先將代碼、英文或數字口語化，或替缺字補注音')
            word = ch
        for j in range(len(word)):
            if overrides[i+j] is None and len(lex[word])!=len(word):
                raise ValueError(f'詞典無法對齊，請指定注音，位置 {i+j}')
            reading = syllable(overrides[i+j]) if overrides[i+j] is not None else lex[word][j]
            aligned[i+j] = reading
            result.append(reading)
        i += len(word)
    if not any(aligned):
        raise ValueError('沒有可朗讀的內容')
    if result[-1] not in PUNCT:
        result.append('。')
    return result, aligned


def split(seq):
    buf = []
    for item in seq:
        buf.append(item)
        if item in '。！？' or (len(buf) >= 48 and item in PUNCT):
            yield ''.join(buf)
            buf = []
        if len(buf) > 125:
            raise ValueError('單句過長，請先按語意加入停頓或分段')
    if buf:
        yield ''.join(buf)


def render(seq, directory, speed, gap_ms, path):
    import numpy as np
    import onnxruntime as ort
    if not 0.7 <= speed <= 1.35:
        raise ValueError('請使用 0.7 到 1.35 倍速')
    tokens = {}
    for line in (directory / 'tokens.txt').read_text(encoding='utf8').splitlines():
        token, value = line.rsplit(' ', 1)
        tokens[token] = int(value)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    ort.set_seed(42)
    engine = ort.InferenceSession(str(directory / 'breeze2-vits.onnx'), sess_options=opts,
                                  providers=['CPUExecutionProvider'])
    rate = int(engine.get_modelmeta().custom_metadata_map['sample_rate'])
    chunks = []
    for phones in split(seq):
        ids = np.zeros((1, 2 * len(phones) + 1), np.int64)
        ids[0, 1::2] = [tokens[p] for p in phones]
        inputs = {'x': ids, 'x_length': np.array([ids.shape[1]], np.int64),
                  'sid': np.array([0], np.int64), 'noise_scale': np.array([0.58], np.float32),
                  'noise_scale_w': np.array([0.55], np.float32),
                  'length_scale': np.array([1 / speed], np.float32)}
        audio = engine.run(['y'], inputs)[0].flatten()
        if not np.isfinite(audio).all() or audio.size == 0 or abs(audio).max() < 0.001:
            raise ValueError('合成結果無效，請檢查分句及注音')
        if chunks:
            chunks.append(np.zeros(round(rate * gap_ms / 1000), np.float32))
        chunks.append(audio)
    samples = np.concatenate(chunks)
    pcm = (samples * (0.89 * 32767 / abs(samples).max())).astype('<i2')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as output, wave.open(output, 'wb') as wav:
        wav.setparams((1, 2, rate, len(pcm), 'NONE', 'not compressed'))
        wav.writeframes(pcm.tobytes())
    return len(pcm) / rate


def main():
    parser = argparse.ArgumentParser(
        description="繁中朗讀稿校音與選配的本機 Breeze2-VITS 合成", allow_abbrev=False)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--text', help='短句，逐次指定讀音可用 [樂]{ㄩㄝˋ}')
    source.add_argument('--file', type=Path, help='UTF-8 文字稿')
    parser.add_argument('--out', type=Path, help='新 WAV 路徑，省略則只列出讀音提示')
    parser.add_argument('--model-dir', type=Path, default=Path('breeze2-assets'))
    parser.add_argument('--download', action='store_true', help='下載缺少的模型檔，首次約 124 MB')
    parser.add_argument('--speed', type=float, default=0.9, help='語速倍率 0.7–1.35')
    parser.add_argument('--gap-ms', type=int, default=200, help='句段間額外加入 0–3000 毫秒')
    args = parser.parse_args()
    if not (args.file or args.text or args.download):
        parser.error('請提供 --file、--text 或 --download')
    if not 0.7 <= args.speed <= 1.35 or not 0 <= args.gap_ms <= 3000:
        parser.error('請檢查語速及句段間停頓')
    if args.out and (args.out.suffix.lower() != '.wav' or args.out.exists()):
        parser.error('請指定尚不存在的 .wav 檔案')
    script = args.file.read_text(encoding='utf-8-sig') if args.file else args.text
    if script is None and args.download and not args.out:
        assets(args.model_dir, True)
        print('模型校驗完成')
        return
    if not script or not script.strip() or len(script) > 3000:
        parser.error('每次請提供 1–3000 字，長稿請先分段')
    plan = annotate(script)
    report = {'text': plan['text'], 'review': plan['review']}
    if args.out or args.download:
        assets(args.model_dir, args.download)
    if args.out:
        seq, _ = phonemes(plan, args.model_dir)
        report['segments'] = list(split(seq))
        seconds = render(seq, args.model_dir, args.speed, args.gap_ms, args.out)
        report.update(wav=str(args.out), seconds=round(seconds, 3))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, ImportError) as error:
        raise SystemExit(str(error)) from None
