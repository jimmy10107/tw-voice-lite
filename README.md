# TW Voice · 繁體中文台灣華語配音

預設以**台中與台北日常對話**為配音方向。保留繁中原稿，分開處理口語稿和字幕，依語境校正破音字、數字與地名。可一次產出 WAV、SRT 和逐句讀音紀錄，也可加做離線語音辨識回查。

[下載原始碼與 Skill](https://github.com/jimmy10107/tw-voice-lite/archive/refs/heads/main.zip) · [Skill 使用說明](skills/tw-voice/SKILL.md) · [MIT 授權](LICENSE)

## 安裝與使用

解壓後把 [`skills/tw-voice`](skills/tw-voice/) 整個資料夾放進用戶端的技能目錄。Codex 個人路徑為 `~/.agents/skills/tw-voice/`。如已安裝舊版，先將 `tw-voice-lite` 移出技能目錄，避免重複觸發。新對話可附上稿件說「繁體中文配音」，或用 `$tw-voice` 指定。

- **逐字校音**預設使用聯發科 Breeze2-VITS，可指定注音。提供兩段已授權的台中、台北錄音及逐字稿，可校準字速與停頓，預設各半。
- **本機聲線設計**可選 BreezeBlue Breeze-TTS-2，內建六種文字描述，支援私人聲線設定。用 `python3 skills/tw-voice/scripts/speak.py --list-voices` 查閱。模型需另備，注音只供核對，合成效果需回聽。
- **指定口音**可選用支援演繹指令的 Google Cloud Gemini-TTS。台灣華語仍屬預覽功能，預設只顯示請求。兩地融合是創作方向，實際口音需聽校。
- **調整錄音**可修改語速、音高、音量及段間停頓。已念錯的字需重錄或重新合成。

## 資料來源與用途

| 用途 | 資料與工具 |
| --- | --- |
| 整詞讀音與注音 | 教育部[簡編本](https://dict.concised.moe.edu.tw/)、[重編本](https://dict.revised.moe.edu.tw/)、[中文譯音](https://crptransfer.moe.gov.tw/)、[小麥注音](https://github.com/openvanilla/McBopomofo/tree/f7e5c1c27daf02139879eea891d902d8b647d8b0/Source/Data)與[領事事務局拼音表](https://www.boca.gov.tw/cp-2-4226-c0eff-1.html)供查核。內建[詞組規則](skills/tw-voice/scripts/readings.py)可用專案詞表覆寫。 |
| 節奏研究 | 數位產業署 [Taiwan Tongues 華語樣本](https://huggingface.co/datasets/adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-zhtw-sample)曾用於整體語速統計，未按城市分組。僅查閱[中研院台灣華語語料庫](https://tmc.ling.sinica.edu.tw/corpus_list_ch/)說明，未使用其受限錄音訓練。 |
| 語音工具 | [Breeze2-VITS](https://huggingface.co/MediaTek-Research/Breeze2-VITS-onnx/tree/4592eb1dc4222707c7a6482d3df4bc263c441041)、[NumPy](https://numpy.org/)、[ONNX Runtime](https://onnxruntime.ai/)、[FFmpeg](https://ffmpeg.org/)、[whisper.cpp](https://github.com/ggml-org/whisper.cpp)、[pywhispercpp](https://github.com/absadiki/pywhispercpp)及選配的 [Gemini-TTS](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)。 |
| 聲線設計 | [BreezeBlue 模型卡](https://huggingface.co/BreezeBlue/Breeze-TTS-2)、[官方 CUDA 推論程式](https://github.com/breezeblue-ai/breeze-tts)與社群 [HoppouAI CPU 版本](https://github.com/HoppouAI/Breeze-TTS-2.cpp)。模型支援中英文，台中、台北是演繹指令。 |

## 使用範圍與授權

原創程式、Skill 和說明採 [MIT](LICENSE)，可商用、修改及再散布，複製全部或重要部分須保留著作權和授權聲明。第三方模型、聲線、資料與輸出另依各自條款。Breeze2-VITS 的商用與輸出散布權需另行確認。

**Breeze-TTS-2 的權重、量化版與自架輸出限研究或非商業用途。** 依 [BreezeBlue 授權 v1.1](https://huggingface.co/BreezeBlue/Breeze-TTS-2/blob/3e28c5151381a722f1d8661b4118c298caa77aa4/LICENSE)，下載或使用即表示同意。商用、代客製作、對外提供推論等須另取得書面授權。勿以該模型或輸出改善其他生成模型。非商業展示請註明 Breeze TTS 2 與 AI 合成來源。

限用已獲授權的稿件及錄音。未附語料、模型權重或示範錄音。請勿辨識語料中的講者或公開含個資的稿件、詞表與處理紀錄。外送稿件前先確認授權及費用。
