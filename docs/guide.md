# 「接著」怎麼念成了「接住」？

我在做教學網站的旁白時，遇到一個很容易漏掉的問題。稿子沒寫錯，轉回來的逐字稿也有「接著」這兩個字。直到我把送進語音模型的音節攤開來看，才發現「著」被指定成了「住」的讀音。

> 請重新啟動。**接著**調整音量，播放一段音樂。

如果你也請 Codex 或 Claude 幫忙配音，可以先拿這一句做實驗。先聽「接著」，再看畫面上留給學員操作的時間夠不夠。這兩個問題，改法完全不同。

## 01　只改一個字，聽聽差多少

我用同一份稿、同一個 Breeze2-VITS 模型和聲線，語速設為 0.90 倍，句間多留 250 毫秒。A 版關掉「接著」這條詞組提示，B 版打開。逐字比較後，兩版送進合成器的音節只差「著」。

| 版本 | 合成器收到的讀音 | 整段時長 | Whisper 寫出的目標詞 |
|---|---|---|---|
| A　沿用模型詞典 | ㄐㄧㄝ ㄓㄨˋ | 4.476 秒 | 接著 |
| B　補上詞組讀音 | ㄐㄧㄝ ˙ㄓㄜ | 4.511 秒 | 接著 |

這句話的「接著」是說下一步要做什麼。教育部《重編國語辭典修訂本》的[「接著」第二義](https://dict.revised.moe.edu.tw/dictView.jsp?ID=89972)可以核對這個用法。可以再念一遍「他[睡著](https://dict.concised.moe.edu.tw/dictView.jsp?ID=35742)了」，這次「著」讀 ㄓㄠˊ。把整份稿的「著」都改成輕聲，下一個錯字就出現了。

**這次轉寫還有一個意外。** 兩版都把「[播放](https://dict.concised.moe.edu.tw/dictView.jsp?ID=234)」寫成「步放」，B 版又把「音量」寫成「一輛」。這提醒我回去聽這幾個地方。單看辨識結果，沒辦法分清是合成咬字、連讀，還是辨識器選錯字。兩份逐字稿都沒全對，也不能拿這一次實驗證明整段旁白已經自然。

我把「接著」的修正寫進[詞組表](../skills/tw-voice-lite/scripts/readings.py)，再加上[測試](../tests/test_speak.py)，同時檢查「接著」和「睡著」。這樣以後調整詞表，重跑測試就能知道有沒有連帶改錯其他用法。

## 02　讓學員來得及按下一步

有些句子每個字都念對了，聽起來還是像在趕進度。我會先把網站上的字和旁白拆開來寫。

**畫面上的說明**

> 請於重新啟動完成後，進行音量調整並播放一段音樂。

**我會放進配音稿的三句話**

> 先重新啟動。
>
> 等畫面回來，再調整音量。
>
> 現在，放一段音樂聽聽看。

第一句說完，畫面還在轉圈，就讓旁白先停下來。音量滑桿出現，再說第二句。學員還在找滑桿時，第三句可以等一下。按鈕名稱、數值和「先不要關閉」這種限制要保留。若任務是逐字朗讀，就保留原文，只調句界和停頓。

### 換你試一次

同一個聲音、同一份稿，先在兩句之間加 250 毫秒，再換成 800 毫秒。跟著畫面實際按一次，記下第二句開始時，手指是不是還在找上一個按鈕。我用這三句做了兩份試音。短版 6.595 秒，長版 7.695 秒。兩個句界各多等 0.55 秒，總共多出 1.10 秒，沒有把字拉長。這兩個數字只是拿來比較。真的遇到重新啟動，請對齊畫面回來的時間。

下載[裝置試聽頁](../skills/tw-voice-lite/preview.html)後，可貼入純文字逐句播放。裝置要有本機台灣華語聲線。瀏覽器和本次實驗用的是不同引擎，裝置試聽適合比較停頓，無法重現上面的注音控制。

### 我怎麼判斷該改哪裡

| 聽到的問題 | 我先動哪裡 | 怎麼驗收 |
|---|---|---|
| 銀行的「行」念成 ㄒㄧㄥˊ | 補「銀行」整詞的 ㄧㄣˊ ㄏㄤˊ | 再測「行動」，保留 ㄒㄧㄥˊ |
| 每個字一樣重 | 把句子縮成一次一個動作，保留關鍵名詞 | 不看字幕，說得出下一步要按哪裡 |
| 尾字和下一句黏在一起 | 先留句間空白，再試小幅降速 | 尾字清楚，下一個動作對得上畫面 |
| 聲音太尖或太小 | 太尖試降一個半音，太小另試增益 2 dB | 同一音量下比較音色，另外確認音量與爆音 |

想修咬字，先回到那一句重配。調低音高不會把「接住」變回「接著」。也不用刻意去掉所有捲舌，或在句尾塞滿「啦、喔、齁」。讓熟悉台灣華語的人聽一次，問他哪一個字需要倒回去聽，通常比問「像不像 AI」更有用。

## 03　我怎麼請 Codex 或 Claude 協作

我把查音、整理台灣語料、查模型授權、合成和校稿拆開做。代理負責找出選項、改稿、執行程式和記錄差異。這次發聲的是 Breeze2-VITS，轉寫用 Whisper。下列指令也可以交給 Claude；這份實驗沒有拿兩個代理做音質評比。用戶端能不能產出 WAV，取決於它實際能使用的語音引擎和執行環境。

### 第一輪只改稿

```text
請把下方教學文字整理成自然的台灣華語旁白，像在學員旁邊示範。
請分欄列出畫面原文、口語稿、學員要做的動作、下一句開始的畫面條件。
保留按鈕原名、數值、單位、否定和操作順序。每句只帶一個動作。
圈出可能念錯的整詞，依上下文給注音。查不到的專名標成待確認。
先不要合成，也不要把私人稿件送到其他服務。

原文：請於重新啟動完成後，進行音量調整並播放一段音樂。
```

### 第二輪只改一件事

```text
請用同一份稿件、聲線、模型、速度和停頓做 A、B 兩版。
A 保留原來的詞典讀法，B 只把「接著」指定成 ㄐㄧㄝ ˙ㄓㄜ。
若有 TW Voice Lite 的完整原始碼和已授權模型，可執行 docs/compare.py。
保存兩版 WAV、送入合成器的音節與實測時長，原稿不要改。
再用不提示原稿的語音辨識回查。另列需要真人回聽的字和原因。
若不能執行，請只提供校音稿、操作步驟和未驗證項目。

測試稿：請重新啟動。接著調整音量，播放一段音樂。
```

修好讀音後，我才換下一輪測語速或停頓。若只有一次特殊用法，我會直接在合成稿標註，例如「兩位[同行]{ㄊㄨㄥˊ ㄏㄤˊ}一起[同行]{ㄊㄨㄥˊ ㄒㄧㄥˊ}」。前面是同業，後面是一起走。這個格式只給 TW Voice Lite 的 speak.py，畫面字幕仍然顯示原句。

## 04　我怎麼把語料和工具接起來

我先用字典和詞表找可能讀錯的地方，再用公開短句估算節奏。最後我把流程拆成三個入口。網頁用裝置聲線試聽節奏。製作固定 WAV 時，先看手動注音，再查輕量版的 44 組讀音提示，其餘字交給模型詞典。拿到現成錄音，就用 FFmpeg 改速度、音高和音量。這套做法沒有重新訓練模型。

### 我從 996 句朗讀得到的起點

數位發展部數位產業署提供的 [Taiwan Tongues 台灣華語示例](https://huggingface.co/datasets/adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-zhtw-sample/tree/ae716234c7188e2b87431b7c1a8a18036819b334)整理自 Mozilla Common Voice 22.0。我從 1,267 組測試音檔與文字中，挑出 996 句長度為 6 到 24 個純漢字的短句，扣掉頭尾靜音，保留句內停頓。中間一半落在每秒 3.33 到 4.74 字，中位數為 **每秒 4.01 字**。

例如一個 6 秒鏡頭，若希望留 2 秒讓人操作，第一稿就先寫約 16 個念出來的字。遇到「3.05%」，要按「百分之三點零五」估時。這批資料是短句朗讀，不能代表所有台灣人的日常對話，也不能拿 4.01 直接當語音引擎的倍速。

量測時將錄音解碼為 16 kHz 單聲道，用 20 毫秒一格的均方根音量，取超過該句最大值 4% 的首末格為界。這是估算，門檻改變會影響結果。[量測程式](pace.py)保留了版本和檔案雜湊。

### 來源、用途和授權

- **教育部辭典與拼音。** 用[簡編本](https://dict.concised.moe.edu.tw/)和[重編本](https://dict.revised.moe.edu.tw/)查整詞，另查[教育部拼音系統](https://crptransfer.moe.gov.tw/)。本篇提供條目連結及自編例句。若要重製辭典或錄音，依[各項公眾授權](https://language.moe.gov.tw/001/Upload/Files/site_content/M0001/respub/index.html)確認版本、署名和禁止改作等要求。
- **小麥注音與拼音表。** 完整研究版曾用 [McBopomofo](https://github.com/openvanilla/McBopomofo/tree/f7e5c1c27daf02139879eea891d902d8b647d8b0/Source/Data) 查候選音，並核對[外交部領事事務局拼音表](https://www.boca.gov.tw/cp-2-4226-c0eff-1.html)。前者採 MIT，使用時保留[原授權](https://github.com/openvanilla/McBopomofo/blob/f7e5c1c27daf02139879eea891d902d8b647d8b0/LICENSE.txt)，後者依[政府資料開放授權](https://www.boca.gov.tw/cp-341-630-2b11c-1.html)標示來源與修改。輕量版只帶小型詞組提示，沒有整部輸入法詞庫或護照表。
- **數產署與中研院。** 上述[華語樣本](https://huggingface.co/datasets/adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-zhtw-sample)標示 CC0-1.0，另遵守不得識別講者等使用條件。只使用彙整數值。[中研院台灣華語語料庫](https://tmc.ling.sinica.edu.tw/corpus_list_ch/)用來了解自然對話研究，依[使用限制](https://tmc.ling.sinica.edu.tw/copyright_ch/)未把受限語料納入工具、訓練或公開教材。
- **合成、辨識與音檔。** 本次實測用[聯發科技研究團隊 Breeze2-VITS](https://huggingface.co/MediaTek-Research/Breeze2-VITS-onnx/tree/4592eb1dc4222707c7a6482d3df4bc263c441041)、[ONNX Runtime](https://onnxruntime.ai/)、[Whisper.cpp](https://github.com/ggml-org/whisper.cpp) 與 [FFmpeg](https://ffmpeg.org/)。[Google Cloud 拼音標記](https://cloud.google.com/text-to-speech/docs/phonemes)和[數產署辨識模型](https://github.com/adi-gov-tw/Taiwan-Tongues-ASR-CE)是研究過的其他選項，沒有參與這次 A、B 合成與轉寫。

**公開分享時，我會把程式和聲音分開看。** TW Voice Lite 的原創程式與教學文字採 [MIT 授權](../LICENSE)，轉用時保留著作權及授權聲明。第三方模型、資料與聲音各有規定。這次使用的 Breeze2-VITS 版本未見明確列出模型商用與輸出再散布條件，因此公開版附程式與量測結果，不附模型或示範錄音。上課或公開播放可另錄自己的聲音，或採用已確認可公開使用的聲線。

## 05　自己重做這個實驗

下載完整原始碼，在儲存庫根目錄執行。先看[安裝說明](../README.md)和模型使用條件。若已有核對過的模型，可略過下載，改用現有模型資料夾。請使用新的輸出目錄。

```bash
python3 -m pip install numpy onnxruntime
python3 skills/tw-voice-lite/scripts/speak.py --download
python3 docs/compare.py --model-dir breeze2-assets --out comparison
```

播放 comparison 裡的 A.wav、B.wav，對照 report.json 的 word_input、changed_indices 與 seconds。這次的差異在從零起算的第 7 號位置「著」，計入標點。換電腦或執行環境時，音訊和辨識結果可能略有差異。

重做三句旁白的停頓實驗時，用同一份文字和語速。下列指令採用預設的 breeze2-assets 模型資料夾。

```bash
python3 skills/tw-voice-lite/scripts/speak.py --text "先重新啟動。等畫面回來，再調整音量。現在，放一段音樂聽聽看。" --speed 0.90 --gap-ms 250 --out short.wav
python3 skills/tw-voice-lite/scripts/speak.py --text "先重新啟動。等畫面回來，再調整音量。現在，放一段音樂聽聽看。" --speed 0.90 --gap-ms 800 --out long.wav
```

選做回查需要 FFmpeg。以下第一個辨識指令在缺少模型時下載約 148 MB。最後一行會另行下載約 36 MB 的公開示例，僅用於重算語速。

```bash
python3 -m pip install pywhispercpp==1.5.1
python3 docs/check_asr.py comparison/A.wav --plan comparison/report.json --download
python3 docs/check_asr.py comparison/B.wav --plan comparison/report.json
python3 docs/pace.py --adi-test
```

### 帶回自己的課試試

挑一句學員常跟不上的旁白。先不要給他看字幕，請他說出聽到的動作，再請他照著畫面做一次。第一遍如果聽錯字，查讀音。第二遍如果來不及按，改停頓。留下這一句的原稿、改法和原因，下次才知道哪個調整值得保留。
