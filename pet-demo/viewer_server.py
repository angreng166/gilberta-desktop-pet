"""Unity in-memory event bridge. No standalone web listener."""
import os, threading, queue, time
HERE = os.path.dirname(os.path.abspath(__file__))

class SharedState:
    def __init__(self):
        self.lock = threading.Lock()
        self.level = 0.0          # 当前播放电平 0~1（驱动口型）
        self.emotion = "默认"
        self.say = ""
        self.user = ""
        self.speaking = False
        self.latency = 0.0
        self.phase = "idle"
        self.viseme = ""          # 当前元音（音素级口型）
        self.emote = ""           # 服务端要求播放的小动作
        self.emote_seq = 0

    def snapshot(self):
        with self.lock:
            return {"level": round(self.level, 3), "emotion": self.emotion,
                    "say": self.say, "user": self.user,
                    "speaking": self.speaking, "latency": round(self.latency, 2),
                    "phase": self.phase, "viseme": self.viseme,
                    "emote": self.emote, "emote_seq": self.emote_seq}


class ViewerServer:
    def __init__(self, port=8770, vrm_path=None, glb_path=None, html_dir=None):
        self.port = port
        self.vrm_path = vrm_path
        self.glb_path = glb_path or os.path.join(HERE, "models", "gilberta.glb")
        self.html_dir = html_dir or os.path.join(HERE, "pet_viewer")
        self.state = SharedState()
        self.text_in = queue.Queue()      # 网页输入框发来的文字
        self.touch_in = queue.Queue()     # 网页点击/触摸事件（head / body）
        self.memory = None                # 由 agent 注入，供 /memory 查询
        self.httpd = None
        self.thread = None

    # ---------- 文本输入（网页 -> agent）
    def take_text(self, timeout=0.5):
        try:
            return self.text_in.get(timeout=timeout)
        except queue.Empty:
            return None

    def take_touch(self, timeout=0.2):
        try:
            return self.touch_in.get(timeout=timeout)
        except queue.Empty:
            return None

    # ---------- agent 侧接口
    def set_level(self, v):
        with self.state.lock:
            self.state.level = max(0.0, min(1.0, float(v)))
            self.state.speaking = self.state.level > 0.02

    def say(self, text, emotion="默认", latency=None):
        with self.state.lock:
            self.state.say = text or ""
            self.state.emotion = emotion or "默认"
            self.state.speaking = True
            self.state.phase = "speaking"
            if latency is not None:
                self.state.latency = latency

    def play_emote(self, name):
        with self.state.lock:
            self.state.emote = name or ""
            self.state.emote_seq += 1

    def set_viseme(self, v):
        with self.state.lock:
            self.state.viseme = v or ""

    def set_phase(self, p):
        with self.state.lock:
            self.state.phase = p

    def set_user(self, text):
        with self.state.lock:
            self.state.user = text or ""

    def idle(self, latency=None):
        with self.state.lock:
            self.state.level = 0.0
            self.state.speaking = False
            self.state.phase = "idle"
            if latency is not None:
                self.state.latency = latency


    def start(self):
        return self

    def stop(self):
        pass
