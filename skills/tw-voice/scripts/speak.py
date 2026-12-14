#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Plan Taiwan Mandarin and render with local VITS or BreezeBlue voice design."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import urllib.request
import wave
from pathlib import Path

import breeze_tts2
from calibrate import timing
from prosody import STYLES, connected, prepare, profile, read_json, subtitles, target_pause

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


def load_lexicon(directory):
    lex = {}
    with (directory / 'lexicon.txt').open(encoding='utf8') as f:
        for line in f:
            word, *phones = line.split()
            lex[word] = re.findall(r'[ㄅ-ㄩ]+[ˉˊˇˋ˙]', ''.join(phones))
    longest = max(map(len, lex))
    return lex, longest


def phonemes(plan, directory, dictionary=None):
    text = plan['text']
    overrides = plan['readings']
    if not isinstance(text, str) or not isinstance(overrides, list) or len(text) != len(overrides):
        raise ValueError('text 和 readings 必須逐字對齊，標點也要保留 null')
    lex, longest = dictionary or load_lexicon(directory)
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
            if overrides[i+j] is None and len(lex[word]) != len(word):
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


def local_sequences(parts, directory, sandhi):
    lex = load_lexicon(directory)
    prepared = []
    for number, part in enumerate(parts, 1):
        try:
            seq, aligned = phonemes(part, directory, lex)
            changes = connected(part, aligned) if sandhi else []
            if changes:
                corrected = list(part["readings"])
                for change in changes:
                    corrected[change["index"]] = change["to"]
                seq, aligned = phonemes(dict(part, readings=corrected), directory, lex)
            count = sum(r is not None for r in aligned)
            if count > 64:
                raise ValueError("超過 64 個音節，請按語意加入逗號或換行")
            prepared.append(dict(text=part["text"], display=part["display"], count=count,
                                 phones="".join(seq), readings=aligned, sandhi=changes))
        except ValueError as e:
            raise ValueError(f"第 {number} 段　{e}") from e
    return prepared


def synthesizer(directory):
    import numpy as np
    import onnxruntime as ort
    tokens = {}
    for row in (directory / "tokens.txt").read_text(encoding="utf8").splitlines():
        token, value = row.rsplit(" ", 1)
        tokens[token] = int(value)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    ort.set_seed(42)
    engine = ort.InferenceSession(str(directory / "breeze2-vits.onnx"), sess_options=opts,
                                  providers=["CPUExecutionProvider"])
    rate = int(engine.get_modelmeta().custom_metadata_map["sample_rate"])

    def infer(phones, speed):
        ids = np.zeros((1, 2 * len(phones) + 1), np.int64)
        ids[0, 1::2] = [tokens[p] for p in phones]
        inputs = {"x": ids, "x_length": np.array([ids.shape[1]], np.int64),
                  "sid": np.array([0], np.int64), "noise_scale": np.array([0.58], np.float32),
                  "noise_scale_w": np.array([0.55], np.float32),
                  "length_scale": np.array([1 / speed], np.float32)}
        audio = engine.run(["y"], inputs)[0].flatten()
        if not np.isfinite(audio).all() or audio.size == 0 or abs(audio).max() < 0.001:
            raise ValueError("合成結果無效，請檢查分句及注音")
        return audio

    return rate, infer


def paced(cue, config, rate, infer):
    """Compare measured articulation after each pass and keep the closest take."""
    target = config["target_cps"]
    speed = config["speed"]
    best = None
    for _ in range(3):
        audio = infer(cue["phones"], speed)
        head, stop, pauses = timing(audio, rate)
        cps = cue["count"] * rate / (stop - head - sum(pauses))
        error = abs(cps / target - 1) if target else 0
        if best is None or error < best[0]:
            best = (error, audio, head, len(audio) - stop, speed, cps)
        if error < 0.045 or cue["count"] < 4:
            break
        updated = min(1.35, max(0.7, speed * target / cps))
        if abs(updated - speed) < 0.005:
            break
        speed = updated
    return best


def render(cues, config, directory, path, warnings):
    import numpy as np
    rate, infer = synthesizer(directory)
    chunks = []
    position = tail = 0
    for i, cue in enumerate(cues):
        error, audio, head, current_tail, speed, cps = paced(cue, config, rate, infer)
        if error > 0.1:
            warnings.append(f"第 {i+1} 段字速與參考相差超過一成，請回聽。")
        if i:
            extra = config["extra_ms"]
            if extra is None:
                desired = target_pause(cues[i-1]["text"], config)
                gap = max(0, round(rate * desired / 1000) - tail - head)
            else:
                gap = round(rate * extra / 1000)
            chunks.append(np.zeros(gap, np.float32))
            position += gap
            cues[i-1]["added_ms"] = round(1000 * gap / rate)
            cues[i-1]["measured_pause_ms"] = round(1000 * (tail + gap + head) / rate)
        cue.update(start=position / rate, end=(position + len(audio)) / rate,
                   speed=round(speed, 4), measured_cps=round(cps, 3))
        position += len(audio)
        tail = current_tail
        chunks.append(audio)
    samples = np.concatenate(chunks)
    pcm = (samples * (0.89 * 32767 / abs(samples).max())).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as output, wave.open(output, "wb") as wav:
        wav.setparams((1, 2, rate, len(pcm), "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())
    return {"wav": str(path), "seconds": len(pcm) / rate, "rate": rate, "cues": cues,
            "engine": "Breeze2-VITS · zh-TW", "model_revision": REV,
            "segments": [cue["phones"] for cue in cues]}


def asr(path, model, report):
    import check_asr
    with wave.open(str(path), "rb") as wav:
        cues = check_asr.intervals(report, wav.getframerate(), wav.getnframes())
        with check_asr.whisper(model) as transcribe:
            return check_asr.check(wav, cues, transcribe)


def write_json(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def main():
    parser = argparse.ArgumentParser(description="TW Voice · 台中 × 台北台灣華語配音", allow_abbrev=False)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--text", help="短句，指定讀音可用 [樂]{ㄩㄝˋ}")
    source.add_argument("--file", type=Path, help="UTF-8 文字稿")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--out", type=Path, help="新 WAV 路徑，未指定輸出時只列 JSON")
    output.add_argument("--take", type=Path, help="新資料夾，含 voice.wav、voice.srt、plan.json")
    parser.add_argument("--asr-model", type=Path, help="搭配 --take，用本機 ggml-base.bin 回查")
    parser.add_argument("--model-dir", type=Path, help="聯發科 Breeze2-VITS 目錄，預設 breeze2-assets")
    parser.add_argument("--download", action="store_true", help="只下載缺少的 Breeze2-VITS 檔案，首次約 124 MB")
    parser.add_argument("--overrides", type=Path, help="專案讀音 JSON，每詞對應一組空格分隔注音")
    parser.add_argument("--style", choices=STYLES, default="natural")
    parser.add_argument("--rhythm", type=Path, help="calibrate.py 的節奏 JSON")
    parser.add_argument("--speed", type=float, help="指定 0.7–1.35 倍速，優先於參考字速")
    parser.add_argument("--gap-ms", type=int, help="改為固定額外停頓 0–3000 毫秒")
    parser.add_argument("--no-numbers", action="store_true", help="保留數字原貌，不做口語化")
    parser.add_argument("--no-sandhi", action="store_true", help="停用本機合成的雙三聲修正")
    breeze_tts2.add_options(parser)
    args = parser.parse_args()
    if args.list_voices:
        print(json.dumps(breeze_tts2.catalog(args.voice_library), ensure_ascii=False, indent=2))
        return
    breeze_tts2.validate(args)
    design = args.engine == "breeze-tts-2"
    if not args.model_dir:
        args.model_dir = Path("breeze2-assets")
    if args.asr_model and not args.take:
        parser.error("--asr-model 需要 --take")
    if args.speed is not None and not 0.7 <= args.speed <= 1.35:
        parser.error("語速請指定 0.7 到 1.35")
    if args.gap_ms is not None and not 0 <= args.gap_ms <= 3000:
        parser.error("額外停頓請指定 0 到 3000 毫秒")
    if args.out and (args.out.suffix.lower() != ".wav" or args.out.exists()):
        parser.error("請指定尚不存在的 .wav 檔案")
    if args.take and (args.take.exists() or args.take.is_symlink()):
        parser.error("請指定尚不存在的配音目錄")
    script = args.file.read_text(encoding="utf-8-sig") if args.file else args.text
    if script is None and args.download and not (args.out or args.take):
        assets(args.model_dir, True)
        print("模型校驗完成")
        return
    if not script or not script.strip() or len(script) > 3000:
        parser.error("每次請提供 1–3000 字，長稿請先分段")
    config = profile(args.style, args.rhythm, args.speed, args.gap_ms)
    overrides = read_json(args.overrides) if args.overrides else None
    parts, report = prepare(script, config, overrides, not args.no_numbers)
    if design:
        breeze_tts2.design(args, report)
    if args.asr_model:
        import check_asr
        check_asr.ensure_model(args.asr_model, False)
    if not design and (args.out or args.take or args.download):
        assets(args.model_dir, args.download)
    if args.out or args.take:
        path = args.take / "voice.wav" if args.take else args.out
        if design:
            report.update(breeze_tts2.render(args, report, parts, path))
        else:
            cues = local_sequences(parts, args.model_dir, not args.no_sandhi)
            if args.take:
                args.take.mkdir(mode=0o700, parents=True)
            report.update(render(cues, config, args.model_dir, path, report["warnings"]))
        if args.take:
            write_json(args.take / "plan.json", report)
            with (args.take / "voice.srt").open("x", encoding="utf-8") as f:
                f.write(subtitles(report["cues"]))
            if args.asr_model:
                write_json(args.take / "check.json", asr(path, args.asr_model, report))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, ValueError, ImportError, wave.Error, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from None
