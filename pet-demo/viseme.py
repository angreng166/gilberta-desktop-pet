"""音素级口型：文本 → 元音序列 → 用 whisper 词级时间戳对齐到音频时间轴。

思路（我们知道自己合成的文本，属于"强制对齐"而非"识别"）：
  1. 文本按字/假名拆开，用 pypinyin / pyopenjtalk 求出每个字的主元音
  2. faster-whisper 给出词级时间戳
  3. 用 difflib 把识别结果对齐到原文，把每个词的时间窗按字数均分
  4. 输出 [(t_start, t_end, 'A'|'I'|'U'|'E'|'O'|'N'), ...]

whisper 不可用时自动退化为"按字符数均分整段时长"，口型仍按音节走，只是时序略粗。
"""
import difflib
import os
import re
import tempfile

import numpy as np

VOWELS = ("A", "I", "U", "E", "O")

# ---- 中文：韵母 -> 主元音（按开口度优先级 a > o > e > i > u）----
_CN_PRIORITY = [("a", "A"), ("o", "O"), ("e", "E"), ("i", "I"), ("u", "U")]


def cn_char_vowel(ch: str):
    """单字 -> 主元音。"""
    try:
        from pypinyin import Style, lazy_pinyin

        fin = lazy_pinyin(ch, style=Style.FINALS, errors="ignore")
        f = (fin[0] if fin else "") or ""
        f = f.replace("ü", "v").lower()
        if not f:
            return None
        for key, v in _CN_PRIORITY:
            if key in f:
                return v
        return "E"          # 只有 n / ng 等鼻音尾
    except Exception:
        return None


# ---- 日文：假名 -> 元音（音拍表；日文是"音拍等时"语言，按音拍均分时序很准）----
_KANA_ROW = [
    ("アカサタナハマヤラワァパガザダバャ", "A"),
    ("イキシチニヒミリヰィピギジヂビ", "I"),
    ("ウクスツヌフムユルヴゥプグズヅブ", "U"),
    ("エケセテネヘメレヱェペゲゼデベ", "E"),
    ("オコソトノホモヨロヲォポゴゾドボョ", "O"),
]
KANA2V = {}
for _row, _v in _KANA_ROW:
    for _c in _row:
        KANA2V[_c] = _v
# 平假名：片假名码位 - 0x60
for _k, _v in list(KANA2V.items()):
    KANA2V[chr(ord(_k) - 0x60)] = _v
SMALL_Y = {"ャ": "A", "ュ": "U", "ョ": "O", "ゃ": "A", "ゅ": "U", "ょ": "O",
           "ァ": "A", "ィ": "I", "ゥ": "U", "ェ": "E", "ォ": "O",
           "ぁ": "A", "ぃ": "I", "ぅ": "U", "ぇ": "E", "ぉ": "O"}


def jp_text_vowels(text: str):
    """返回 (音拍字符列表, 每拍元音)。优先 pyopenjtalk 取假名读法，失败则直接用原文假名。"""
    kana = None
    try:
        import pyopenjtalk

        kana = pyopenjtalk.g2p(text, kana=True)
    except Exception:
        kana = None
    if not kana:
        kana = text
    morae, vs = [], []
    for ch in kana:
        if ch in ("、", "。", "，", "！", "？", " ", "\u3000"):
            continue
        if ch == "ー":                      # 长音符：延长上一拍，不新增
            continue
        if ch in SMALL_Y:                   # 拗音：并入上一拍（替换元音）
            if vs:
                vs[-1] = SMALL_Y[ch]
                continue
        if ch == "ッ" or ch == "っ" or ch == "ン" or ch == "ん":
            morae.append(ch)
            vs.append("N")
            continue
        v = KANA2V.get(ch)
        if v:
            morae.append(ch)
            vs.append(v)
        # 汉字等无假名映射的字符跳过（读法已由 g2p 转成假名）
    if not morae:
        return None
    return morae, vs


def text_vowels(text: str, lang: str):
    """整句 -> (单元列表, 对应元音列表)。单元用于与识别结果对齐。"""
    if lang == "日语":
        r = jp_text_vowels(text)
        if r:
            return r
        return [], []
    clean = re.sub(r"[^\w\u4e00-\u9fff]", "", text or "")
    if not clean:
        return [], []
    chars, vs = [], []
    for ch in clean:
        v = cn_char_vowel(ch)
        chars.append(ch)
        vs.append(v)
    return chars, vs


class VisemeAligner:
    """把文本对齐到合成音频，产出元音时间轴。"""

    def __init__(self, model_dir=None, device="cuda", compute_type="float16"):
        self.model_dir = model_dir
        self.device = device
        self.compute_type = compute_type
        self.model = None
        self.ready = False
        self.failed = False

    # ---------- 模型 ----------
    def load(self):
        if self.ready or self.failed:
            return self.ready
        if not self.model_dir or not os.path.isdir(self.model_dir):
            self.failed = True
            return False
        try:
            from faster_whisper import WhisperModel

            try:
                self.model = WhisperModel(self.model_dir, device=self.device,
                                          compute_type=self.compute_type)
            except Exception:
                self.model = WhisperModel(self.model_dir, device="cpu",
                                          compute_type="int8")
            self.ready = True
        except Exception as e:
            print(f"[viseme] whisper 加载失败，退化为均分模式: {type(e).__name__} {e}", flush=True)
            self.failed = True
        return self.ready

    # ---------- 对齐 ----------
    def align(self, audio, sr, text, lang="中文"):
        """返回 [(t0, t1, vowel), ...]；失败返回 None。"""
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        if audio.size < sr * 0.08:
            return None
        units, vowels = text_vowels(text, lang)
        if not units:
            return None
        dur = len(audio) / float(sr)

        # 日文是音拍等时语言：按音拍数均分比 whisper 更准，也不依赖识别质量
        if lang == "日语":
            return self._uniform(units, vowels, dur)

        words = None
        if self.load():
            try:
                words = self._word_times(audio, sr, lang)
            except Exception:
                words = None

        if not words:
            return self._uniform(units, vowels, dur)
        return self._align_words(units, vowels, words, dur)

    def _word_times(self, audio, sr, lang):
        """whisper 词级时间戳 -> [(text, start, end)]"""
        tmp = None
        try:
            fd, tmp = tempfile.mkstemp(suffix=".wav")
            os.close(fd)
            import soundfile as sf

            sf.write(tmp, audio, sr)
            segs, _info = self.model.transcribe(
                tmp, language="ja" if lang == "日语" else "zh",
                word_timestamps=True, vad_filter=False,
                condition_on_previous_text=False, beam_size=1,
            )
            out = []
            for s in segs:
                for w in (s.words or []):
                    t = re.sub(r"[^\w\u3040-\u30ff\u4e00-\u9fff]", "", w.word or "")
                    if t:
                        out.append((t, float(w.start), float(w.end)))
            return out
        finally:
            if tmp and os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except Exception:
                    pass

    def _align_words(self, chars, vowels, words, dur):
        rec = "".join(w[0] for w in words)
        ours = "".join(chars)
        # 识别文本 -> 每个字符归属哪个词
        rec_owner = []
        for wi, (t, _s, _e) in enumerate(words):
            rec_owner.extend([wi] * len(t))

        sm = difflib.SequenceMatcher(None, ours, rec, autojunk=False)
        char_time = [None] * len(chars)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                for k in range(i2 - i1):
                    wi = rec_owner[j1 + k] if j1 + k < len(rec_owner) else None
                    if wi is None:
                        continue
                    _t, s, e = words[wi]
                    # 该词内部的排位
                    same = [x for x in range(len(rec_owner)) if rec_owner[x] == wi]
                    pos = same.index(j1 + k)
                    frac0 = pos / max(1, len(same))
                    frac1 = (pos + 1) / max(1, len(same))
                    char_time[i1 + k] = (s + (e - s) * frac0, s + (e - s) * frac1)

        # 线性插值填补空洞
        known = [i for i, v in enumerate(char_time) if v]
        if not known:
            return self._uniform(chars, vowels, dur)
        if known[0] > 0:
            t0 = char_time[known[0]][0]
            for i in range(known[0]):
                char_time[i] = (t0 * i / max(1, known[0]), t0 * (i + 1) / max(1, known[0]))
        for a, b in zip(known, known[1:]):
            if b - a > 1:
                s = char_time[a][1]
                e = char_time[b][0]
                span = b - a
                for k in range(1, span):
                    char_time[a + k] = (s + (e - s) * (k - 1) / span, s + (e - s) * k / span)
        last = known[-1]
        if last < len(chars) - 1:
            s = char_time[last][1]
            span = len(chars) - last
            for k in range(1, span):
                char_time[last + k] = (s + (dur - s) * (k - 1) / span, s + (dur - s) * k / span)

        return self._attach_visemes(chars, vowels, char_time)

    @staticmethod
    def _uniform(chars, vowels, dur):
        n = len(chars)
        times = [(dur * i / n, dur * (i + 1) / n) for i in range(n)]
        return VisemeAligner._attach_visemes(chars, vowels, times)

    @staticmethod
    def _attach_visemes(chars, vowels, times):
        out = []
        for v, (s, e) in zip(vowels, times):
            if not v or e <= s:
                continue
            out.append((round(float(s), 4), round(float(e), 4), v))
        return out or None


def viseme_at(timeline, t):
    """查询 t 秒时应该用哪个元音。"""
    if not timeline:
        return None
    for s, e, v in timeline:
        if s <= t < e:
            return v
    return timeline[-1][2] if t >= timeline[-1][1] else timeline[0][2]
