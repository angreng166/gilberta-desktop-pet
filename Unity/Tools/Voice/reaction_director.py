"""Bind performed Mandarin reactions to the actual final speech buffer, not wall time."""
import re
import numpy as np
import vocal_cues as vc

# Beat, portrait row (zero based), eligible existing gestures, accent and smile in %.
_TABLE={
'疑惑':('好奇中',48,(223,175),66,7),
'思索':('思考轻',75,(178,124),43,6),
'亲昵':('认同轻',60,(148,28),52,47),
'问候':('问候中',29,(41,40),76,61),
'欣喜':('庆祝强',28,(13,222,99),94,84),
'惊喜':('惊讶中',67,(59,608),83,63),
'欢笑':('开心强',34,(616,62,5),89,83),
'俏皮':('俏皮中',14,(608,5,62),72,68),
'浅笑':('愉快轻',60,(5,608),49,58),
'愉快':('愉快中',29,(608,6),64,59),
'无奈':('无奈轻',32,(139,149,28),44,3),
'微恼':('恼怒轻',4,(49,149),63,3),
'傲娇':('俏皮轻',80,(149,49),59,19),
'得意':('得意中',22,(49,82),73,49),
'失落':('难过轻',51,(117,114),40,2),
'悲伤':('伤心中',53,(117,114),52,0),
'痛':('苦恼中',39,(68,117),79,0),
'释然':('平静轻',63,(6,28),42,32),
'意外':('惊讶中',66,(59,175),74,16),
'惊恐':('担忧强',0,(68,35),96,0),
'急切':('担心中',45,(35,68),86,0),
'认真':('严肃轻',58,(144,24),55,7),
'冷静':('平静轻',19,(147,),35,4),
'冷淡':('严肃轻',20,(149,28),41,0),
'困倦':('困倦轻',36,(7,4),38,4),
'平叙':('平静轻',38,(6,28),40,13),
'害羞':('害羞轻',59,(136,602,11),54,47),
'揭晓':('介绍中',29,(144,82,29),70,60),
'拍照':('开心中',30,(99,222),82,74),
'呼叫':('问候中',29,(41,40),72,44),
'喷嚏':('惊讶轻',66,(114,),77,2),
'敲门':('好奇轻',47,(223,175),55,14),
'模仿':('俏皮轻',15,(608,28),65,51),
'听声':('好奇轻',47,(175,223),55,9),
'赞同':('认同中',60,(148,6),47,40)
}
_TABLE['疼痛']=_TABLE['痛']
_TABLE['担忧']=('担心轻',83,(68,117),54,2)
_TABLE['安慰']=('安慰轻',57,(117,28),42,16)
_JOY=re.compile(r'庆祝|开心|欣喜|喜悦|欢乐|兴奋|激动|恭喜|赢[啦了]|胜利|做到了|成功|太好了|太棒|第一名|好棒|过关|通关|终于|晋级|满分')
_HEY={'欸嘿','哎嘿','诶嘿','欸嘿嘿','哎嘿嘿','诶嘿嘿'}
_QUESTION={'嗯','嗯嗯','唔','咦','诶','欸','啊','噫','哦','噢','哎','嗯哼','喂','哈','哼'}
_BAD=re.compile(r'失败|落选|失去|没能|没赢|输了|难过|难受|委屈|失望|伤心|不开心|不高兴|不好笑|笑不出来|别笑|不要笑|别闹|不想笑|别庆祝|别恭喜|葬礼|离世|去世|生病|生气了')
_SKIP=re.compile(r'原封不动|照着|一字不|只读|只说|只回|就说|念一遍|别动|不要动|别做动作|不[用做]动作|不要做动作|手势|只动嘴|别加|不要加|不加语气|别乱加|禁止|别发出|模仿.{0,4}说话|台词')
_REPEAT=re.compile('同样的话|重复|说一遍|引用|照着读|照着说|写一|输出|代码|网址|指令|总结|怎么拼|翻译|回答.{0,3}字|介绍自己|你是谁')
_DIALOG=re.compile(r'["“”「」『』《》]|[a-zA-Z0-9]{3}|(?:^|[。！？])(?:例如|比如说)|这个词')
def category(t,mood,body='',beat=''):
    k=vc.key(t)
    intent=vc.reaction_intent(t,body)
    if intent:return intent
    ctx=body[:40]
    # An interjection can be a protest, a retreat or a startle. Keep
    # its audio peak but derive the pose from the sentence that follows.
    if k.startswith(('哎','呀','唉','啊','诶','欸','哇')) and not re.search('比如|假如|如果|他说|她说|好疼|危险|救命',ctx):
        if re.search('被你发现|被你看穿|被你夸|我都不好意思|我脸红|被看出来|我都害羞',ctx) and not re.search('没被你|没脸红|没害羞|不害羞',ctx):
            return '害羞'
        if re.search('深呼吸|紧张.{0,4}正常|谁还没点紧张|别紧张|放轻松|别太担心|别自责|别给自己压力',ctx) and not re.search('我好紧张|我有点紧张|我.{0,3}害怕',ctx):
            return '安慰'
    if k.startswith(('哎','呀','唉','啊','诶','欸')) and not re.search('比如|假如|如果|他说|她说',ctx):
        if re.search('别生气|开玩笑的|没生气|不生气|没怪你|原谅你|说开了',ctx):return '释然'
        if re.search('我.{0,5}(?:伤心|难过|心里难受|受伤|委屈)',ctx) and not re.search('不伤心|不难过|没有受伤|别难过',ctx):return '失落'
        if re.search('怎么能这么说我|怎么这么说我|别这样说|别这么说我|我.{0,5}(?:生气|恼火)|太过分|听着不舒服',ctx) or beat[:2] in ('生气','恼怒','拒绝'):
            return '微恼'
        if beat[:2] in ('伤心','难过') and re.search('说我|怪我|怪你|委屈|难过|不开心',ctx):return '失落'
        if beat[:2]=='无奈' and re.search('没办法|好吧|犟|拗不过|不拦',ctx):return '无奈'
    if k in _QUESTION and t.rstrip().endswith(('？','?')):return '疑惑'
    if k in _HEY:
        if re.search('害羞|脸红|不好意思|别夸|被你发现|看穿|难为情',beat+ctx):return '害羞'
        if (_JOY.search(beat+ctx) or '高兴' in beat+ctx) and not _BAD.search(beat+ctx) and not re.search('希望|如果|还没|没成功|不一定|难道|会成功|没做到|要是|万一',ctx):return '欣喜'
    if k.startswith(('喂喂','诶诶','哎哎','欸欸')) and re.search('等等|停|等一|别|慢点|等我|不要|小心',ctx):return '急切'
    if k.startswith(('喂','嘿','嗨','哟')) and re.search('在吗|你好|你来|回来|早安|早上|等我|听到|好久不见',ctx):return '呼叫'
    if k.startswith(('嗯嗯','嗯呐','嗯哪')) or (k=='嗯' and mood!='思索'):return '赞同'
    if k in ('哈啾','啊嚏','阿嚏','哈秋'):return '喷嚏'
    if k=='哼' and re.search('才没|才不|吃醋|逗我|害羞',beat+ctx):return '傲娇'
    if k.startswith(('哎','欸','诶','啊','呜','嗷','嘶')) and re.search('好疼|好痛|扭到|撞到|烫到|疼死|痛死',ctx):return '痛'
    if k.startswith(('哇','呀','啊','呜哇','砰','嘭','咚','啪','扑通','噗通','噼','劈','乒')):
        if re.search('别怕|别害怕|不用怕|不要怕',ctx):return '安慰'
        if re.search('吓|救命|害怕|可怕|危险|恐怖|小心|惊恐',beat+ctx):return '惊恐'
    if k.startswith(('唉','呜','哎')) and re.search('别担心|别难过|没关系|有我在',ctx):return '安慰'
    if k.startswith(('哎','欸','诶','啊','呀')) and re.search('怎么办|担心|糟糕|来不及|小心|慢一点|慢点走',ctx):return '担忧'
    if k.startswith(('咔嚓','喀嚓','咔擦')) and re.search('拍|照片|相机|茄子|镜头|笑得',ctx):return '拍照'
    # Check the entire clock / water sound before matching its "滴滴" prefix.
    if k.startswith(('滴','嘀','叮','铃','嘟','铛','当')):
        if re.search('答|嗒',k) or re.search('雨|时钟|水滴|闹钟|门铃|铃声|响了|来电|电话|听见|听到',ctx):return '听声'
        return '揭晓'
    if k.startswith('咚咚'):return '敲门'
    if k.startswith(('嗷','喵','汪','布谷','布咕','啾','啵','啦啦','咕嘟','咕噜')):return '模仿'
    if k.startswith(('沙沙','嗒嗒','哒哒','吱','咔','喀','咚','噼','劈','乒','啪嗒','咕咚','嗖','飕')):return '听声'
    if k in ('嘿咻','嘿哟','嘿呦') or k.startswith(('呼哧','呼嗤')):
        return '得意' if re.search('(?<!没)成功了|完成啦|搞定|做到了|搬完了',ctx) and not _BAD.search(ctx) else '认真'
    if k.startswith(('哈哈','呵呵','嘿嘿','嘻嘻')) and re.search('尴尬|不好意思|脸红|被你发现|害羞',ctx):return '害羞'
    return mood if mood in _TABLE else '平叙'

def decorate(chat,user,line):
    """At most one new spontaneous onset per three replies; never change a requested reading."""
    import performance as pf
    remaining=getattr(chat,'_cue_rest',0)
    chat._cue_rest=max(0,remaining-1)
    if (not 5<=len(line)<=46 or _DIALOG.search(line) or
        _SKIP.search(user) or _REPEAT.search(user) or vc._PROTECTED.search(user+line)
        or pf.wants_quiet(user) or pf.setback(user) or _BAD.search(user+line)
        or re.search('很疼|生气|危险|害怕|安慰|伤害|焦虑|道歉|对不起|消失|不舒服|害羞|求助|帮我|动作|怎么做|能不能|不要|别再|我说|请说|不要说',user)):return line
    if any(vc.key(t) in vc.CUES or len(vc.separate(t))>1 for t in re.split('[。！？!?,，、；…]',line)):
        chat._cue_rest=2
        return line
    if remaining or re.match('啊|哇|哈|嘿|哎|欸|唉|呀|嗯|喂|嘻|呵|咦|哦|唔|诶|嗨|好[耶欸诶]|呼[，。]|哼',line):return line
    plans=getattr(chat,'plans',None) or ()
    key=plans[0][1] if plans else 0
    tone=(getattr(chat,'beat','') or '')[:2]
    prefix=''
    if _JOY.search(line) and not re.search(r'[？?]|听说|是真的吗|恐怕|没成功|不成功|没想到会失败|失败|终于可以睡|终于能休息|没做到|难道|要是|不一定',line) and (key==13 or tone in ('庆祝','激动','开心') or _JOY.search(user)) and not re.search('如果|还没|未必|没有|也许|一定会|万一|不能|没能|终于要|别急|加油|会成功|不一定',line):
        prefix='欸嘿，' if getattr(chat,'_last_cue','')!='欸嘿，' else '好耶，'
    elif re.search('什么[意情]|没听清|没听懂|你是说|你说的.{0,4}是|再说一遍|没明白|什么意思',line[:18]) and ('？' in line or key==223):
        prefix='嗯？' if getattr(chat,'_last_cue','')!='嗯？' else '咦？'
    elif re.match('让我想一想|让我想想|这个嘛',line) and (key in (178,124) or tone=='思考'):prefix='唔，'
    elif re.match('被你发现了|被你猜中|这都被你猜',line):prefix='嘿嘿，'
    elif re.match('好困|我都快睡着|我有点困',line):prefix='呼啊，'
    elif re.match('小声点|小声一点|轻点声',line):prefix='嘘，'
    elif re.match('我记住啦|我记住了|我会记住的',line) and key==148:prefix='嗯嗯，'
    if prefix:
        chat._cue_rest=2
        chat._last_cue=prefix
    return prefix+line

def _stroke(s,threshold):
    """First audible stress. Ignore isolated clicks and stop before a repeated attack."""
    if len(s)<4:return int(np.argmax(s))
    power=np.convolve(s,[.12,.23,.30,.23,.12] if len(s)>=5 else [.22,.56,.22],'same')
    # A weak aspirated onset belongs to the following vowel. Once a stressed
    # vowel subsides, a louder second laugh should not pull its anchor along.
    high=power.max()*.35
    top=0
    supported=np.convolve((s>=threshold).astype(int),[1,1,1],'same')>=2
    if supported.any():
        power[~supported]=0
        high=power.max()*.35
    for j,v in enumerate(power):
        if v>power[top]:top=j
        if power[top]>=high and j>=top+3 and v<.42*power[top]:break
    return top if s[top]>=threshold else int(np.argmax(s[:top+1]))

def measure(clip,audio,rms,threshold):
    """Indices are measured inside accepted spans after trimming, gaps and prosody shaping."""
    timeline=getattr(audio,'cue_timeline',None)
    if not timeline or np.size(audio)<len(clip.audio):return []
    first=round(clip.lead*clip.rate/clip.step)
    ms=1000*clip.step/clip.rate
    out=[]
    last=0
    for text,mood,a,b in timeline:
        if not last<=a<b<=np.size(audio) or a>=len(clip.audio):return []
        last=b
        # Include partially voiced boundary frames, even after Clip shortens
        # a quiet tail. Never count a boundary frame twice.
        lo=max(out[-1][6] if out else 0,a//clip.step)
        hi=min(len(rms),(b+clip.step-1)//clip.step)
        s=rms[lo:hi]
        active=np.flatnonzero(s>=threshold)
        if not len(active):return []
        # Weight the first stressed syllable, without letting a stop release set the peak.
        onset=lo+int(active[0])
        end=lo+1+int(active[-1])
        short=rms[onset:min(end,onset+55)]
        peak=onset+_stroke(short,threshold)
        at=lambda f:max(0,min(clip.length,round((f-first)*ms)))
        out.append((text,mood,at(onset),at(peak),at(end),lo,hi))
    return out

def local_mouth(clip,rms,threshold,mandarin,aligned):
    # Keep forced phone timing for speech when available. Confine laughter and breaths
    # to their own voiced frames, so a word aligner cannot stretch them over the next word.
    n=lambda t:len(re.sub(r'[\W_]','',t))
    if n(clip.text)!=sum(n(x[0]) for x in clip.reactions):return None
    frames=['N']*len(rms)
    marks=[]
    step=clip.step/clip.rate
    for text,mood,at,peak,end,a,b in clip.reactions:
        sub=[]; count=n(text)
        bounds=None
        if not mood and aligned is not None and len(aligned)==n(clip.text):
            bounds=np.asarray(aligned[len(marks):len(marks)+count],dtype=float).copy()
            # _mandarin compares with the full local RMS window, including
            # the lead-in. Word marks themselves are relative to speech onset.
            if not len(bounds) or abs(bounds[0,0]-at)>90 or bounds[-1,0]>end:bounds=None
            else:bounds-=round(1000*(a*step-clip.lead))
        shape=mandarin(text,rms[a:b],threshold,step,sub,bounds)
        if not shape and mood and count==1:
            # An extended interjection may exceed the ordinary syllable cap.
            idx=rms[a:b]>=threshold
            vowel='N' if vc.key(text) in ('嗯','唔','哼') else 'I' if vc.key(text)=='咦' else 'E'
            shape=np.where(idx,vowel,'N').tolist()
            sub=[0]
        if not shape or len(shape)!=b-a or len(sub)!=count:return None
        frames[a:b]=shape
        marks.extend(at+i for i in sub)
    if len(marks)>1 and any(b<=a for a,b in zip(marks,marks[1:])):return None
    clip.marks[:]=marks
    clip.alignment='cue+speech'
    return frames


def _choose(cat,ms,prev,user,body):
    import performance as pf
    tone,face,pool,energy,smile=_TABLE[cat]
    # Reserve covered-mouth poses for post-speech. Pick an open mouth for speech itself.
    if cat=='欢笑':pool=(616,608)
    if cat=='害羞' and ms<2550:pool=(608,602)
    if cat=='揭晓' and ms<3000:pool=(82,29)
    if cat=='认真' and ms<3000:pool=(82,144)
    if cat in ('失落','悲伤') and ms<3000:pool=(6,117) if cat=='失落' else (117,6)
    if cat=='欣喜' and ms<1350:pool=(13,99)
    if cat=='急切' and ms<2450:pool=(149,68)
    if cat=='意外' and ms<4185:pool=(59,223)
    if cat=='急切' and not re.search('等|停|别|慢|不要|小心|危险|躲|来不及|快回来',body):pool=(68,41)
    if cat in ('微恼','傲娇') and ms<2300:pool=(149,49)
    if cat=='俏皮' and ms>=1800:pool=(608,616)
    if cat=='听声' and ms<4185:pool=(223,175)
    # In the user's text "我都脸红了" describes the user. In the spoken
    # line the same words are the actor's own reaction. Retain user vetoes.
    spoken=body
    if cat=='害羞':
        spoken=re.sub(r'我(?:有点|都|才是|觉得自己|现在|已经|自己|在)(?=.{0,3}(?:害羞|脸红|不好意思))','',spoken)
        spoken=re.sub(r'(?:别|不用|不要)(?:再)?夸我','',spoken)
    allowed=[k for k in pool if k in pf.SPEECH_IDS and not pf.forbidden(k,user) and not pf.conflicts(k,spoken)]
    # Prefer an in-speech variant over deferring a gesture merely for variety.
    # Never replace a short sneeze, yawn or thoughtful pause by another action.
    if cat in ('欣喜','疑惑','听声','敲门','欢笑','问候','呼叫','赞同','急切'):
        allowed=[k for k in allowed if _phase(k,ms)==1] or allowed
    fresh=[k for k in allowed if k not in prev[-2:]]
    if cat in ('欣喜','疑惑') and allowed and allowed[0] not in prev[-1:]:return allowed[0]
    return next(iter(fresh or allowed),0)

def _phase(key,ms):
    if not key:return 1
    if key in (5,7,11,62,114,124):return 2
    # SpeechDirector allows a natural release for 13/223 after 1000 ms of
    # speech. Leave 30 ms for delivery. Hand contacts need their full reach.
    floor={13:1030,223:1030,148:610,149:650,40:1420,41:1160,68:1480,
           616:1190,608:1410,117:4380,175:4185,147:1550,178:2360,
           136:2700,602:2370,59:1380,222:1860,99:1190,144:2650,
           29:2600,24:2700,82:1430,6:1340,28:2370,49:1530}
    return 1 if ms>=floor.get(key,1550) else 2

def _suffix(text,content):
    n=lambda v:re.sub(r'[\W_]','',v)
    tail=n(content)
    chars=list(re.finditer(r'\w',text))
    if tail and n(text).endswith(tail) and len(chars)>=len(tail):return text[chars[-len(tail)].start():]
    return ''

def _change(plan,ms,tail,beat,face,pick=0):
    for k in list(plan):
        if k.startswith(('change','final')):del plan[k]
    plan.update(changeMs=ms,changePick=pick,changeText=tail,changeBeat=beat,
                changeFace=face,changeVoiceFace=face+1,changeHold=False,changeLimit=1)

_AFFECT={
    '担忧':1,'安慰':1,'亲昵':1,'释然':1,'害羞':1,'赞同':1,
    '欣喜':2,'欢笑':2,'俏皮':2,'浅笑':2,'愉快':2,'问候':2,'模仿':2,'拍照':2,
    '微恼':3,'急切':3,'失落':4,'悲伤':4,'痛':4,'疼痛':4,
    '疑惑':5,'听声':5,'敲门':5,'思索':5,
    '惊喜':6,'意外':6,'惊恐':6,'揭晓':6,'喷嚏':6,
}

def _track(cues):
    # Unity accepts seven non-overlapping spans of at least 150 ms. A run
    # of related syllables can share one blend, never a gap occupied by words.
    track=[]
    previous=-2
    for j,cat,a,_,z,_ in cues:
        label=_AFFECT.get(cat,0)
        strength=max(43,_TABLE[cat][3])
        if track and j==previous+1 and track[-1][2]==label and a-track[-1][1]<=260:
            track[-1][1]=z
            track[-1][3]=max(track[-1][3],strength)
        else:track.append([a,z,label,strength])
        previous=j
    return [x for x in track if x[1]-x[0]>=150][:7]

def _setup(text,user,expr):
    from voice_act import identify,BEAT,KIND
    face=identify(text,'',user)
    if re.search('别急|别怕|慢慢来|没关系|不用怕',text):return 57,'安慰轻'
    if re.search('吓|怕|差点|以为.{0,5}丢|担心|急坏',text):face=0 if '吓' in text else 83
    elif re.search('没听懂|没看清|不知道|没听清',text):face=75
    elif face is None or face==expr:face=38
    return face,BEAT.get(KIND.get(face),'平静轻')

def _onset_lead(plan,index):
    # Let an utterance-initial exclamation breathe. Never insert a mid-sentence gap.
    old=int(plan.get("leadMs") or 0)
    if index or plan.get("phase")!=1 or not plan.get("reaction"):
        return old
    target={59:350,616:340,223:305,13:235}.get(plan.get("pick"))
    peak=plan.get("anchorMs") or 0
    if not target or not 0<peak<=245 or 0<(plan.get("changeMs") or 0)<950:
        return old
    return max(old,min(190,10*round((target-peak)/10)))


def apply(turn,clip,index,plan,original,recent):
    """Late binding after ordinary planning. Do not invent a second body motion on a short line."""
    import performance as pf
    from voice_act import literal,identify,KIND,BEAT
    spans=getattr(clip,'reactions',())
    if not spans or not turn.enabled or (plan or {}).get('quiet'):return plan
    user=turn.user_text or ''
    if (_SKIP.search(user) or literal(user) or vc._PROTECTED.search(user+clip.text) or
        pf.wants_quiet(user) or pf.avoid_contact(user,clip.text) or _DIALOG.search(clip.text)
        or re.search('动作编号|先做|先跳|给我挥手|先挥|点个头|摇个头|先鞠躬|边.{1,6}边说',user)):return plan
    cues=[]
    for i,(t,mood,start,peak,end,_,_) in enumerate(spans):
        if not mood:continue
        stop=next((j for j in range(i+1,len(spans)) if spans[j][1]),len(spans))
        body=''.join(q[0] for q in spans[i+1:min(i+3,stop)])
        cat=category(t,mood,body,original if not i else '')
        tone,face,pool,energy,smile=_TABLE[cat]
        if (pf.setback(user) or _BAD.search(body+user)) and smile>=40 and cat not in ('赞同',):continue
        cues.append((i,cat,start,peak,end,body))
    if not cues:return plan
    length=clip.length
    i,cat,start,peak,end,body=cues[0]
    beat,face,pool,e,s=_TABLE[cat]
    out=dict(plan or dict(beat=original or '平静轻',pick=0,expression=38,phase=1,hold=False,leadMs=0))
    # Only the first performed cue can claim the onset. An interior one never
    # moves the preceding phrase or sends the hand up while an earlier word is playing.
    for k in list(out):
        if k.startswith(('change','final')) or k in ('gesture','emotionTrack','anchorMs','stressMs','stressNextMs'):del out[k]
    if i:
        # The global planner can nominate the payoff on the first word,
        # including when the actual reaction is too close to either edge
        # for Unity's portrait transition. Only keep a compatible setup.
        setup=''.join(x[0] for x in spans[:i])
        startface,tone=_setup(setup,user,face)
        key=out['pick']
        if (out['phase']!=1 or key not in pf.groups[tone[:2]][0] or key in pool
            or _phase(key,start)!=1 or pf.forbidden(key,user) or pf.conflicts(key,setup)):key=0
        out.update(voiceFace=startface+1,expression=startface,beat=tone,
                   pick=key,phase=1,leadMs=0,anchorMs=spans[0][3] if key else 0,hold=False,loopLimit=1)
    else:
        # Segment() includes the existing preparation in its motion budget.
        # Quantize that lead to the same 10 ms frames as stage_clip, keeping
        # the accent itself relative to the first audible frame.
        prep=min(100,max(0,120-peak))
        key=_choose(cat,length+prep,recent,user,body)
        if not key:return plan
        if cat in ('欣喜','欢笑','俏皮') and re.search('别笑|别跳|别庆祝|不要笑|不要跳|不要庆祝',user):return plan
        phase=_phase(key,length+prep)
        conflict=next((a for _,c,a,*_ in cues[1:] if _TABLE[c][1]!=face),None)
        if (phase==2 and index+1<len(getattr(turn,'beats',()))) or (
            conflict is not None and _phase(key,conflict)!=1):key=0;phase=1
        lead=0 if phase==2 or not key else prep
        out.update(beat=beat,expression=face,voiceFace=face+1,pick=key,phase=phase,
                   anchorMs=peak if phase==1 else 0,hold=False,leadMs=lead,loopLimit=1)
        if key in (40,41,59,136,178,49,147) and phase==1 and length>3550 and conflict is None:
            limit=pf.loop_limit(key,beat,clip.text,length,True)
            out.update(hold=limit>1,loopLimit=min(limit,2))
        # A joke turning serious or a fright resolving into relief should not
        # leave a grin or a startled face over the entire rest of the sentence.
        if phase==1:
            for j,(t,kind,at,*_) in enumerate(spans[1:],1):
                if kind:continue
                if not 1050<=at<=length-1050:continue
                nextface=identify(t,original,user)
                if re.search('认真|正经|说正事|别闹|严肃',t):nextface=58
                elif re.search('没事了|没事就好|还好|放心了|吓死我了',t):nextface=63
                elif re.search('可惜|失望|难过|没赶上',t):nextface=51
                elif re.search('成功啦|太棒了|太好了',t):nextface=28
                if nextface is None or nextface==face or nextface not in KIND:continue
                if KIND[nextface] in ('平叙','浅笑','愉快') or (nextface in (29,28,34,35) and s>=50):continue
                tail=_suffix(clip.text,''.join(a[0] for a in spans[j:]))
                if not tail:continue
                tone=BEAT.get(KIND[nextface],_TABLE.get(KIND[nextface],('平静轻',))[0])
                out.update(hold=False,loopLimit=1)
                _change(out,at,tail,tone,nextface)
                break
    changes=cues if i else cues[1:]
    for j,follow,at,top,stop,rest in changes:
        if not i and _TABLE[follow][1]==face:continue
        if not 1050<=at<=length-1050:continue
        tail=_suffix(clip.text,''.join(a[0] for a in spans[j:]))
        if not tail:continue
        tone,expr,*_=_TABLE[follow]
        if out['phase']!=1:continue
        # A second gesture only owns the time until the next conflicting
        # cue. Reserving the rest of the line can make a laugh span a sigh.
        until=next((a for n,c,a,*_ in cues if n>j and _TABLE[c][1]!=expr),length)
        room=until-at
        second=_choose(follow,room,recent+[out['pick']],user,rest)
        if (at<2450 or room<1750 or second==out['pick'] or _phase(second,room)!=1
            or _phase(out['pick'],at)!=1 or out['pick'] in (117,136,178,147,175,144,24,29,608)):second=0
        if i and not second:
            # A short setup and its payoff share one complete action. Delay
            # the main stroke, not the sound. Do not celebrate the setup.
            k=_choose(follow,room,recent,user,rest)
            reserve={59:2750,68:2790,82:2750}
            if k and _phase(k,room)==1 and room>=reserve.get(k,0) and k in (13,223,59,68,41,148,149,99,222,82,616):
                out.update(pick=k,anchorMs=top,hold=False,loopLimit=1)
            elif follow=='释然' and out.get('voiceFace') in (1,84):
                out.update(pick=68 if length>=2450 and not pf.forbidden(68,user) else 0,anchorMs=spans[0][3],hold=False,loopLimit=1)
            elif follow=='思索' and startface==75 and length>=2450 and not pf.forbidden(178,user):
                out.update(pick=178,anchorMs=spans[0][3],hold=False,loopLimit=1)
            elif follow=='揭晓' and '许个愿' in setup and not pf.forbidden(59,user):
                out.update(pick=59,anchorMs=spans[0][3],hold=False,loopLimit=1)
            elif out['pick'] in pool:out.update(pick=0,anchorMs=0,hold=False,loopLimit=1)
        if second:
            if i and follow=='疑惑' and re.search('没听懂|没听清|没看清|不理解',setup) and not pf.forbidden(6,user):
                out.update(pick=6,hold=False,loopLimit=1)
        _change(out,at,tail,tone,expr,second)
        # The first and second vocal accents share the PCM origin, not
        # a single slot. _change clears stale keys, so write this last.
        if second:out['changeAnchorMs']=top
        break
    accents=[]
    for j,c,a,b,z,_ in cues:
        _,_,_,energy,smile=_TABLE[c]
        if not accents or b-accents[-1][0]>=600:accents.append([int(b),energy,smile])
    for old in (plan or {}).get('faceCues',()):
        if (len(old)==3 and any(not m and a<=old[0]<z for _,m,a,_,z,*_ in spans)
            and all(abs(old[0]-x[0])>=600 for x in accents)):accents.append(list(map(int,old)))
    # One recorded exclamation, no trailing narration. The player can
    # start its mouth-safe gesture on the sound and let only the release
    # continue. Keep phase 2 as a safe fallback for an older player.
    if (not i and len(cues)==1 and not body.strip() and out['phase']==2
            and index+1>=len(getattr(turn,'beats',())) and 0<=start<=160
            and out['pick'] in (13,41,49,59,68,82,99,148,149,208,222,223,608,616)):
        out['pickupMs']=int(peak)
    out.update(reaction=True,faceCues=sorted(accents)[:10],emotionTrack=_track(cues))
    # A short "oh!" belongs to the face. The actual welcome belongs
    # to the arm. Use the recorded cue boundaries, not punctuation estimates.
    if (not i and len(cues)==1 and cat in ('惊喜','意外','欣喜','揭晓')
        and start<=220 and end<=1100 and length>=2650 and out['phase']==1
        and not out.get('changeMs') and len(spans)>1 and not pf.setback(user)
        and not _BAD.search(body+user) and not re.search('别挥|不用挥|不要挥|不想|别笑',user)):
        plans=getattr(turn,'plans',()) or ()
        chosen=plans[index] if index<len(plans) else ()
        wave=chosen[1] if len(chosen)>=4 and chosen[3]==1 and chosen[0].startswith('问候') else 0
        welcome=bool(re.search('欢迎(?:你)?回|好久不见|你(?:终于)?回来|早上好|你好呀|又见面',body))
        eager=bool(re.search('期待|迫不及待|好想知道|想拆开|好想看|快打开',body))
        if welcome and wave in (40,41) and wave not in recent[-2:] and not pf.forbidden(wave,user):
            out.update(pick=wave,beat=chosen[0],anchorMs=spans[1][3],
                       hold=False,loopLimit=1)
        elif (eager and out.get('pick')==608 and length>=3080 and 59 not in recent[-2:]
              and not pf.forbidden(59,user) and pf.compatible(59,body)):
            out.update(pick=59,anchorMs=spans[1][3],hold=False,loopLimit=1)
        if welcome or eager:
            for k,(_,kind,left,top,right,*_) in enumerate(spans[1:],1):
                if kind or right-left<150:continue
                if len(out['emotionTrack'])<7 and (not out['emotionTrack'] or left>=out['emotionTrack'][-1][1]):
                    out['emotionTrack'].append([left,right,2,68 if welcome else 59])
                if all(abs(top-q[0])>=620 for q in out['faceCues']) and len(out['faceCues'])<10:
                    out['faceCues'].append([top,66,54 if welcome else 42])
                if not out.get('changeMs') and 1050<=left<=length-1150:
                    tail=_suffix(clip.text,''.join(q[0] for q in spans[k:]))
                    if tail:_change(out,left,tail,'愉快轻',61 if welcome else 60)
            out['faceCues'].sort()
    # A short interjection is a facial accent. Keep a more specific reply
    # gesture only when its meaning is confirmed in the audible clause.
    if (not i and not index and len(cues)==1 and 0<=start<190 and end<=1250
        and len(spans)>1 and length-end>=1450 and not out.get('changePick')
        and not pf.wants_quiet(user) and not pf.setback(user) and not pf.tentative_result(user)
        and not re.search('别笑|别跳|不要跳|别庆祝|不要庆祝|不用做|别做|别挥|不要挥',user)):
        words=''.join(x[0] for x in spans[1:])
        proposals=getattr(turn,'plans',()) or ()
        first=proposals[0] if proposals else ()
        intent=first[1] if len(first)>1 else 0
        scene=(getattr(turn,'cue_hint',None) or {}).get('primary',0)
        candidate=0
        if cat in ('惊喜','意外','欣喜','揭晓','问候'):
            if re.search('欢迎.{0,2}回来|好久不见|你终于回来了|久等啦',words) and scene in (40,41):
                candidate=scene
            elif (intent==7 and re.search('你.{0,10}(困|打呵欠|哈欠|眼皮|睡觉|休息)',user)
                  and re.search('我.{0,8}(有点困|犯困|困了)|眼皮.{0,8}(沉|打架)|困得|睁不开|瞌睡',words)
                  and not re.search('没困|不困|毫无睡意|精神.{0,2}(好|足)|我不累|我没累',words)):candidate=7
            elif intent==12 and re.search('谢|感激|费心|辛苦你',words):candidate=12
            elif intent==114 and re.search('抓个正着|发现|识破|被你|露馅|不好意思|瞒不过',words):candidate=114
            elif intent==142 and re.search('错了|记错|搞错|弄反|原来是|对不起|抱歉|不好意思',words):candidate=142
            elif intent==208 and pf.encourage(user) and re.search('加油|一定|相信|勇敢|鼓劲|稳住|舞台|冲呀',words):candidate=208
            elif intent==222 and re.search('恭喜|祝贺|太厉害|真棒|做到了|成功了',words) and not pf.pending_result(user):candidate=222
        elif cat in ('欢笑','俏皮','浅笑') and intent in (5,62) and not _BAD.search(words+user):
            if re.search('偷笑|憋笑|忍不住笑|好笑|可爱|逗|小猫|玩笑|糗|忍得住',user+words):candidate=intent
        floor={40:2950,41:1970,12:2530,142:2820,208:2130,222:2220}
        deferred=candidate in (5,7,62,114) or (candidate==142 and length<4520)
        if (candidate and candidate not in recent[-2:] and length>=floor.get(candidate,1950)
            and (not deferred or len(getattr(turn,'beats',()))<=1)
            and pf.compatible(candidate,words) and not pf.forbidden(candidate,user)
            and not pf.conflicts(candidate,user) and not pf.conflicts(candidate,words)
            and not (candidate==222 and re.search(r'(?:还没|尚未|还在等|等着).{0,6}(?:结果|公布|名单|通知|揭晓|确定)|不(?:能|该|急着|说)?恭喜|恭喜.{0,4}太早|(?:没|没有|尚未|还未)(?:成功|做到|通过|获奖)',words))):
            out.update(pick=candidate,phase=2 if deferred else 1,leadMs=0,
                       anchorMs=0 if deferred else min(length-400,spans[1][3]),
                       hold=False,loopLimit=1)
            if not out.get('changeMs') and len(first)>2 and candidate==intent and first[2]>=0:
                # The recording leads. Relax out of surprise on a real word.
                at=next((q[2] for q in spans[1:] if 980<=q[2]<=length-1000),0)
                if at and not deferred:
                    tail=_suffix(clip.text,''.join(q[0] for q in spans if q[2]>=at))
                    if tail:_change(out,at,tail,first[0],first[2])
                elif deferred:
                    out.update(beat=first[0],expression=first[2],voiceFace=first[2]+1)
    # Keep the acoustic accent on a short filler, but let a more strongly
    # grounded phrase own the body, with the original timing and release.
    if not i and len(cues)==1 and plan and plan.get('pick')!=out.get('pick'):
        from everyday_direction import response_gesture
        if response_gesture(plan,turn,clip,index,recent):
            base=dict(plan,reaction=True)
            if not pf.setback(user) and not _BAD.search(user+body):
                base.update(faceCues=out['faceCues'],emotionTrack=out['emotionTrack'])
            pf.recent[:]=(recent+[base[k] for k in ('pick','changePick','finalPick') if base.get(k)])[-10:]
            return base
    pf.recent[:]=(recent+[out[k] for k in ('pick','changePick','finalPick') if out.get(k)])[-10:]
    out['leadMs']=_onset_lead(out,index)
    return out
