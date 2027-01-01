"""Mandarin synthesis for the desktop pet. Return one continuous clip to the director."""
from pathlib import Path
from difflib import SequenceMatcher
import math, re, threading, hashlib
import numpy as np
import vocal_cues as cues

def words(text):
    return re.sub(r'[^\w]|_', '',text)

def _spoken_clock(m):
    # Speak HH:MM as one phrase. Keep ratios, identifiers and timestamps alone.
    def digits(n):
        if n<10:return '零一二三四五六七八九'[n]
        return (digits(n//10) if n>=20 else '')+'十'+(digits(n%10) if n%10 else '')
    h,minute=map(int,m.groups())
    return ('两' if h==2 else digits(h))+'点'+(('零' if minute<10 else '')+digits(minute)+'分' if minute else '整')

def phrases(text,limit=16):
    # Keep the original words, including short replies, interjections and final thanks.
    text=re.sub(r'[.…]{2,}|…+|[\r\n]+','，',text.strip())
    text=re.sub(r'(?<!\d)\.(?!\d)','。',text)
    text=re.sub(r'(?<=\d),(?=\d{3}\b)','',text)
    if not re.search('比分|比率|比例|配比|比值|缩放|分辨率',text):
        text=re.sub(r'(?<![\d:：a-zA-Z])([01]?\d|2[0-3])[:：]([0-5]\d)(?![\d:：a-zA-Z])',_spoken_clock,text)
    text=text.translate(str.maketrans('!?,;:','！？，；：'))
    text=cues.compact(re.sub(r'[，、：；。？！]+',lambda m:m[0][-1],text))
    parts=[]
    for m in re.finditer(r'[^，、：；。？！]+[，、：；。？！]?',text):
        p=m[0].strip()
        if not words(p):continue
        if p[-1] not in '，、：；。？！':p+='。'
        if cues.preserve(p):
            parts.append(p)
            continue
        burst=cues.separate(p)
        if len(burst)==2:
            parts.append(burst[0])
            p=burst[1]
        # Avoid a fresh breath and isolated consonant on a very short descriptive tail.
        if (parts and parts[-1].endswith('，') and not cues.preserve(parts[-1])
            and 2<=len(words(p))<=3 and len(words(parts[-1]))>=5 and
            len(words(parts[-1]))+len(words(p))<=limit and
            re.match(r'^(?:真|太|好|很|挺|有点|还有|特别|不太|难怪)',p) and p[-1] in '。！'):
            p=parts.pop()+p
        # Keep a short instruction and its direct object in one breath.
        if (parts and parts[-1].endswith('，') and not cues.preserve(parts[-1])
            and re.match(r'^(?:先看|先读|先把|先将|首先|然后|接着|接下来)',parts[-1])
            and re.match(r'^(?:把|将|再|接着|然后)',p)
            and len(words(parts[-1]))+len(words(p))<=limit):
            p=parts.pop()+p
        if parts and not cues.preserve(parts[-1]) and len(words(parts[-1]))<=3 and len(words(p))+len(words(parts[-1]))<=limit and parts[-1][-1] in '，、：；':
            head=parts.pop()
            p=(head[:-1] if len(words(head))==1 else head)+p
        while len(words(p))>limit+2:
            # Prefer a syntactic break over cutting a compound in half.
            # Reserve a full rhythmic group for the end, including its verb.
            ceiling=min(limit,len(words(p))-5)
            cuts=[h.start() for h in re.finditer(r'然后|但是|不过|因为|所以|而且|还有|如果|就可以|一起|记得|我们|你们|可以|也会|的时候',p) if 6<=h.start()<=ceiling]
            if not cuts:
                try:
                    import jieba
                    cuts=[b for _,a,b in jieba.tokenize(p) if 6<=b<=ceiling]
                except Exception: pass
            k=cuts[-1] if cuts else max(1,ceiling)
            if len(words(p))<=limit*2:
                # Balance both breaths; disfavor a split immediately after a particle or modifier.
                center=(len(words(p))+.5)*.5
                if cuts:k=min(cuts,key=lambda i:abs(i-center)+(3 if p[i-1] in '把被就正再很和与不也会给每' or p[i] in '的了着过吗呢吧' else 0))
            parts.append(p[:k]+'，')
            p=p[k:]
        parts.append(p)
    return parts

def _repair_wrap(a):
    # A +1.0 sample cast after scaling by 32768 can become int16(-32768).
    # Only repair an isolated rail hit surrounded by same-polarity positive peaks.
    src=np.asarray(a).reshape(-1)
    x=src.astype(np.float32,copy=False)
    if src.dtype!=np.int16 or len(x)<3:return x,0
    idx=np.flatnonzero((src[1:-1]==-32768)&(src[:-2]>16384)&(src[2:]>16384))+1
    if len(idx):x[idx]=(x[idx-1]+x[idx+1])*.5
    return x,len(idx)

def _rms(x,sr):
    step=sr//100
    return np.sqrt(np.mean(np.pad(x,(0,(-len(x))%step)).reshape(-1,step)**2,axis=1)+1e-12)

def _trim(x,sr):
    step=sr//100
    rms=_rms(x,sr)
    active=np.flatnonzero(rms>max(.002,rms.max(initial=0)*.017))
    if not len(active):return np.zeros(0,'float32')
    # A loud stressed vowel can otherwise move the trim threshold past a
    # much quieter initial fricative or final Mandarin particle. Include
    # local runs of quiet speech but leave isolated floor noise alone.
    soft=rms>min(.0014,max(.00072,rms.max(initial=0)*.004))
    sustained=soft & (np.r_[False,soft[:-1]] | np.r_[soft[1:],False])
    weak=np.flatnonzero(sustained)
    weak=weak[(weak>=active[0]-16)&(weak<=active[-1]+20)]
    if len(weak):active=np.union1d(active,weak)
    lo=max(0,(active[0]-2)*step)
    hi=min(len(x),(active[-1]+4)*step)
    ends=np.where(np.diff(active)>46)[0]
    # Retain breath tails. Remove only the interior of a long near-silent gap.
    if len(ends):
        keep=[]
        for k in ends:
            left=x[lo:(active[k]+12)*step].copy()
            fade=int(.008*sr)
            left[-fade:]*=np.linspace(1,0,fade)
            keep.append(left)
            lo=(active[k+1]-8)*step
            x=x.copy()
            x[lo:lo+fade]*=np.linspace(0,1,fade)
        x=np.concatenate(keep+[x[lo:hi]])
    else:x=x[lo:hi].copy()
    return x

def _shorten_quiet(x,sr):
    # Only remove the interior of a long quiet run. Leave onset consonants,
    # trailing air and short rhetorical pauses in the original waveform.
    step=sr//100
    rms=_rms(x,sr)
    voiced=np.flatnonzero(rms>min(.005,max(.002,rms.max(initial=0)*.017)))
    for j in np.flatnonzero(np.diff(voiced)>29)[::-1]:
        lo=(voiced[j]+13)*step
        hi=(voiced[j+1]-10)*step
        n=int(.008*sr)
        if hi<=lo+n or np.max(np.abs(x[lo:hi+n]))>.022:continue
        if rms[lo//step:hi//step+1].max(initial=0)>.0014:continue
        w=np.linspace(0,1,n,dtype=x.dtype)
        bridge=x[lo:lo+n]*(1-w)+x[hi:hi+n]*w
        x=np.concatenate((x[:lo],bridge,x[hi+n:]))
    return x

def _soft_release(z,sr):
    # Only ease a generated tail that ends at appreciable loudness.
    # Match small groups of glottal pulses within the last vowel. Each
    # overlap spans a different part. No word, breath or consonant repeats.
    k=sr//100
    if len(z)<16*k:return z
    tail=z[-8*k:]
    level=np.sqrt((tail.reshape(8,k)**2).mean(axis=1))
    if level[-2]<.009 or level[-1]<.003:return z
    if np.ptp(level)<.055*np.mean(level):return z
    added=0
    if level[-2]>.014 and level[-4:-1].min()>.011:
        n=round(.010*sr)
        a=round(.002*sr);b=round(.012*sr)
        fade=np.sin(np.linspace(0,np.pi/2,n))**2
        cap=round(sr*.018)
        for ms in (12,25,38,51,64):
            at=len(z)-added-n-round(ms*.001*sr)
            prev=z[at-b:at-a+n];target=z[at:at+n]
            energy=np.cumsum(np.r_[0.,prev**2])
            scale=energy[n:]-energy[:-n]
            ref=np.dot(target,target)
            corr=np.correlate(prev,target,mode='valid')/np.sqrt(np.maximum(1e-14,scale*ref))
            valid=(corr>.936)&(scale<1.5*ref)&(scale>.67*ref)
            if not valid.any():continue
            j=int(np.argmax(np.where(valid,corr-.00015*np.arange(len(corr)),0.)))
            delay=b-j
            if delay+added>cap:continue
            cut=at-delay
            mix=target*(1-fade)+z[cut:cut+n]*fade
            z=np.concatenate((z[:at],mix,z[cut+n:]))
            added+=delay
    # With no stable periodic sound, keep the original consonant.
    count=round(.019*sr)+min(added,round(.035*sr))
    z[-count:]*=np.cos(np.linspace(0,np.pi/2,count))**1.45
    return z

def _smooth_pickup(audio,sr,times,previous):
    """Ease only a measured change of vocal level between accepted clips.

    Use robust 10 ms voiced windows, not syllable peaks. One bounded
    envelope returns to unity before the body of the line. Never splice
    audio, shift timing, or feed an adjusted level into the next decision.
    """
    if len(times)<16 or len(audio)<sr*.42:return audio,None,0.
    k=sr//100
    idx=np.clip(np.floor(times*sr/k).astype(int),0,(len(audio)-1)//k)
    energy=_rms(audio,sr)[idx]
    def level(window):
        if len(window)<16:return None
        x=float(np.percentile(window,62))
        return 20*math.log10(x) if .018<x<.38 else None
    tail=level(energy[times>times[-1]-.60][-28:])
    if previous is None or times[0]>.38:return audio,tail,0.
    head=level(energy[times<times[0]+.60][:28])
    if head is None:return audio,tail,0.
    jump=head-previous
    # Preserve the natural pickup after a quiet sentence. Attenuation
    # is safer than lifting a deliberately whispered line.
    db=float(np.clip(-math.copysign(max(0.,abs(jump)-2.25)*.54,jump),-1.28,.75))
    if abs(db)<.10:return audio,tail,0.
    end=min(len(audio),int(sr*(times[0]+.50)),int(sr*times[-1]*.72))
    start=int(sr*(times[0]+.10))
    if end-start<sr*.16:return audio,tail,0.
    if db>0:
        peak=float(np.max(np.abs(audio[:end])))
        db=min(db,20*math.log10(.954/max(.001,peak)))
        if db<.10:return audio,tail,0.
    adjusted=audio.copy()
    ramp=np.ones(end)
    ramp[start:]=.5+.5*np.cos(np.linspace(0.,np.pi,end-start))
    adjusted[:end]*=10**(ramp*(db/20.))
    return adjusted,tail,db

class TimedSpeech(np.ndarray):
    # Metadata travels with exactly one accepted audio buffer, even with prefetch.
    pass

def _finish(pieces,sr,parts,performance=None,ease=True,timeline=None):
    from scipy.signal import butter,sosfilt
    # Gentle rumble filter, soft upper shelf and bounded level matching.
    hp=butter(2,65,btype='highpass',fs=sr,output='sos')
    lp=butter(2,min(6800,sr*.42),fs=sr,output='sos')
    out=[]
    edge=butter(2,min(4800,sr*.34),btype='highpass',fs=sr,output='sos')
    for i,x in enumerate(pieces):
        if not len(x):continue
        z=sosfilt(hp,x)
        z=.76*z+.24*sosfilt(lp,z)
        r=_rms(z,sr)
        volume=np.percentile(r[r>.004],72) if np.any(r>.004) else .09
        z*=np.clip(.116/volume,.70,1.36)
        # Attenuate only conspicuous high-frequency bursts, not entire syllables.
        band=sosfilt(edge,z)
        activity=_rms(band,sr)
        depth=np.clip((activity-.030)*3.5,0,.24)
        # Reduce isolated treble spikes, not sustained consonant noise.
        if len(activity)>4:
            shoulder=np.maximum(activity[:-2],activity[2:])
            excess=activity[1:-1]-1.85*shoulder
            depth[1:-1]=np.minimum(.32,depth[1:-1]+np.clip((excess-.026)*2.5,0,.11))
        z-=band*np.interp(np.arange(len(z)),(np.arange(len(depth))+.5)*(sr//100),depth)
        if performance is not None:
            envelope=performance.levels[i]
            z*=np.interp(np.linspace(0,len(envelope)-1,len(z)),np.arange(len(envelope)),envelope)
        if performance is not None and ease and not cues.preserve(parts[i]):z=_soft_release(z,sr)
        # Retain breath tails and avoid an extra stop on each written comma.
        r=_rms(z,sr)
        active=np.flatnonzero(r>max(.0025,r.max(initial=0)*.024))
        before=(int(active[0])*.01) if len(active) else 0
        after=(len(r)-1-int(active[-1]))*.01 if len(active) else 0
        fade=min(len(z)//3,int(.006*sr))
        if fade:
            w=np.sin(np.linspace(0,np.pi/2,fade))**2
            z[:fade]*=w
            z[-fade:]*=w[::-1]
        if i:
            previous=parts[i-1]
            gap=.196 if previous[-1] in '。？！' else .095 if len(words(previous))>6 else .072
            if performance is not None:
                gap=max(.012,performance.pauses[i-1]-before-last_after)
            out.append(np.zeros(round(sr*gap)))
        last_after=after
        if timeline is not None:
            start=sum(map(len,out))
            timeline.append((i,start,start+len(z)))
        out.append(z)
    if not out:raise ValueError('No voiced audio')
    # A short tail lets the final consonant/vowel drain through slower sound devices.
    out.append(np.zeros(round(sr*.115)))
    z=np.concatenate(out)
    z*=min(1.,.954/max(.001,np.max(np.abs(z))))
    return z.astype('float32')

def _phones(t):
    from pypinyin import lazy_pinyin
    return lazy_pinyin(words(t))

def _score(text,heard):
    # Penalize missing runs and the lost tail, tolerate homophones and particles.
    a,b=_phones(text),_phones(heard)
    if not a:return 1.
    if not b:return 0.
    m=SequenceMatcher(None,a,b,autojunk=False)
    blocks=m.get_matching_blocks()[:-1]
    tail=len(a)-blocks[-1].a-blocks[-1].size if blocks else len(a)
    lost=max([j-i for op,i,j,k,l in m.get_opcodes() if op!='equal']+[0])
    penalty=.34 if lost>=3 or tail>=2 and len(b)<len(a) else 0
    # A repeated multi-syllable run can still score >90% on a long line.
    # Penalize only a new adjacent echo with otherwise exact recognition.
    delta=len(b)-len(a)
    if 2<=delta<=6 and len(a)>=5:
        for op,i,j,k,l in m.get_opcodes():
            if op=='insert' and l-k==delta and b[:k]+b[l:]==a:
                echo=b[k:l]
                if (k>=delta and b[k-delta:k]==echo) or b[l:l+delta]==echo:
                    return min(.40,m.ratio())
    return m.ratio()-penalty

def _clear_repeated_breath(x,sr,text):
    # Require two separated, unvoiced noises before the first vowel.
    # A single breath, voiced interjection, or consonant stays intact.
    if len(x)<sr*.93 or not re.fullmatch('[一-鿿]+',words(text)) or re.match(r'^[哈哼哎唉嘶呼啊咦诶咳欸嘿嗯]',text):
        return x
    step=sr//100
    y=x[:int(sr*1.36)]
    rms=_rms(y,sr)
    active=np.flatnonzero(rms>max(.0025,.016*rms.max(initial=0)))
    gaps=np.flatnonzero(np.diff(active)>=13)
    if len(gaps)<2:return x
    start=int(active[gaps[1]+1])
    if not 48<=start<=113 or active[0]>6:return x
    if active[gaps[0]]-active[0]<5 or active[gaps[1]]-active[gaps[0]+1]<5:return x
    try:
        import parselmouth
        p=parselmouth.Sound(y,sr).to_pitch(.01,130,680)
        voiced=p.xs()[p.selected_array['frequency']>0]
        # Pitch trackers may label a breath release as voiced for 1-4 frames.
        pre=voiced[voiced<start*.01-.018]
        post=voiced[voiced>=start*.01-.018]
        if len(pre)>4 or len(post)<4 or post[0]>start*.01+.27:return x
    except Exception:return x
    pos=(start-4)*step
    if np.max(np.abs(x[pos:pos+step]))>.018:return x
    kept=x[pos:].copy()
    kept[:step]*=np.sin(np.linspace(0,np.pi/2,step))**2
    return kept



PROFILE_PACE={'c077_00': 0.923, 'c220_02': 0.93, 'c073_00': 0.94}

def _same_pickup(text,heard):
    a,b=_phones(text),_phones(heard)
    if a==b:return True
    # ASR often writes the particle 啦 as 了. Require every other syllable,
    # and the original tail samples, before tolerating that spelling.
    return (len(a)>=6 and len(a)==len(b) and a[:-1]==b[:-1]
            and words(text).endswith('啦') and words(heard).endswith('了'))

def _settle_intakes(x,sr,text):
    """Only shorten isolated, breath-like islands surrounded by quiet.
    Never touch a sustained vowel, a fricative connected to speech or an explicit reaction.
    The caller compares the complete readings before accepting any change.
    """
    if len(x)<.88*sr or not re.fullmatch('[一-鿿]+',words(text)):return x
    if re.search('哈哈|嘿嘿|嘻嘻|呵呵|喘口气|深呼吸|吸口气|叹气',text):return x
    k=sr//100
    rms=_rms(x,sr)
    active=np.flatnonzero(rms>max(.0025,.022*rms.max(initial=0)))
    if len(active)<16:return x
    regions=[(int(r[0]),int(r[-1]+1)) for r in np.split(active,np.flatnonzero(np.diff(active)>6)+1)]
    if len(regions)<2:return x
    suspects=[]
    for i,(a,b) in enumerate(regions[:-1]):
        if not 8<=b-a<=40 or regions[i+1][0]-b<8:continue
        if not i and (a>9 or re.match('[哈哼哎唉嘶呼啊咦诶咳欸嘿嗯哦噢哇呀]',words(text))):continue
        if rms[a:b].max()>.080:continue
        suspects.append(i)
    if not suspects:return x
    import parselmouth
    pitch=parselmouth.Sound(x,sr).to_pitch(.01,120,670)
    ts=pitch.xs()[pitch.selected_array['frequency']>0]*100.
    intervals=[]
    for i in suspects:
        a,b=regions[i]
        v=np.count_nonzero((ts>=a)&(ts<b))
        if v>1 and not (i+1 in suspects and v<=(6 if i==0 else 3) and np.count_nonzero((ts>=regions[1][0])&(ts<regions[1][1]))==0):continue
        sig=x[a*k:b*k]
        e=np.abs(np.fft.rfft(sig))**2
        freq=np.fft.rfftfreq(len(sig),1/sr)
        centroid=np.dot(freq,e)/max(1.e-10,e.sum())
        if not 1350<centroid<4400 or e[freq>5000].sum()>.32*e.sum():continue
        if intervals and intervals[-1][1]==i:intervals[-1][1]+=1
        else:intervals.append([i,i+1])
    if not intervals:return x
    result=x
    for i,j in reversed(intervals):
        a=regions[i][0];nextstart=regions[j][0]
        if not np.any((ts>=nextstart)&(ts<nextstart+42)):continue
        if i:
            end=regions[i-1][1]
            if nextstart-end<37:continue
            left=(end+min(8,(a-end)//2))*k
            right=(nextstart-8)*k
            if np.max(np.abs(x[left-k:left]))>.022:continue
        else:
            if nextstart<32:continue
            left=0;right=(nextstart-4)*k
        if right-left<k*10 or np.max(np.abs(x[right:right+k]))>.022:continue
        y=np.concatenate((result[:left],result[right:]))
        fade=np.sin(np.linspace(0,np.pi/2,k))**2
        if left:y[left-k:left]*=fade[::-1]
        y[left:left+k]*=fade
        result=y
    if len(result)<.52*len(x) or len(words(text))>len(result)/sr*6.9:return x
    return result


def _weak_clause(parts,heard):
    """Return one suspect lexical span. Ignore homophones and expressive fillers."""
    line=words(''.join(parts))
    if not heard or not 4<=len(line)<=42 or not re.fullmatch('[一-鿿]+',line):return None
    if re.search('哈哈|嘿嘿|呵呵|嘻嘻',line):return None
    phones=_phones(line)
    match=SequenceMatcher(None,phones,_phones(heard),autojunk=False)
    if match.ratio()<.68 or match.ratio()>=.999:return None
    trouble=[]
    for op,a,z,b,y in match.get_opcodes():
        if op not in ('delete','replace') or a>=len(line):continue
        if not line[a:z].strip('啊呀咯嘛啦呢哇呗哦吧嗯哼唉哎欸咦诶哟哈嘿噢儿了的'):continue
        if z-a==1 and y-b==1 and line[a] in '得地还着过':continue
        while a<z and line[a] in '啊呀咯嘛啦呢哇呗哦吧嗯哼唉哎欸咦诶哟哈嘿噢儿了的':a+=1
        trouble.append((z-a,a))
    if not trouble:return None
    pos=max(trouble)[1]
    for idx,part in enumerate(parts):
        width=len(words(part))
        if pos<width:return idx
        pos-=width
    return None

def _render_batch(tts,request,count):
    """Read lengths from the local SoVITS mixer, without changing its PCM.
    The mixer appends zeros before restoring batch order. Long silent regions
    in the rendered speech itself are not necessarily phrase boundaries."""
    lengths=[]
    mixer=getattr(tts,'audio_postprocess',None)
    enabled=count>1 and callable(mixer) and hasattr(tts,'__dict__') and 'audio_postprocess' not in vars(tts)
    def record(*args,**kwargs):
        result=mixer(*args,**kwargs)
        try:
            if len(args)>=5 and not kwargs:
                batches,order,split=args[0],args[2],args[4]
                flat=tts.recovery_order(batches,order) if split else sum(batches,[])
                sizes=[len(part) for part in flat]
                if len(sizes)==count and sum(sizes)==len(result[1]):
                    lengths[:]=sizes
        except (AttributeError,IndexError,TypeError,ValueError):
            pass
        return result
    if enabled:tts.audio_postprocess=record
    try:
        gen=tts.run(request)
        try:sr,pcm=next(gen)
        finally:gen.close()
    finally:
        if enabled:del tts.audio_postprocess
    return sr,pcm,lengths

def _known_boundaries(x,sr,sizes,count):
    pad=round(sr*.1)
    if len(sizes)!=count or sum(sizes)!=len(x) or not sizes:return
    parts=[]
    offset=0
    for size in sizes:
        end=offset+size
        if size<=pad or np.any(x[end-pad:end]):return
        part=x[offset:end-pad]
        # Match the ordinary silence splitter at the exact outer edges.
        part=np.trim_zeros(part,'fb')
        if not len(part):return
        parts.append(_trim(part,sr))
        offset=end
    return parts

class _ReferenceBank:
    """Small, instance-local cache for the v2Pro speaker features only.
    The upstream pipeline mutates the list holding the primary spectrogram.
    Never share that list across references. Never keep generated speech."""
    def __init__(self):
        self.items={}
        self.model=None

    def select(self,tts,req):
        cache=getattr(tts,'prompt_cache',None)
        if not isinstance(cache,dict) or not getattr(tts,'is_v2pro',False):return
        generation=(id(tts),id(getattr(tts,'vits_model',None)),id(getattr(tts,'t2s_model',None)),
                    str(getattr(tts.configs,'device','')),str(getattr(tts,'precision','')))
        if self.model!=generation:
            self.items.clear()
            self.model=generation
        def identity(name):
            info=Path(name).stat()
            return str(name),info.st_size,info.st_mtime_ns
        try:
            key=(identity(req['ref_audio_path']),req['prompt_text'],req['prompt_lang'],
                 tuple(identity(p) for p in req.get('aux_ref_audio_paths',())))
        except (OSError,TypeError,ValueError):
            cache.update(ref_audio_path=None,prompt_text=None,aux_ref_audio_paths=[],refer_spec=[])
            return
        if key in self.items:
            entry=self.items.pop(key)
            self.items[key]=entry
            cache.update(self._copy(entry))
        elif cache.get('ref_audio_path')==req['ref_audio_path'] or cache.get('aux_ref_audio_paths'):
            # Path is unchanged but its contents or transcript may have changed.
            cache.update(ref_audio_path=None,prompt_text=None,aux_ref_audio_paths=[],refer_spec=[])
        return key

    @staticmethod
    def _copy(cache):
        return {k:v[:] if isinstance(v,list) else v for k,v in cache.items()}

    def remember(self,tts,key):
        if key is None:return
        cache=tts.prompt_cache
        if (cache.get('ref_audio_path')!=key[0][0] or cache.get('prompt_semantic') is None
                or cache.get('bert_features') is None or len(cache.get('refer_spec') or ())!=1+len(key[3])
                or tuple(cache.get('aux_ref_audio_paths') or ())!=tuple(x[0] for x in key[3])):return
        self.items[key]=self._copy(cache)
        if len(self.items)>4:self.items.pop(next(iter(self.items)))

class StableVoice:
    def __init__(self,host):
        self._refs=_ReferenceBank()
        self._reads=None
        self._takes=None
        self.host=host
        self.original=host.synth
        self.lock=threading.Lock()
        self.checker=None
        self.checked=False
        self.cancelled=lambda:False
        self.reference='温柔'
        self.pace=.965
        self.stats={}
        self.context=lambda:None
        self._beats_key=None
        self._register=None
        self._tail_level=None
        self._index=0
        self._held={}
        self._prosody=None
        self._bright=False
    def load_checker(self):
        if self.checked or (Path(__file__).parent/"local/voice-check/disabled").is_file():return
        self.checked=True
        try:
            from voice_check import Readback
            self.checker=Readback()
        except Exception as e:
            print('Voice check unavailable',type(e).__name__,flush=True)
    def _render(self,pieces,attempt):
        host=self.host
        host.load()
        tts=host.tts
        refs=host.refs['中文']
        anchor=refs.get(self.reference,refs['默认'])
        wav,prompt=anchor
        # cut0 preserves explicit lines. Pad length for the upstream <5-character
        # merger; the preprocessor strips it before the text reaches the model.
        lines='\n'.join(t.ljust(6) for t in pieces)
        # Brisk source dialogue can swallow a short imperative or a final
        # consonant. Adjust only the acoustic timing, before alignment.
        pace=self.pace
        if self.reference.startswith('语气_'):
            if Path(wav).stem=='s0783_00':pace=min(pace,.912)
            pace=min(pace,PROFILE_PACE.get(Path(wav).stem,1.0))
        # Keep the shared identity for bright lines but vary the semantic
        # reading and tempo. Retries cycle through the same three seeds.
        seeds=(8256,4861,17081)
        # Adjacent Mandarin retroflexes frequently collapse on the
        # breathy track. Pick the clearer attack before enabling any retry.
        if any(re.search(r'到[。！？；]$',p) for p in pieces):
            seeds=(17081,8256,4861)
        if self.reference=='语气_认真' and any(re.match('这是|只是|试试',x) for x in pieces):
            seeds=(4861,8256,17081)
        if self._prosody and self.reference=='温柔' and all(p.kind=='欣喜' for p in self._prosody):
            seeds=(4861,8256,17081)
            pace=.99
        if self.reference.startswith('语气_') and self._prosody:
            from voice_calibration import tempo
            limit=min(PROFILE_PACE.get(Path(wav).stem,1.),.912 if Path(wav).stem=='s0783_00' else 1.)
            pace=tempo(self.reference,limit,self._prosody,pace)
        # Do not interpolate the decoder's latent sequence on short, already
        # well-paced reaction pickups. Retain the slower safety limits on retries.
        if (attempt==0 and self._held and len(pieces)==1 and self._prosody
                and self._prosody[0].performed and not self._literal
                and 5<=len(words(pieces[0]))<=14
                and self._prosody[0].kind in ('欣喜','欢笑','惊喜','安慰','俏皮','疑惑')
                and self.reference in ('语气_鼓励','语气_愉快','语气_亲昵','语气_好奇','语气_安慰')):
            pace=1.
        self.stats['speed_factor']=round(pace,3)
        req=dict(text=lines,text_lang='zh',ref_audio_path=wav,prompt_text=prompt,prompt_lang='zh',
                 top_k=10,top_p=.85,temperature=.7 if not attempt else .64,
                 text_split_method='cut0',batch_size=6,speed_factor=pace,
                 seed=seeds[attempt],parallel_infer=True,repetition_penalty=1.10,
                 streaming_mode=False,fragment_interval=.10,sample_steps=32,if_sr=True)
        # Keep the same supporting voice for every expressive prompt. GPT uses
        # only the main transcript, SoVITS also gets the familiar timbre.
        if self.reference.startswith('语气_') and '温柔' in refs and wav!=refs['温柔'][0]:
            req['aux_ref_audio_paths']=[refs['温柔'][0]]
            self.stats['support']=Path(refs['温柔'][0]).stem
        self.stats['prompt']=Path(wav).stem
        cfg=tts.configs
        saved=cfg.max_sec
        cfg.max_sec=min(saved,max(3,math.ceil(max(len(words(t)) for t in pieces)*.36+1.25)))
        try:
            key=self._refs.select(tts,req)
            # Per-clause and final-mix repairs can ask for exactly the same
            # seeded take. Only reuse retries in the current synthesis job.
            take=None
            if key and attempt and self._takes is not None:
                take=(self._refs.model,key,self.reference,cfg.max_sec,
                      tuple((k,tuple(x) if isinstance(x,list) else x) for k,x in req.items()))
                if take in self._takes:
                    self.stats['reused_retry']=self.stats.get('reused_retry',0)+1
                    retry,sr=self._takes[take]
                    return [x.copy() for x in retry],sr
            sr,a,sizes=_render_batch(tts,req,len(pieces))
        finally:cfg.max_sec=saved
        x,fixed=_repair_wrap(a)
        if fixed:self.stats['wrap_repairs']=self.stats.get('wrap_repairs',0)+fixed
        if not np.isfinite(x).all():raise ValueError('Invalid samples')
        if np.max(np.abs(x),initial=0)>2:x=x/32768.
        edge=np.diff(np.r_[0,(x==0)*1,0])
        pos=0
        chunks=[]
        for i,j in zip(np.where(edge==1)[0],np.where(edge==-1)[0]):
            if j-i>=round(sr*.1):
                chunks.append(_trim(x[pos:i],sr))
                pos=j
        if pos<len(x):chunks.append(_trim(x[pos:],sr))
        if len(chunks)!=len(pieces):
            if len(pieces)==1:return [_trim(x,sr)],sr
            chunks=_known_boundaries(x,sr,sizes,len(pieces))
            if not chunks:raise ValueError('Unmatched segment count')
            self.stats['batch_edges']=True
        self._refs.remember(tts,key)
        for i,part in enumerate(pieces):
            clean=_clear_repeated_breath(chunks[i],sr,part)
            if len(clean)<len(chunks[i]):
                self.stats['breath_cleared']=True
                chunks[i]=clean
        if take and len(self._takes)<4:
            self._takes[take]=([x.copy() for x in chunks],sr)
        return chunks,sr
    def _listen(self,x,sr):
        if self.checker is None:return None
        try:
            # Reuse a successful check only within this utterance. Even a
            # one-sample edit to the final mix requires a fresh recognition.
            memo=getattr(self,'_reads',None)
            if memo is None:return self.checker.decode(x,sr)
            samples=np.ascontiguousarray(x)
            key=(sr,samples.dtype.str,samples.shape,hashlib.sha256(samples).digest())
            if key in memo:return memo[key]
            heard=self.checker.decode(x,sr)
            if heard:memo[key]=heard
            return heard
        except Exception as e:
            print('Voice readback skipped',type(e).__name__,flush=True)
            return None
    def _quality(self,p,x,sr,heard):
        n=len(words(p))
        if not len(x):return -2.
        duration=len(x)/sr
        rms=_rms(x,sr)
        voiced=(rms>max(.003,rms.max()*.025)).sum()*.01
        if duration>n*.39+.85 or voiced<max(.09,n*.072):return -1.
        if heard is None or not re.fullmatch('[一-鿿]+',words(p)):return 1.
        # A short vocal pickup can mask a dropped first syllable. Check the
        # following speech on its own, never score laughter as a lexical error.
        if getattr(self,'_held',None) and heard and 3<=n<=16:
            want,got=_phones(p),_phones(heard)
            if got and want and got[0]!=want[0] and (got[:2]==want[1:3] or got[1:3]==want[1:3]):
                return min(.43,_score(p,heard))
        # Sentence-level similarity can hide the loss of a single final.
        if words(p).endswith('吗') and heard:
            tail=_phones(heard)
            if tail and tail[-1] in ('mie','me','mei','mi','mian','mae','mo','mai'):
                return min(.42,_score(p,heard))
        if heard and re.match('这是|只是',p):
            want,got=_phones(p),_phones(heard)
            if got and (got==want[1:] or got[:2]==['shi','shi']):
                return min(.42,_score(p,heard))
        return _score(p,heard)

    def _clear_pickup(self,text,sr):
        """Recover a collapsed initial nasal pair, without changing the line.
        Require an actual pause and verify BOTH sides independently. A
        continuous or uncertain reading is never cut mid-phoneme."""
        if (self.cancelled() or self.checker is None or self.stats['retries']>=2
                or self._literal or not re.fullmatch(r'晚安(?:，[一-鿿]{2,10})?[。！？；]?',text)):
            return None
        try:
            cue='跟你说一句'
            self.stats['retries']+=1
            parts,rate=self._render([cue+'，'+text],0)
            if rate!=sr or len(parts)!=1 or self.cancelled():return None
            take=parts[0]
            level=_rms(take,sr)
            quiet=np.flatnonzero(level<max(.0025,min(.004,level.max(initial=0)*.022)))
            pauses=[a for a in np.split(quiet,np.flatnonzero(np.diff(quiet)>1)+1)
                    if len(a)>=7 and 43<=a[0]<=172]
            for a in sorted(pauses,key=len,reverse=True)[:2]:
                if self.cancelled():break
                cut=int(a[len(a)//2])*(sr//100)
                tail=_trim(take[cut:],sr)
                if not 2.25<=len(words(text))*sr/max(len(tail),1)<=6.5:continue
                heard=self._listen(tail,sr)
                if not heard or _phones(heard)!=_phones(text):continue
                head=self._listen(take[:cut],sr)
                if head and _phones(head)==_phones(cue):
                    self.stats['onset_recovered']=True
                    return tail
        except (ValueError,RuntimeError,IndexError):pass
        return None

    def _tight_buffer(self):
        # Never waive missing-word or intelligibility checks to save time.
        import time
        end=getattr(self.context(),'audio_buffer_until',None)
        return end is not None and end-time.perf_counter()<1.

    def _make(self,parts):
        held=getattr(self,'_held',{})
        plain=[t for i,t in enumerate(parts) if i not in held]
        if plain:
            try:rendered,sr=self._render(plain,0)
            except Exception:
                if len(plain)==1:raise
                track=[self._render([p],1) for p in plain]
                rendered,sr=[x[0][0] for x in track],track[0][1]
            if len(rendered)!=len(plain):raise ValueError('Missing spoken clause')
        else:rendered,sr=[],32000
        if held and sr!=32000:
            from scipy.signal import resample_poly
            g=math.gcd(sr,32000)
            held={i:resample_poly(x,sr//g,32000//g) for i,x in held.items()}
        body=iter(rendered)
        clips=[held[i] if i in held else next(body) for i in range(len(parts))]
        raw_scores=[]
        for i,(text,clip) in enumerate(zip(parts,clips)):
            if self.cancelled():break
            if i in held:
                raw_scores.append(1.)
                continue
            heard=self._listen(clip,sr)
            score=self._quality(text,clip,sr,heard)
            threshold=.73 if len(words(text))>=5 else .48
            if held and 3<=len(words(text))<=5 and not text.rstrip('，。！？').endswith(('啦','啊','呀','呢','喔','吧')):
                threshold=max(threshold,.76)
            if self.reference.startswith('语气_') and len(words(text))==4:
                threshold=max(threshold,.72)
            # Assertive readings compress consonants. Check short words and
            # final syllables more closely without changing normal dialogue.
            if (self.stats.get('prompt')=='s0783_00' and 4<=len(words(text))<=9
                    and any(p.kind in ('警觉','严怒','生气') for p in self._prosody or ())):
                threshold=.81
            if score<threshold and text.startswith('晚安') and self.reference=='语气_放松':
                recovered=self._clear_pickup(text,sr)
                if recovered is not None:clips[i],score=recovered,1.
            # Permit one extra take only for an aligned, clearly damaged onset.
            # A weak ASR match on a particle or a polyphone must not replace a good take.
            retry_head=False
            if (not held and heard and threshold<=score<.98 and self.stats['retries']==0
                    and re.fullmatch('[一-鿿]{4,22}',words(text)) and
                    not re.match('[嗯啊唉哎哈呵嘿咦噢诶哦喂呀欸哼还得着重行长只地好]',text)):
                expected,found=_phones(text),_phones(heard)
                retry_head=(len(found)>=3 and found[0]!=expected[0] and
                            (found[:3]==expected[1:4] or found[1:4]==expected[1:4]
                             or (len(found)>=4 and found[2:4]==expected[2:4] and found[1]!=expected[1])))
            # Losing a Mandarin result complement changes the meaning. A short final
            # mismatch deserves another reading, with the same prompt and speaker.
            retry_end=False
            if (heard and threshold<=score<.999 and self.stats['retries']<2
                    and len(words(text))>=4 and words(text)[-1] not in '啦啊哦呀呢吧哈嘛呗哟哎欸了着过'):
                expected,found=_phones(text),_phones(heard)
                retry_end=bool(found and found[-1]!=expected[-1] and
                         (found[-3:]==expected[-4:-1] or found[-3:-1]==expected[-3:-1]))
            # Some exported checkpoints reduce phrase-final dao4 to a weak de.
            # Only rerender a verified mismatch. The spoken phonemes d + ao4
            # are unchanged. Never alter the subtitle or the text used to score.
            if (retry_end and words(text).endswith('到') and _phones(heard)[-1] in ('de','da','di')
                    and self.checker is not None and not self.cancelled()):
                try:
                    marked=re.sub(r'到(?=[。！？；，]?$)','道',text)
                    self.stats['retries']+=1
                    takes,rate=self._render([marked],0)
                    if rate==sr and len(takes)==1 and .80*len(clip)<=len(takes[0])<=1.23*len(clip):
                        fresh=self._listen(takes[0],sr)
                        from mandarin_expression import register
                        base_pitch,new_pitch=register(clip,sr),register(takes[0],sr)
                        compatible=base_pitch is None or new_pitch is None or abs(base_pitch-new_pitch)<=2.
                        if fresh and compatible and _phones(fresh)==_phones(text):
                            clips[i],score=takes[0],1.
                            self.stats['ending_recovered']=i
                            retry_end=False
                except (ValueError,RuntimeError,IndexError):
                    pass
            if retry_head and score>=.9 and len(_phones(heard))==len(_phones(text)) and self._tight_buffer():
                # Optional alternate onset only; never bypass a failed take.
                retry_head=False
            for attempt in (1,2):
                if (score>=threshold and not ((retry_head or retry_end) and attempt==1)) or self.cancelled():break
                if text.startswith('晚安') and self.stats['retries']>=2:break
                self.stats['retries']+=1
                try:
                    retry,rate=self._render([text],attempt)
                    if rate!=sr:continue
                    r=retry[0]
                    quality=self._quality(text,r,sr,self._listen(r,sr))
                    if (retry_head or retry_end) and score>=threshold:
                        # Preserve the speaker and the timing of the phrase on an optional retry.
                        if quality<.975 or not .82*len(clip)<=len(r)<=1.22*len(clip):continue
                        from mandarin_expression import register
                        first_pitch=register(clip,sr)
                        new_pitch=register(r,sr)
                        if first_pitch is not None and new_pitch is not None and abs(first_pitch-new_pitch)>2.:continue
                        self.stats['ending_recovered' if retry_end else 'onset_recovered']=i
                    if quality>score or quality==score and score<0 and len(r)<len(clips[i]):
                        clips[i],score=r,quality
                except Exception:continue
            raw_scores.append(score)
            if score<threshold:
                self.stats['uncertain']+=1
                # This expressive take has exhausted its pronunciation repairs.
                # It cannot be accepted, so do not style it or retry the other
                # phrases before rendering the complete fallback reading.
                if self.reference.startswith('语气_') and not self.cancelled():
                    raise ValueError("Low confidence for expressive reference")
        if any(len(x)<sr*.06 for x in clips):
            raise ValueError("Incomplete synthesis")
        if held:
            for i,t in enumerate(parts):
                if i-1 not in held or i in held:continue
                clean=_clear_repeated_breath(clips[i],sr,t)
                if clean is clips[i] and self.checker is not None:
                    # The performed clip already owns the intake. A second, isolated
                    # inhale belongs to the generated body; never cut the cue itself.
                    try:clean=_settle_intakes(clips[i],sr,t)
                    except (ImportError,ValueError,RuntimeError):clean=clips[i]
                if len(clean)<len(clips[i]) and self.checker is not None and not self.cancelled():
                    heard=self._listen(clean,sr)
                    if (heard and _same_pickup(t,heard) and np.array_equal(clean[-sr//4:],clips[i][-sr//4:])
                            and self._quality(t,clean,sr,heard)>=max(.8,raw_scores[i]-.005)):
                        clips[i]=clean
                        self.stats.setdefault('pickup_cleanup',[]).append(i)
        clips=[x if i in held else _shorten_quiet(x,sr) for i,x in enumerate(clips)]
        if self._prosody and not self.cancelled():
            try:
                from mandarin_expression import shape
                styled=shape(clips,sr,self._prosody,self._register)
                if self._bright:styled.pauses=[max(.07,p-.012) for p in styled.pauses]
                # An ASR transcript cannot score laughter. Validate each
                # articulated clause on its own, including after shaping.
                if held and plain and self.checker is not None and not self.cancelled():
                    for i,t in enumerate(parts):
                        if i in held or styled.audio[i] is clips[i]:continue
                        heard=self._listen(styled.audio[i],sr)
                        if heard and self._quality(t,styled.audio[i],sr,heard)+.005<raw_scores[i]:
                            styled.audio[i]=clips[i]
                            styled.levels[i]=np.ones(2)
                            self.stats.setdefault('clarity_recovered',[]).append(i)
                spans=[] if held else None
                output=_finish(styled.audio,sr,parts,styled,timeline=spans)
                if spans and any(self._prosody[i].performed for i in held):
                    timeline=[(parts[i],self._prosody[i].kind if i in held and self._prosody[i].performed else '',a,b) for i,a,b in spans]
                    self.stats['cue_timeline']=timeline
                    output=output.view(TimedSpeech)
                    output.cue_timeline=timeline
                if not held and self.checker is not None and not self.cancelled():
                    try:
                        self._query_repair=any(q<.999 for q in raw_scores) and all(a is b for a,b in zip(clips,styled.audio))
                        output=self._verify_style(output,clips,parts,sr,styled,raw_scores)
                        if self._query_repair and not self.cancelled():
                            checked=output
                            output,styled=self._repair_once(output,clips,parts,sr,styled)
                            if checked is output and not self.cancelled() and len(parts)<=2:
                                output,styled=self._join_short_reading(output,parts,sr,styled)
                    except Exception as exc:self.stats['readback_skipped']=type(exc).__name__
                self._register=styled.register
                return output,sr
            except Exception as exc:
                # Never regenerate an already checked sentence for an optional effect.
                self.stats['prosody_fallback']=type(exc).__name__
        return _finish(clips,sr,parts),sr
    def _join_short_reading(self,output,parts,sr,styled):
        # A very short clause can lose its onset in isolation. Give the
        # synthesizer both sides of the comma, never a new emotional context.
        from mandarin_expression import shape
        from dataclasses import replace
        line=''.join(parts)
        if (self.stats.get('retries',0)>2 or self.stats.get('uncertain')
            or len(words(line))>15 or '，' not in line
            or len({p.kind for p in self._prosody})!=1):return output,styled
        before=self._listen(output,sr)
        if _weak_clause(parts,before) is None:return output,styled
        want=_phones(line)
        got=_phones(before)
        if len(got)>=len(want) and _score(line,before)>.84:return output,styled
        # If a syllable disappeared, prefer one complete re-reading with the
        # shared voice over further retries of the very same expressive prompt.
        # Nothing has played yet. Never change speaker cues mid-turn.
        if (len(got)<len(want) and self._index==1 and
                self.reference.startswith('语气_') and '温柔' in self.host.refs['中文']):
            ref=self.reference
            original=self.stats.copy()
            accepted=False
            try:
                self.reference='温柔'
                self.stats.pop('support',None)
                for attempt in (0,1):
                    if self.cancelled() or self.stats['retries']>=4:break
                    self.stats['retries']+=1
                    track,rate=self._render(parts,attempt)
                    if rate!=sr or len(track)!=len(parts):continue
                    perf=shape([_shorten_quiet(x,sr) for x in track],sr,self._prosody,self._register)
                    perf.pauses=styled.pauses.copy()
                    trial=_finish(perf.audio,sr,parts,perf)
                    if not len(want)/6.3<=len(trial)/sr<=len(want)/2.9:continue
                    transcript=self._listen(trial,sr)
                    if transcript and _score(line,transcript)>=.999:
                        self.stats['reference_recovered']=True
                        self.stats['onset_recovered']=True
                        accepted=True
                        return trial,perf
            finally:
                if not accepted:
                    self.reference=ref
                    original['retries']=self.stats['retries']
                    self.stats=original
            return output,styled
        for attempt in ((2,) if len(parts)==1 else (1,0)):
            if self.cancelled() or self.stats['retries']>=4:break
            self.stats['retries']+=1
            track,rate=self._render([line],attempt)
            if rate!=sr or len(track)!=1:continue
            val=_shorten_quiet(track[0],sr)
            if not len(words(line))/6.25<=len(val)/sr<=len(words(line))/2.95:continue
            phr=replace(self._prosody[-1],focus=.48)
            perf=shape([val],sr,[phr],self._register)
            trial=_finish(perf.audio,sr,[line],perf)
            transcript=self._listen(trial,sr)
            if transcript and _score(line,transcript)>=.999:
                self.stats['linked_reading']=True
                return trial,perf
        return output,styled

    def _repair_once(self,output,clips,parts,sr,styled):
        # Use the final assembled reading. Single-phrase ASR can miss short words.
        # Keep the same reference and re-shape the turn to preserve pitch continuity.
        from mandarin_expression import shape
        if self.stats.get('retries',0)>=3 or self.stats.get('uncertain'):return output,styled
        line=''.join(parts)
        heard=self._listen(output,sr)
        idx=_weak_clause(parts,heard)
        if idx is None or self.cancelled():return output,styled
        # Do not spend another inference on a particle ambiguity after two complete takes.
        if self.stats.get('retries',0)>=2 and len(_phones(line))==len(_phones(heard)) and _score(line,heard)>=.89:
            return output,styled
        original=clips[idx]
        attempt=2 if self.stats.get('retries') else 1
        self.stats['retries']+=1
        replacement,rate=self._render([parts[idx]],attempt)
        if rate!=sr or len(replacement)!=1 or self.cancelled():return output,styled
        alt=_shorten_quiet(replacement[0],sr)
        if not .70*len(original)<=len(alt)<=1.35*len(original):return output,styled
        if self._quality(parts[idx],alt,sr,self._listen(alt,sr))<.91:return output,styled
        updated=list(clips)
        updated[idx]=alt
        perf=shape(updated,sr,self._prosody,self._register)
        perf.pauses=styled.pauses.copy()
        candidate=_finish(perf.audio,sr,parts,perf)
        report=self._listen(candidate,sr)
        if report and _score(line,report)>_score(line,heard)+.01 and _weak_clause(parts,report) is None:
            self.stats['clause_recovered']=idx
            return candidate,perf
        return output,styled

    def _verify_style(self,output,clips,parts,sr,styled,raw_scores):
        # A plosive can soften when duration is changed. Compare whole readings
        # so an ASR boundary mistake on a short word does not cause a retry.
        from dataclasses import replace
        if all(a is b for a,b in zip(clips,styled.audio)):return output
        line=''.join(parts)
        if not re.fullmatch('[一-鿿]+',words(line)):return output
        heard=self._listen(output,sr)
        if heard is None:return output
        target=_phones(line)
        match=SequenceMatcher(None,target,_phones(heard),autojunk=False)
        if match.ratio()>=.999:return output
        self._query_repair=True
        changed=set()
        for op,a,b,_,_ in match.get_opcodes():
            if op!='equal':changed.update(range(min(a,len(target)-1),max(b,a+1)))
        start=0;affected=[]
        for i,t in enumerate(parts):
            end=start+len(_phones(t))
            if (styled.audio[i] is not clips[i] and any(start<=j<end for j in changed)
                    and (raw_scores[i]>=.94 or raw_scores[i]<.89)):
                affected.append(i)
            start=end
        if self.cancelled():return output
        best=_score(line,heard)
        # When several syllables become unclear together, audition the
        # untouched release first. Do not resynthesise the whole reply.
        if match.ratio()<.87 and not re.search('哈哈|嘿嘿|呵呵',line):
            direct=_finish(styled.audio,sr,parts,styled,ease=False)
            report=None if np.array_equal(direct,output) else self._listen(direct,sr)
            if report and _score(line,report)>best+.015:
                self.stats['release_restored']=True
                best=_score(line,report)
                output=direct
                if best>.97:return output
        if best<.87 and len(parts)>1 and (not affected or self.stats.get('release_restored')) and not re.search('哈哈|嘿嘿|呵呵',line):
            # Keep the same pauses. Let the checked recording carry the
            # articulation when even a pitch-only change is ambiguous.
            clean=replace(styled,audio=clips,levels=[np.ones(2)]*len(parts))
            dry=_finish(clips,sr,parts,clean,ease=False)
            transcript=self._listen(dry,sr)
            if transcript and _score(line,transcript)>best+.015:
                self.stats['original_articulation']=True
                best=_score(line,transcript)
                output=dry
        if not affected or self.cancelled() or best>.97:return output
        proposal=replace(styled,audio=styled.audio.copy())
        for i in affected:
            # Retain the original consonants and only the new energy envelope.
            proposal.audio[i]=clips[i]
        candidate=_finish(proposal.audio,sr,parts,proposal)
        alt=self._listen(candidate,sr)
        if alt is not None and _score(line,alt)>best+.001:
            self.stats['clarity_recovered']=affected
            return candidate
        return output

    def _dialog_reference(self,kinds,beats,parts,user):
        """One prompt for a single synthesis job. Keep the neutral anchor on contrast and quoted speech."""
        refs=getattr(self.host,'refs',{}).get('中文',{})
        if not refs or '温柔' not in refs or not kinds:return '温柔'
        line=''.join(parts)
        if len(words(line))>32 or re.search(r'[“”「」]|(?:但[是]?|不过|然而|话说回来)',line):return '温柔'
        if re.search('复述|逐字|跟读|念一遍|原样|照读|朗读|读出来|翻译|造句',user):return '温柔'
        # Keep one speaker reference throughout this audio clip. Align the
        # colour of related clauses. Leave the local accents to the phrase plan.
        if (set(kinds)=={'平叙'} and len(words(line))>=8 and
            re.search('(?:是|有|在).{2,}的[。；]$|^(?:这份|这封|这次|目前|现在是)',line)
            and '语气_认真' in refs and not re.search('？|！|晚安|想你|喜欢|开心',line)):
            return '语气_认真'
        names=['语气_'+kind for kind in kinds]
        if all(n in refs for n in names) and len({refs[n][0] for n in names})==1:
            return names[0]
        colours=set(kinds)
        groups=(
            ('安慰','安慰 鼓励 放松 担忧 释然'),
            ('疼痛','疼痛 担忧 放松 安慰'),
            ('担忧','害怕 担忧 亲昵'),
            ('害怕','害怕 亲昵'),
            ('冷静','冷静 认真 讲解'),
            ('担忧','担忧 放松 释然'),
            ('晚安','困倦 晚安 放松 亲昵'),
            ('惊喜','惊喜 欣喜 好奇 愉快'),
            ('欣喜','欣喜 愉快 欢笑 浅笑 鼓励'),
            ('问候','问候 浅笑 好奇 亲昵'),
            ('认真','认真 讲解 冷静 坚定'),
            ('生气','生气 严怒 微恼'),
            ('悲伤','悲伤 失落'),
        )
        for owner,allowed in groups:
            if owner in colours and colours.issubset(allowed.split()) and '语气_'+owner in refs:
                return '语气_'+owner
        return '温柔'

    def _turn_reference(self,kinds,parts,user,beats):
        """Keep the main prompt within a sentence. Related sentences share
        a palette. At a real intent change we can move to a compatible take."""
        from mandarin_expression import _FAMILY
        candidate=self._dialog_reference(kinds,beats,parts,user)
        if not kinds:return candidate
        last=self._last_kind
        lead=kinds[0]
        old,new=_FAMILY.get(last),_FAMILY.get(lead)
        # No switch on grammatical fragments, quotes, or instruction text.
        if self._literal or len(words(''.join(parts)))>32:return '温柔'
        if not self._sentence_end and last:return self.reference
        # Recover from the neutral bridge on a repeated clear intent.
        if last and lead==last and not self._recovered and lead!='晚安' and len(set(kinds))==1:
            return candidate if self.reference=='温柔' else self.reference
        if self._register is not None and self._register>.42 and old in ('warm','bright') and lead in ('认真','冷静','担忧','失落'):
            return '温柔'
        if len(set(kinds))>1:
            if lead=='亲昵' and set(kinds)<={'亲昵','疑惑','好奇'} and '语气_亲昵' in getattr(self.host,'refs',{}).get('中文',{}):
                return '语气_亲昵'
            if set(kinds)<={'失落','释然','安慰','担忧','放松'} and '语气_担忧' in getattr(self.host,'refs',{}).get('中文',{}):return '语气_担忧'
            if set(kinds)<={'亲昵','疑惑','好奇','意外'} and '语气_好奇' in getattr(self.host,'refs',{}).get('中文',{}):return '语气_好奇'
            return candidate
        if (not last and lead=='晚安' and len(kinds)==1 and parts[0].startswith(('早点睡','好好睡','早点休息'))
            and '语气_安慰' in getattr(self.host,'refs',{}).get('中文',{})):return '语气_安慰'
        if len(beats)<2 and not last and not (lead=='晚安' and parts[0].startswith('晚安')):return candidate
        if last and old and old==new and not self._recovered and lead not in ('晚安','鼓励','欣喜','惊喜','傲娇'):
            return self.reference
        refs=getattr(self.host,'refs',{}).get('中文',{})
        if '温柔' not in refs:return '温柔'
        # Bridge traits sit near the middle of the character's range.
        # Do not jump from a whisper-like take straight to a shout.
        mid={
            '惊喜':'好奇','意外':'好奇','惊恐':'担忧','害怕':'担忧',
            '失落':'释然','悲伤':'释然','困倦':'放松','羞涩':'亲昵',
            '严怒':'生气','鼓励':'愉快','安慰':'亲昵','晚安':'晚安',
        }
        safe=mid.get(lead,lead)
        if lead=='晚安':
            if not last and len(words(''.join(parts)))>=7 and '语气_晚安' in refs:return '语气_晚安'
            return '语气_放松' if '语气_放松' in refs else '温柔'
        # A short caring preface sounds breathless on a hushed take.
        if lead=='安慰' and not last and len(parts)>1 and len(words(parts[0]))<=4:return '温柔'
        if lead=='愉快' and old=='light' and len(parts)>1:safe='欣喜'
        if lead=='欣喜' and old=='firm' and len(parts)>1:return '温柔'
        if lead=='释然' and last in ('担忧','害怕','惊恐'):safe='担忧'
        if lead=='鼓励' and last in ('安慰','释然','失落'):safe='放松'
        if lead=='傲娇' and last=='羞涩':safe='俏皮'
        if last and (old in ('low','care','warm') and new=='bright' or old=='bright' and new in ('low','care','warm')):
            safe={'bright':'愉快','low':'释然','care':'担忧','warm':'亲昵'}[new]
        if last and old and len(words(''.join(parts)))<=3 and old==new and not self._recovered:return self.reference
        name='语气_'+safe
        return name if name in refs else candidate

    def _prepare(self,parts,emotion):
        self._prosody=None
        self._held={}
        self._literal=True  # keep accepted audio unchanged if planning is unavailable
        try:
            from mandarin_expression import plan,literal
            turn=self.context()
            if getattr(turn,'done',False):turn=None
            number=getattr(turn,'number',None)
            first=number is None or self._beats_key!=number
            if first:
                self.reference='温柔'
                self._index=0
                self._beats_key=number
                self._register=None
                self._tail_level=None
                self._last_kind=''
                self._sentence_end=True
                self._recovered=False
                self._bright=False
            beats=tuple(getattr(turn,'beats',()) or ())
            plans=getattr(turn,'plans',()) or ()
            pos=self._index
            beat=beats[pos] if pos<len(beats) else beats[0] if len(beats)==1 and emotion in ('默认','平静','') else ''
            point=plans[pos] if pos<len(plans) else ()
            key=point[1] if len(point)>1 else 0
            hint=getattr(turn,'phrase_hint',None) if pos==0 and len(beats)==1 else None
            user=getattr(turn,'user_text','') or ''
            self._literal=literal(user) or bool(re.search(r'[“”「」]|复述|跟读|逐字|原样念|朗读|翻译|造句',user+''.join(parts)))
            self._index+=1
            self._prosody=plan(parts,emotion,user,beat,key,prior=self._last_kind,hint=hint)
            # Within a multi-sentence turn only, ramp a strong first accent out of a quiet phrase.
            if self._last_kind and self._prosody and self._sentence_end and not self._literal:
                from mandarin_expression import _FAMILY
                from dataclasses import replace
                head=self._prosody[0]
                if head.kind!=self._last_kind and _FAMILY.get(head.kind)!=_FAMILY.get(self._last_kind):
                    self._prosody[0]=replace(head,strength=min(1.,head.strength))
            self._held=cues.prepare(self,parts,user,beat,emotion)
            kinds=[p.kind for p in self._prosody]
            # Let real words choose the speaker prompt, not a prefixed laugh.
            spoken=[i for i in range(len(parts)) if i not in self._held]
            if self._held and not spoken:self.stats['prompt']='local'
            self.reference=self._turn_reference([kinds[i] for i in spoken],[parts[i] for i in spoken],user,beats) if spoken else '温柔'
            # A high-energy take already carries the attack. Follow with
            # a clear line instead of putting a second gasp on its first word.
            if self._held and spoken and 0 in self._held and self._prosody[0].performed:
                if self.reference in ('语气_欣喜','语气_欢笑','语气_惊喜','语气_得意','语气_意外','语气_愉快','语气_问候','语气_思索'):
                    self.reference='温柔'
            if (not self._literal and len(spoken)==1 and parts[spoken[0]].startswith('这是')
                    and words(parts[spoken[0]]).endswith('吗') and '语气_认真' in getattr(self.host,'refs',{}).get('中文',{})):
                self.reference='语气_认真'
            if spoken and not self._literal and (first or self._sentence_end):
                # Avoid a breathy second attack after an already performed exclamation.
                # Use phrase semantics; keep the shared anchor for quoted or long mixed material.
                line=''.join(parts[i] for i in spoken)
                moods={kinds[i] for i in spoken}
                primary=kinds[spoken[0]]
                cue=self._prosody[0].kind if 0 in self._held else ''
                selected=''
                if len(words(line))<=32 and moods=={'安慰'} and re.search('虽然|遗憾|可惜|很难',line) and re.search('但是|不过|还有|好在',line):
                    selected='安慰'
                elif len(words(line))<=32 and not re.search('但是|不过|然而|话说回来',line):
                    if cue=='担忧' and re.search('差点|差一点|险些|小心',line):
                        selected='担忧'
                    elif cue=='冷淡' and re.search('不好笑|没意思|无聊|不想理',line):
                        selected='微恼'
                    elif cue and moods=={'平叙'} and re.search('明天|下午|上午|几点|点见|点钟',line):
                        selected='认真'
                    elif cue=='急切' and re.search('停下|别动|快躲|危险|来不及|快回来',line):
                        selected='急切'
                    elif cue=='认真' and re.search('不同意|不赞同|不能这么说|不认同|不是这样',line):
                        selected='亲昵'
                    elif moods<={'生气','严怒','微恼'} and len(spoken)>1 and re.search('别再|不要再|请不要|请你|希望你',line):
                        selected='微恼'
                    elif primary in ('平叙','亲昵','释然') and re.search('谢谢你|多亏了你|好感动|真的感谢',line):
                        selected='释然'
                    elif cue=='微恼' and moods<={'释然','微恼','傲娇','困扰'}:
                        selected='微恼'
                    elif cue=='欢笑' and moods<={'欢笑','愉快','欣喜','浅笑'}:
                        selected='愉快'
                    elif cue=='疑惑' and primary=='意外' and line.endswith('？'):
                        selected='好奇'
                    elif cue=='惊喜' and len(spoken)==1 and moods<={'欣喜','好奇','惊喜','愉快'}:
                        selected='亲昵'
                    elif primary=='晚安' and line.startswith('晚安') and len(words(line))>=5:
                        selected='安慰'
                    elif moods=={'安慰'} and re.search('没关系|慢慢|不着急|别着急|别紧张|不用担心',line):
                        selected='亲昵'
                    elif moods=={'讲解'} and len(spoken)>1 and re.search('先|然后|接着|再|下一',line):
                        selected='认真'
                    elif primary in ('意外','好奇') and kinds[spoken[-1]]=='释然':
                        selected='亲昵'
                    elif self.reference=='温柔' and '欣喜' in moods and self._last_kind in ('安慰','鼓励','放松') and len(spoken)>1:
                        selected='愉快'
                if '语气_'+selected in getattr(self.host,'refs',{}).get('中文',{}):
                    self.reference='语气_'+selected
            if self.reference not in getattr(self.host,'refs',{}).get('中文',{}):self.reference='温柔'
            self._bright=(len(beats)<=1 and '欣喜' in kinds and
                all(k in ('欣喜','鼓励','俏皮') for k in kinds) and
                (beat[:2] in ('庆祝','激动','开心') or emotion in ('激动','兴奋')))
            self._last_kind=kinds[-1] if kinds else ''
            self._sentence_end=bool(parts and parts[-1].endswith(('。','？','！','；')))
            self._recovered=False
            self.stats['tone']=kinds
        except Exception as exc:
            self._bright=False
            self.reference='温柔'
            self._last_kind=''
            self.stats['prosody_fallback']=type(exc).__name__

    def synth(self,text,emotion='默认',lang='中文'):
        if lang!='中文':return self.original(text,emotion,lang)
        parts=phrases(text)
        if not parts:return self.original(text,emotion,lang)
        with self.lock:
            self._reads={}
            self._takes={}
            try:return self._checked_synth(text,parts,emotion,lang)
            finally:self._reads=self._takes=None

    def _checked_synth(self,text,parts,emotion,lang):
        self.pace=.965
        self.stats=dict(retries=0,uncertain=0,parts=len(parts))
        self._prepare(parts,emotion)
        self.load_checker()
        try:
            saved_register=self._register
            try:
                audio,sr=self._make(parts)
            except Exception:
                if not self.reference.startswith('语气_') or self.cancelled():raise
                self.reference='温柔'
                self._register=saved_register
                self.stats['uncertain']=0
                self.stats.pop('support',None)
                self.stats['reference_recovered']=True
                audio,sr=self._make(parts)
        except Exception as e:
            self._tail_level=None
            print('Stable voice fallback',type(e).__name__,str(e)[:90],flush=True)
            return self.original(text,'温柔',lang)
        if not self._held and self.checker is not None and not self.cancelled():
            try:
                soft=_settle_intakes(audio,sr,text)
                if soft is not audio and not self.cancelled():
                    before=self._listen(audio,sr)
                    after=self._listen(soft,sr)
                    if before and after and _score(text,after)>=max(.88,_score(text,before)-.0001):
                        self.stats['intake_ms']=round((len(audio)-len(soft))*1000/sr)
                        audio=soft
            except Exception as exc:self.stats['breath_skip']=type(exc).__name__
        # Re-sample the actual accepted waveform after articulation
        # recovery. Never carry the pitch of a discarded attempt.
        try:
            from mandarin_expression import register
            voiced=[]
            self._register=register(audio,sr,saved_register,voiced=voiced)
            self._recovered=bool(self.stats.get('reference_recovered'))
            prior,self._tail_level=self._tail_level,None
            if voiced and self._prosody and not self._held and not self._literal and not self.cancelled():
                audio,self._tail_level,change=_smooth_pickup(audio,sr,voiced[0],prior)
                if change:self.stats['pickup_db']=round(change,2)
        except (RuntimeError,ValueError,ImportError):
            self._register=saved_register
            self._tail_level=None
        self.host.n+=1
        # Unity consumes the in-memory waveform. Keep explicit exports opt-in.
        dst=''
        if getattr(self.host,'save_audio',True):
            dst=str(Path(self.host.out_dir)/('tts_%04d_stable.wav'%self.host.n))
            import soundfile as sf
            sf.write(dst,audio,sr)
        print('Voice check',self.stats,flush=True)
        return audio,sr,dst
