# TW Voice Lite · 台灣華語輕配音

把「慢一點，聲音低一點，兩段之間留半秒」變成一段可以試聽、重做、另存的旁白。

A small local-first Agent Skill for Taiwan Mandarin. Preview text with a device voice, adjust existing audio with FFmpeg, or optionally synthesize a WAV on CPU. No API keys.

[教學文章](docs/guide.md) · [互動教學頁](docs/index.html) · [試聽頁](skills/tw-voice-lite/preview.html) · [Skill 使用指引](skills/tw-voice-lite/SKILL.md) · [MIT 授權](LICENSE)

| 你手上的素材 | 怎麼做 | 需要什麼 |
|---|---|---|
| 一段文字，想試試講話節奏 | 打開試聽頁，逐句播放，調整四個滑桿 | 瀏覽器與本機台灣華語聲線 |
| 一個或多個錄音，要修改後另存 WAV | 執行 `adjust.py` | Python 3.10+ 和 FFmpeg 5.1+ |
| 稿件有破音字，要找讀音提示 | 執行 `speak.py`，省略 `--out` | Python 3.10+ |
| 想從文字生成固定 WAV | 執行 `speak.py` 加 `--out` | 另裝 NumPy、ONNX Runtime 與模型 |

## 打開就能試聽

下載專案、解壓縮，直接用瀏覽器開啟 `skills/tw-voice-lite/preview.html`。若在 GitHub 點進檔案，請用 **Download raw file** 下載後在本機開啟。

貼上這兩句，選一個聲音，先把語速調成 0.95 倍，再試著把句間停頓從 300 改成 500 毫秒。

> 今天下午，我們在車站門口見。晚上一起去聽音樂會。

頁面只列出瀏覽器回報為本機的台灣華語聲線。若未列出，請先在作業系統安裝中文（台灣）語音，或使用下方可輸出音檔的方法。試聽頁不連外，可匯出與載入 JSON 設定。檔案只記聲線和四個參數，不含稿件或錄音。裝置音高 1 是原聲，和音檔工具的半音單位不同。

## 安裝成 Agent Skill

將 [skills/tw-voice-lite](skills/tw-voice-lite/) 整個資料夾放入支援 Agent Skills 的用戶端。Codex 個人目錄為 `~/.agents/skills/`，專案目錄為 `.agents/skills/`。使用支援 ZIP 匯入的用戶端時，壓縮單一 `tw-voice-lite` 技能目錄，保留 SKILL.md、agents、scripts、LICENSE 與 preview.html。開新對話後可明確點名 `$tw-voice-lite`，自然語言自動選用依用戶端而定。

> 繁體中文配音，保留原稿。請把附件調慢 5%，音高降一個半音，另存 WAV。

> 用台灣華語朗讀這兩句，句子中間多停 0.4 秒。先核對「重新」和「重點」的讀法。

## 處理現有錄音

以下指令從儲存庫根目錄執行。Windows 可將 python3 改成 py。輸出檔名需尚未使用。

```bash
cd skills/tw-voice-lite
python3 scripts/adjust.py input.mp3 voice.wav --speed 0.95 --pitch -1 --gain -2
python3 scripts/adjust.py first.wav joined.wav --append second.wav --gap-ms 500
```

| 參數 | 單位與範圍 | 預設 |
|---|---|---|
| `--speed` | 語速 0.5–2 倍 | 1 |
| `--pitch` | 音高 −6 至 +6 半音 | 0 |
| `--gain` | 增益 −36 至 +12 dB | 0 |
| `--gap-ms` | 片段間額外 0–10000 毫秒，搭配可重複的 `--append` | 0 |

讀取本機 WAV、MP3、M4A、FLAC、Ogg 等格式的第一條音軌，輸出 48 kHz 單聲道 PCM16 WAV。依 FFmpeg 編譯選項支援格式。變調優先使用 rubberband 保留共振峰，沒有時用重取樣和速度補償，音色可能改變。輸出有峰值限制，片段原有的靜音會保留。一次輸出須小於 4 GiB。混有音樂時會一起調整，建議提供獨立人聲軌。

## 輕量校音與選配合成

仍在 `skills/tw-voice-lite` 目錄時，先試不需模型的讀音提示。

```bash
python3 scripts/speak.py --text '兩位[同行]{ㄊㄨㄥˊ ㄏㄤˊ}一起[同行]{ㄊㄨㄥˊ ㄒㄧㄥˊ}。'
```

同業讀 háng，一起走讀 xíng。方括號內是原字，大括號每字一個注音，半形空白分隔，例如 `[跟著]{ㄍㄣ ˙ㄓㄜ}`。內建小型詞組表，手動標註優先。省略標記時靠詞組和引擎判讀，無法涵蓋所有歧義。瀏覽器試聽請用未加標記的純文字。

需要合成檔案時，可選擇本機 CPU 推論。先查看 [Breeze2-VITS 模型頁](https://huggingface.co/MediaTek-Research/Breeze2-VITS-onnx) 的使用條件。建議使用 Python 3.12 虛擬環境。

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install numpy onnxruntime
python3 scripts/speak.py --download
python3 scripts/speak.py --text '重新啟動之後，請先調整音量。' --out take.wav
python3 scripts/adjust.py take.wav final.wav --pitch -1 --gain -2
```

Windows PowerShell 啟用虛擬環境用 `.venv\Scripts\Activate.ps1`。模型首次取得約 124 MB，固定版本且逐檔檢查 SHA-256。已有檔案可用 `--model-dir` 指定資料夾，未使用 `--download` 不會下載。推論不傳送稿件。合成輸出 22.05 kHz 單聲道 WAV。此模式語速範圍 0.7–1.35 倍，預設 0.9，額外句段留白 0–3000 毫秒，預設 200。可改用 `--file spoken.txt`，每次上限 3000 字。先將數字、單位與代碼寫成要讀的中文，長句按語意加入標點。保留 CLI 產生的 JSON 若要核對讀音，裡面包含稿件，請勿公開私人內容。

## 測試與授權

回到儲存庫根目錄執行 `python3 -m unittest discover -s tests -v`。測試使用合成正弦波和小型測試詞表，不下載模型。沒有 FFmpeg 時音檔測試會略過。歡迎以不含個資的最小例句或測試改進發音規則。

本專案程式和說明採 [MIT](LICENSE)。不包含模型權重、錄音、私人稿件、API 金鑰或第三方整部辭典。裝置語音、[FFmpeg](https://ffmpeg.org/)、[ONNX Runtime](https://onnxruntime.ai/) 和模型各有授權。模型頁未明確保證商用及輸出散布權，正式發行前請另行確認。使用他人錄音前應取得許可。需要查考台灣讀音可參考[教育部國語辭典簡編本](https://dict.concised.moe.edu.tw/)和[中文譯音使用原則](https://crptransfer.moe.gov.tw/)。
