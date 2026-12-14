# SPDX-License-Identifier: MIT
"""Taiwan Mandarin phrase readings, per-project terms and local annotations."""
from itertools import groupby
import re

HINTS = {
    "接著": "ㄐㄧㄝ ˙ㄓㄜ", "跟著": "ㄍㄣ ˙ㄓㄜ",
    "播放": "ㄅㄛˋ ㄈㄤˋ", "一段": "ㄧˊ ㄉㄨㄢˋ",
    "音量": "ㄧㄣ ㄌㄧㄤˋ", "睡著": "ㄕㄨㄟˋ ㄓㄠˊ",
    "銀行行長": "ㄧㄣˊ ㄏㄤˊ ㄏㄤˊ ㄓㄤˇ", "銀行": "ㄧㄣˊ ㄏㄤˊ",
    "行動": "ㄒㄧㄥˊ ㄉㄨㄥˋ", "行程": "ㄒㄧㄥˊ ㄔㄥˊ",
    "一行人": "ㄧˋ ㄒㄧㄥˊ ㄖㄣˊ", "一行字": "ㄧˋ ㄏㄤˊ ㄗˋ",
    "重點": "ㄓㄨㄥˋ ㄉㄧㄢˇ", "重複": "ㄔㄨㄥˊ ㄈㄨˋ",
    "重新": "ㄔㄨㄥˊ ㄒㄧㄣ", "重量": "ㄓㄨㄥˋ ㄌㄧㄤˋ",
    "重播": "ㄔㄨㄥˊ ㄅㄛˋ", "重要": "ㄓㄨㄥˋ ㄧㄠˋ",
    "調整": "ㄊㄧㄠˊ ㄓㄥˇ", "聲調": "ㄕㄥ ㄉㄧㄠˋ",
    "調高": "ㄊㄧㄠˊ ㄍㄠ", "音調": "ㄧㄣ ㄉㄧㄠˋ",
    "音樂": "ㄧㄣ ㄩㄝˋ", "快樂": "ㄎㄨㄞˋ ㄌㄜˋ",
    "樂器": "ㄩㄝˋ ㄑㄧˋ", "配樂": "ㄆㄟˋ ㄩㄝˋ",
    "還沒": "ㄏㄞˊ ㄇㄟˊ", "還錢": "ㄏㄨㄢˊ ㄑㄧㄢˊ",
    "還書": "ㄏㄨㄢˊ ㄕㄨ", "校長": "ㄒㄧㄠˋ ㄓㄤˇ",
    "校對": "ㄐㄧㄠˋ ㄉㄨㄟˋ", "學校": "ㄒㄩㄝˊ ㄒㄧㄠˋ",
    "啟動": "ㄑㄧˇ ㄉㄨㄥˋ", "認識": "ㄖㄣˋ ㄕˋ",
    "垃圾": "ㄌㄜˋ ㄙㄜˋ", "星期": "ㄒㄧㄥ ㄑㄧˊ",
    "角色": "ㄐㄩㄝˊ ㄙㄜˋ", "影片": "ㄧㄥˇ ㄆㄧㄢˋ",
    "研究": "ㄧㄢˊ ㄐㄧㄡˋ", "檔案": "ㄉㄤˇ ㄢˋ",
    "軟體": "ㄖㄨㄢˇ ㄊㄧˇ", "會計": "ㄎㄨㄞˋ ㄐㄧˋ",
    "調低": "ㄊㄧㄠˊ ㄉㄧ", "訊息": "ㄒㄩㄣˋ ㄒㄧˊ",
    # Place names and directions. Keep the spelling of the original script.
    "台灣": "ㄊㄞˊ ㄨㄢ", "臺灣": "ㄊㄞˊ ㄨㄢ",
    "台中": "ㄊㄞˊ ㄓㄨㄥ", "臺中": "ㄊㄞˊ ㄓㄨㄥ",
    "台北": "ㄊㄞˊ ㄅㄟˇ", "臺北": "ㄊㄞˊ ㄅㄟˇ",
    "大甲": "ㄉㄚˋ ㄐㄧㄚˇ", "日南": "ㄖˋ ㄋㄢˊ",
    "后里": "ㄏㄡˋ ㄌㄧˇ", "豐原": "ㄈㄥ ㄩㄢˊ",
    "逢甲": "ㄈㄥˊ ㄐㄧㄚˇ", "西屯": "ㄒㄧ ㄊㄨㄣˊ",
    "南屯": "ㄋㄢˊ ㄊㄨㄣˊ", "北屯": "ㄅㄟˇ ㄊㄨㄣˊ",
    "沙鹿": "ㄕㄚ ㄌㄨˋ", "梧棲": "ㄨˊ ㄑㄧ",
    "烏日": "ㄨ ㄖˋ", "東勢": "ㄉㄨㄥ ㄕˋ",
    "霧峰": "ㄨˋ ㄈㄥ", "清水": "ㄑㄧㄥ ㄕㄨㄟˇ",
    "潭子": "ㄊㄢˊ ㄗˇ", "大雅": "ㄉㄚˋ ㄧㄚˇ",
    "木柵": "ㄇㄨˋ ㄓㄚˋ", "復興": "ㄈㄨˋ ㄒㄧㄥ",
    "西門町": "ㄒㄧ ㄇㄣˊ ㄉㄧㄥ", "艋舺": "ㄇㄥˇ ㄐㄧㄚˇ",
    "行車": "ㄒㄧㄥˊ ㄔㄜ", "還車": "ㄏㄨㄢˊ ㄔㄜ",
    "假日": "ㄐㄧㄚˋ ㄖˋ", "便當": "ㄅㄧㄢˋ ㄉㄤ",
    "北投": "ㄅㄟˇ ㄊㄡˊ", "士林": "ㄕˋ ㄌㄧㄣˊ",
    "大稻埕": "ㄉㄚˋ ㄉㄠˋ ㄔㄥˊ", "萬華": "ㄨㄢˋ ㄏㄨㄚˊ",
    "行天宮": "ㄒㄧㄥˊ ㄊㄧㄢ ㄍㄨㄥ", "重慶": "ㄔㄨㄥˊ ㄑㄧㄥˋ",
    "內湖": "ㄋㄟˋ ㄏㄨˊ", "南港": "ㄋㄢˊ ㄍㄤˇ",
    "信義": "ㄒㄧㄣˋ ㄧˋ", "大安": "ㄉㄚˋ ㄢ",
    "高鐵": "ㄍㄠ ㄊㄧㄝˇ", "捷運": "ㄐㄧㄝˊ ㄩㄣˋ",
    "車站": "ㄔㄜ ㄓㄢˋ", "轉乘": "ㄓㄨㄢˇ ㄔㄥˊ",
    "轉車": "ㄓㄨㄢˇ ㄔㄜ", "轉角": "ㄓㄨㄢˇ ㄐㄧㄠˇ",

    # Select readings by word or by a specific, longer context.
    "一行程式碼": "ㄧˋ ㄏㄤˊ ㄔㄥˊ ㄕˋ ㄇㄚˇ",
    "兩位同行": "ㄌㄧㄤˇ ㄨㄟˋ ㄊㄨㄥˊ ㄏㄤˊ",
    "一起同行": "ㄧˋ ㄑㄧˇ ㄊㄨㄥˊ ㄒㄧㄥˊ",
    "陰陽五行": "ㄧㄣ ㄧㄤˊ ㄨˇ ㄒㄧㄥˊ",
    "行業": "ㄏㄤˊ ㄧㄝˋ", "行家": "ㄏㄤˊ ㄐㄧㄚ",
    "行人": "ㄒㄧㄥˊ ㄖㄣˊ", "行李": "ㄒㄧㄥˊ ㄌㄧˇ",
    "旅行": "ㄌㄩˇ ㄒㄧㄥˊ", "執行": "ㄓˊ ㄒㄧㄥˊ",
    "進行": "ㄐㄧㄣˋ ㄒㄧㄥˊ", "行政": "ㄒㄧㄥˊ ㄓㄥˋ",
    "重看": "ㄔㄨㄥˊ ㄎㄢˋ", "重試": "ㄔㄨㄥˊ ㄕˋ",
    "重來": "ㄔㄨㄥˊ ㄌㄞˊ", "重錄": "ㄔㄨㄥˊ ㄌㄨˋ",
    "重做": "ㄔㄨㄥˊ ㄗㄨㄛˋ", "重啟": "ㄔㄨㄥˊ ㄑㄧˇ",
    "重疊": "ㄔㄨㄥˊ ㄉㄧㄝˊ", "重整": "ㄔㄨㄥˊ ㄓㄥˇ",
    "重心": "ㄓㄨㄥˋ ㄒㄧㄣ", "重視": "ㄓㄨㄥˋ ㄕˋ",
    "色調": "ㄙㄜˋ ㄉㄧㄠˋ", "強調": "ㄑㄧㄤˊ ㄉㄧㄠˋ",
    "調查": "ㄉㄧㄠˋ ㄔㄚˊ", "調音": "ㄊㄧㄠˊ ㄧㄣ",
    "調音量": "ㄊㄧㄠˊ ㄧㄣ ㄌㄧㄤˋ", "調音高": "ㄊㄧㄠˊ ㄧㄣ ㄍㄠ",
    "看著": "ㄎㄢˋ ˙ㄓㄜ", "沿著": "ㄧㄢˊ ˙ㄓㄜ",
    "帶著": "ㄉㄞˋ ˙ㄓㄜ", "按著": "ㄢˋ ˙ㄓㄜ",
    "著作": "ㄓㄨˋ ㄗㄨㄛˋ", "著名": "ㄓㄨˋ ㄇㄧㄥˊ",
    "著火": "ㄓㄠˊ ㄏㄨㄛˇ", "著手": "ㄓㄨㄛˊ ㄕㄡˇ",
    "成長": "ㄔㄥˊ ㄓㄤˇ", "長大後": "ㄓㄤˇ ㄉㄚˋ ㄏㄡˋ",
    "長大衣": "ㄔㄤˊ ㄉㄚˋ ㄧ", "長按": "ㄔㄤˊ ㄢˋ",
    "長度": "ㄔㄤˊ ㄉㄨˋ", "長短": "ㄔㄤˊ ㄉㄨㄢˇ",
    "還有": "ㄏㄞˊ ㄧㄡˇ", "還是": "ㄏㄞˊ ㄕˋ",
    "還早": "ㄏㄞˊ ㄗㄠˇ", "還好": "ㄏㄞˊ ㄏㄠˇ",
    "看得出來": "ㄎㄢˋ ˙ㄉㄜ ㄔㄨ ㄌㄞˊ", "聽得出來": "ㄊㄧㄥ ˙ㄉㄜ ㄔㄨ ㄌㄞˊ",
    "聽得懂": "ㄊㄧㄥ ˙ㄉㄜ ㄉㄨㄥˇ", "看得懂": "ㄎㄢˋ ˙ㄉㄜ ㄉㄨㄥˇ",
    "哪裡": "ㄋㄚˇ ㄌㄧˇ", "那裡": "ㄋㄚˋ ㄌㄧˇ",
    "還在": "ㄏㄞˊ ㄗㄞˋ", "還要": "ㄏㄞˊ ㄧㄠˋ",
    "歸還": "ㄍㄨㄟ ㄏㄨㄢˊ", "還款": "ㄏㄨㄢˊ ㄎㄨㄢˇ",
    "方便": "ㄈㄤ ㄅㄧㄢˋ", "便宜": "ㄆㄧㄢˊ ㄧˊ",
    "和平": "ㄏㄜˊ ㄆㄧㄥˊ", "附和": "ㄈㄨˋ ㄏㄜˋ",
    "語音": "ㄩˇ ㄧㄣ", "螢幕": "ㄧㄥˊ ㄇㄨˋ",
    "品質": "ㄆㄧㄣˇ ㄓˊ", "音質": "ㄧㄣ ㄓˊ",
    "資料": "ㄗ ㄌㄧㄠˋ", "資訊": "ㄗ ㄒㄩㄣˋ",
    "下載": "ㄒㄧㄚˋ ㄗㄞˇ", "上傳": "ㄕㄤˋ ㄔㄨㄢˊ",
    "校正": "ㄐㄧㄠˋ ㄓㄥˋ", "處理": "ㄔㄨˇ ㄌㄧˇ",
    "重新整理": "ㄔㄨㄥˊ ㄒㄧㄣ ㄓㄥˇ ㄌㄧˇ",
    "數位": "ㄕㄨˋ ㄨㄟˋ", "數字": "ㄕㄨˋ ㄗˋ",
    "目的": "ㄇㄨˋ ㄉㄧˋ", "解說": "ㄐㄧㄝˇ ㄕㄨㄛ",
    "休息": "ㄒㄧㄡ ㄒㄧˊ", "教學": "ㄐㄧㄠˋ ㄒㄩㄝˊ",

    # Narration, sound editing and user interfaces. Resolve 應用 and 倒數
    # only in unambiguous compounds; keep other senses available for review.
    "辨識": "ㄅㄧㄢˋ ㄕˋ", "音檔": "ㄧㄣ ㄉㄤˇ",
    "識別": "ㄕˋ ㄅㄧㄝˊ", "知識": "ㄓ ㄕˋ",
    "意識": "ㄧˋ ㄕˋ", "共識": "ㄍㄨㄥˋ ㄕˋ",
    "重設": "ㄔㄨㄥˊ ㄕㄜˋ", "重置": "ㄔㄨㄥˊ ㄓˋ",
    "重製": "ㄔㄨㄥˊ ㄓˋ", "校準": "ㄐㄧㄠˋ ㄓㄨㄣˇ",
    "存檔": "ㄘㄨㄣˊ ㄉㄤˇ", "轉檔": "ㄓㄨㄢˇ ㄉㄤˇ",
    "開檔": "ㄎㄞ ㄉㄤˇ", "檔名": "ㄉㄤˇ ㄇㄧㄥˊ",
    "原始檔": "ㄩㄢˊ ㄕˇ ㄉㄤˇ", "文字檔": "ㄨㄣˊ ㄗˋ ㄉㄤˇ",
    "影片檔": "ㄧㄥˇ ㄆㄧㄢˋ ㄉㄤˇ", "語音檔": "ㄩˇ ㄧㄣ ㄉㄤˇ",
    "音樂檔": "ㄧㄣ ㄩㄝˋ ㄉㄤˇ", "音效檔": "ㄧㄣ ㄒㄧㄠˋ ㄉㄤˇ",
    "儲存": "ㄔㄨˊ ㄘㄨㄣˊ", "電子": "ㄉㄧㄢˋ ㄗˇ",
    "反應": "ㄈㄢˇ ㄧㄥˋ", "回應": "ㄏㄨㄟˊ ㄧㄥˋ",
    "應用程式": "ㄧㄥˋ ㄩㄥˋ ㄔㄥˊ ㄕˋ", "應用軟體": "ㄧㄥˋ ㄩㄥˋ ㄖㄨㄢˇ ㄊㄧˇ",
    "應用於": "ㄧㄥˋ ㄩㄥˋ ㄩˊ", "應用在": "ㄧㄥˋ ㄩㄥˋ ㄗㄞˋ",
    "變更": "ㄅㄧㄢˋ ㄍㄥ", "量測": "ㄌㄧㄤˊ ㄘㄜˋ",
    "間隔": "ㄐㄧㄢˋ ㄍㄜˊ", "週期": "ㄓㄡ ㄑㄧˊ",
    "企劃": "ㄑㄧˋ ㄏㄨㄚˋ", "企業": "ㄑㄧˋ ㄧㄝˋ",
    "期望": "ㄑㄧˊ ㄨㄤˋ", "協調": "ㄒㄧㄝˊ ㄊㄧㄠˊ",
    "畫質": "ㄏㄨㄚˋ ㄓˊ", "照片": "ㄓㄠˋ ㄆㄧㄢˋ",
    "校稿": "ㄐㄧㄠˋ ㄍㄠˇ", "校閱": "ㄐㄧㄠˋ ㄩㄝˋ",
    "播音": "ㄅㄛˋ ㄧㄣ", "樂團": "ㄩㄝˋ ㄊㄨㄢˊ",
    "樂曲": "ㄩㄝˋ ㄑㄩˇ", "曲調": "ㄑㄩˇ ㄉㄧㄠˋ",
    "樂譜": "ㄩㄝˋ ㄆㄨˇ", "歌曲": "ㄍㄜ ㄑㄩˇ",
    "調節": "ㄊㄧㄠˊ ㄐㄧㄝˊ", "調頻": "ㄊㄧㄠˊ ㄆㄧㄣˊ",
    "語調": "ㄩˇ ㄉㄧㄠˋ", "調號": "ㄉㄧㄠˋ ㄏㄠˋ",
    "調色": "ㄊㄧㄠˊ ㄙㄜˋ", "調度": "ㄉㄧㄠˋ ㄉㄨˋ",
    "調快": "ㄊㄧㄠˊ ㄎㄨㄞˋ", "調慢": "ㄊㄧㄠˊ ㄇㄢˋ",
    "調速": "ㄊㄧㄠˊ ㄙㄨˋ", "調大": "ㄊㄧㄠˊ ㄉㄚˋ",
    "調小": "ㄊㄧㄠˊ ㄒㄧㄠˇ", "調亮": "ㄊㄧㄠˊ ㄌㄧㄤˋ",
    "倒數計時": "ㄉㄠˋ ㄕㄨˇ ㄐㄧˋ ㄕˊ", "樂章": "ㄩㄝˋ ㄓㄤ",
    "隨著": "ㄙㄨㄟˊ ˙ㄓㄜ", "趁著": "ㄔㄣˋ ˙ㄓㄜ",
    "試著": "ㄕˋ ˙ㄓㄜ", "聽著": "ㄊㄧㄥ ˙ㄓㄜ",

    # Keep underlying third tones for the renderer. Apply 一 and 不 only in
    # familiar, contiguous phrases; never infer them from the next character alone.
    "你好": "ㄋㄧˇ ㄏㄠˇ", "可以": "ㄎㄜˇ ㄧˇ",
    "請選": "ㄑㄧㄥˇ ㄒㄩㄢˇ", "點選": "ㄉㄧㄢˇ ㄒㄩㄢˇ",
    "改版": "ㄍㄞˇ ㄅㄢˇ", "按鈕": "ㄢˋ ㄋㄧㄡˇ",
    "第一": "ㄉㄧˋ ㄧ", "一起": "ㄧˋ ㄑㄧˇ",
    "一天": "ㄧˋ ㄊㄧㄢ", "一點": "ㄧˋ ㄉㄧㄢˇ",
    "一張": "ㄧˋ ㄓㄤ", "一台": "ㄧˋ ㄊㄞˊ",
    "一站": "ㄧˊ ㄓㄢˋ", "一首": "ㄧˋ ㄕㄡˇ",
    "一臺": "ㄧˋ ㄊㄞˊ", "一個": "ㄧˊ ˙ㄍㄜ",
    "一次": "ㄧˊ ㄘˋ", "一下": "ㄧˊ ㄒㄧㄚˋ",
    "一步": "ㄧˊ ㄅㄨˋ", "一遍": "ㄧˊ ㄅㄧㄢˋ",
    "一樣": "ㄧˊ ㄧㄤˋ", "一半": "ㄧˊ ㄅㄢˋ",
    "不要": "ㄅㄨˊ ㄧㄠˋ", "不對": "ㄅㄨˊ ㄉㄨㄟˋ",
    "不是": "ㄅㄨˊ ㄕˋ", "不會": "ㄅㄨˊ ㄏㄨㄟˋ",
    "不用": "ㄅㄨˊ ㄩㄥˋ", "不必": "ㄅㄨˊ ㄅㄧˋ",
    "不行": "ㄅㄨˋ ㄒㄧㄥˊ", "不能": "ㄅㄨˋ ㄋㄥˊ",
}
HAN = r"[㐀-䶿一-鿿𠀀-𲎯]"
WORD = re.compile(r"\[(" + HAN + r"+)\]\{([^{}\n]+)\}")
BASE = r"(?:[ㄓ-ㄙ]|[ㄅ-ㄙ]?(?:[ㄧ-ㄩ][ㄚ-ㄦ]?|[ㄚ-ㄦ]))"
SYLLABLE = re.compile(rf"(?:˙{BASE}|{BASE}[ˉˊˇˋ˙]?)")
DIGITS = "零〇一二三四五六七八九十百千萬兩0123456789０１２３４５６７８９"
ROWS = re.compile(rf"第[{DIGITS}]+行(?=$|[，。？！：、；\s的])|"
                  rf"[{DIGITS}幾這那每]+行(?=字|文|程式|字幕|資料|標題|歌詞)")
COUNTDOWN = re.compile(rf"倒數(?=\s*[{DIGITS}]+\s*秒)")
RISK = re.compile(r"同行|東西|一行|重拍|重讀|倒數|應用|便宜行事|[和還行重長樂調著校]")
MEANINGS = {
    "同行": "同業讀ㄏㄤˊ，一起走讀ㄒㄧㄥˊ",
    "東西": "確認是方位或物件",
    "一行": "確認是文字行數或一群人",
    "重拍": "重新拍攝或音樂重拍",
    "重讀": "確認是再讀一次或加重語氣",
    "應用": "確認是運用或應該使用",
    "倒數": "確認是倒數計時或數學上的倒數",
    "便宜行事": "確認讀作ㄅㄧㄢˋ ㄧˊ ㄒㄧㄥˊ ㄕˋ",
}


def _syllables(word, pronunciation):
    if not isinstance(word, str) or not re.fullmatch(HAN + "+", word):
        raise ValueError("詞表的詞組須為漢字")
    parts = pronunciation.split() if isinstance(pronunciation, str) else []
    if len(parts) != len(word) or not all(SYLLABLE.fullmatch(z) for z in parts):
        raise ValueError(f"請逐字檢查「{word}」的注音，每字一個音節，以空格隔開")
    return parts


def _unmark(script):
    """Remove markup first so that word matches can cross its boundaries."""
    text, manual = [], []
    i = 0
    while i < len(script):
        match = WORD.match(script, i)
        if match:
            word, z = match.groups()
            manual.append((len(text), _syllables(word, z)))
            text.extend(word)
            i = match.end()
        elif script[i] in "[]{}":
            raise ValueError("注音格式範例 [同行]{ㄊㄨㄥˊ ㄏㄤˊ}")
        else:
            text.append(script[i])
            i += 1
    return "".join(text), manual


def _matches(text, terms):
    """Within a layer take complete, longest phrases first, then leftmost."""
    matches = [(m.start(), word) for word in terms if word in text
               for m in re.finditer(word, text)]
    used = set()
    for start, word in sorted(matches, key=lambda pair: (-len(pair[1]), pair[0])):
        span = range(start, start + len(word))
        if not used.isdisjoint(span):
            continue
        if terms is HINTS:
            # Keep ordinals, digit sequences and decimals distinct from 一點
            # in 一點鐘 or 慢一點.
            if word[0] == "一":
                if start and text[start - 1] in "第" + DIGITS:
                    continue
                if word == "一點" and text[start + 2:].startswith(tuple(DIGITS)):
                    continue
                if start >= 2 and text[start - 1] == "點" and text[start - 2] in DIGITS:
                    continue
            if word == "便宜" and text.startswith("便宜行事", start):
                continue
            # In 把聲音調慢 the verb starts at 調. Preserve 音調 in 音調很高.
            if (word == "音調" and start and text[start-1] in "聲配錄混語"
                    and text.startswith(("調高", "調低", "調快", "調慢", "調大", "調小"), start+1)):
                continue
            if word in ("重設", "重製") and start and text[start-1] in "尊注看著嚴慎":
                continue
            if word == "變更" and (text.startswith(("變更好", "變更快", "變更多", "變更大"), start)
                                 or (start and text[start-1] == "改")):
                continue
        yield start, terms[word].split()
        used.update(span)


def annotate(script, overrides=None):
    """Return clean text, aligned readings, review spans and ambiguity warnings.

    A local [詞]{注音} wins over a project entry, which wins over built-in
    hints. Only the overlapping syllables change. Offsets refer to clean text.
    """
    if overrides is None:
        overrides = {}
    if not isinstance(overrides, dict):
        raise ValueError("專案詞表須為詞組對應注音的 JSON 物件")
    for word, z in overrides.items():
        _syllables(word, z)
    text, manual = _unmark(script)
    readings = [None] * len(text)
    owners = [None] * len(text)

    def put(start, parts, source):
        end = start + len(parts)
        readings[start:end] = parts
        owners[start:end] = [(source, start)] * len(parts)

    for start, parts in _matches(text, HINTS):
        put(start, parts, "hint")
    for row in ROWS.finditer(text):
        put(row.end() - 1, ["ㄏㄤˊ"], "hint")
    for match in COUNTDOWN.finditer(text):
        put(match.start(), ["ㄉㄠˋ", "ㄕㄨˇ"], "hint")
    for start, parts in _matches(text, overrides):
        put(start, parts, "override")
    for start, parts in manual:
        put(start, parts, "manual")

    review, warnings = [], []
    start = 0
    for owner, run in groupby(owners):
        end = start + len(list(run))
        if owner:
            review.append({"start": start, "word": text[start:end],
                           "zhuyin": " ".join(readings[start:end]), "source": owner[0]})
        start = end
    for m in RISK.finditer(text):
        index = m.start() if m[0] in ("重拍", "重讀", "應用", "便宜行事") else m.end() - 1
        if readings[index] is None:
            clue = MEANINGS.get(m[0], "請依詞義或專名確認讀音")
            warnings.append(f"位置 {m.start()}「{m[0]}」{clue}")
    for word in overrides:
        if len(word) == 1 and word in text:
            warnings.append(f"詞表中的「{word}」會套用到單字，請逐處核對或改用詞組")
    return {"text": text, "readings": readings, "review": review, "warnings": warnings}
