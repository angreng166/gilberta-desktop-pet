"""流式语音播放：文本片段 → 合成 → 连续播放，支持随时打断。

两条流水线：
    [待合成队列] --合成线程--> [待播放队列] --播放线程--> 声卡
单线程各自串行，保证语序不错乱。
"""
import queue
import threading
import time

import numpy as np
import sounddevice as sd


class StreamingSpeaker:
    def __init__(self, tts, lang="中文", device=None, on_level=None, aligner=None,
                 on_clause=None):
        self.tts = tts
        self.lang = lang
        self.device = device
        self.on_level = on_level              # 回调：播放电平(0~1) + 当前元音，驱动口型
        self.aligner = aligner                # 音素对齐器（None 则退化为音量驱动）
        self.on_clause = on_clause            # 回调：某片段真正开始播放时（用于字幕同步）
        self.text_q = queue.Queue()
        self.audio_q = queue.Queue()
        self.stop_evt = threading.Event()
        self.first_audio_at = None            # 首次出声的时刻（相对 started_at）
        self.started_at = None
        self.clauses = []                     # 已合成的片段文本
        self.align_ms = []                    # 每段对齐耗时（诊断用）
        self._t_synth = threading.Thread(target=self._synth_loop, daemon=True)
        self._t_play = threading.Thread(target=self._play_loop, daemon=True)
        self._t_synth.start()
        self._t_play.start()

    # ---------- 对外接口
    def say(self, text, emotion="默认"):
        """提交一个片段（按顺序合成播放）。"""
        text = (text or "").strip()
        if not text:
            return
        self.clauses.append((emotion, text))
        self.text_q.put((emotion, text))

    def close(self):
        """没有更多片段了。"""
        self.text_q.put(None)

    def join(self):
        self._t_synth.join()
        self._t_play.join()

    def stop(self):
        """被打断：立刻停播并丢弃未播内容。"""
        self.stop_evt.set()
        for q in (self.text_q, self.audio_q):
            while True:
                try:
                    q.get_nowait()
                except queue.Empty:
                    break

    # ---------- 合成线程
    def _synth_loop(self):
        while True:
            item = self.text_q.get()
            if item is None:
                self.audio_q.put(None)
                return
            if self.stop_evt.is_set():
                continue
            emotion, text = item
            try:
                audio, sr, _path = self.tts.synth(text, emotion, self.lang)
                if self.stop_evt.is_set():
                    continue
                # 音素级口型：对合成音频做强制对齐，得到元音时间轴
                visemes = None
                if self.aligner is not None:
                    t_a = time.time()
                    try:
                        visemes = self.aligner.align(audio, sr, text, self.lang)
                    except Exception as e:
                        print(f"[streaming] 对齐失败: {type(e).__name__} {e}", flush=True)
                    ms = int((time.time() - t_a) * 1000)
                    self.align_ms.append(ms)
                    n = len(visemes) if visemes else 0
                    print(f"[streaming] 对齐 {text[:12]}… {ms}ms  {n} 个元音片段", flush=True)
                self.audio_q.put((audio, sr, emotion, text, visemes))
            except Exception as e:
                self.audio_q.put(("ERROR", str(e), emotion, text, None))

    # ---------- 播放线程
    def _play_loop(self):
        self.started_at = time.time()
        while True:
            item = self.audio_q.get()
            if item is None:
                if self.on_level:
                    self.on_level(0.0, None)
                return
            audio, sr, emotion, text, visemes = item
            if isinstance(audio, str) and audio == "ERROR":
                continue
            if self.stop_evt.is_set():
                continue
            block = int(sr * 0.03)
            if self.on_clause:
                try:
                    self.on_clause(text, emotion)
                except Exception:
                    pass
            try:
                with sd.OutputStream(samplerate=sr, channels=1, dtype="float32",
                                     blocksize=block, device=self.device) as out:
                    for i in range(0, len(audio), block):
                        if self.stop_evt.is_set():
                            break
                        seg = audio[i:i + block]
                        if self.first_audio_at is None:
                            self.first_audio_at = time.time() - self.started_at
                        if self.on_level:
                            rms = float(np.sqrt(np.mean(seg ** 2)))
                            v = self._viseme_now(visemes, i / float(sr))
                            self.on_level(min(1.0, rms * 5.0), v)
                        out.write(seg)
            except Exception:
                continue
        if self.on_level:
            self.on_level(0.0, None)

    @staticmethod
    def _viseme_now(visemes, t):
        """按播放位置查询当前元音。"""
        if not visemes:
            return None
        for s, e, v in visemes:
            if s <= t < e:
                return v
        return visemes[-1][2] if t >= visemes[-1][1] else visemes[0][2]


# ---------------------------------------------------------------- 流式文本切句
_STRONG = "。！？!?…；;\n"
_WEAK = "，,、"


def split_stream(pending, force=False):
    """从待定文本里切出可以立即合成的句子。

    返回 (可合成片段, 剩余文本)。
    """
    if not pending:
        return "", ""
    for i, ch in enumerate(pending):
        # 强标点也要够长才切，否则「诶？」这种 2 字片段会让语音听起来一顿一顿
        if ch in _STRONG and i + 1 >= 4:
            return pending[:i + 1], pending[i + 1:]
    # 弱标点：片段够长才切，避免太碎
    if len(pending) >= 12:
        for i, ch in enumerate(pending):
            if ch in _WEAK and i + 1 >= 10:
                return pending[:i + 1], pending[i + 1:]
    if force or len(pending) >= 28:
        return pending, ""
    return "", pending
