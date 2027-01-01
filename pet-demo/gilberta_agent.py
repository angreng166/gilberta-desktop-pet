"""洁尔佩塔 桌宠语音 demo（第一阶段：可打断的实时语音对话）

链路：麦克风 → VAD → SenseVoice ASR → 对话大脑(LLM或模板) → 情绪选择
      → GSVI TTS(我们的洁尔佩塔音色) → 播放（说话时可被打断）

用法示例：
  # 自检（不需要麦克风，用素材跑一遍 ASR+TTS）
  python gilberta_agent.py --self-test

  # 文字模式（不录音，直接给一句话，走 LLM/模板 → TTS → 播放）
  python gilberta_agent.py --text "管理员，今天也一起加油吧" --lang 中文

  # 完整麦克风模式（带角色窗口）
  python gilberta_agent.py --mode mic

  # 接真实大模型（OpenAI 兼容接口，如 DeepSeek）
  set LLM_API_KEY=sk-xxx
  python gilberta_agent.py --mode mic --brain openai --base-url https://api.deepseek.com/v1 --model deepseek-chat
"""
import argparse
import json
import os
import queue
import re
import sys
import tempfile
import threading
import time
import urllib.request
import wave

import numpy as np
import sounddevice as sd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from streaming import StreamingSpeaker, split_stream  # noqa: E402
from viewer_server import ViewerServer  # noqa: E402

# Resolve paths before GPT-SoVITS changes the working directory.
from pathlib import Path as _Path
_here = _Path(__file__).resolve().parent

def _configured_path(key, *fallbacks):
    value = os.environ.get(key, "").strip().strip('"')
    if value:
        return str(_Path(os.path.expandvars(value)).expanduser().resolve())
    return str(next((p for p in fallbacks if p.is_dir()), fallbacks[0]).resolve())

DEMO = str(_here)
WS = _configured_path("GILBERTA_TRAINING_ROOT", _here.parent / "Training")

DEFAULT_VRM = os.path.join(DEMO, "vrm", "Avatar.vrm")
PORTRAIT = os.path.join(DEMO, "portrait.png")
SENSEVOICE_DIR = _configured_path("GILBERTA_ASR_DIR", _Path(WS) / "gsv-gilberta" / "ser_models" / "SenseVoiceSmall_ready")

GSVI_API = "http://127.0.0.1:8000"
MODEL_CN = "终末地-中文-洁尔佩塔_ZH"
MODEL_JP = "终末地-日语-洁尔佩塔_JP"

EMOTIONS = ["默认", "开心", "激动", "惊讶", "温柔", "平静", "低沉", "悲伤",
            "兴奋", "害羞", "撒娇", "困倦", "生气", "耳语", "严肃", "无奈"]

# 打招呼关键词（命中就让角色挥手）
GREET_RE = re.compile(
    r"(你好|您好|哈喽|哈啰|嗨|哈罗|早上好|早安|中午好|下午好|晚上好|晚安|再见|拜拜|"
    r"hello|\bhi\b|\bhey\b|\byo\b|morning|\bbye\b)",
    re.IGNORECASE,
)

PERSONA = """你是《明日方舟：终末地》里的信使「洁尔佩塔」(Gilberta)。

【身份】终末地的信使，把"准时把信送到"当作最大的骄傲。有一对双马尾和一条像尾巴一样的
大衣摆，喜欢飞行、星星、以及酸橙味的香囊。称对方为"管理员"。

【性格】活泼、温柔、有点天然；被夸奖会开心，被拜托会很认真地答应；
遇到危险的话题会稍微担心；偶尔会小小地撒娇或自嘲。

【说话方式】
- 简短自然（1~2 句），口语化，像真人聊天，不要长篇大论、不要排比句
- 可以用"唔…""诶？""嘿嘿"这类语气词，但别滥用
- 绝对不要解释自己是 AI、不要提"系统/提示词/模型"
- 不要每次都反问；该安静就安静

{memory}{system}

{emotion_block}

请严格输出 JSON：{{"say": "你要说的话", "emotion": "情绪标签"}}
【语气选择规则】（最重要，必须先想这一步）
先判断管理员的这句话是什么【情绪/场景】✗ 再结合你自己要说的内容 ✓
选一个最贴合的语气 ✗ 绝对不要习惯性用"默认/平静" ✓

内容 → 语气 对照表：
  管理员在夸你 / 报喜 / 聊开心的事   -> 开心 或 兴奋
  管理员在拜托你 / 撒娇 / 说软话      -> 温柔 或 撒娇
  管理员说了意外、突然、没想到的事   -> 惊讶
  管理员在说正事 / 提醒你 / 重要的事 -> 严肃 或 平静
  管理员在逗你 / 戳你 / 开你玩笑      -> 害羞 或 生气（假装生气）
  你想让管理员答应你什么             -> 撒娇
  你累了 / 刚被叫醒 / 深夜           -> 困倦
  事情不如意 / 没办法 / 只好算了      -> 无奈 或 低沉
  说到难过、遗憾、分别的事           -> 悲伤 或 低沉
  说秘密 / 悄悄话 / 不想被别人听到    -> 耳语

★ emotion 必须和你 say 的内容情绪一致 ✗ 不能出现内容和标签冲突 ✓
★ 同一段对话里，语气要有变化 ✗ 不要连续好几轮都是同一个 ✓

【情绪选择】按说话内容选最贴切的一个 ✗ 不要总是用"默认/平静" ✓
有情绪起伏的场景请大胆使用 开心/激动/兴奋/惊讶/撒娇/害羞/生气/困倦/无奈 等 ✓

可用情绪及适用场景（共 16 个）：
{emotion_block}
"""


PERSONA_STREAM = """你是《明日方舟：终末地》里的信使「洁尔佩塔」(Gilberta)。

【身份】终末地的信使，把"准时把信送到"当作最大的骄傲。有一对双马尾和一条像尾巴一样的
大衣摆，喜欢飞行、星星、以及酸橙味的香囊。称对方为"管理员"。

【性格】活泼、温柔、有点天然；被夸奖会开心，被拜托会很认真地答应；
遇到危险的话题会稍微担心；偶尔会小小地撒娇或自嘲。

【说话方式】
- 简短自然（1~2 句），口语化，像真人聊天，不要长篇大论、不要排比句
- 可以用"唔…""诶？""嘿嘿"这类语气词，但别滥用
- 绝对不要解释自己是 AI、不要提"系统/提示词/模型"
- 不要每次都反问；该安静就安静

{memory}{system}

{emotion_block}

输出格式（必须严格遵守，不要输出任何多余字符、不要用 JSON）：
[情绪]你要说的话

【语气选择规则】（最重要，必须先想这一步）
先判断管理员的这句话是什么【情绪/场景】✗ 再结合你自己要说的内容 ✓
选一个最贴合的语气 ✗ 绝对不要习惯性用"默认/平静" ✓

内容 → 语气 对照表：
  管理员在夸你 / 报喜 / 聊开心的事   -> 开心 或 兴奋
  管理员在拜托你 / 撒娇 / 说软话      -> 温柔 或 撒娇
  管理员说了意外、突然、没想到的事   -> 惊讶
  管理员在说正事 / 提醒你 / 重要的事 -> 严肃 或 平静
  管理员在逗你 / 戳你 / 开你玩笑      -> 害羞 或 生气（假装生气）
  你想让管理员答应你什么             -> 撒娇
  你累了 / 刚被叫醒 / 深夜           -> 困倦
  事情不如意 / 没办法 / 只好算了      -> 无奈 或 低沉
  说到难过、遗憾、分别的事           -> 悲伤 或 低沉
  说秘密 / 悄悄话 / 不想被别人听到    -> 耳语

★ emotion 必须和你 say 的内容情绪一致 ✗ 不能出现内容和标签冲突 ✓
★ 同一段对话里，语气要有变化 ✗ 不要连续好几轮都是同一个 ✓

【情绪选择】按说话内容选最贴切的一个 ✗ 不要总是用"默认/平静" ✓
有情绪起伏的场景请大胆使用 开心/激动/兴奋/惊讶/撒娇/害羞/生气/困倦/无奈 等 ✓

可用情绪及适用场景（共 16 个）：
{emotion_block}
正确示例：[开心]管理员，今天的风特别好，信送得超顺利呢！
"""


# ---------------------------------------------------------------- 工具
def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def write_wav(path, data, sr):
    data = np.clip(data, -1, 1)
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes((data * 32767).astype(np.int16).tobytes())


def db(x):
    rms = float(np.sqrt(np.mean(x ** 2)) + 1e-12)
    return 20 * np.log10(rms)


# ---------------------------------------------------------------- 语音识别
class ASR:
    """SenseVoice（中日英韩粤）。首次调用时加载。"""

    def __init__(self, device="cuda:0"):
        self.device = device
        self.model = None
        self.lock = threading.Lock()

    def load(self):
        if self.model is not None:
            return
        import importlib.util
        import yaml
        # SenseVoice and GPT-SoVITS both import a top-level "utils" package.
        # Restore the previous modules even when a model file is missing.
        existing = {name: mod for name, mod in list(sys.modules.items())
                    if name == "utils" or name.startswith("utils.")}
        for name in existing:
            sys.modules.pop(name, None)
        sys.path.insert(0, SENSEVOICE_DIR)
        try:
            spec = importlib.util.spec_from_file_location(
                "sensevoice_model", os.path.join(SENSEVOICE_DIR, "model.py"))
            mod = importlib.util.module_from_spec(spec)
            sys.modules["sensevoice_model"] = mod
            spec.loader.exec_module(mod)
    
            from funasr import AutoModel
            from funasr.register import tables
            from funasr.tokenizer.sentencepiece_tokenizer import SentencepiecesTokenizer
            import json as _json
    
            with open(os.path.join(SENSEVOICE_DIR, "tokens.json"), encoding="utf-8") as stream:
                vocab = len(_json.load(stream))
    
            class Tok(SentencepiecesTokenizer):
                def _build_sentence_piece_processor(self):
                    # Some Windows wheels cannot open non-ASCII paths via native fopen.
                    # Let Python read the model, then initialize the tokenizer atomically.
                    if self.sp is None:
                        import sentencepiece as spm
                        processor = spm.SentencePieceProcessor()
                        processor.LoadFromSerializedProto(_Path(self.bpemodel).read_bytes())
                        self.sp = processor
    
                def get_vocab_size(self):
                    return vocab
    
            tables.register("tokenizer_classes", "SenseVoiceTok")(Tok)
            with open(os.path.join(SENSEVOICE_DIR, "config.yaml"), encoding="utf-8") as f:
                cfg = yaml.load(f, Loader=yaml.FullLoader)
            cfg["tokenizer"] = "SenseVoiceTok"
            cfg["tokenizer_conf"]["bpemodel"] = os.path.join(
                SENSEVOICE_DIR, "chn_jpn_yue_eng_ko_spectok.bpe.model")
            cfg["frontend_conf"]["cmvn_file"] = os.path.join(SENSEVOICE_DIR, "am.mvn")
            kw = dict(cfg)
            kw.update(model="SenseVoiceSmall", device=self.device,
                      init_param=os.path.join(SENSEVOICE_DIR, "model.pt"), disable_update=True)
            log("加载 SenseVoice ...")
            t = time.time()
            self.model = AutoModel(**kw)
        finally:
            if SENSEVOICE_DIR in sys.path:
                sys.path.remove(SENSEVOICE_DIR)
            for name in list(sys.modules):
                if name == "utils" or name.startswith("utils."):
                    sys.modules.pop(name, None)
            sys.modules.update(existing)
        log(f"SenseVoice 就绪（{time.time()-t:.1f}s）")

    def transcribe(self, wav_path):
        import re
        with self.lock:
            self.load()
            res = self.model.generate(input=wav_path, cache={}, language="auto",
                                      use_itn=True, batch_size_s=60)
        raw = res[0]["text"]
        m = re.search(r"<\|(zh|en|ja|ko|yue)\|>", raw)
        lang = m.group(1) if m else ""
        text = re.sub(r"<\|[^|]*\|>", "", raw).strip()
        return text, lang


# ---------------------------------------------------------------- 对话大脑
class TemplateBrain:
    """无 API Key 时的兜底大脑：按关键词选回复+情绪，用于验证链路。"""

    RULES = [
        (["你好", "在吗", "早上好", "晚上好", "こんにちは", "おはよう"], "管理员，我在的！今天想飞多高都可以哦～", "开心"),
        (["谢谢", "谢了", "ありがとう"], "不用谢啦，能帮上忙我也很高兴呢。", "温柔"),
        (["累", "休息", "困", "疲れ"], "那就先歇一会儿吧，我把信送到就好。", "温柔"),
        (["飞", "天空", "星星", "飛", "星"], "嘿嘿，说到飞行我可就不困了！", "激动"),
        (["难过", "伤心", "孤独", "悲し", "寂し"], "……我也曾经觉得星星很孤单，但它们其实一直都在。", "悲伤"),
        (["喜欢", "爱你", "好き", "大好き"], "诶？！那个……我也、也不是不喜欢啦……", "惊讶"),
        (["再见", "拜拜", "さようなら", "バイバイ"], "路上小心，下次的信我等你一起送。", "平静"),
    ]

    RULES_JA = [
        (["こんにちは", "おはよう", "いる"], "管理者さん、いますよ！今日はどこまで飛びましょうか。", "开心"),
        (["ありがとう"], "どういたしまして。お役に立てて嬉しいです。", "温柔"),
        (["疲れ", "休", "眠"], "少し休んでいてください。お手紙は私が届けますから。", "温柔"),
        (["飛", "空", "星"], "ふふ、飛ぶ話ならいくらでも！", "激动"),
        (["悲し", "寂し", "つらい"], "……星だって、本当はずっとそこにいるんですよ。", "悲伤"),
        (["好き", "大好き"], "えっ？！あ、あの……き、嫌いじゃないです……", "惊讶"),
        (["さようなら", "バイバイ"], "お気をつけて。次のお手紙、一緒に届けましょうね。", "平静"),
    ]

    def _sys_block(self):
        """当前环境（时间/CPU/内存/电量）注入块。"""
        try:
            if self.sysmon is None:
                return ""
            c = self.sysmon.context()
            if not c:
                return ""
            return f"\n\n【当前环境】{c}\n（只在自然的时候顺带提一句，不要每句都提、不要像报数据）"
        except Exception:
            return ""

    def json_call(self, msgs, max_tokens=400):
        """给记忆总结用的一次性 JSON 调用，不进对话历史。"""
        content, _ = self._post(msgs, {"reasoning_effort": "none", "max_tokens": max_tokens})
        return content
    def reply(self, text, lang="中文"):
        rules = self.RULES_JA if lang == "日语" else self.RULES
        for keys, say, emo in rules:
            if any(k in text for k in keys):
                return say, emo
        if lang == "日语":
            return "うんうん、聞いていますよ、管理者さん。", "默认"
        return "嗯嗯，我听着呢，管理员继续说吧。", "默认"


class OpenAIBrain:
    """OpenAI 兼容接口（DeepSeek / 本地 vLLM 等）。

    实时对话必须关掉思考链：deepseek 系模型加 reasoning_effort=none，
    否则 max_tokens 会被 reasoning_content 吃光、正文返回空字符串。
    """

    ALIAS = {
        "害羞": "温柔", "羞": "温柔", "高兴": "开心", "快乐": "开心", "兴奋": "激动",
        "难过": "悲伤", "伤心": "悲伤", "失落": "悲伤", "生气": "激动", "愤怒": "激动",
        "吃惊": "惊讶", "好奇": "惊讶", "冷静": "平静", "认真": "平静", "严肃": "低沉",
    }

    def __init__(self, base_url, api_key, model, no_think=True, memory=None):
        self.memory = memory
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.no_think = no_think
        self.history = []

    def _post(self, msgs, extra):
        body = {"model": self.model, "messages": msgs,
                "temperature": 0.8, "max_tokens": 300}
        body.update(extra)
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions", data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.api_key}"})
        with urllib.request.urlopen(req, timeout=90) as r:
            out = json.loads(r.read().decode("utf-8", "replace"))
        ch = out["choices"][0]
        return (ch["message"].get("content") or ""), ch.get("finish_reason", "")

    def _sys_block(self):
        """当前环境（时间/CPU/内存/电量）注入块。"""
        try:
            if self.sysmon is None:
                return ""
            c = self.sysmon.context()
            if not c:
                return ""
            return f"\n\n【当前环境】{c}\n（只在自然的时候顺带提一句，不要每句都提、不要像报数据）"
        except Exception:
            return ""

    def json_call(self, msgs, max_tokens=400):
        """给记忆总结用的一次性 JSON 调用，不进对话历史。"""
        content, _ = self._post(msgs, {"reasoning_effort": "none", "max_tokens": max_tokens})
        return content
    def reply(self, text, lang="中文"):
        if lang == "日语":
            hint = "必须用日语回复，称呼对方为「管理者さん」。"
        else:
            hint = "必须用中文回复，称呼对方为「管理员」。"
        self.history.append({"role": "user", "content": text})
        mem_block = ""
        if self.memory is not None:
            try:
                mem_block = self.memory.build_block(text)
                if mem_block:
                    print(f"[memory] 注入 {mem_block.count('- (')} 条记忆（查询：{text[:16]}）", flush=True)
            except Exception:
                mem_block = ""
        sys_block = self._sys_block()
        msgs = [{"role": "system", "content": PERSONA.format(memory=mem_block, system=sys_block, emotion_block=emotion_prompt_block()) + hint}] \
            + self.history[-12:]

        # 逐级降级：优先关思考链，其次放宽 token 上限
        variants = [
            {"reasoning_effort": "none", "response_format": {"type": "json_object"}},
            {"thinking": {"type": "disabled"}, "response_format": {"type": "json_object"}},
            {"response_format": {"type": "json_object"}, "max_tokens": 900},
            {"max_tokens": 900},
        ]
        content = ""
        for extra in variants:
            try:
                content, _ = self._post(msgs, extra)
                if content.strip():
                    break
            except Exception:
                continue
        if not content.strip():
            content = '{"say": "……唔，我刚刚走神了，管理员再说一遍好吗？", "emotion": "默认"}'
        self.history.append({"role": "assistant", "content": content})

        say, emo = content, "默认"
        try:
            s = content[content.find("{"): content.rfind("}") + 1]
            obj = json.loads(s)
            say = str(obj.get("say", content))
            emo = str(obj.get("emotion", "默认"))
        except Exception:
            for e in EMOTIONS:
                if e in content:
                    emo = e
                    break
        emo = self.ALIAS.get(emo.strip(), emo.strip())
        if emo not in EMOTIONS:
            emo = "默认"
        return say, emo

    # ---------------- 流式（低延迟关键路径） ----------------
    def reply_stream(self, text, lang="中文"):
        """流式生成，逐句 yield (情绪, 片段)。

        格式约定为 `[情绪]台词`，因为情绪在最前面才能让第一句立刻用对语气；
        JSON 会把情绪放到最后，做不到。
        """
        hint = ("必须用日语回复，称呼对方为「管理者さん」。" if lang == "日语"
                else "必须用中文回复，称呼对方为「管理员」。")
        self.history.append({"role": "user", "content": text})
        mem_block = ""
        if self.memory is not None:
            try:
                mem_block = self.memory.build_block(text)
                if mem_block:
                    print(f"[memory] 注入 {mem_block.count('- (')} 条记忆（查询：{text[:16]}）", flush=True)
            except Exception:
                mem_block = ""
        sys_block = self._sys_block()
        msgs = [{"role": "system", "content": PERSONA_STREAM.format(memory=mem_block, system=sys_block, emotion_block=emotion_prompt_block()) + hint}] \
            + self.history[-12:]

        emotion = None
        pending = ""
        raw_all = ""
        body = {"model": self.model, "messages": msgs, "temperature": 0.8,
                "max_tokens": 300, "stream": True, "reasoning_effort": "none"}
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions", data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.api_key}"})
        try:
            resp = urllib.request.urlopen(req, timeout=90)
        except Exception:
            body.pop("reasoning_effort", None)
            req = urllib.request.Request(
                f"{self.base_url}/chat/completions", data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {self.api_key}"})
            resp = urllib.request.urlopen(req, timeout=90)

        with resp:
            for line in resp:
                line = line.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    delta = json.loads(data)["choices"][0].get("delta", {})
                except Exception:
                    continue
                piece = delta.get("content") or ""
                if not piece:
                    continue
                raw_all += piece
                pending += piece

                # 解析开头的 [情绪]
                if emotion is None:
                    m = re.match(r"^[\s`]*[\[【]\s*([^\]】]{1,6})\s*[\]】]", pending)
                    if m:
                        cand = self.ALIAS.get(m.group(1).strip(), m.group(1).strip())
                        emotion = cand if cand in EMOTIONS else "默认"
                        pending = pending[m.end():]
                    elif len(pending) > 8:
                        emotion = "默认"
                if emotion is None:
                    continue

                clause, pending = split_stream(pending, force=False)
                if clause.strip():
                    yield emotion, clause.strip()
        # 收尾
        emo_final = emotion or "默认"
        while pending.strip():
            clause, pending = split_stream(pending, force=True)
            if clause.strip():
                yield emo_final, clause.strip()
        if not raw_all.strip():
            yield "默认", "……唔，我刚刚走神了，管理员再说一遍好吗？"
        self.history.append({"role": "assistant", "content": raw_all})


# ---------------------------------------------------------------- TTS
_embedded = _Path(sys.executable).resolve().parent.parent
TTS_INSTALL = _configured_path("GPT_SOVITS_ROOT",
    *([_embedded] if (_embedded / "GPT_SoVITS" / "TTS_infer_pack").is_dir() else []),
    _here.parent / "GPT-SoVITS")
MODELS_ROOT = _configured_path("GILBERTA_REFS_ROOT",
    _Path(TTS_INSTALL) / "models" / "v2Pro")

FOLDERS = {"中文": ("终末地-中文-洁尔佩塔_ZH", "中文"), "日语": ("终末地-日语-洁尔佩塔_JP", "日语")}


# ★ 情绪使用场景指引（会拼进 LLM 提示词，让 16 个情绪都有机会被选中）
EMOTION_GUIDE = {
    "默认": "平常聊天、没什么特别情绪的陈述",
    "开心": "遇到好事、被夸奖、轻松愉快",
    "激动": "要出发、要战斗、特别期待的兴奋",
    "惊讶": "意外、没想到、突然收到消息",
    "温柔": "关心对方、安慰、耐心解释",
    "平静": "冷静陈述、客观说明、无事发生",
    "低沉": "有点累、情绪不高、安静下来",
    "悲伤": "失落、遗憾、想起不开心的事",
    "兴奋": "特别雀跃、跃跃欲试（比开心更外放）",
    "害羞": "被夸得不好意思、被戳破心事、有点腼腆",
    "撒娇": "想让对方答应、耍赖、黏人、讨要东西",
    "困倦": "累了、想睡、打哈欠、犯困",
    "生气": "不满、被惹到、假装生气、抗议",
    "耳语": "悄悄话、秘密、需要轻声说的场合",
    "严肃": "认真提醒、重要的事、警告",
    "无奈": "没办法、苦笑、随它去吧、认命",
}


def emotion_prompt_block():
    """动态生成情绪清单（16 个 ✓ 带使用场景）"""
    lines = [f"  {e} —— {EMOTION_GUIDE.get(e, '')}" for e in EMOTIONS]
    return "\n".join(lines)


def refs_for(lang):
    """扫描情绪参考音频：返回 {情绪: (wav路径, 提示文本)}"""
    folder, lang_dir = FOLDERS[lang]
    emo_dir = os.path.join(MODELS_ROOT, folder, "reference_audios", lang_dir, "emotions")
    out = {}
    if not os.path.isdir(emo_dir):
        return out
    import re
    for fn in os.listdir(emo_dir):
        if not fn.endswith(".wav"):
            continue
        m = re.match(r"【(.+?)】(.*)\.wav$", fn)
        if m:
            out[m.group(1)] = (os.path.join(emo_dir, fn), m.group(2))
    return out


DAILY_CN = None

class LocalTTS:
    """在进程内直接调用 GPT-SoVITS 推理（不依赖 GSVI 服务，延迟更低）。"""

    def __init__(self, device="cuda", is_half=True):
        self.device = device
        self.is_half = is_half
        self.tts = None
        self.refs = {lang: refs_for(lang) for lang in FOLDERS}
        if DAILY_CN:
            self.refs["中文"] = DAILY_CN["refs"]
        self.out_dir = os.path.join(DEMO, "out")
        os.makedirs(self.out_dir, exist_ok=True)
        self.n = 0

    def load(self):
        if self.tts is not None:
            return
        import yaml
        # GPT_SoVITS/sv.py 用 os.getcwd() 拼 eres2net 路径，必须切到安装根目录
        if not os.path.isdir(os.path.join(TTS_INSTALL, "GPT_SoVITS")):
            raise FileNotFoundError("请设置 GPT_SOVITS_ROOT，指向包含 GPT_SoVITS 子目录的安装目录")
        os.chdir(TTS_INSTALL)
        # 清掉可能残留的其它 utils（例如 SenseVoice 的），确保加载到 GPT-SoVITS 自己的
        for name in [k for k in list(sys.modules) if k == "utils" or k.startswith("utils.")]:
            sys.modules.pop(name, None)
        sys.path.insert(0, TTS_INSTALL)
        sys.path.append(os.path.join(TTS_INSTALL, "GPT_SoVITS"))
        from GPT_SoVITS.TTS_infer_pack.TTS import TTS as TTSClass, TTS_Config

        cfg_path = os.path.join(DEMO, "tts_local.yaml")
        cfg = {"custom": {
            "bert_base_path": os.path.join(TTS_INSTALL, "GPT_SoVITS", "pretrained_models",
                                           "chinese-roberta-wwm-ext-large"),
            "cnhuhbert_base_path": os.path.join(TTS_INSTALL, "GPT_SoVITS", "pretrained_models",
                                                "chinese-hubert-base"),
            "device": self.device, "is_half": self.is_half, "version": "v2Pro",
            "t2s_weights_path": os.path.join(TTS_INSTALL, "GPT_weights_v2Pro", "gilberta_cn_jp-e10.ckpt"),
            "vits_weights_path": os.path.join(TTS_INSTALL, "SoVITS_weights_v2Pro", "gilberta_cn_jp_e12_s1200.pth"),
        }}
        if DAILY_CN:
            cfg["custom"].update(DAILY_CN["weights"])
        with open(cfg_path, "w", encoding="utf-8") as f:
            f.write(yaml.dump(cfg, allow_unicode=True))
        log("加载 GPT-SoVITS(洁尔佩塔) 推理管线 ...")
        t = time.time()
        self.tts = TTSClass(TTS_Config(cfg_path))
        log(f"TTS 就绪（{time.time()-t:.1f}s）；情绪参考: "
            f"中文 {len(self.refs['中文'])} 条 / 日语 {len(self.refs['日语'])} 条")

    @staticmethod
    def _normalize_text(t):
        """合成前的文本归一化：
           ① 省略号 -> 逗号（省略号会让模型无限拖音 = 长延音）
           ② 合并重复标点、去开头标点
           ③ 结尾补句末标点（帮模型收尾，减少尾部延音）
        """
        import re as _re
        if not t:
            return t
        t = t.replace('……', '，').replace('...', '，').replace('…', '，')
        t = _re.sub(r'[，,]{2,}', '，', t)
        t = _re.sub(r'([。！？!?])[。！？!?，,]+', r'\1', t)
        # ★ 语气词后面不留停顿："唔，让我想想" -> "唔让我想想"
        #   （GPT-SoVITS 遇到"单音节语气词 + 标点"会把元音拖得很长 = 延音）
        t = _re.sub(r'^([唔嗯诶欸啊哦噢呀哎唉喂][，,、])\s*', r'\1', t)
        t = _re.sub(r'([。！？!?])([唔嗯诶欸啊哦噢呀哎唉喂])[，,、]\s*', r'\1\2', t)
        # 连续语气词只留一个："唔…嗯…那个" -> "唔，那个"
        t = _re.sub(r'([唔嗯诶欸啊哦噢呀哎唉喂])[，,、]([唔嗯诶欸啊哦噢呀哎唉喂])[，,、]', r'\1，', t)
        # ★ 开头语气词直接整段去掉（剩余 >4 字时）："唔，让我想想" -> "让我想想"
        #   这是治"单音节语气词拖长音"最有效的手段
        _m = _re.match(r'^([唔嗯诶欸啊哦噢呀哎唉喂])[，,、]?\s*(.+)$', t)
        if _m and len(_m.group(2)) > 2:
            t = _m.group(2)
        t = t.lstrip('，。！？、；：,.;:').strip()
        # 结尾：先去掉收尾的逗号，再补一个句末标点（避免出现 "，。" 这种组合）
        t = t.rstrip('，,、；;：:')
        if t and t[-1] not in '。！？!?~～':
            t += '。'
        return t

    def synth(self, text, emotion="默认", lang="中文"):
        text = self._normalize_text(text)
        self.load()
        ref_map = self.refs.get(lang) or self.refs["中文"]
        if not ref_map:
            raise ValueError("缺少参考音频，请检查 GILBERTA_VOICE_PROFILE 或 GILBERTA_REFS_ROOT")
        if emotion not in ref_map:
            emotion = "默认" if "默认" in ref_map else next(iter(ref_map))
        ref_wav, prompt_text = ref_map[emotion]
        code = "ja" if lang == "日语" else "zh"
        req = {
            "text": text, "text_lang": code,
            "ref_audio_path": ref_wav, "prompt_text": prompt_text, "prompt_lang": code,
            "top_k": 10, "top_p": 0.9, "temperature": 0.6,
            "text_split_method": "cut0",         # ★ 不再 5 句一切，减少接缝吞词
            "batch_size": 1, "speed_factor": 1.06,   # ★ 略加速：缓解拖音/延音（1.0 -> 1.06）
            "seed": -1,
            "parallel_infer": True,
            "repetition_penalty": 1.08,          # ★ 1.2 -> 1.08 治吞词的关键
            "streaming_mode": False, "sample_steps": 32, "if_sr": True,
        }
        sr, audio = next(self.tts.run(req))
        if DAILY_CN and lang == "中文":
            # Retry a grossly truncated line once, keeping the better take.
            chars = sum("一" <= c <= "鿿" for c in text)
            if chars >= 7 and len(audio) / sr < chars / 8.0:
                backup_wav, backup_text = ref_map.get("默认", (ref_wav, prompt_text))
                retry = dict(req, ref_audio_path=backup_wav, prompt_text=backup_text,
                             seed=2026, speed_factor=1.0, temperature=0.65)
                sr2, second = next(self.tts.run(retry))
                if len(audio)/sr < len(second)/sr2 < chars*.48+1.5:
                    sr, audio = sr2, second
        audio = np.asarray(audio, dtype="float32")
        # GPT-SoVITS 返回的是 int16 量级的浮点数组（峰值上万的量级），必须归一化，
        # 否则下游（口型包络、音量判断）会全部饱和。
        peak = float(np.max(np.abs(audio))) if audio.size else 0.0
        if peak > 2.0:
            audio = audio / 32768.0
        self.n += 1
        if not getattr(self, "save_audio", True):
            return audio, sr, ""
        import soundfile as sf
        dst = os.path.join(self.out_dir, f"tts_{self.n:04d}_{emotion}.wav")
        sf.write(dst, audio, sr)
        return audio, sr, dst


class GsviTTS:
    """通过 GSVI 的 HTTP 接口合成（需要 GSVI 正在运行）。"""

    def __init__(self, api=GSVI_API):
        self.api = api.rstrip("/")
        self.out_dir = os.path.join(DEMO, "out")
        os.makedirs(self.out_dir, exist_ok=True)
        self.n = 0

    def synth(self, text, emotion="默认", lang="中文"):
        is_jp = lang == "日语"
        payload = {
            "version": "v2Pro",
            "model_name": MODEL_JP if is_jp else MODEL_CN,
            "prompt_text_lang": "日语" if is_jp else "中文",
            "emotion": emotion if emotion in EMOTIONS else "默认",
            "text": text, "text_lang": "日语" if is_jp else "中文",
            "top_k": 10, "top_p": 0.9, "temperature": 0.7,
            "repetition_penalty": 1.2, "sample_steps": 32, "if_sr": True,
            "text_split_method": "按标点符号切", "batch_size": 1,
            "media_type": "wav", "parallel_infer": True, "seed": -1,
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(f"{self.api}/infer_single", data=body,
                                     headers={"Content-Type": "application/json; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=300) as r:
            res = json.loads(r.read().decode("utf-8", "replace"))
        url = (res.get("audio_url") or "").replace("0.0.0.0", "127.0.0.1")
        if not url:
            raise RuntimeError(f"TTS 失败: {res}")
        self.n += 1
        dst = os.path.join(self.out_dir, f"tts_{self.n:04d}_{emotion}.wav")
        with urllib.request.urlopen(url, timeout=120) as r, open(dst, "wb") as f:
            f.write(r.read())
        import soundfile as sf
        audio, sr = sf.read(dst, dtype="float32", always_2d=True)
        return audio.mean(axis=1), sr, dst


# ---------------------------------------------------------------- 主程序
class Agent:
    def __init__(self, args):
        self.args = args
        self.sr_in = 16000
        self.state = "idle"          # idle / recording / thinking / speaking
        self.status = "待机"
        self.last_latency = {}
        self.partial = ""
        self.spectrum = 0.0
        self.asr = ASR(args.asr_device)
        self.tts = LocalTTS() if args.tts == "local" else GsviTTS(args.gsvi)
        # 长期记忆：跨会话记住管理员的信息
        try:
            from memory import MemoryStore

            _here = os.path.dirname(os.path.abspath(__file__))
            self.memory = MemoryStore(os.path.join(_here, "memory.json"))
            log(f"长期记忆已加载：{self.memory.stats()}")
        except Exception as e:
            log(f"长期记忆不可用: {type(e).__name__} {e}")
            self.memory = None
        self._conv_buf = []          # 待总结的对话
        self._summarizing = False
        # 系统感知（时间/CPU/内存/电量）
        try:
            from sysmon import SysMonitor
            self.sysmon = SysMonitor()
            log("系统感知已启用（时间 / CPU / 内存 / 电量）")
        except Exception as e:
            log(f"系统感知不可用: {type(e).__name__} {e}")
            self.sysmon = None
        # 音素级口型对齐器（whisper 词级时间戳）；模型缺失时自动退化为音量驱动
        self.aligner = self._make_aligner()
        self.brain = self._make_brain(args)
        try:
            self.brain.memory = self.memory       # 让大脑能召回记忆
        except Exception:
            pass
        self.audio_q = queue.Queue()
        self.playing = False
        self.stop_playback = threading.Event()
        self.mic_level = -120.0
        self._stream = None
        self.use_stream = bool(args.stream) and isinstance(self.brain, OpenAIBrain)
        if self.use_stream:
            log("已启用流式合成（LLM 边生成 → 遇标点立刻合成 → 边合成边播）")

        # 3D 形象窗口（浏览器打开）
        self.viewer = None
        if getattr(args, "avatar", False):
            vrm = args.vrm or DEFAULT_VRM
            if not os.path.exists(vrm):
                log(f"未找到 VRM: {vrm}")
            try:
                self.viewer = ViewerServer(port=args.viewer_port, vrm_path=vrm).start()
                self.viewer.memory = self.memory      # 供网页 /memory 面板查询
                log(f"★ 形象窗口已启动，浏览器打开: http://127.0.0.1:{args.viewer_port}/")
                log(f"  使用模型: {os.path.basename(vrm)}")
            except Exception as e:
                log(f"形象服务启动失败: {type(e).__name__} {e}")

    def _make_aligner(self):
        """音素级口型对齐器：找本地 faster-whisper 模型；找不到就返回 None。"""
        try:
            from viseme import VisemeAligner

            here = os.path.dirname(os.path.abspath(__file__))
            root = TTS_INSTALL

            cand = [
                os.path.join(here, "models", "faster-whisper-base"),
                os.path.join(root, "tools", "asr", "models", "faster-whisper-base"),
                os.path.join(root, "tools", "asr", "models", "faster-whisper-small"),
            ]
            for d in cand:
                if os.path.isdir(d) and os.path.exists(os.path.join(d, "model.bin")):
                    al = VisemeAligner(model_dir=d)
                    log(f"音素级口型：使用 {os.path.basename(d)}")
                    return al
            log("音素级口型：未找到 whisper 模型，回退为音量驱动")
        except Exception as e:
            log(f"音素级口型初始化失败（回退音量驱动）: {type(e).__name__} {e}")
        return None

    def _make_brain(self, args):
        key = args.api_key or os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
        if args.brain == "openai" and key:
            log(f"使用大模型: {args.model} @ {args.base_url}")
            return OpenAIBrain(args.base_url, key, args.model)
        if args.brain == "openai":
            log("未检测到 LLM_API_KEY，回退到模板大脑")
        else:
            log("使用模板大脑（无需 API Key，仅用于验证链路）")
        return TemplateBrain()

    # ---------- 麦克风
    def start_mic(self):
        def cb(indata, frames, t, status):
            mono = indata[:, 0].copy()
            self.mic_level = db(mono)
            if self.state == "recording":
                self.audio_q.put(mono)
            elif self.state == "speaking" and self.mic_level > self.args.barge_db:
                self.stop_playback.set()
        self._stream = sd.InputStream(
            samplerate=self.sr_in, channels=1, dtype="float32",
            blocksize=int(self.sr_in * 0.03),
            device=self.args.input_device, callback=cb)
        self._stream.start()

    def record_utterance(self):
        """等语音开始 → 录到静音结束，返回 16k wav 路径。"""
        self.state = "recording"
        self.status = "聆听中…"
        while not self.audio_q.empty():
            self.audio_q.get()
        # 等第一段人声
        while True:
            if self.mic_level > self.args.vad_db:
                break
            time.sleep(0.02)
        log("检测到人声，开始录音…")
        chunks, silence, voiced = [], 0.0, 0.0
        t0 = time.time()
        while True:
            try:
                c = self.audio_q.get(timeout=0.5)
            except queue.Empty:
                break
            chunks.append(c)
            voiced = time.time() - t0
            if self.mic_level < self.args.vad_db:
                silence += len(c) / self.sr_in
            else:
                silence = 0.0
            if silence > self.args.silence or voiced > self.args.max_sec:
                break
        audio = np.concatenate(chunks) if chunks else np.zeros(1, dtype="float32")
        path = os.path.join(tempfile.gettempdir(), f"gilberta_in_{int(time.time()*1000)}.wav")
        write_wav(path, audio, self.sr_in)
        return path, len(audio) / self.sr_in

    # ---------- 播放（可被打断）
    def play(self, audio, sr):
        self.state = "speaking"
        self.status = "说话中…"
        self.stop_playback.clear()
        block = int(sr * 0.03)
        with sd.OutputStream(samplerate=sr, channels=1, dtype="float32",
                             blocksize=block, device=self.args.output_device) as out:
            for i in range(0, len(audio), block):
                if self.stop_playback.is_set():
                    log("⛔ 被打断")
                    break
                seg = audio[i:i + block]
                self.spectrum = float(np.abs(seg).max())
                if self.viewer:
                    self.viewer.set_level(self.spectrum)
                out.write(seg)
        self.spectrum = 0.0

    # ---------- 一轮对话
    def turn(self, text=None, wav_path=None):
        lat = {}
        t0 = time.time()
        if wav_path:
            t = time.time()
            text, lang_code = self.asr.transcribe(wav_path)
            lat["ASR"] = time.time() - t
            if not text:
                log("没听清，跳过")
                return None
            log(f"你说：{text}")
            if self.viewer:
                self.viewer.set_user(text)
        else:
            lang_code = ""
        lang = self.args.lang
        if lang == "auto":
            lang = "日语" if lang_code == "ja" else ("中文" if lang_code in ("zh", "yue") else self.args.lang_default)
        if not text:
            return None

        t = time.time()
        if self.use_stream:
            return self.turn_stream(text, lang, lat, t0)

        say, emotion = self.brain.reply(text, lang)
        lat["大脑"] = time.time() - t
        log(f"洁尔佩塔（{emotion}）：{say}")

        t = time.time()
        audio, sr, path = self.tts.synth(say, emotion, lang)
        lat["TTS"] = time.time() - t
        lat["总延迟"] = time.time() - t0
        lat["音频时长"] = len(audio) / sr
        self.last_latency = lat
        self.remember_turn(text, say)              # 长期记忆：积累本轮
        log(f"    延迟: ASR {lat.get('ASR', 0):.2f}s | 大脑 {lat.get('大脑', 0):.2f}s | "
            f"TTS {lat.get('TTS', 0):.2f}s | 合计 {lat.get('总延迟', 0):.2f}s | "
            f"语音 {lat.get('音频时长', 0):.2f}s")
        if self.viewer:
            self.viewer.say(say, emotion, lat.get('总延迟'))
        if self.args.save_only:
            log(f"    已保存: {path}")
            return path
        self.play(audio, sr)
        self.state = "idle"
        self.status = "待机"
        return path

    def _on_clause_playing(self, text, emotion):
        """某个片段真正开始播放时才更新字幕（否则字幕会跑到语音前面）。"""
        if self.viewer:
            self.viewer.say(text, emotion)

    # ---------- 长期记忆 ----------
    def remember_turn(self, user_text, reply_text):
        """把这一轮对话放进缓冲；积累到一定量就在后台抽取长期记忆。"""
        if self.memory is None:
            return
        self._conv_buf.append(f"管理员：{user_text}\n洁尔佩塔：{reply_text}")
        if len(self._conv_buf) >= 4 and not self._summarizing:
            self._summarizing = True
            buf = self._conv_buf[:]
            self._conv_buf = []

            def _work():
                try:
                    from memory import summarize
                    items = summarize("\n".join(buf), self.brain.json_call)
                    added = 0
                    for t, kind in items:
                        if self.memory.add(t, kind):
                            added += 1
                    if items:
                        log(f"记忆整理：抽取 {len(items)} 条，新增 {added} 条（共 {self.memory.stats()['facts']}）")
                        for t, k in items:
                            log(f"    + [{k}] {t}")
                except Exception as e:
                    log(f"记忆整理失败: {type(e).__name__} {e}")
                finally:
                    self._summarizing = False

            threading.Thread(target=_work, daemon=True).start()

    def flush_memory(self):
        """退出/收尾：把剩余对话也总结掉。"""
        if self.memory is None or not self._conv_buf:
            return
        try:
            from memory import summarize
            items = summarize("\n".join(self._conv_buf), self.brain.json_call)
            for t, kind in items:
                self.memory.add(t, kind)
            if items:
                log(f"退出前记忆整理：新增 {len(items)} 条")
            self._conv_buf = []
        except Exception:
            pass

    def turn_stream(self, text, lang, lat, t0):
        """流式一轮：LLM 边生成 → 遇标点立刻合成 → 边合成边播。

        关键指标是 first_audio（从用户说完到听见第一声）。
        """
        def _on_level(v, viseme=None):
            self.spectrum = v
            if self.viewer:
                self.viewer.set_level(v)
                self.viewer.set_viseme(viseme or "")

        speaker = StreamingSpeaker(self.tts, lang, self.args.output_device,
                                   on_level=_on_level, aligner=self.aligner,
                                   on_clause=self._on_clause_playing)
        if self.viewer:
            self.viewer.set_phase("thinking")   # 让网页切到"思考"姿势
        self.state = "speaking"
        self.status = "说话中…"
        first_clause_at = None
        n_clause = 0
        pieces = []
        done = threading.Event()

        def _watch_barge():
            """播放期间监听打断：一旦用户插嘴，立刻掐掉说话与后续合成。"""
            while not done.is_set():
                if self.stop_playback.is_set():
                    speaker.stop()
                    return
                time.sleep(0.05)

        threading.Thread(target=_watch_barge, daemon=True).start()
        try:
            for emotion, clause in self.brain.reply_stream(text, lang):
                if first_clause_at is None:
                    first_clause_at = time.time() - t0
                n_clause += 1
                pieces.append(f"[{emotion}]{clause}")
                log(f"  片段{n_clause}（{emotion}）: {clause}")
                speaker.say(clause, emotion)
                if self.stop_playback.is_set():      # 被打断就停止后续生成
                    break
        except Exception as e:
            log(f"流式生成出错: {type(e).__name__} {e}")
        speaker.close()
        speaker.join()
        done.set()

        lat["首句可用"] = first_clause_at or 0.0
        lat["首声延迟"] = speaker.first_audio_at or 0.0
        lat["片段数"] = n_clause
        lat["总延迟"] = time.time() - t0
        lat["语音"] = " ".join(pieces)
        self.last_latency = lat
        log(f"洁尔佩塔：{lat['语音']}")
        self.remember_turn(text, lat["语音"])      # 长期记忆：积累本轮
        log(f"    延迟: ASR {lat.get('ASR', 0):.2f}s | 首句可用 {lat['首句可用']:.2f}s | "
            f"★首声 {lat['首声延迟']:.2f}s | 说完共 {lat['总延迟']:.2f}s | {n_clause} 段")
        if self.viewer:
            self.viewer.idle(lat.get('首声延迟'))
        self.stop_playback.clear()
        self.state = "idle"
        self.status = "待机"
        return None

    def _touch_worker(self):
        """独立的触摸监听线程：一戳/一摸立刻反应，不等主循环空下来。"""
        log("【互动】触摸监听线程已启动")
        while True:
            try:
                part = self.viewer.take_touch(timeout=0.25)
            except Exception:
                time.sleep(0.1)
                continue
            if not part:
                continue
            try:
                self._last_active = time.time()
                self.react_touch(part)
            except Exception as e:
                log(f"【互动】反应失败: {type(e).__name__} {e}")

    def serve_loop(self):
        """纯文本测试模式：不开麦克风，等网页输入框发来的文字。"""
        if not self.viewer:
            log("serve 模式需要形象窗口（--avatar）")
            return
        if not self.args.no_warmup:
            self.warmup()
        log("=" * 52)
        log("  文本测试模式已就绪")
        log(f"  在浏览器 http://127.0.0.1:{self.args.viewer_port}/ 的输入框打字")
        log("  回车发送 → 它用洁尔佩塔的声音回答，网页里嘴会动")
        log("=" * 52)
        threading.Thread(target=self._touch_worker, daemon=True).start()
        while True:
            text = self.viewer.take_text(timeout=0.5)
            if not text:
                self._maybe_proactive()
                continue
            self._last_active = time.time()
            log(f"【文本输入】{text}")
            try:
                self.turn(text=text)
            except Exception as e:
                log(f"处理失败: {type(e).__name__} {e}")
                self.state = "idle"
                self.status = "待机"
                if self.viewer:
                    self.viewer.idle()

    def _maybe_proactive(self):
        """安静久了主动说一句（仅 --proactive 开启时；有冷却）。"""
        if not getattr(self.args, "proactive", False) or self.sysmon is None:
            return
        now = time.time()
        if now - getattr(self, "_last_active", now) < 300:
            return
        if now - getattr(self, "_last_proactive", 0) < 1200:
            return
        hint = self.sysmon.hint()
        if not hint:
            return
        self._last_proactive = now
        self._last_active = now
        log(f"【主动关心】{hint}")
        try:
            self.turn(text=f"（{hint}，你想主动关心一下管理员）")
        except Exception as e:
            log(f"主动发言失败: {type(e).__name__} {e}")

    # ---------- 触摸互动 ----------
    TOUCH_TEXT = {
        "head": "（管理员伸手轻轻摸了摸你的头，慢慢揉了两下，手心暖暖的）",
        "body": "（管理员用手指戳了戳你的肩膀，戳了一下）",
        "hair": "（管理员轻轻碰了碰你的双马尾）",
        "tail": "（管理员不小心碰到了你大衣摆上像尾巴的那一块）",
    }

    def react_touch(self, part):
        """被摸/被戳时的即时反应：先切表情，再让 LLM 说一句符合人设的话。

        节流（避免连点导致"说个不停"）：
          1) 正在说话时忽略（不插话、不排队）
          2) 两次互动至少间隔 5 秒（连点/连摸只算一次）
        """
        part = part if part in self.TOUCH_TEXT else "body"
        now = time.time()
        if now - getattr(self, "_last_touch", 0) < 5.0:
            log(f"【互动】{part}（太频繁，忽略）")
            return
        if self.state == "speaking" or self.stop_playback.is_set():
            log(f"【互动】{part}（正在说话，忽略）")
            return
        self._last_touch = now
        log(f"【互动】{part}")
        if self.viewer:
            self.viewer.play_emote("shy" if part == "head" else "surprise")
        line = self.TOUCH_TEXT[part] + " 只用一句话回应（20 字以内），不要多段。"
        try:
            self.turn(text=line)
        except Exception as e:
            log(f"互动回应失败: {type(e).__name__} {e}")
            self.state = "idle"
            if self.viewer:
                self.viewer.idle()

    def warmup(self):
        """首次合成要初始化 CUDA 算子/SV模型，约 10 秒；提前预热，之后每轮约 1 秒。"""
        log("预热模型（首次较慢，之后每轮约 1 秒）…")
        t = time.time()
        wlang = self.args.lang if self.args.lang in ("中文", "日语") else self.args.lang_default
        try:
            self.asr.load()
            self.tts.synth("准备好啦", "默认", wlang)
        except Exception as e:
            log(f"预热失败（不影响使用）: {type(e).__name__} {e}")
        log(f"预热完成（{time.time()-t:.1f}s）")

    def loop(self):
        self.start_mic()
        if not self.args.no_warmup:
            self.warmup()
        log("开始对话（对着麦克风说话即可；它会等你说完再答，说话时插嘴可打断）")
        while True:
            try:
                wav, dur = self.record_utterance()
                if dur < 0.25:
                    self.state = "idle"
                    continue
                self.state = "thinking"
                self.status = "思考中…"
                self.turn(wav_path=wav)
            except KeyboardInterrupt:
                break
            except Exception as e:
                log(f"出错: {type(e).__name__} {e}")
                self.state = "idle"
                time.sleep(0.5)


# ---------------------------------------------------------------- GUI
def run_gui(agent, args):
    import tkinter as tk
    from PIL import Image, ImageTk

    root = tk.Tk()
    root.title("洁尔佩塔 · 语音 demo")
    root.configure(bg="#101014")
    root.geometry("420x640")

    img = None
    if os.path.exists(PORTRAIT):
        base = Image.open(PORTRAIT).convert("RGBA")
        base.thumbnail((380, 520))
        img = base

    canvas = tk.Canvas(root, width=420, height=520, bg="#101014", highlightthickness=0)
    canvas.pack()
    tkimg = None
    if img is not None:
        tkimg = ImageTk.PhotoImage(img)
        canvas.create_image(210, 260, image=tkimg)

    status = tk.Label(root, text="待机", fg="#9be7ff", bg="#101014",
                      font=("Microsoft YaHei", 12))
    status.pack(pady=4)
    info = tk.Label(root, text="", fg="#8892a6", bg="#101014",
                    font=("Consolas", 9), justify="left")
    info.pack()

    def tick():
        # 说话时画出"口型"能量条 + 轻微浮动
        canvas.delete("mouth")
        if agent.spectrum > 0.01:
            h = int(min(agent.spectrum, 1.0) * 26)
            canvas.create_rectangle(170, 470, 250, 470 + h, fill="#ffcc66", outline="", tags="mouth")
        status.config(text=agent.status)
        if agent.last_latency:
            l = agent.last_latency
            info.config(text=(f"ASR {l.get('ASR',0):.2f}s | 大脑 {l.get('大脑',0):.2f}s | "
                              f"TTS {l.get('TTS',0):.2f}s\n总 {l.get('总延迟',0):.2f}s | "
                              f"音频 {l.get('音频时长',0):.2f}s"))
        root.after(60, tick)

    threading.Thread(target=agent.loop, daemon=True).start()
    tick()
    root.mainloop()


# ---------------------------------------------------------------- 入口
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--proactive", action="store_true", help="安静时主动关心管理员（深夜/低电量）")
    ap.add_argument("--mode", choices=["mic", "text", "file", "serve"], default="mic",
                    help="serve=纯文本测试模式（网页输入框打字）")
    ap.add_argument("--text", help="text 模式要合成的话")
    ap.add_argument("--file", help="file 模式：把某个 wav 当麦克风输入")
    ap.add_argument("--lang", default="auto", choices=["auto", "中文", "日语"],
                    help="auto=跟随你说话的语言")
    ap.add_argument("--lang-default", default="中文")
    ap.add_argument("--brain", default="template", choices=["template", "openai"])
    ap.add_argument("--base-url", default="https://api.deepseek.com/v1")
    ap.add_argument("--api-key", default="")
    ap.add_argument("--model", default="deepseek-chat")
    ap.add_argument("--gsvi", default=GSVI_API)
    ap.add_argument("--tts", default="local", choices=["local", "gsvi"],
                    help="local=进程内直接合成(推荐,不依赖服务)；gsvi=走 GSVI 的 HTTP 接口")
    ap.add_argument("--input-device", type=int, default=None)
    ap.add_argument("--output-device", type=int, default=None)
    ap.add_argument("--vad-db", type=float, default=-38.0)
    ap.add_argument("--barge-db", type=float, default=-32.0)
    ap.add_argument("--silence", type=float, default=0.7)
    ap.add_argument("--max-sec", type=float, default=15.0)
    ap.add_argument("--save-only", action="store_true", help="不播放，只保存音频")
    ap.add_argument("--no-gui", action="store_true")
    ap.add_argument("--asr-device", default="cuda:0")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--gui-smoke", action="store_true")
    ap.add_argument("--no-warmup", action="store_true")
    ap.add_argument("--avatar", dest="avatar", action="store_true", default=True,
                    help="启动 3D 形象窗口（浏览器打开）")
    ap.add_argument("--no-avatar", dest="avatar", action="store_false")
    ap.add_argument("--viewer-port", type=int, default=8770)
    ap.add_argument("--vrm", default="", help="VRM 模型路径")
    ap.add_argument("--bench", action="store_true")
    ap.add_argument("--no-stream", dest="stream", action="store_false", default=True,
                    help="关闭流式合成（默认开启）")
    ap.add_argument("--emotion-showcase", action="store_true",
                    help="把同一句话用 8 种情绪各合成一遍，方便试听对比")
    ap.add_argument("--showcase-lang", default="both", choices=["both", "中文", "日语"])
    args = ap.parse_args()

    agent = Agent(args)

    if args.gui_smoke:
        class Smoke:
            state, status = "idle", "GUI 自检中"
            last_latency = {"ASR": 0.06, "大脑": 0.00, "TTS": 0.97, "总延迟": 1.03, "音频时长": 2.4}
            spectrum = 0.6
        import tkinter as tk
        from PIL import Image, ImageTk

        root = tk.Tk()
        root.title("洁尔佩塔 · GUI 自检")
        root.geometry("420x640")
        root.configure(bg="#101014")
        canvas = tk.Canvas(root, width=420, height=520, bg="#101014", highlightthickness=0)
        canvas.pack()
        if os.path.exists(PORTRAIT):
            im = Image.open(PORTRAIT).convert("RGBA")
            im.thumbnail((380, 520))
            tkimg = ImageTk.PhotoImage(im)
            canvas.create_image(210, 260, image=tkimg)
            log(f"立绘加载成功: {im.size}")
        else:
            log("未找到立绘")
        tk.Label(root, text="待机", fg="#9be7ff", bg="#101014").pack()
        root.after(4000, root.destroy)
        root.mainloop()
        log("GUI 自检通过")
        return

    if args.bench:
        args.save_only = True
        agent.warmup()
        log("=== 连续对话延迟测试（单进程，等价于实际使用）===")
        for t in ["管理员，今天的信都送到了吗？", "我刚才看到一颗特别亮的星星",
                  "那我们一起飞一圈吧，抓紧我的手！"]:
            log(f"--- 用户: {t} ---")
            agent.turn(text=t)
        wav = os.path.join(WS, "gsv-gilberta", "cn", "gilberta", "cn_0001.wav")
        if os.path.exists(wav):
            log("--- 用户（语音输入）: cn_0001.wav ---")
            agent.turn(wav_path=wav)
        log("完成")
        return

    if args.emotion_showcase:
        args.save_only = True
        text = {"中文": "管理员，今天的风，很适合飞行呢。",
                "日语": "管理者さん、今日の風は、飛ぶのにぴったりですね。"}
        for lang in (["中文", "日语"] if args.showcase_lang == "both" else [args.showcase_lang]):
            for emo in EMOTIONS:
                try:
                    t = time.time()
                    audio, sr, path = agent.tts.synth(text[lang], emo, lang)
                    log(f"  {lang} 【{emo}】 {len(audio)/sr:.2f}s  "
                        f"耗时 {time.time()-t:.2f}s  -> {os.path.basename(path)}")
                except Exception as e:
                    log(f"  {lang} 【{emo}】失败: {type(e).__name__} {e}")
        log("情绪展示生成完毕")
        return

    if args.self_test:
        log("=== 自检：素材 → ASR → 大脑 → TTS ===")
        samples = [
            (os.path.join(WS, "gsv-gilberta", "cn", "gilberta", "cn_0002.wav")),
            (os.path.join(WS, "gsv-gilberta", "jp", "gilberta", "jp_0001.wav")),
            (os.path.join(WS, "gsv-gilberta", "cn", "gilberta", "cn_0001.wav")),
        ]
        args.save_only = True
        for wav in samples:
            if not os.path.exists(wav):
                log(f"跳过（缺文件）{wav}")
                continue
            log(f"--- 输入: {os.path.basename(wav)} ---")
            p = agent.turn(wav_path=wav)
            if p:
                lat = agent.last_latency
                log(f"    输出: {os.path.basename(p)}")
                log(f"    延迟: ASR {lat.get('ASR',0):.2f}s | 大脑 {lat.get('大脑',0):.2f}s | "
                    f"TTS {lat.get('TTS',0):.2f}s | 合计 {lat.get('总延迟',0):.2f}s")
        log("自检结束")
        return

    if args.mode == "serve":
        agent.serve_loop()
        return

    if args.mode == "text":
        args.save_only = args.save_only or False
        agent.turn(text=args.text or "管理员，今天也一起加油吧")
        return

    if args.mode == "file":
        agent.turn(wav_path=args.file)
        return

    if args.no_gui:
        agent.loop()
    else:
        run_gui(agent, args)


if __name__ == "__main__":
    main()
