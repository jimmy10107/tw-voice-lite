# SPDX-License-Identifier: MIT
"""Local voice design for BreezeBlue Breeze TTS 2. No weights or runtime bundled."""
import array
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import wave

LICENSE = "https://huggingface.co/BreezeBlue/Breeze-TTS-2/blob/3e28c5151381a722f1d8661b4118c298caa77aa4/LICENSE"
ENGINE = "BreezeBlue/Breeze-TTS-2"
# Descriptions are original directions, not audio samples or speaker identities.
VOICES = {
    "neighbor": ("日常聊天", "成年女聲，音色溫暖明亮，像在車站遇見熟朋友，輕鬆自然，問句帶一點笑意。"),
    "companion": ("自在對談", "成年男聲，中音略低，聲音乾淨，語氣隨和，像面對面分享今天的行程。"),
    "teacher": ("教學示範", "成年女聲，中音清澈，溫和有耐心，像在學員身旁示範，每個動作交代清楚。"),
    "explainer": ("操作解說", "成年男聲，發音清晰，沉穩親切，講解時強調步驟和數字，留一點操作時間。"),
    "storyteller": ("地方故事", "成熟女聲，音色柔和有厚度，像說一段親身經歷，轉折自然，情緒細膩。"),
    "guide": ("街區導覽", "成熟男聲，中低音有共鳴，親切地介紹沿途街景，地名和方向念清楚。"),
}
ACCENTS = {
    "blend": "自然融合台中和台北日常對話的台灣華語口音",
    "taichung": "自然的台中日常台灣華語口音",
    "taipei": "自然的台北日常台灣華語口音",
}
STYLES = {
    "natural": ("neighbor", "像跟身旁一個人說話，詞組內自然連讀，句尾輕收。"),
    "lesson": ("teacher", "步調從容，每個操作之間自然換氣，關鍵詞清楚但不逐字用力。"),
    "story": ("storyteller", "隨敘事輕重調整節奏，轉場略停，語尾放鬆。"),
}


def add_options(parser):
    group = parser.add_argument_group("BreezeBlue Breeze TTS 2 · 僅在本機使用")
    group.add_argument("--engine", choices=("breeze2-vits", "breeze-tts-2"), default="breeze2-vits")
    group.add_argument("--list-voices", action="store_true", help="列出 Breeze TTS 2 的聲線設計")
    group.add_argument("--voice", help="聲線代號，預設依 --style 選用。可用 --list-voices 查閱")
    group.add_argument("--voice-library", type=Path, help="本機自訂 voices.json 聲線設計與種子")
    group.add_argument("--accent", choices=ACCENTS, help="口音演繹方向，預設 blend")
    group.add_argument("--seed", type=int, help="取樣種子，預設 42")
    group.add_argument("--cfg-scale", type=float, help="指令強度，官方預設採建議值 4，GGUF 採 1")
    group.add_argument("--breeze-model", type=Path, help="已取得授權的本機模型目錄，或 HoppouAI GGUF 檔案")
    runtime = group.add_mutually_exclusive_group()
    runtime.add_argument("--breeze-infer", type=Path, help="可信任的官方 infer.py 路徑，需 CUDA")
    runtime.add_argument("--breeze-cli", type=Path, help="可信任的 HoppouAI breeze-cli 路徑，使用 CPU")


def catalog(library=None):
    voices = {k: {"name": v[0], "description": v[1], "seed": 42} for k, v in VOICES.items()}
    if library is not None:
        if not library.is_file() or library.stat().st_size > 65536:
            raise ValueError("請提供不超過 64 KiB 的聲線設定檔")
        custom = json.loads(library.read_text(encoding="utf-8-sig"))
        if not isinstance(custom, dict) or not custom:
            raise ValueError("聲線庫需包含代號和相應的設定")
        for key, item in custom.items():
            if key in VOICES or not re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", key):
                raise ValueError("請使用未占用的小寫英文代號，最多 40 字，可搭配數字、連字號或底線")
            if not isinstance(item, dict) or item.keys() - {"name", "description", "seed"}:
                raise ValueError("聲線只接受 name、description 和 seed")
            for field, size in (("name", 32), ("description", 180)):
                value = item.get(field)
                if (not isinstance(value, str) or not value.strip() or len(value) > size
                        or not value.isprintable() or any(c in value for c in "<>[]")):
                    raise ValueError(f"請確認聲線 {key} 的 {field}，限 {size} 字單行純文字")
            seed = item.get("seed", 42)
            if type(seed) is not int or not 0 <= seed <= 2147483647:
                raise ValueError("聲線種子需為 0 至 2147483647 的整數")
            voices[key] = {**item, "seed": seed}
    return {"engine": ENGINE, "mode": "voice_design", "license": LICENSE, "voices": voices,
            "accents": ACCENTS, "defaults": {k: v[0] for k, v in STYLES.items()}}


def validate(args):
    if args.engine != "breeze-tts-2":
        if any(v is not None for v in (args.voice, args.accent, args.seed, args.cfg_scale,
                                       args.breeze_cli, args.breeze_infer, args.breeze_model, args.voice_library)):
            raise ValueError("Breeze TTS 2 聲線與執行參數需搭配 --engine breeze-tts-2")
        return
    if (args.download or args.model_dir or args.rhythm or args.speed is not None
            or args.gap_ms is not None or args.no_sandhi):
        raise ValueError("此引擎使用文字指令，無法套用 VITS 的下載、模型目錄、變調或精確節奏參數")
    if args.seed is not None and not 0 <= args.seed <= 2147483647:
        raise ValueError("請指定 0–2147483647 的取樣種子")
    if args.cfg_scale is not None and not 0 < args.cfg_scale <= 10:
        raise ValueError("請使用大於 0 且不超過 10 的指令強度")
    if args.out or args.take:
        if not args.breeze_model or not (args.breeze_cli or args.breeze_infer):
            raise ValueError("請指定 --breeze-model 和 --breeze-cli 或 --breeze-infer，不會自動下載或換引擎")


def design(args, report):
    default_voice, delivery = STYLES[args.style]
    voice = args.voice or default_voice
    entry = catalog(args.voice_library)["voices"].get(voice)
    if not entry:
        raise ValueError("找不到指定的聲線設計，請先用 --list-voices 查閱")
    accent = args.accent or "blend"
    backend = "gguf-cpu" if args.breeze_cli else "pytorch-cuda" if args.breeze_infer else "preview"
    cfg = args.cfg_scale if args.cfg_scale is not None else {"gguf-cpu": 1., "pytorch-cuda": 4.}.get(backend)
    direction = f"{entry['description'].rstrip('。')}。使用{ACCENTS[accent]}。{delivery}"
    report.update(engine=ENGINE, license=LICENSE, direction=direction,
                  delivery={"mode": "voice_design", "backend": backend, "style": args.style,
                            "voice": voice, "accent": accent, "cfg_scale": cfg,
                            "seed": entry["seed"] if args.seed is None else args.seed})
    if len(report["text"]) > 120:
        raise ValueError("單次聲線設計請控制在 120 字以內，依語意分段，避免長稿漏讀")
    report["warnings"].append("聲線和地區是演繹指令，注音只供聽校。此引擎不逐字鎖音。")
    if any(item["source"] in ("manual", "override") for item in report["review"]):
        report["warnings"].append("有手動或專案讀音。要求精準套用時請使用 breeze2-vits。")


def command(args, report, target):
    model = args.breeze_model.resolve()
    settings = report["delivery"]
    if args.breeze_cli:
        cli = args.breeze_cli.resolve()
        if not cli.is_file() or not model.is_file() or model.suffix.lower() != ".gguf":
            raise ValueError("CPU 模式需要本機 breeze-cli 與相容的 HoppouAI .gguf 模型")
        cmd = [str(cli), str(model), "--cpu", "--split-chars", "0", "--max-new", "750"]
    else:
        infer = args.breeze_infer.resolve()
        if not infer.is_file() or infer.name != "infer.py" or not (model / "config.json").is_file():
            raise ValueError("CUDA 模式需要官方 infer.py 與完整的模型目錄")
        cmd = [sys.executable, str(infer), str(model)]
    # Keep all text in one argument, never interpolate it into a shell command.
    text = report["text"]
    if text.startswith("-") or "\x00" in text:
        raise ValueError("請檢查稿件開頭的減號或無效字元")
    return cmd + ["--text", text, "--instruction", report["direction"],
                  "--cfg-scale", str(settings["cfg_scale"]), "--seed", str(settings["seed"]),
                  "--output", str(target)]


def inspect_audio(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("引擎未輸出音檔")
    with wave.open(str(path), "rb") as wav:
        channels, width, rate, frames, comp, _ = wav.getparams()
        if (channels, width, rate, comp) != (1, 2, 24000, "NONE") or not 0 < frames <= 120 * rate:
            raise ValueError("需要 24 kHz 單聲道 PCM16 WAV，請檢查模型與執行環境")
        data = wav.readframes(frames)
    if len(data) != frames * 2:
        raise ValueError("WAV 資料不完整")
    pcm = array.array("h", data)
    if sys.byteorder != "little":
        pcm.byteswap()
    peak = max(map(abs, pcm))
    if peak < 32:
        raise ValueError("合成音檔近乎無聲")
    return frames / rate, peak


def render(args, report, parts, path):
    # Single continuous take preserves speaker identity. Never invent per-sentence timing.
    with tempfile.TemporaryDirectory(prefix="tw-voice-") as temp:
        wav = Path(temp).resolve() / "speech.wav"
        cmd = command(args, report, wav)
        try:
            result = subprocess.run(cmd, cwd=temp, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=1800)
        except subprocess.TimeoutExpired:
            raise ValueError("合成逾時，請縮短稿件或檢查運算資源") from None
        if result.returncode:
            raise ValueError(f"Breeze TTS 2 執行失敗（狀態碼 {result.returncode}），請核對模型、執行檔與依賴")
        duration, peak = inspect_audio(wav)
        if duration >= (60 if args.breeze_cli else 120) - .08:
            raise ValueError("輸出已達引擎長度上限，請分段重做以免截斷")
        if args.asr_model and duration > 30:
            raise ValueError("配音超過回查上限 30 秒，請將口語稿分段再合成")
        if peak >= 32767:
            report["warnings"].append("輸出振幅達滿刻度，請檢查是否有削波。")
        if args.take:
            args.take.mkdir(mode=0o700, parents=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
        with wav.open("rb") as src, path.open("xb") as dest:
            shutil.copyfileobj(src, dest)
    cue = {"text": report["text"], "display": "\n".join(p["display"] for p in parts),
           "start": 0., "end": duration}
    return {"wav": str(path), "seconds": duration, "rate": 24000, "peak_pcm": peak,
            "timing": "whole_take", "cues": [cue]}
