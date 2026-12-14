#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""台灣華語 Gemini-TTS 演繹指令。預設僅在本機顯示請求，明確指定 --send 才送稿並可能計費。

https://docs.cloud.google.com/text-to-speech/docs/gemini-tts
台灣華語為預覽語言。合成結果需聽校，地區口音和逐字注音無法保證。
"""
import argparse
import base64
import io
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request
import wave

API = "https://texttospeech.googleapis.com/v1/text:synthesize"
VOICES = ("Achernar Achird Algenib Algieba Alnilam Aoede Autonoe Callirrhoe Charon "
          "Despina Enceladus Erinome Fenrir Gacrux Iapetus Kore Laomedeia Leda Orus "
          "Pulcherrima Puck Rasalgethi Sadachbia Sadaltager Schedar Sulafat Umbriel "
          "Vindemiatrix Zephyr Zubenelgenubi").split()
RATE = 24000
MAX_REPLY = 48 * 1024 * 1024


class Problem(Exception):
    """Safe to display. Do not include credentials, request content or response bodies."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Problem("語音服務要求重新導向，已停止。")


def payload(plan, voice):
    if not isinstance(plan, dict) or voice not in VOICES:
        raise Problem("請檢查配音計畫格式和聲線。")
    for field in ("text", "direction"):
        value = plan.get(field)
        if not isinstance(value, str) or not value.strip() or len(value.encode("utf-8")) > 4000:
            raise Problem(f"{field} 需為非空文字，最多 4,000 個 UTF-8 位元組。請按語意分段。")
    return {
        "input": {"text": plan["text"], "prompt": plan["direction"]},
        "voice": {"languageCode": "cmn-TW", "name": voice, "modelName": "gemini-2.5-pro-tts"},
        "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": RATE},
    }


def decode_audio(reply):
    try:
        data = base64.b64decode(json.loads(reply)["audioContent"], validate=True)
        if len(data) != int.from_bytes(data[4:8], "little") + 8:
            raise ValueError()
        with wave.open(io.BytesIO(data), "rb") as wav:
            frames = wav.getnframes()
            if (wav.getnchannels() != 1 or wav.getsampwidth() != 2
                    or wav.getframerate() != RATE or wav.getcomptype() != "NONE"
                    or not 0 < frames <= len(data) // 2):
                raise ValueError()
            pcm = wav.readframes(frames)
            if len(pcm) != 2 * frames or not any(pcm):
                raise ValueError()
        return data, frames / RATE
    except Exception:
        raise Problem("未收到完整的 24 kHz 單聲道 PCM16 WAV，未寫檔。") from None


def synthesize(body):
    token = os.environ.get("GOOGLE_OAUTH_ACCESS_TOKEN", "")
    project = os.environ.get("GOOGLE_CLOUD_PROJECT", "")
    if not re.fullmatch(r"[!-~]+", token) or not re.fullmatch(r"[A-Za-z0-9.:-]+", project):
        raise Problem("請設定有效的 GOOGLE_OAUTH_ACCESS_TOKEN 和 GOOGLE_CLOUD_PROJECT。")
    request = urllib.request.Request(
        API, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + token, "x-goog-user-project": project,
                 "Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=180) as response:
            if response.status != 200:
                raise Problem("Google Cloud 語音服務未正常回應。")
            reply = response.read(MAX_REPLY + 1)
            if len(reply) > MAX_REPLY:
                raise Problem("音訊回應過長，請先分段。")
    except urllib.error.HTTPError as error:
        raise Problem(f"Google Cloud TTS 回傳 HTTP {int(error.code)}，請檢查權限與額度。") from None
    return decode_audio(reply)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("plan", type=Path, help="speak.py 產生的 JSON 計畫")
    parser.add_argument("--voice", choices=VOICES, default="Kore")
    parser.add_argument("--send", action="store_true", help="將 text 和 direction 傳至 Google Cloud，可能計費")
    parser.add_argument("--out", type=Path, help="送出時須指定尚不存在的 WAV 路徑")
    args = parser.parse_args(argv)
    try:
        body = payload(json.loads(args.plan.read_text(encoding="utf-8-sig")), args.voice)
        if not args.send:
            print(json.dumps(body, ensure_ascii=False, indent=2))
            return 0
        path = args.out
        if (path is None or path.suffix.lower() != ".wav" or not path.parent.is_dir()
                or os.path.lexists(path)):
            raise Problem("請用 --out 指定現有目錄中尚未使用的 .wav 檔案。")
        data, seconds = synthesize(body)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as output:
            output.write(data)
        print(json.dumps({"voice": args.voice, "seconds": round(seconds, 3), "rate": RATE}))
        return 0
    except Problem as error:
        print(error, file=sys.stderr)
    except Exception:
        print("處理失敗，請檢查 JSON、檔案權限與網路。若已送出，重試前先核對用量。", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
