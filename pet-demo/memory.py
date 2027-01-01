"""长期记忆：把对话里值得记住的事持久化，并在后续对话里自动召回。

存储结构（memory.json）：
{
  "facts":    [{"text": "...", "kind": "preference|event|promise|info", "ts": 1700000000, "hits": 0}],
  "profile":  {"称呼": "...", "偏好": ["..."]},
  "sessions": [{"ts": ..., "turns": 12, "summary": "..."}]
}

召回打分 = 字符二元组重合度 × 2 + 时间衰减 + 类型权重
（中文没有分词依赖，二元组足够稳）
"""
import json
import os
import re
import threading
import time

MAX_FACTS = 400
DECAY_DAYS = 45.0
KIND_WEIGHT = {"promise": 1.35, "preference": 1.25, "event": 1.0, "info": 0.9}


def _clean(s):
    return re.sub(r"[^\w\u4e00-\u9fff]", "", s or "")


def _bigrams(s):
    s = _clean(s)
    if len(s) < 2:
        return {s} if s else set()
    return {s[i:i + 2] for i in range(len(s) - 1)}


class MemoryStore:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.facts = []
        self.profile = {}
        self.sessions = []
        self.load()

    # ---------- 持久化 ----------
    def load(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            self.facts = d.get("facts", []) or []
            self.profile = d.get("profile", {}) or {}
            self.sessions = d.get("sessions", []) or []
        except Exception as e:
            print(f"[memory] 读取失败（忽略）: {type(e).__name__} {e}", flush=True)

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"facts": self.facts[-MAX_FACTS:], "profile": self.profile,
                           "sessions": self.sessions[-40:]}, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except Exception as e:
            print(f"[memory] 保存失败: {type(e).__name__} {e}", flush=True)

    # ---------- 写入 ----------
    def add(self, text, kind="info", ts=None):
        text = (text or "").strip()
        if len(text) < 2:
            return False
        key = _clean(text)
        nb = _bigrams(text)
        with self.lock:
            for f in self.facts:
                k2 = _clean(f.get("text", ""))
                # 1) 完全包含  2) 二元组相似度 > 0.62（近似重复，如"最喜欢喝手冲咖啡"/"平时喜欢喝手冲咖啡"）
                dup = k2 == key or (len(key) > 4 and (key in k2 or k2 in key))
                if not dup and nb:
                    fb = _bigrams(f.get("text", ""))
                    if fb:
                        sim = len(nb & fb) / min(len(nb), len(fb))
                        dup = sim > 0.62
                if dup:
                    f["ts"] = max(f.get("ts", 0), ts or time.time())
                    f["hits"] = f.get("hits", 0) + 1
                    # 保留更完整的表述
                    if len(text) > len(f.get("text", "")):
                        f["text"] = text
                        f["kind"] = kind
                    return False
            self.facts.append({"text": text, "kind": kind,
                               "ts": ts or time.time(), "hits": 0})
            if len(self.facts) > MAX_FACTS:
                self.facts = self.facts[-MAX_FACTS:]
        self.save()
        return True

    def add_profile(self, key, value):
        with self.lock:
            self.profile[key] = value
        self.save()

    def add_session(self, turns, summary):
        with self.lock:
            self.sessions.append({"ts": time.time(), "turns": turns, "summary": summary})
        self.save()

    # ---------- 召回 ----------
    def recall(self, query, k=6):
        now = time.time()
        scored = []
        for f in self.facts:
            text = f.get("text", "")
            qb, fb = _bigrams(query), _bigrams(text)
            qc, fc = set(_clean(query)), set(_clean(text))
            bi = (len(qb & fb) / len(qb)) if (qb and fb) else 0.0
            ci = (len(qc & fc) / len(qc)) if (qc and fc) else 0.0
            overlap = max(bi, ci * 0.7)      # 单字查询（如"猫"）也能命中
            age_days = (now - f.get("ts", now)) / 86400.0
            rec = 1.0 / (1.0 + age_days / DECAY_DAYS)
            w = KIND_WEIGHT.get(f.get("kind", "info"), 1.0)
            score = overlap * 2.2 + rec * 0.45 + (w - 1.0) * 0.3 + min(f.get("hits", 0), 5) * 0.05
            scored.append((score, overlap, f))
        scored.sort(key=lambda t: -t[0])
        # 有相关性的优先；不足 k 条再用"最近记住的"补齐
        out = [f for s, ov, f in scored if ov > 0.05][:k]
        if len(out) < k:
            for _s, _ov, f in sorted(scored, key=lambda t: -t[2].get("ts", 0)):
                if f not in out:
                    out.append(f)
                if len(out) >= k:
                    break
        return out[:k]

    def build_block(self, query, k=6):
        """生成注入到系统提示里的记忆块。"""
        parts = []
        if self.profile:
            kv = "；".join(f"{k}：{v}" for k, v in list(self.profile.items())[:8])
            parts.append("【已知的管理员信息】" + kv)
        mems = self.recall(query, k)
        if mems:
            lines = []
            for f in mems:
                days = (time.time() - f.get("ts", time.time())) / 86400.0
                when = "今天" if days < 1 else (f"{int(days)} 天前" if days < 30 else "更早")
                lines.append(f"- ({when}) {f['text']}")
            parts.append("【你记得的事】\n" + "\n".join(lines))
        if not parts:
            return ""
        return "\n\n" + "\n".join(parts) + "\n（自然地运用这些记忆，不要生硬罗列，也不要说「我查到了记录」）"

    # ---------- 统计 ----------
    def stats(self):
        return {"facts": len(self.facts), "sessions": len(self.sessions),
                "profile_keys": len(self.profile)}


SUMMARY_PROMPT = """阅读下面这段对话，提取**值得长期记住**的信息。

要求：
1. 只提取关于「管理员」的偏好/习惯/身份/重要事件，或洁尔佩塔做出的承诺。
2. 每条一句话，具体、可复用（例如"管理员喜欢在深夜工作"而不是"聊了工作"）。
3. 没有值得记的就输出 []。
4. 严格输出 JSON 数组，不要任何多余文字：
[{"text": "…", "kind": "preference|event|promise|info"}]

对话：
%s
"""


def summarize(conversation_text, llm_json):
    """用 LLM 抽取记忆条目。llm_json(messages) -> dict/list"""
    msgs = [{"role": "user", "content": SUMMARY_PROMPT % conversation_text}]
    try:
        out = llm_json(msgs)
    except Exception as e:
        print(f"[memory] 总结失败: {type(e).__name__} {e}", flush=True)
        return []
    if isinstance(out, str):
        try:
            s = out[out.find("["): out.rfind("]") + 1]
            out = json.loads(s)
        except Exception:
            return []
    if not isinstance(out, list):
        return []
    res = []
    for it in out:
        if isinstance(it, dict) and it.get("text"):
            res.append((str(it["text"])[:120], str(it.get("kind", "info"))))
    return res
