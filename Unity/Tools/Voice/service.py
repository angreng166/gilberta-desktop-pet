"""Private Unity companion. Import the existing agent, never start a browser or microphone."""
from pathlib import Path
import ast,json,os,sys,time,threading,queue,ctypes,tempfile,wave,io
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
def _configure_keys(env,legacy_path,local_only):
    # An unrelated API credential in the parent environment is not consent
    # to send chats to an external provider. Local/test mode always wins.
    if local_only or env.get('GILBERTA_ENABLE_CLOUD')!='1':
        env.pop('LLM_API_KEY',None)
        env.pop('OPENAI_API_KEY',None)
        return
    # Reading keys from a historical launcher is opt-in. Do not execute it.
    if env.get('LLM_API_KEY') or env.get('GILBERTA_ALLOW_LEGACY_KEY')!='1':return
    try:
        for node in ast.walk(ast.parse(legacy_path.read_text('utf-8-sig'))):
            if (isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute)
                    and node.func.attr=='setdefault' and len(node.args)==2
                    and getattr(node.args[0],'value',None)=='LLM_API_KEY'):
                val=ast.literal_eval(node.args[1])
                if isinstance(val,str) and val:
                    env['LLM_API_KEY']=val
                    return
    except (OSError,SyntaxError,ValueError):pass

def _read_voice_profile(path):
    # Paths in a portable config are resolved relative to the config, not
    # the GPT-SoVITS working directory, which changes during synthesis.
    def audio_file(filename):
        if not isinstance(filename,str) or not filename:raise ValueError()
        file=(path.parent/filename).resolve()
        if not file.is_file():raise ValueError()
        return str(file)
    try:
        profile=json.loads(path.read_text(encoding='utf-8-sig'))
        weights=profile['weights']
        refs=profile['refs']
        if not isinstance(weights,dict) or not isinstance(refs,dict) or not refs:return None
        keys=('t2s_weights_path','vits_weights_path')
        profile['weights']={k:audio_file(weights[k]) for k in keys}
        for name,pair in refs.items():
            if not isinstance(pair,list) or len(pair)!=2 or not isinstance(pair[1],str):return None
            pair[0]=audio_file(pair[0])
        return profile
    except (OSError,ValueError,TypeError,KeyError,RuntimeError):
        return None

def _read_pcm(headers,stream):
    # Only accept one fixed-size, 16-bit mono recording. An incomplete
    # upload must not interrupt speech or submit partial audio to recognition.
    lengths=headers.get_all('Content-Length',[])
    if len(lengths)!=1 or headers.get('Transfer-Encoding') is not None:raise ValueError()
    value=lengths[0].strip()
    if not value.isascii() or not value.isdecimal() or len(value)>6:raise ValueError()
    n=int(value)
    if not 1600<=n<=640000 or n%2:raise ValueError()
    raw=stream.read(n)
    if len(raw)!=n:raise ValueError()
    return raw

def _authorized(headers,port,token):
    return (headers.get_all('Host')==['127.0.0.1:'+str(port)] and
            headers.get_all('X-Pet')==[token] and 'Origin' not in headers)

def dictate(agent,raw):
    if not 1600<=len(raw)<=640000 or len(raw)%2: raise ValueError()
    with tempfile.TemporaryDirectory() as folder:
        path=str(Path(folder)/'speech.wav')
        with wave.open(path,'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(raw)
        return agent.asr.transcribe(path)[0]
_active_chat=_http_server=_scratch=None

def _shutdown():
    if _http_server:_http_server.server_close()
    if _active_chat:
        try:_active_chat.close()
        except (OSError,TimeoutError):pass
    if _scratch:
        try:_scratch.cleanup()
        except OSError:pass

def _watch_parent(pid):
    win=ctypes.windll.kernel32
    win.OpenProcess.restype=ctypes.c_void_p
    h=win.OpenProcess(0x100000,False,pid)
    if h:
        try:win.WaitForSingleObject(ctypes.c_void_p(h),0xffffffff)
        finally:win.CloseHandle(ctypes.c_void_p(h))
    try:_shutdown()
    finally:os._exit(0)

def run(agent):
    view=agent.viewer
    agent._last_active=time.time()
    agent.brain.sysmon=agent.sysmon
    if check:
        import numpy as np
        with wave.open(str(root/'Gilberta'/'Assets'/'Resources'/'Greetings'/'01.wav'),'rb') as wavefile:
            hz=wavefile.getframerate()
            x=np.frombuffer(wavefile.readframes(wavefile.getnframes()),dtype='<i2')[::wavefile.getnchannels()]
        raw=np.interp(np.arange(0,len(x),hz/16000),np.arange(len(x)),x).astype('<i2').tobytes()
        text=dictate(agent,raw)
        assert len(text)>3
        print('PASS local ASR',len(text),flush=True)
        assert view and agent.memory and not ai
        agent.memory.add('今天试用新桌宠','event')
        assert agent.memory.recall('试用桌宠')
        assert agent.sysmon is not None
        print('PASS agent, local memory, system monitor, refs',len(agent.tts.refs['中文']),flush=True)
        audio,sr,_=agent.tts.synth('管理员，早上好呀。','默认','中文')
        assert len(audio)>sr*.25
        print('PASS local TTS',sr,len(audio),flush=True)
        return
    if mock:agent.memory.add('测试偏好：喜欢薄荷茶','preference')
    companion=None
    if parent:
        threading.Thread(target=_watch_parent,args=(parent,),daemon=True).start()
    if local:
        from companion import Chat
        companion=Chat(cache,agent.memory)
        global _active_chat
        _active_chat=companion
        companion.start()
        from recall_local import warm as prepare_recall
        threading.Thread(target=prepare_recall,daemon=True).start()
        agent.brain=companion
        agent.use_stream=True
        # Store explicit facts only. Never run the old remote summarizer.
        agent.remember_turn=lambda *_:None
    from audio_director import DirectorAudio
    tracing=os.getenv('GILBERTA_DIRECTOR_TRACE')=='1'
    director=DirectorAudio(cache/'director-audio.jsonl' if tracing else None)
    ga.StreamingSpeaker=director.speaker
    if companion and not mock:
        from voice_stability import StableVoice
        stable=StableVoice(agent.tts)
        stable.context=lambda:director.active
        stable.cancelled=lambda: bool(director.active and director.active.cancel.is_set())
        def reliable_synth(text,emotion='默认',lang='中文'):
            # A service retry belongs to the same sentence, not to the next
            # emotion beat. Only rewind the acoustic history of this turn.
            owner=director.active
            fields=('_beats_key','_index','reference','_register','_tail_level',
                    '_last_kind','_sentence_end','_recovered','_bright')
            checkpoint={k:getattr(stable,k) for k in fields if hasattr(stable,k)}
            try:
                result=stable.synth(text,emotion,lang)
                if len(result[0])>result[1]*.10 and abs(result[0]).max()>0:return result
            except Exception:
                if stable.cancelled():raise
            with stable.lock:
                if stable.cancelled() or director.active is not owner:raise InterruptedError()
                for attr,value in checkpoint.items():setattr(stable,attr,value)
            return stable.synth(text,'平静',lang)
        agent.tts.synth=reliable_synth
    jobs=queue.Queue(maxsize=3)
    server_status={'error':getattr(companion,'profile_error',''),'busy':False,'warming':bool(companion),'switching':''}
    switch_lock=threading.Lock()
    def request_model(label):
        from brain_profiles import ROOT,NAMES
        if not companion or label not in NAMES or not (ROOT/NAMES[label]).is_file():return 404
        with switch_lock:
            if server_status['warming'] or server_status['busy'] or server_status['switching'] or not jobs.empty():return 409
            if label!=companion.profile or companion.proc is None or companion.proc.poll() is not None:
                server_status.update(switching=label,error='')
        return 202
    # The agent also speaks on a touch or a proactive reminder. All three paths
    # use the same audio clock. Retain the original player with director off.
    original_turn=agent.turn
    original_streaming=agent.use_stream
    if not original_streaming:
        def one_clause(text,lang):
            line,emotion=agent.brain.reply(text,lang)
            yield emotion,line
        agent.brain.reply_stream=one_clause
    def say_turn(*args,**kw):
        owned=not director.active or director.active.done
        current=director.begin() if owned else director.active
        if owned:server_status.update(busy=True,error='')
        agent.use_stream=original_streaming or current.enabled
        if companion:
            companion.turn=current
            companion.cancel=current.cancel
            companion.directed=current.enabled
        try:
            if not current.cancel.is_set():return original_turn(*args,**kw)
        finally:
            agent.use_stream=original_streaming
            if companion:
                companion.turn=None
                companion.cancel=None
            if owned:
                director.finish(current)
                server_status['busy']=False
    agent.turn=say_turn
    if dialog_test:
        try:
            agent.tts.synth('准备好啦。','默认','中文')
            q='请用一句很短的中文介绍你自己。'
            agent.turn(text=q)
            print('DIALOG',view.seq,agent.last_latency['语音'][:100],agent.last_latency['首声延迟'],flush=True)
            assert view.seq>0 and agent.last_latency['首声延迟']>0
        finally:companion.close()
        return
    def panel_send(line):
        with switch_lock:
            if server_status['busy'] or server_status['warming'] or server_status['switching'] or not jobs.empty():return False
            try:director.submit(jobs,'/say',line)
            except queue.Full:return False
            return True
    panel=None
    if companion:
        from chat_panel import Panel
        panel=Panel(companion,server_status,panel_send,lambda:director.interrupt(jobs))
    class Handler(BaseHTTPRequestHandler):
        timeout=10
        def log_message(self,*a):pass
        def do_POST(self):
            if not _authorized(self.headers,port,token):return self.send_error(403)
            if self.path in ('/brain/4B','/brain/9B'):
                status=request_model(self.path[-2:])
                self.send_response(status);self.send_header("Content-Length","0");self.end_headers()
                return
            if self.path!='/dictate':return self.send_error(404)
            try:raw=_read_pcm(self.headers,self.rfile)
            except (ValueError,OSError):return self.send_error(400)
            try:
                director.interrupt(jobs)
                text="测试听写" if mock else dictate(agent,raw)
                self.send_response(200);self.end_headers();self.wfile.write(text.encode("utf8"))
            except Exception:self.send_error(500)
        def do_GET(self):
            if not _authorized(self.headers,port,token):
                return self.send_error(403)
            try:
                raw=urlsplit(self.path);path=raw.path;args=parse_qs(raw.query,max_num_fields=12)
            except ValueError:return self.send_error(400)
            data={'ok':True}
            if path=='/state':
                data=view.state.snapshot()
                data.update(server_status,seq=view.seq,proactive=agent.args.proactive,mode='模拟' if mock else ('千问 '+companion.profile if companion else 'AI' if ai else '本地'))
                if companion:data.update(brain=companion.profile,backend=companion.backend,observing=bool(panel and panel.observing()))
                director.snapshot(data,args.get('director',['1'])==['1'])
            elif path=='/panel':
                if panel:panel.open()
                else:return self.send_error(409)
            elif path=='/interrupt':
                director.interrupt(jobs)
            elif path=='/memory':
                facts=list(agent.memory.facts) if agent.memory else []
                if companion:
                    facts.extend({'text':x.content} for x in reversed(companion.notes.all()))
                data={'facts':facts}
            elif path=='/care':
                agent.args.proactive=args.get('on')==['1'];agent._last_active=time.time()
            elif path in ('/touch','/say'):
                text=args.get('part' if path=='/touch' else 'text',[''])[0].strip()
                if not text or len(text)>240 or (path=='/touch' and text not in agent.TOUCH_TEXT):return self.send_error(400)
                with switch_lock:
                    if server_status['switching']:return self.send_error(409)
                    try:director.submit(jobs,path,text)
                    except queue.Full:return self.send_error(429)
            else:return self.send_error(404)
            body=json.dumps(data,ensure_ascii=False).encode('utf-8')
            self.send_response(200);self.send_header('Cache-Control','no-store');self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    global _http_server
    _http_server=server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    if companion:
        # Warm up on the same thread used for turns, avoiding parallel TTS loads.
        warm=None
        try:warm=agent.tts.synth('准备好啦。','默认','中文')[:2]
        except Exception:server_status['error']='语音预热失败，发送消息会重试'
        finally:server_status['warming']=False
        # Load the aligner after TTS has finished importing torch.
        if not mock and not check:
            import word_alignment
            word_alignment.start(warm if companion else None)
    while True:
        label=server_status['switching']
        if label:
            from brain_profiles import switch
            try:
                switch(companion,label,save=not isolated)
                server_status.update(error='')
            except Exception:
                server_status.update(error='切换失败，当前模型 '+companion.profile)
            finally:
                server_status['switching']=''
            continue
        try:path,text,generation=jobs.get(timeout=.25)
        except queue.Empty:
            if not (mock or isolated or server_status['switching']):agent._maybe_proactive()
            continue
        turn=director.begin(generation)
        if turn is None:continue
        turn.silent_check=isolated and os.getenv("GILBERTA_SILENT_CHECK")=="1"
        turn.shared=getattr(text,'shared',None)
        text=str(text)
        turn.user_text=text if path=="/say" else ""
        agent._last_active=time.time()
        server_status.update(busy=True,error='')
        start_seq=view.seq
        try:
            if companion and turn.user_text:
                if panel and not turn.cancel.is_set():turn.shared=panel.once(text,turn.shared)
                if turn.cancel.is_set():continue
                companion.journal.waiting(text,turn.shared)
            if mock:
                view.play_emote('nod');view.say('收到测试消息' if path=='/say' else '触摸测试成功','开心')
                for vowel in 'AIUEO':
                    if turn.cancel.is_set():break
                    view.set_level(.54);view.set_viseme(vowel);time.sleep(.14)
            elif path=='/touch':agent.react_touch(text)
            else:agent.turn(text=text)
            if turn.error:server_status['error']=turn.error
            elif view.seq==start_seq and path=='/say':server_status['error']='没有收到回复，请重试'
        except Exception as e:
            server_status['error']='本地服务出错 · '+type(e).__name__
        finally:
            turn.shared=None
            if companion and turn.user_text:companion.journal.waiting('')
            if isolated and server_status['error']:ga.log('ERROR',server_status['error'])
            director.finish(turn)
            if turn.cancel.is_set():server_status['error']=''
            view.idle();view.set_viseme('');agent.state='idle';server_status['busy']=False

if __name__=='__main__':
    root=Path(__file__).resolve().parents[2]
    old=root.parent/'pet-demo'
    sys.path.insert(0,str(old))
    check='--check' in sys.argv
    mock='--mock' in sys.argv
    dialog_test='--dialog-check' in sys.argv
    isolated='--isolated' in sys.argv
    sys.path.insert(0,str(root/'Tools/Voice'))
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    port=18770 if mock else 18771
    parent=int(sys.argv[sys.argv.index('--parent')+1]) if '--parent' in sys.argv else 0
    # SpeechDemo on installed desktop builds uses the regular parent flag.
    if parent and not isolated:
        import psutil
        try:isolated='-speechDemo' in psutil.Process(parent).cmdline()
        except (psutil.Error,ValueError,OSError):pass
    _scratch=tempfile.TemporaryDirectory(prefix='gilberta-') if check or mock or dialog_test or isolated else None
    cache=Path(_scratch.name) if _scratch else root/'VoiceData'
    cache.mkdir(exist_ok=True)
    local=isolated or dialog_test or (root/'Tools/Voice/local/enabled').exists() and not (mock or check)
    basic=local or (root/'VoiceData'/'basic-only.flag').exists()
    _configure_keys(os.environ,old/'启动桌宠_auto.py',check or mock or basic)
    ai=bool(os.getenv('LLM_API_KEY'))
    token=os.environ.pop("GILBERTA_SESSION","Gilberta" if mock or check or dialog_test else "")
    if not token:raise SystemExit(2)
    override=os.getenv('GILBERTA_VOICE_PROFILE')
    voice_profile=Path(override).expanduser().resolve() if override else Path(__file__).with_name('daily_cn.json')
    os.chdir(old)
    diagnostic=isolated and os.getenv("GILBERTA_SILENT_CHECK")=="1"
    if not check and not dialog_test:
        sys.stdout=sys.stderr=open(root/'DirectorLabVoice.log' if diagnostic else os.devnull,'w',encoding='utf8',buffering=1)
    from viewer_server import ViewerServer
    import memory
    import gilberta_agent as ga
    profile=_read_voice_profile(voice_profile)
    if profile:ga.DAILY_CN=profile
    ga.LocalTTS.save_audio = os.getenv('GILBERTA_SAVE_AUDIO')=='1'
    ga.DEMO=str(cache)
    ga.log=lambda *a:None
    if diagnostic:
        def test_log(*args):
            line=' '.join(str(x) for x in args)
            if any(x in line for x in ('出错','异常','片段','失败','ERROR')):
                with (root/'GptVoiceQA.log').open('a',encoding='utf8') as f:print(line[:160],file=f)
        ga.log=test_log
    if mock or check or dialog_test or isolated:
        Original=memory.MemoryStore
        memory.MemoryStore=lambda path:Original(str(cache/'fixture.json'))
    class LocalViewer(ViewerServer):
        seq=0
        def start(self):return self
        def say(self,*a,**kw):
            super().say(*a,**kw)
            self.seq+=1
    ga.ViewerServer=LocalViewer
    ga.Agent.serve_loop=run
    sys.argv=[sys.argv[0],'--mode','serve','--brain','openai' if ai else 'template','--model',os.getenv('GILBERTA_MODEL','deepseek-flash'),'--avatar','--no-warmup']
    if local:
        # TimedSpeaker owns Mandarin timestamps. Avoid a second recognizer.
        ga.Agent._make_aligner=lambda self:None
    try:ga.main()
    finally:_shutdown()
