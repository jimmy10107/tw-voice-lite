#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Cross-check a short WAV locally; ASR text similarity does not certify accent.
Requires pywhispercpp==1.5.1, numpy and ffmpeg. Download is opt-in.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unicodedata
from urllib.request import urlopen

MODEL = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin'
SHA256 = '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe'


def verify_model(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for part in iter(lambda: f.read(1024*1024), b''):
            h.update(part)
    if h.hexdigest() != SHA256:
        raise ValueError('ggml-base.bin 校驗失敗')


def recognize(audio, model, adi=False):
    import numpy as np
    with audio.open('rb', buffering=0) as f:
        if f.read(4) != b'RIFF' or f.read(8)[-4:] != b'WAVE':
            raise ValueError('僅支援本機 WAV 檔')
        f.seek(0)
        raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-protocol_whitelist', 'pipe',
            '-f', 'wav', '-i', 'pipe:0', '-t', '31', '-ac', '1', '-ar', '16000', '-f', 's16le', 'pipe:1'], stdin=f)
    signal = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768
    if not 0 < len(signal) <= 30 * 16000:
        raise ValueError('請按語意分段，單一音檔限 30 秒內')
    if adi:
        from faster_whisper import WhisperModel
        if not model.is_dir() or not (model/'tokenizer.json').is_file():
            raise ValueError('請提供完整本機 Taiwan Tongues CTranslate2 模型及 tokenizer.json')
        engine = WhisperModel(str(model.resolve()), device='cpu', compute_type='int8', local_files_only=True)
        segments,_ = engine.transcribe(signal,language='zh',task='transcribe')
        return ''.join(x.text for x in segments).strip()
    import _pywhispercpp as pw
    ctx = pw.whisper_init_from_file_with_params(str(model), pw.whisper_context_default_params())
    try:
        p = pw.whisper_full_default_params(pw.whisper_sampling_strategy.WHISPER_SAMPLING_GREEDY)
        p.language, p.n_threads, p.print_progress, p.no_context = 'zh', 3, False, True
        if pw.whisper_full(ctx, p, signal, len(signal)) != 0:
            raise RuntimeError('無法完成辨識')
        return b''.join(pw.whisper_full_get_segment_text(ctx, i)
                        for i in range(pw.whisper_full_n_segments(ctx))).decode().strip()
    finally:
        pw.whisper_free(ctx)


def normalized(s):
    return ''.join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith('P'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('audio', type=Path)
    p.add_argument('--plan', type=Path, help='同一段音檔的 plan.json')
    p.add_argument('--model', default=Path('ggml-base.bin'), type=Path)
    p.add_argument('--download', action='store_true', help='缺模型時下載約 148 MB 的 Whisper base')
    p.add_argument('--adi-dir', type=Path, help='使用現有 Taiwan Tongues ASR CE v1.0 模型目錄，需 faster-whisper')
    a = p.parse_args()
    if a.adi_dir and a.download:
        p.error('本程式不代下載 Taiwan Tongues')
    if a.download and not a.model.exists():
        a.model.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=a.model.parent) as d:
            tmp = Path(d) / 'ggml-base.bin'
            with urlopen(MODEL, timeout=120) as src, tmp.open('wb') as dst:
                shutil.copyfileobj(src, dst)
            verify_model(tmp)
            tmp.replace(a.model)
    if not a.adi_dir:
        verify_model(a.model)
    text = recognize(a.audio, a.adi_dir or a.model, bool(a.adi_dir))
    result = {'model': 'local CTranslate2' if a.adi_dir else 'whisper.cpp base', 'recognized': text}
    if a.plan:
        ref = json.loads(a.plan.read_text(encoding='utf-8-sig'))['text']
        result.update(reference=ref, match_ignoring_punctuation_and_spaces=normalized(ref) == normalized(text))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
