---
name: tw-voice
description: '使用者要「繁體中文配音」、繁中旁白、台灣腔、台中腔、台北腔、臺灣華語朗讀、Breeze-TTS-2 聲線設計、校正咬字或調整錄音時使用。預設以台中與台北日常對話為演繹方向，支援注音、破音字、數字、句間節奏、WAV、字幕及語音辨識回查。Use for Traditional Chinese voiceover in Taiwan Mandarin.'
---

# TW Voice · 台灣華語配音

直接承接最近指定的稿件、字幕或錄音。若只問讀音，直接回答。只有完全沒有素材時才索取。指定聲線、語言、口音、長度與逐字要求優先。只有「繁體中文配音」時，預設繁體字與自然台灣華語。台語、客語與混語另依指示分段。

## 聲音方向

用同一個人在台中和台北日常對話都自然的口吻。像和身旁的人說話，起句放鬆，重點放在動作與對象，說完整個語組再換氣。陳述自然收尾，問句留時間回應。保留在地詞音，別整批替換聲母、消掉捲舌、刻意加語尾或用錯字模仿口音。地名、品牌以本人或在地確認的讀法優先。

地域是演繹目標，勿推測講者背景或宣稱已驗證城市口音。需精確注音、逐句字幕或量測節奏時，預設用聯發科 Breeze2-VITS。明確要求 Breeze-TTS-2 或本機聲線設計時，用下方的 BreezeBlue 流程。缺少模型或授權時先製作設定預覽，說明限制，勿以別的引擎冒充。Google Cloud 需另確認外送和計費。

## 完成一份配音

從技能目錄解析腳本路徑，在專案的新目錄工作，保留原稿、畫面字幕與原音。下列指令假設目前在技能目錄，實際使用時改為可寫的專案路徑。已有對應環境、模型或讀音表就直接沿用。

1. **製稿。** 先跑第一行，只需 Python 3.10 以上。核對 `text`、`review` 和 `warnings`。口語稿可展開常見日期、時間、金額和單位，字幕保留原寫法。可用 `--no-numbers` 停用。人名、代碼、版本、英文與疑義數字逐項確認，不得跳過。每次最多 3000 字，每段最多 64 音節，長稿按語意分批，保留順序與否定詞。
2. **核音。** 專案詞表用 `--overrides names.json`，格式如 `{"大甲":"ㄉㄚˋ ㄐㄧㄚˇ"}`。單次標記優先，例如「兩位[同行]{ㄊㄨㄥˊ ㄏㄤˊ}一起[同行]{ㄊㄨㄥˊ ㄒㄧㄥˊ}」。只改標記位置，詞表次之，最後採內建提示與模型詞典。VITS 合成會對部分雙三聲詞做連讀，保留指定音。必要時使用 `--no-sandhi`。
3. **合成。** 先核對授權和依賴。選 `natural` 日常、`lesson` 教學或 `story` 敘事。先試含地名和數字的一段，修正後完成全稿。使用者要求音檔時實際合成並交付。
4. **驗收。** 檢查音檔解碼、實際句長、送入的音節、數字和尾音。辨識差異需對照語境回聽，機器轉寫無法判定腔調。需對齊影片時，對照原時碼逐段調整，不切尾字。說明聲音來源和未驗證處，別把合成器輸入當作已聽校的結果。

```bash
python3 scripts/speak.py --file script.txt > draft.json
python3 scripts/speak.py --file script.txt --style natural --model-dir breeze2-assets --take take01 --asr-model ggml-base.bin
```

`--take` 一次輸出 `voice.wav`、`voice.srt` 和 `plan.json`。加 `--asr-model` 才產生 `check.json`。未安裝辨識模型時省略此參數。只要音檔可改用 `--out voice.wav`。JSON 含稿件及路徑，留在私人專案。SRT 時碼依實際合成段落產生，原片字幕仍要分開保留。

## BreezeBlue Breeze-TTS-2 聲線庫

先讀[權重授權](https://huggingface.co/BreezeBlue/Breeze-TTS-2/blob/3e28c5151381a722f1d8661b4118c298caa77aa4/LICENSE)。下載或使用視為接受條款。模型、量化版和自架輸出限研究或非商業用途，代客、營利與提供推論服務等須另獲書面授權。勿用模型或輸出改善其他生成模型。展示時註明 Breeze TTS 2 和 AI 合成。只使用有權處理的素材，勿冒用真人身分。

以下命令從技能目錄執行。前兩行只在本機列出設定。後兩行是不同硬體的替代方案，路徑改為已備妥且可信任的本機程式與權重。引擎透過命令列接收口語稿和指令，共用主機上的程序清單可能顯示文字。

```bash
python3 scripts/speak.py --list-voices
python3 scripts/speak.py --engine breeze-tts-2 --style lesson --voice teacher --accent blend --text '請先打開手機上的應用程式。'
python3 scripts/speak.py --engine breeze-tts-2 --style lesson --file script.txt --breeze-cli /path/to/breeze-cli --breeze-model /path/to/breeze-tts-2-q4_k.gguf --take take02
python3 scripts/speak.py --engine breeze-tts-2 --style lesson --file script.txt --breeze-infer /path/to/breeze-tts/infer.py --breeze-model /path/to/Breeze-TTS-2 --take take03
```

- CPU 使用 [HoppouAI breeze-cli](https://github.com/HoppouAI/Breeze-TTS-2.cpp/releases/tag/v0.1.7) 與[相容 GGUF](https://huggingface.co/HoppouAI/Breeze-TTS-2.cpp/tree/e4fae6493ffb8bbeacc402d1b36f18dfa18fc8d5)。CUDA 使用[官方環境](https://github.com/breezeblue-ai/breeze-tts/tree/a43d19e718b322e1cb3b2aa66f6d37d7945f4b21)和[完整版模型](https://huggingface.co/BreezeBlue/Breeze-TTS-2)，在安裝好相依套件的相同 Python 環境執行。兩者均不使用 VITS 的 `--download`。
- 日常選 `neighbor`、`companion`，教學選 `teacher`、`explainer`，敘事與導覽選 `storyteller`、`guide`。口音方向可選 `blend`（預設）、`taichung` 或 `taipei`。這些是文字描述。固定 `--seed` 有助於比較設定，無法保證不同句子音色完全一致。
- 專案可自建私有 `voices.json`，例如 `{"reader":{"name":"導讀","description":"溫暖的中音，像在書店和朋友分享故事","seed":21}}`。加 `--voice-library voices.json --voice reader` 套用。設定只接受文字與整數種子，請留在本機。
- 單次口語稿限 120 字，整段合成以維持聲線，原文與口語稿分開。輸出 24 kHz WAV 與整段實測時碼，沒有逐字強制注音或逐句對齊。加 `--asr-model` 時請控制在 30 秒內。聽校專名和數字，逐字校音請另用 VITS。

## 模型與選配功能

- **本機合成**需 NumPy 和 ONNX Runtime。先查 [Breeze2-VITS 使用條件](https://huggingface.co/MediaTek-Research/Breeze2-VITS-onnx)，尤其是商用與音檔再散布權。許可下載時執行 `python3 scripts/speak.py --download --model-dir breeze2-assets`，約 124 MB，校驗 SHA-256。離線時使用已有模型。
- **本機回查**另需 FFmpeg、NumPy 和 `pywhispercpp==1.5.1`。首次可執行 `python3 scripts/check_asr.py take01/voice.wav --plan take01/plan.json --model ggml-base.bin --download > take01/check.json`，下載約 148 MB。每段最多 30 秒，整份可包含多段。後續直接沿用模型。
- **校準節奏**使用可合法處理的乾淨人聲。兩地各一段 2–60 秒 PCM16 WAV，建議兩人念同份稿，逐字稿依實際發音寫成漢字。執行 `python3 scripts/calibrate.py --taichung a.wav a.txt --taipei b.wav b.txt --taipei-weight 0.5 --out rhythm.json`，合成時加 `--rhythm rhythm.json`。台北參考權重為 0 到 1，預設各半。只混合實測字速和停頓。合成會比較實測字速，保留較接近的版本，句界只補不足的停頓。若指定 `--speed` 或 `--gap-ms`，各自優先，後者為額外靜音。
- **演繹指令**用 `python3 scripts/directed.py draft.json` 在本機預覽 [Google Cloud Gemini-TTS](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts) 台灣華語請求。確認外送範圍與計費授權後，在環境提供 `GOOGLE_OAUTH_ACCESS_TOKEN`、`GOOGLE_CLOUD_PROJECT`，加 `--send --out directed.wav` 才會送出。僅傳口語稿、演繹指令與必要設定，文字和指令各最多 4000 UTF-8 位元組。此聲線不套用本機逐字注音、節奏或時碼。勿沿用另一段錄音的字幕時碼。
- **試聽和後製**可用瀏覽器開啟 [preview.html](preview.html)，只列裝置本機台灣華語聲線。已錄好的人聲可用 FFmpeg 5.1 以上與 `python3 scripts/adjust.py input.wav new.wav --speed 0.95 --pitch -1 --gain -2` 另存。音高單位為半音，增益為 dB。加 `--append second.wav --gap-ms 500` 可接續錄音。調音無法修正讀錯的字，必要時局部重配。
