"""Switch one local llama-server at a time. No model files or DLL paths from HTTP."""
import json, os, tempfile, subprocess, sys, time, threading
from pathlib import Path

ROOT=Path(__file__).resolve().parent/'local'
CONFIG=ROOT/'brain.json'
NAMES={k:f'Qwen3.5-{k}-Q4_K_M.gguf' for k in ('4B','9B')}

def read_config():
    try:
        cfg=json.loads(CONFIG.read_text('utf-8-sig'))
        return cfg if isinstance(cfg,dict) else {}
    except (OSError,ValueError):return {}

def resolve(cfg,label):
    if label not in NAMES:raise ValueError('unknown profile')
    default={'model':NAMES[label],'runtime':'runtime/llama-server.exe','context':4096,'threads':6,'gpu_layers':0}
    profiles=cfg.get('profiles')
    profile=profiles.get(label) if isinstance(profiles,dict) else None
    if isinstance(profile,dict):default.update(profile)
    default['model']=NAMES[label]
    return default

def choose(cfg,label):
    out=dict(cfg)
    out.update(resolve(cfg,label))
    return out

def persist(cfg):
    tmp=None
    try:
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=CONFIG.parent,delete=False) as file:
            tmp=Path(file.name)
            json.dump(cfg,file,ensure_ascii=False,indent=2)
            file.write('\n')
        os.replace(tmp,CONFIG)
    finally:
        if tmp:tmp.unlink(missing_ok=True)

def _bind_child(proc):
    """Also release the local model if Windows abruptly terminates the service."""
    if os.name!='nt':return None
    try:
        import win32job, win32api
    except ImportError:
        return None
    try:
        job=win32job.CreateJobObject(None,'')
        info=win32job.QueryInformationJobObject(job,win32job.JobObjectExtendedLimitInformation)
        info['BasicLimitInformation']['LimitFlags']|=win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(job,win32job.JobObjectExtendedLimitInformation,info)
        win32job.AssignProcessToJobObject(job,int(proc._handle))
        return job
    except (win32api.error,AttributeError,TypeError):
        # Some managed sessions forbid nested jobs. The parent watcher and
        # normal explicit close still handle shutdown on those machines.
        return None

def _free_mib():
    # Only the local single-NVIDIA profile opts into this. Ambiguous GPU
    # mapping or unavailable counters must leave the base profile unchanged.
    if os.name!='nt':return 0
    import ctypes as ct
    class Memory(ct.Structure):
        _fields_=[(n,ct.c_ulonglong) for n in ('total','free','used')]
    try:
        lib=ct.WinDLL('nvml.dll',winmode=0x800) # system32 only
        count,device,memory=ct.c_uint(),ct.c_void_p(),Memory()
        if lib.nvmlInit_v2()!=0:return 0
        try:
            if lib.nvmlDeviceGetCount_v2(ct.byref(count))!=0 or count.value!=1:return 0
            if lib.nvmlDeviceGetHandleByIndex_v2(0,ct.byref(device))!=0:return 0
            if lib.nvmlDeviceGetMemoryInfo(device,ct.byref(memory))!=0:return 0
            return memory.free//(1024*1024)
        finally:lib.nvmlShutdown()
    except (AttributeError,OSError,ValueError):
        return 0

def _boost(options,label):
    # Measured 9B budget: ~2.7 GiB for 14 layers, with the remaining
    # headroom reserved for GPT-SoVITS, alignment, the renderer and spikes.
    return (label=='9B' and options.get('gpu_layers')==12 and
            options.get('device')=='Vulkan0' and options.get('adaptive_layers') is True
            and _free_mib()>=5900)

def launch(chat,cfg,label,cpu=False,vision=True,boost=False):
    options=resolve(cfg,label)
    model=ROOT/options['model']
    if not model.is_file():raise FileNotFoundError(model)
    runtime=ROOT/('runtime/llama-server.exe' if cpu else options['runtime'])
    layers=0 if cpu else int(options['gpu_layers'])
    if boost and not cpu:layers+=2
    args=[str(runtime),'-m',str(model),'--host','127.0.0.1','--port',chat.url.rsplit(':',1)[1],
          '-c',str(options['context']),'-t',str(options['threads']),'-np','1',
          '--reasoning','off','--no-webui','--no-warmup','-ngl',str(layers)]
    batch=options.get('batch_threads')
    if isinstance(batch,int) and 1<=batch<=min(32,os.cpu_count() or 1):
        args+=['-tb',str(batch)]
    proj=ROOT/('vision-'+label+'.gguf')
    chat.vision=vision and proj.is_file()
    if chat.vision:
        args+=['--mmproj',str(proj),'--no-mmproj-offload','--image-max-tokens','640']
    env=dict(os.environ,LLAMA_API_KEY=chat.secret)
    for key in ('GILBERTA_SESSION','LLM_API_KEY','OPENAI_API_KEY'):env.pop(key,None)
    if layers:
        args+=['--device',options.get('device','Vulkan0'),'-fa','on']
        env['PATH']=str(Path(sys.executable).parent/'Lib/site-packages/torch/lib')+os.pathsep+env['PATH']
    chat.proc=subprocess.Popen(args,env=env,creationflags=subprocess.CREATE_NO_WINDOW,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    chat._brain_job=_bind_child(chat.proc)
    deadline=time.monotonic()+55
    while time.monotonic()<deadline:
        if chat.proc.poll() is not None:raise RuntimeError('model stopped')
        try:
            with chat.request('/v1/models',timeout=2) as resp:
                ready=json.load(resp)['data']
        except (OSError,KeyError,ValueError):ready=None
        if ready and chat.proc.poll() is None:
            chat.loaded_layers=layers
            chat.profile=label
            chat.backend=options.get('device','GPU') if layers else 'CPU'
            return
        time.sleep(.25)
    raise TimeoutError('model load timeout')

def load(chat,cfg,label):
    options=resolve(cfg,label)
    attempts=[(False,False),(True,False)] if options['gpu_layers'] else [(False,False)]
    if _boost(options,label):attempts.insert(0,(False,True))
    for vision in ([True,False] if (ROOT/('vision-'+label+'.gguf')).is_file() else [False]):
        for cpu,boost in attempts:
            try:
                launch(chat,cfg,label,cpu=cpu,vision=vision,boost=boost)
                return
            except Exception as e:
                chat.close()
                error=e
    raise error

def start(chat):
    cfg=read_config()
    model=Path(str(os.getenv('GILBERTA_BRAIN_MODEL') or cfg.get('model') or NAMES['4B'])).name
    label=next((k for k,v in NAMES.items() if v==model),'4B')
    if label=='4B' and not (ROOT/NAMES[label]).is_file() and (ROOT/NAMES['9B']).is_file():label='9B'
    try:load(chat,cfg,label)
    except Exception:
        if label=='4B' or not (ROOT/NAMES['4B']).is_file():raise
        load(chat,cfg,'4B')
        chat.profile_error='9B 加载失败，已回到 4B'
    threading.Thread(target=chat._warm,daemon=True,name='brain-warm').start()

def switch(chat,label,save=True):
    if label not in NAMES or not (ROOT/NAMES[label]).is_file():raise ValueError('missing model')
    if label==chat.profile and chat.proc is not None and chat.proc.poll() is None:return
    cfg=read_config()
    previous=chat.profile
    chat.close()
    try:
        load(chat,cfg,label)
        if save:persist(choose(cfg,label))
    except Exception:
        chat.close()
        if previous!=label:load(chat,cfg,previous)
        raise
    finally:
        if chat.proc is not None and chat.proc.poll() is None:
            threading.Thread(target=chat._warm,daemon=True,name='brain-warm').start()
