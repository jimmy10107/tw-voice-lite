# TW Voice Lite · 台灣華語輕配音

用注音標記破音字，在本機試聽繁中旁白，或調整錄音的語速、音高、音量與段間停頓。調音能改變節奏，已念錯的字仍需重錄或重新合成。

[下載原始碼與 Skill（ZIP）](https://github.com/jimmy10107/tw-voice-lite/archive/refs/heads/main.zip) · [Skill 說明](skills/tw-voice-lite/SKILL.md) · [MIT 授權](LICENSE)

## 使用方式

解壓後將 [`skills/tw-voice-lite`](skills/tw-voice-lite/) 整個資料夾放進用戶端的技能目錄。Codex 個人安裝路徑為 `~/.agents/skills/tw-voice-lite/`。開新對話、附上素材後，可用「繁體中文配音」提出需求，或輸入 `$tw-voice-lite` 指定技能。

- 本機試聽需要瀏覽器和裝置上的台灣華語聲線。查讀音只需 Python 3.10 以上。
- 調整錄音另需 [FFmpeg](https://ffmpeg.org/) 5.1 以上。選用文字轉語音時，另需 [NumPy](https://numpy.org/)、[ONNX Runtime](https://onnxruntime.ai/) 和 [Breeze2-VITS 模型](https://huggingface.co/MediaTek-Research/Breeze2-VITS-onnx/tree/4592eb1dc4222707c7a6482d3df4bc263c441041)。

## 資料來源

| 用途 | 來源與範圍 |
| --- | --- |
| 詞組讀音 | 參考教育部[《國語辭典簡編本》](https://dict.concised.moe.edu.tw/)、[《重編國語辭典修訂本》](https://dict.revised.moe.edu.tw/)及[中文譯音使用原則](https://crptransfer.moe.gov.tw/)。內建[小型詞組表](skills/tw-voice-lite/scripts/readings.py)，讀音需按語境確認。 |
| 注音與拼音查核 | 研發時參考[小麥注音](https://github.com/openvanilla/McBopomofo/tree/f7e5c1c27daf02139879eea891d902d8b647d8b0/Source/Data)與[外交部領事事務局拼音表](https://www.boca.gov.tw/cp-2-4226-c0eff-1.html)。 |
| 語音研究 | 用數位發展部數位產業署 [Taiwan Tongues 華語樣本](https://huggingface.co/datasets/adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-zhtw-sample)統計語速。僅查閱[中研院台灣華語語料庫](https://tmc.ling.sinica.edu.tw/corpus_list_ch/)的說明。 |
| 辨識與合成參考 | 曾用 [whisper.cpp](https://github.com/ggml-org/whisper.cpp) 回查轉寫，並查閱[數產署語音辨識](https://github.com/adi-gov-tw/Taiwan-Tongues-ASR-CE)及 [Google Cloud 發音標記](https://cloud.google.com/text-to-speech/docs/phonemes)文件。執行 Skill 無須使用這些服務或工具。 |

## 使用範圍與授權

- 原創程式、Skill 和說明採 [MIT](LICENSE)，可商用、修改及再散布。複製或散布全部或重要部分時，請保留著作權與授權聲明。
- 本專案未附第三方語料、完整辭典、模型權重或錄音。另行取用資料時，請遵守各來源的授權、署名及隱私規定，勿嘗試辨識語料中的講者。
- 僅處理有權使用的稿件與錄音。模型、裝置聲線及合成音檔的權利須另行確認，尤其是商用、公開播放與再散布。請勿公開含私人稿件的處理紀錄。
