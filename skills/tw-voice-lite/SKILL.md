---
name: tw-voice-lite
description: 使用者說「繁體中文配音」「台灣華語旁白」「語速慢一點」「聲音低一點」「兩句中間停半秒」、想用本機試聽繁中、調整現有音檔的語速、音高、音量、段間停頓，或要替破音字指定注音時使用。Use for Taiwan Mandarin voiceover, local TTS preview and small voice edits.
---

# 台灣華語輕配音

先讀這次指定的稿件或音檔。只說「繁體中文配音」就用最近指定的素材，採清楚自然的台灣華語。沒有素材才請對方提供。從技能目錄解析以下相對路徑，將成品放進可寫的專案目錄。原檔、字幕、專名、數字和否定詞要保留。

## 有現成錄音

依需求用 [adjust.py](scripts/adjust.py) 另存 WAV，只改指定項目。需要 Python 3.10+ 與 FFmpeg 5.1+。未指定時維持原速、原音高與原增益。不要將純音訊後製說成已校正口音。修正讀錯的字要局部重錄或重新合成。

| 對方說 | 第一版試調 |
|---|---|
| 慢一點，保持原本音高 | `--speed 0.95` |
| 音調低一點 | `--pitch -1`，降低一個半音 |
| 音量小一點 | `--gain -2`，減少 2 dB |
| 兩段之間多停半秒 | 在第一段後加 `--append next.wav --gap-ms 500` |

「低一點」若語境無法分辨音高或音量，用兩個短樣比較。原音已含停頓時，留白會再相加。只有一段錄音時，先聽出可切的句界，再分段調整。要求精準秒數時重新量測，不切尾音。

```bash
python3 scripts/adjust.py input.wav output.wav --speed 0.95 --pitch -1
python3 scripts/adjust.py first.wav joined.wav --append second.wav --gap-ms 500
```

## 只有稿件

- 要試聽或自己調整時交付可下載的 [preview.html](preview.html)，告知用瀏覽器開啟，貼入純文字並選裝置上的台灣聲線。替使用者製作帶稿試聽頁時，複製到專案並以 HTML 跳脫後的文字替換 textarea 範例，不在原始碼或公開專案放私人稿。網頁音高用裝置相對值，勿換算成固定半音。匯出的 JSON 僅含聲線與設定。
- 要實際 WAV 時，可用已取得合適授權的台灣聲線。選用本機 [speak.py](scripts/speak.py) 時先校稿。它需要 NumPy、ONNX Runtime 與另行取得的 Breeze2-VITS 模型。只列讀音提示時不用模型。首次下載約 124 MB，確認適用權利後才下載，無需 API 金鑰。執行環境若缺少依賴，在專案虛擬環境用 `python3 -m pip install numpy onnxruntime`。明確要求離線時，僅使用已有模型。商用前須另外確認模型與輸出權利。
- 「重新啟動」重讀 chóng，「重點」重讀 zhòng。用完整詞判斷「行」「著」「還」「調」。先採本人、機構或在地確認的專名讀法。避免強改整篇同一個字，必要時逐次加注音。詞組提示只是候選。數字、縮寫和符號先在口語稿中展開，英文和其他語言另用合適的聲線。注音標記只交給 speak.py。
- 語氣像面對一個人說話，重音留給動作和地名。先用短句試聽，確認連讀與原稿意思。遇到速度與時碼衝突，先調整停頓，保留否定詞、日期、金額、單位與專名。

```bash
python3 scripts/speak.py --text '兩位[同行]{ㄊㄨㄥˊ ㄏㄤˊ}一起[同行]{ㄊㄨㄥˊ ㄒㄧㄥˊ}。'
python3 scripts/speak.py --download --model-dir ./breeze2-assets
python3 scripts/speak.py --file spoken.txt --out voice.wav --speed 0.9 --gap-ms 250
```

檢查回傳的讀音提示與實際音節，確認輸出能解碼、尾字未切掉、語速與音量符合需求。需要再改音高或音量才使用 adjust.py，避免重複調速。提供原檔與新版的比較、參數及實際可播放的成品。只有預覽或機器檢查時說明限制。不要把稿件或聲音送到未授權的服務。
