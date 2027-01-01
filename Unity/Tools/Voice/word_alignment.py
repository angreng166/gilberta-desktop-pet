"""Local FA-ZH. No network access or changes to the playback buffer."""
import queue, threading, re, time, math
from pathlib import Path
import numpy as np

folder=Path(__file__).resolve().parent/"local"/"fa-zh"
ready=threading.Event()
requests=queue.Queue(maxsize=1)
started=False

def _worker(warm=None):
    try:
        import torch
        from scipy.signal import resample_poly
        from funasr import AutoModel
        model=AutoModel(model=str(folder), disable_update=True, device="cpu",
                        ncpu=2, disable_pbar=True, disable_log=True)
    except Exception as exc:
        print("FA-ZH unavailable", type(exc).__name__,str(exc)[:160],flush=True)
        return
    # Prime lazy kernels on real, already synthesized audio, off the caller.
    if warm is not None and not ready.is_set():
        try:
            audio,sr=warm
            g=math.gcd(sr,16000)
            pcm=resample_poly(np.asarray(audio,dtype='float32').reshape(-1),16000//g,sr//g)
            with torch.inference_mode():
                model.generate(input=(pcm,'准备好啦'),data_type=('sound','text'),disable_pbar=True)
        except Exception:pass
    ready.set()
    while True:
        audio,rate,chars,deadline,out=requests.get()
        if time.monotonic()>deadline: continue
        result=None
        try:
            g=math.gcd(rate,16000)
            pcm=resample_poly(audio,16000//g,rate//g) if rate!=16000 else audio.copy()
            with torch.inference_mode():
                entry=model.generate(input=(pcm,chars),data_type=("sound","text"),disable_pbar=True)[0]
            marks=np.asarray(entry["timestamp"],dtype=np.float64)
            if (marks.shape==(len(chars),2) and np.isfinite(marks).all() and
                np.all(np.diff(marks[:,0])>=25) and np.all(marks[:,1]>marks[:,0]) and
                marks[0,0]>=0 and marks[-1,1]<=len(audio)*1000/rate+220):
                result=marks
        except Exception as exc:
            print("FA-ZH fallback",type(exc).__name__,flush=True)
        out.put_nowait(result)

def start(warm=None):
    global started
    if not started and (folder/"model.pt").is_file() and not (folder/"disabled").exists():
        started=True
        threading.Thread(target=_worker,args=(warm,),daemon=True,name="FA-ZH cpu").start()

def align(audio, rate, text, budget=.24):
    chars=re.sub(r"[^\w]|_","",text or "")
    if (budget<=0 or not ready.is_set() or not re.fullmatch(r"[一-鿿]{3,72}",chars)
            or len(audio)>rate*16): return None
    out=queue.Queue(maxsize=1)
    try:
        requests.put_nowait((audio,rate,chars,time.monotonic()+budget,out))
        return out.get(timeout=budget)
    except (queue.Empty,queue.Full):
        return None

class MandarinTimeline:
    """Called by StreamingSpeaker on its synthesis thread, never the device thread."""
    def align(self, audio, sr, text, lang):
        if lang!="中文": return None
        data=np.ascontiguousarray(audio,dtype="float32").reshape(-1)
        # This is a deadline on the synthesis worker, not a sleep.
        # Long sentences regularly need >430 ms of CPU alignment. Return
        # immediately on success and keep the fallback bounded if overloaded.
        seconds=len(data)/float(sr)
        budget=min(.77,.24+.048*max(0,seconds-1.4))
        if seconds>=6.5 and len(text)>=32:
            budget=min(.82,budget+.075)
        result=align(data,int(sr),text,budget=budget)
        return {"character_times":result} if result is not None else None
