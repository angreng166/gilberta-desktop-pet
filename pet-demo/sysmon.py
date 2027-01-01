"""系统感知：把时间/CPU/内存/电量整理成一句自然语言，供洁尔佩塔自然引用。

采样在后台线程做（psutil 的首次 cpu_percent 需要间隔），context() 直接返回缓存。
"""
import threading
import time


def _period(h):
    if h < 5:
        return "凌晨"
    if h < 9:
        return "清早"
    if h < 12:
        return "上午"
    if h < 14:
        return "中午"
    if h < 18:
        return "下午"
    if h < 23:
        return "晚上"
    return "深夜"


class SysMonitor:
    def __init__(self, interval=20.0):
        self.interval = interval
        self.lock = threading.Lock()
        self.cpu = None
        self.mem = None
        self.batt = None
        self.boot_hours = None
        self.ok = False
        self._stop = False
        self._t = threading.Thread(target=self._loop, daemon=True)
        self._t.start()

    def _loop(self):
        try:
            import psutil
        except Exception:
            return
        try:
            psutil.cpu_percent(interval=None)      # 首次调用用于建立基线
            while not self._stop:
                cpu = psutil.cpu_percent(interval=None)
                vm = psutil.virtual_memory()
                try:
                    b = psutil.sensors_battery()
                except Exception:
                    b = None
                with self.lock:
                    self.cpu = cpu
                    self.mem = vm.percent
                    self.batt = (round(b.percent), bool(b.power_plugged)) if b else None
                    self.boot_hours = (time.time() - psutil.boot_time()) / 3600.0
                    self.ok = True
                time.sleep(self.interval)
        except Exception:
            return

    def context(self):
        """返回注入提示的简短环境描述；不可用时返回空字符串。"""
        lt = time.localtime()
        parts = [f"现在是 {_period(lt.tm_hour)}{lt.tm_hour}点{lt.tm_min:02d}分"]
        with self.lock:
            if self.ok:
                if self.cpu is not None:
                    lvl = "几乎空闲" if self.cpu < 15 else ("有点忙" if self.cpu < 55 else "很吃紧")
                    parts.append(f"电脑 CPU {self.cpu:.0f}%（{lvl}）")
                if self.mem is not None:
                    parts.append(f"内存 {self.mem:.0f}%")
                if self.batt is not None:
                    pct, plug = self.batt
                    parts.append(f"电量 {pct}%" + ("（充电中）" if plug else "（用电池）"))
            if self.boot_hours is not None and self.boot_hours > 8:
                parts.append(f"这台电脑已经开了 {self.boot_hours:.0f} 小时")
        return "；".join(parts)

    def snapshot(self):
        lt = time.localtime()
        with self.lock:
            return {"time": time.strftime("%H:%M", lt), "period": _period(lt.tm_hour),
                    "cpu": self.cpu, "mem": self.mem, "batt": self.batt,
                    "boot_hours": self.boot_hours, "ok": self.ok}

    def hint(self):
        """给主动性发言用的一句提醒（不需要就不返回）。"""
        with self.lock:
            if self.batt is not None:
                pct, plug = self.batt
                if not plug and pct <= 20:
                    return f"管理员的笔记本电量只剩 {pct}% 了"
            h = time.localtime().tm_hour
            if h >= 1 and h < 5:
                return "现在是凌晨，管理员还没睡"
        return ""
