"""Utterance and clause readings shared by the voice, portrait and gesture clocks.
Only the bundled BGE encoder and dialogue head are used, never a generation call.
"""
import functools
import re
import numpy as np
from pathlib import Path

# Actor directions for the local semantic index. Rebuild via bake() when changed.
SCENES={
 '失落':'被朋友欺骗了好伤心|满心欢喜推开门却没人在等我|房间里冷冷清清的一个人也没有|越想越委屈忍不住掉泪|独自一人等到天黑也没等来他|努力了这么久最后还是落选了|忍着眼泪装作坚强|这一刻只剩下失望和孤单|鼓起勇气却遭到了拒绝',
 '释然':'总算可以安心了|不再感到恐惧和紧张|心里的石头终于落地了|好险啊幸好没事|终于能放松下来长舒一口气|放心了这次没有危险了|虚惊一场还好赶上了|我已经不害怕了|我们终于安全地回到了家',
 '担忧':'心里七上八下紧张得发抖|着急地在原地走来走去|会不会发生什么不好的事情|可是他始终没有出现|我怕考不好给大家添麻烦|我以为自己失败了|被大雨困住了不知道怎么办|害怕找不到回家的路',
 '欣喜':'得到了一等奖他兴奋地欢呼|意外收到了一份生日礼物|朋友们出现了大家笑得好开心|我替你高兴祝贺你|朋友们一起祝他生日快乐|看到他来了就开心地笑了|真没想到我居然做到了|终于如愿以偿真是太好了',
 '安慰':'别着急慢慢说我在听|有什么事可以和我说|不用自责我会一直陪你|没关系我来帮你|想给你一个温暖的拥抱|伸手轻轻拍了拍他的肩膀',
 '平叙':'来听一个小故事吧|这里有一只可爱的小狐狸|他在路边走了一会儿|首先我们把题目看一遍|他拿起杯子喝了一口水|我们可以从头开始|接下来介绍第二个方法',
}
# Current voice contour, dialogue beat, portrait, eight-way emotion head.
MAP={'失落':('难过轻',51,4),'释然':('安慰轻',63,1),'担忧':('担忧轻',83,4),
     '欣喜':('愉快轻',61,2),'安慰':('安慰轻',60,1),'期待':('愉快轻',60,2),
     '克制':('平静轻',60,0),'惊疑':('惊讶轻',74,6),'思索':('思考轻',76,0)}
SOUND={'克制':'平叙','惊疑':'好奇','期待':'欣喜','思索':'认真','宽心':'释然'}
MAP['宽心']=('愉快轻',60,1)
SCENES['欣喜']+='|拿到心仪学校的录取通知书|获颁奖牌的那一刻太幸福了|能和你重逢真好|顺利通过了一直担心的考试|付出总算有了回报'
SCENES['失落']+='|成绩公布时发现榜上没有自己|我嘴上说没事其实很受伤|白白期待了这么久|盼了很久的约定落空了'
SCENES['释然']+='|发现东西就在身边没有丢|原来是个误会|最难的一关总算过去了|松了一口气悬着的心终于放下了'
SCENES['担忧']+='|我担心自己把东西弄丢了|心都快跳出来了|她怕站在台上讲不出话来|想到明天的考试就睡不着'
INDEX=Path(__file__).with_name('arc_zh.npz')
def bake():
    from emotion_flow import _model
    enc=_model()[0]
    pairs=[(kind,t) for kind,lines in SCENES.items() for t in lines.split('|')]
    np.savez_compressed(INDEX,labels=[k for k,t in pairs],vectors=np.stack([enc.vector(t) for k,t in pairs]))
@functools.lru_cache(1)
def index():
    with np.load(INDEX,allow_pickle=False) as d:
        vec=d['vectors']
        return [(k,vec[d['labels']==k]) for k in SCENES]
def nearest(text):
    from emotion_flow import _model
    model=_model()
    if model is None:return '',0.,0.,0,0.
    enc,w,b=model
    q=enc.vector(text)
    logits=w@q+b
    p=np.exp(logits-logits.max());p/=p.sum()
    k=int(p.argmax())
    ranks=[]
    for name,examples in index():
        match=sorted(examples@q)
        ranks.append((.76*match[-1]+.24*match[-2],name))
    ranks.sort(reverse=True)
    return ranks[0][1],float(ranks[0][0]),float(ranks[0][0]-ranks[1][0]),k,float(p[k])

SKIP=re.compile('复述|照读|跟读|逐字|原样念|念一遍|只动嘴|跟我读|翻译|读出来|怎么读|造句|例句|不要做动作|别做动作')
TURN=re.compile('然而|可是|没想到|以为|却|但[是我他她它这最]|结果|原来|后来|终于|总算|好在|还好|幸好|竟然|居然|反而|才知道|最后')
JOY_TEARS=re.compile('喜极而泣|(?:开心|感动|高兴|激动|幸福)(?:得|到|的).{0,8}(?:泪|哭)|含着(?:幸福|喜悦)的泪')
AVOIDED=re.compile('(?:并没(?:有)?|没(?:有)?|并未|并非|根本没|幸好没)(?:真的|再|再次)?(?:被骗|上当|受骗|落选|输掉|失败|迟到)(?!才怪)')
HYPOTHETICAL=re.compile('要是|假如|万一|如果|说不定|没准|也许|会不会|是不是|要不要|能不能|倘若|才怪')

def semantic(t):
    try:
        name,score,margin,k,p=nearest(t)
    except (OSError,ValueError,RuntimeError,KeyError,ImportError,TypeError):
        return ''
    if name not in MAP:return ''
    agree=k==MAP[name][2] and p>.55
    if name=='释然' and re.search('害怕|紧张|怕你|担心',t) and not re.search('不怕|不再|不担心|不用|没事|终于|放松|还好',t):return ''
    if score>=(.65 if agree else .72) and margin>=(.03 if agree else .055):return name
    if score>=.665 and margin>.095 and name in ('失落','担忧','欣喜'):return name
    return ''

def interpret(text):
    t=text.strip(' ，、。？！,!?；…')
    if len(t)<3:return ''
    if JOY_TEARS.search(t):return '欣喜'
    if AVOIDED.search(t):return '释然'
    if HYPOTHETICAL.search(t):return ''
    # Negation and resolution have scope over the emotion word that follows.
    if re.search('并非不|不是不|没法不|别说|如果|假如|要是|是不是|会不会|也许|未必|并没有|开心得.*泪|喜极而泣',t):return ''
    if re.search('不再(?:那么)?(?:怕|害怕|紧张|担心)|再也不(?:怕|害怕)|(?:松了?|松下|舒了?)(?:一口|口)气|放下心|总算.*(?:放松|放下|安心|熬过)|虚惊一场|如释重负',t):return '释然'
    if re.search('别(?:害怕|难过|担心|紧张|这么苛责)|我陪你|我在呢|没关系.*(?:听|陪|在呢)|心疼',t):return '安慰'
    if re.search('(?:通过|考上|考过|及格|过关|获奖|入选)了|(?:得了|拿下|赢得|收获|捧回|夺得|获得|拿到|收到).{0,8}(?:冠军|奖|金牌|录取|第一|好消息)|真(?:高兴|开心)|太棒了',t) and not re.search('没有|没能|未能|并未|没|不是|不及格|失败|可惜|[不没](?:通过|获奖|考上)',t):return '欣喜'
    if re.search('庆祝|喜极而泣|惊喜',t) and not re.search('不要|不必|不用|并不|哪里|别|谈不上|不想|没有|不是|称不上|没什么',t):return '欣喜'
    if re.search('擦干|擦去|抹去|止住|破涕为笑|眼泪.*(?:停了|止住)|不再哭',t):return '释然'
    if re.search('不难过|没哭|不伤心|不是.*错|不再失望|不再孤单|不能放弃|不认输|不要放弃',t):return ''
    if re.search('难过|落选了|失望|失落|错过了|没及格|没通过|没能通过',t) and not re.search('没(?:有)?(?:那么)?(?:难过|失落|失望)|不(?:会|再|要)?(?:难过|失望|失落)|别(?:难过|失望)',t):return '失落'
    if re.search('空无一人|人去楼空|(?:上当|被骗|受骗)(?:了|啦|过|$)|(?:眼泪|泪水).{0,5}(?:掉|落|流|涌)|泪流满面|泣不成声|没等到|终究没|白忙|扑了个空',t):return '失落'
    if re.search('(?:祝|生日).*快乐|暖暖的|开心得|太好了|拿到.{0,4}等奖|拿了第一|笑开了花|(?:收到|准备|送给|给了).{0,9}惊喜',t):return '欣喜'
    if re.search('急得|紧张得|吓得|以为.{0,9}(?:失败|完了|搞砸|来不了|失约)',t):return '担忧'
    return semantic(t)
def blocked(text,user=''):
    return bool(SKIP.search(user) or re.search('“|”|「|」|例如|比如|这个词|的意思|翻译|怎么说|例子|才怪|反义词',text))

_RESOLVED=re.compile('找到了|找到啦|失而复得|心里踏实|放心了|放心啦|有惊无险|没事了|平安了|终于.{0,6}松开|总算.{0,4}安心|松了口气')
_LOOKBACK=re.compile('(?:刚才|方才|刚刚|先前|之前|当时|原先|那会儿).{0,10}(?:担心|以为|找不到|害怕|焦急|紧张|急得|吓坏|吓了)')

def recollection(text):
    # Once the outcome is known, an aside about an earlier scare does
    # not retroactively change the speaker's opening pose or pitch.
    previous=_LOOKBACK.search(text)
    if not previous or not _RESOLVED.search(text[:previous.start()]):return None
    if re.search('可是现在|现在又|仍然|还是很|没想到又|又出|依旧|再次',text[previous.end():]):return None
    return previous.start()

# This cache only holds bounded fragments of the current local session.
@functools.lru_cache(96)
def arc(text):
    if not text or len(text)>180 or blocked(text) or HYPOTHETICAL.search(text):return ()
    chunks=[(m.start(),m.group()) for m in re.finditer(r'[^，,。！？；!?;…]+',text) if m.group().strip()]
    if len(chunks)<2 or len(chunks)>7:return ()
    memory=recollection(text)
    if memory is not None:
        start,last=chunks[-1]
        if start>memory and interpret(last)=='释然':return ('宽心','释然',start)
        return ()
    # Let independent model readings nominate a turn even without a conjunction.
    explicit=bool(TURN.search(text) or re.search('泪|没关系|放松|赢了|笑着|松口气|紧张|原以为|不怕|担心|失望|难过|眼睛一亮|别怕|温暖|安慰|拿到|祝贺|吓坏|庆祝|心疼',text))
    if not explicit and not semantic(chunks[0][1]):return ()
    best=()
    for j,(start,t) in enumerate(chunks[1:],1):
        tail=interpret(t) if explicit else semantic(t)
        left=text[:start].strip(' ，,。！？；!?;…')
        if len(left)<4:continue
        head=interpret(chunks[0][1])
        misplaced=re.search('以为.*(?:丢了|不见|忘了带|忘带|弄丢|找不到|落在)',left)
        if misplaced and re.search('(?:结果|原来|没想到|幸好|其实).{0,8}(?:就在|还在|一直在|找到了|没丢|找回)',t):
            head,tail='担忧','释然'
        if not tail:continue
        if tail=='失落':
            if AVOIDED.search(t) or JOY_TEARS.search(t):continue
            if re.search('强笑|笑着|笑了|没关系|说没事|装作|故作|强颜欢笑',left):head='克制'
            elif re.search('回家|盼着|期待|如愿|兴高采烈|兴冲冲|开开心心|高高兴兴',left):head='期待'
            elif re.search('明白|发现|意识到|才知道|以为',left):head='惊疑'
        elif tail in ('释然','欣喜','安慰'):
            if re.search('紧张|不安|害怕|吓坏|担心|以为.*(?:失败|完了|来不了|赶不上|不来|忘了|忘记|搞砸)|焦急|担忧',left):head='担忧'
            elif re.search('失落|失败|落选|失约|哭了|委屈|伤心|很难过|失望|没及格|没通过',left):head='失落'
            elif re.search('惊讶|吓了一跳|愣住|睁大|哇|真的吗|没想到',left):head='惊疑'
        if (head,tail) not in {('克制','失落'),('期待','失落'),('惊疑','失落'),('欣喜','失落'),('担忧','释然'),('担忧','欣喜'),('担忧','安慰'),('失落','欣喜'),('失落','释然'),('失落','安慰'),('惊疑','欣喜'),('惊疑','释然'),('欣喜','担忧'),('释然','安慰')}:
            continue
        if not best or TURN.search(t):best=(head,tail,start)
    return best

def contour(text,user):
    if blocked(text,user):return ()
    return arc(text)

def story_mood(text):
    if blocked(text):return ''
    if recollection(text) is not None:return '愉快轻'
    if JOY_TEARS.search(text):return '愉快轻'
    if AVOIDED.search(text) and not HYPOTHETICAL.search(text):return '安慰轻'
    result=arc(text)
    if result:return MAP[result[0]][0]
    if re.search('睡着|闭上.*眼|睡得|入睡|呼噜声|梦乡|好梦|睡熟|晚安',text):return ''
    if re.search('松口气|不再害怕|再也不怕|放心了|舒了口气|松了口气|急得|被骗|擦干眼泪|终于|总算|失望|生日快乐|失约|害怕|盼着|落选|小心翼翼|很孤独|迫不及待|失落|惊喜|回到家|找不到|暖暖的',text):
        t=re.sub('^.*[，,](?=.{5,}$)','',text)
        mood=interpret(t) or interpret(text)
        return MAP[mood][0] if mood else ''
    return ''

def narrative_beat(original,candidate,cues,clip,turn):
    if (original[:2]!='平静' or candidate[:2] not in ('愉快','好奇','惊讶','难过')
        or getattr(turn,'narration','')!='story' or not cues or blocked(clip.text)
        or arc(clip.text) or HYPOTHETICAL.search(clip.text)):
        return original
    start,end,kind,confidence=cues[0]
    expected={'愉快':2,'难过':4,'好奇':5,'惊讶':6}[candidate[:2]]
    if start or end<min(clip.length*.55,1450) or kind!=expected or confidence<87:
        return original
    if kind==4 and (AVOIDED.search(clip.text) or JOY_TEARS.search(clip.text)
                    or re.search('安心|放心|松了口气|没事了',clip.text)):return original
    return candidate[:2]+'轻'

# Align the settling point to a syllable nucleus, not to the next start:
# a pause between syllables does not make the first vowel last longer.
def stresses(clip,plan):
    ends=getattr(clip,'syllable_ends',())
    marks=getattr(clip,'marks',())
    if len(ends)!=len(marks) or not len(ends):return
    offset=round(clip.lead*100)
    for key in ('stressMs','stressNextMs'):
        at=plan.get(key,0)
        if not at or at==plan.get('anchorMs'):continue
        j=int(np.searchsorted(marks,at,side='right'))-1
        if j<0:continue
        a=int(marks[j])
        b=min(int(ends[j]),a+330,marks[j+1] if j+1<len(marks) else clip.length)
        if b-a<75:continue
        levels=clip.level[offset+round(a/10):offset+round(b/10)]
        if len(levels)<6 or max(levels)<.065:continue
        sm=np.convolve(levels,[.18,.28,.32,.22],mode='valid')
        focus=a+int(10*(1.5+np.average(np.arange(len(sm)),weights=sm**2+.00001)))
        new=int(at+np.clip(.65*(focus-at),-54,54))
        if 380<=new<=clip.length-540 and (key!='stressNextMs' or new-plan.get('stressMs',0)>=1660):
            plan[key]=new

# Work in syllable time. Only a real clause boundary can schedule hands.
_SUPPORT=re.compile(r'(?:先)?(?:别(?:太|再)?(?:慌|怕|紧张|着急|担心|自责)|不(?:用|必|要)(?:太)?(?:慌|怕|担心|紧张|着急)|没关系|放轻松|慢慢来)')
_ADVICE=re.compile(r'先.{0,14}(?:呼吸|试|想|看|把|做|放|说|写|数)|不妨|试着|试试|可以先|办法|小技巧|接下来|第一步')
_TURN=re.compile(r'(?:其实|你看|要知道|这说明|然后|接下来|再把|再试|哪怕|即使|就算|比如|这样一来)')
_BAD=re.compile('但我|可是我|其实我|仍然|依旧|我很难过|还是怕|忍不住哭|我也怕|做不到|没办法|受不了|失败了|没能|没拿到|丢了')
_WIN=re.compile(r'(?:拿|获|得|获得)(?:到|了)?(?:奖|第[一二三]|[一二三特]等奖|冠)|赢了|通过了|成功了|夺冠|入选了')
_RELAX=re.compile('松(?:了|下)?(?:一)?口气|放心了|踏实了|安心了|不用再担心|终于能放松')
# Keep denial, other people's outcomes and rhetorical questions out
# of the positive override. Let the existing model handle ambiguity.
_SETBACK=re.compile('落选|没选上|遗憾|未通过|没通过|未入选|没入选|淘汰|输了|输掉|没(?:有)?(?:获|得|拿到)奖|失利|替你难过|为你难过|没考上|没中|无缘|错过了')
_OTHER=re.compile('(?:获奖|拿(?:到|了)?(?:奖|第[一二三]|[一二三特]等奖)|得(?:到|了)?(?:奖|第[一二三]|[一二三特]等奖)|赢|入选|夺冠)(?:了)?的(?:却|居然|又|竟然)?(?:不是我|是别人|是[他她])|(?:别人|[他她]们?|对方|同学|同事|朋友|队友)(?:却|都|又|也|终于|竟然|真的)?(?:获奖|得奖|拿到|拿了|赢了|夺冠|入选|通过了)')
_UNCERTAIN=re.compile('你以为|怎么(?:可能|能|会)|哪能|难道|谁说|凭什么|才怪|并没|根本没|不放心|未必|还不能|没法|不能|没有|没能|无法|还没|并不|不可能|假如|如果|要是|万一|能不能|会不会|等.{0,15}(?:再|才|就|能)|希望.{0,8}能')
_PRAISE=re.compile('灵感|创意|惊喜|了不起|真棒|厉害|优秀|精彩|太棒|出色')

def spoken_support(plan,clip,user):
    from performance import compatible,forbidden,minimum,SPEECH_IDS,recent,budget_gestures
    text=clip.text
    if plan.get('changePick') or _BAD.search(text) or _BAD.search(user) or plan.get('beat','')[:2] in ('生气','拒绝','道歉','恼怒','伤心','告别'):return False
    if _SETBACK.search(text) and not AVOIDED.search(text):return False
    parts=list(re.finditer(r'[^，,。！？；!?;…]+',text))
    if not parts:return False
    helper=bool(_SUPPORT.search(text))
    advice=bool(_ADVICE.search(text))
    # An imagined difficulty inside practical advice is not a new sad event.
    if helper and (advice or re.search('能|会|在意|勇气|相信|加油',text)):
        if plan.get('changeBeat','')[:2] in ('难过','伤心','悲伤','担忧','担心','害怕','苦恼') and _SUPPORT.match(plan.get('changeText','')):
            plan.update(changeBeat='安慰轻',changeFace=60,changeVoiceFace=61)
    marks=getattr(clip,'marks',())
    aligned=getattr(clip,'alignment','')=='fa-zh' and len(marks)==len(re.findall(r'\w',text))
    if not aligned or not len(marks):return False
    joy=_PRAISE.search(text)
    if (joy and not plan.get('changeMs') and plan.get('beat','')[:2] in ('好奇','疑惑','平静','惊讶')
        and _WIN.search(user) and not _OTHER.search(user) and not _SETBACK.search(user) and
        not re.search('如果|能不能|想要|万一|要是|没拿|没赢|没获|没得|没通过|未获|未得|未拿|没有|未能|假如|没成功',user+text) and
        not re.search('并不|不算|算不上|谈不上|讽刺|反话|输给|沮丧|难过|不高兴|不开心',text)):
        # A curious question may lead into delight, not another puzzled face.
        pos=joy.start()
        at=int(marks[len(re.findall(r'\w',text[:pos]))])
        if re.match('毕竟|而且|还真|果然|确实|也难怪|所以|难怪|这就|看来',text) and not plan.get('changeMs'):
            plan.update(voiceFace=62,expression=61,emotionTrack=[[0,clip.length,2,73]])
        elif 1260<=at<=clip.length-1250 and not plan.get('changeMs'):
            plan.update(changeMs=at,changeFace=61,changeVoiceFace=62,changeBeat='愉快轻',
                changeText=text[pos:],changePick=0,changeHold=False,changeLimit=0,
                emotionTrack=[[0,at,5,68],[at,clip.length,2,82]])
        elif not plan.get('changeMs'):
            plan.update(voiceFace=62,expression=61,emotionTrack=[[0,clip.length,2,72]])
        return True
    for m in parts[1:]:
        pos=m.start()
        n=len(re.findall(r'\w',text[:pos]))
        if n>=len(marks):continue
        at=int(marks[n]);remaining=clip.length-at
        if at<1350 or remaining<1320:continue
        if (_RELAX.search(m.group()) and re.search('怕|紧张|担心|不安|慌|出汗',text[:pos])
            and not _UNCERTAIN.search(text[pos:])):
            plan.update(expression=60,voiceFace=61,changeMs=at,changeFace=63,changeVoiceFace=64,
                changeBeat='安慰轻',changePick=0,changeText=text[pos:],changeHold=False,changeLimit=0,
                emotionTrack=[[0,at,1,74],[at,clip.length,1,60]])
            return True
        if not (helper and _TURN.match(m.group()) and (advice or re.search('勇气|相信|能做到|加油|没问题|一定能|很棒',text[pos:]))):continue
        if plan.get('changeMs') and not _SUPPORT.match(plan.get('changeText','')):continue
        first=plan.get('pick',0)
        action=0
        if first and at>=max(3300,minimum.get(first,2600)+220) and remaining>=3320:
            choices=(29,31,144,150) if advice else (144,29,31)
            action=next((i for i in choices if i in SPEECH_IDS and i!=first and i not in recent[-3:]
                and remaining>=minimum.get(i,2850)+520 and compatible(i,text[pos:]) and not forbidden(i,user)),0)
        if action and plan.get('anchorMs',0)>at-680:plan['anchorMs']=0
        plan.update(changeMs=at,changeFace=60,changeVoiceFace=61,changeBeat='解释轻' if action else '安慰轻',
            changeText=text[pos:],changePick=action,changeHold=False,changeLimit=1 if action else 0,
            emotionTrack=[[0,at,1,68],[at,clip.length,1 if advice else 2,61]])
        if action:
            budget_gestures(plan,clip)
            recent.append(action);del recent[:-10]
        return True
    return False

def time_arc(plan,turn,clip,story):
    from emotion_flow import _clauses
    from performance import budget_gestures,compatible,forbidden,minimum,SPEECH_IDS,recent
    if plan.get('phase')!=1 or plan.get('finalMs') or plan.get('reaction'):return
    user=getattr(turn,'user_text','')
    if blocked(clip.text,user) or plan.get('quiet'):return
    # A Qwen shortlist is not a second, timed beat. Retain its gesture and
    # let voice/face follow the clause. Two explicit acting plans keep priority.
    if getattr(turn,'phrase_hint',None):
        stresses(clip,plan)
        return
    if not story and _RELAX.search(clip.text) and _UNCERTAIN.search(clip.text):
        stresses(clip,plan)
        return
    if not story and spoken_support(plan,clip,user):
        stresses(clip,plan)
        return
    reading=arc(clip.text)
    if not reading:
        if JOY_TEARS.search(clip.text) and not HYPOTHETICAL.search(clip.text):
            plan.update(expression=61,voiceFace=62,emotionTrack=[[0,clip.length,2,74]])
        elif (story or plan.get('beat','')[:2] in ('平静','安慰','担忧','倾听','无奈','认同')) and not plan.get('changeMs') and not HYPOTHETICAL.search(clip.text) and (AVOIDED.search(clip.text) or re.search('再也不怕|不再害怕|松了?口气|如释重负|松了一口气|虚惊一场',clip.text)):
            plan.update(expression=63,voiceFace=64,emotionTrack=[[0,clip.length,1,61]])
        stresses(clip,plan)
        return
    head,tail,pos=reading
    # A mixed-language estimate is usable only when the existing pause
    # detector independently finds the exact text boundary.
    n=len(re.findall(r'\w',clip.text[:pos]))
    marks=getattr(clip,'marks',())
    measured=getattr(clip,'alignment','')=='fa-zh'
    if measured and 0<n<len(marks) and len(marks)==len(re.findall(r'\w',clip.text)):
        at=int(marks[n])
    else:
        at=next((a for a,b,t in _clauses(clip) if a and clip.text[pos:].startswith(t)),0)
    # A short, fully aligned question (e.g. "真的吗？") can settle on the
    # first stressed syllable of the answer. Keep time for both expressions.
    short=measured and 850<=at<1050 and clip.length-at>=1400 and reading[0]=='惊疑'
    if not short and not 1050<=at<=clip.length-1050:return
    hb,hf,hk=MAP[head];tb,tf,tk=MAP[tail]
    previous=plan.get('changePick',0)
    if previous and abs(plan.get('changeMs',0)-at)>420:return
    if previous and not story and plan.get('changeBeat','')[:2]!=tb[:2]:return
    if head=='克制':hf=60
    if not story and plan.get('beat','')[:2] in ('解释','告别','问候','介绍','感谢','拒绝','道歉'):return
    first=plan.get('pick',0)
    action=previous
    if story and first and not action and measured and at>=3350 and clip.length-at>=2900 and first in (6,28,29,31,38,59,117,144,223):
        # No forced second gesture for a short turn. Only choose compatible
        # existing speaking gestures that leave time for release on both sides.
        options={ '失落':(117,28), '欣喜':(59,144), '安慰':(28,117), '释然':(28,6) }
        if at>=minimum.get(first,2150)+400:
            action=next((k for k in options.get(tail,()) if k in SPEECH_IDS and k!=first
                       and k not in recent[-2:] and compatible(k,clip.text[pos:]) and not forbidden(k,user)
                       and clip.length-at>=minimum.get(k,2450)+390),0)
            if action:recent.append(action);del recent[:-10]
    if plan.get('anchorMs',0)>=at-550:plan['anchorMs']=0
    plan.update(beat=hb,expression=hf,voiceFace=hf+1,
                changeBeat=tb,changeFace=tf,changeVoiceFace=tf+1,
                changeMs=at,changeText=clip.text[pos:],changePick=action,
                emotionTrack=[[0,at,hk,58 if head=='克制' else 72],[at,clip.length,tk,78]])
    if first:budget_gestures(plan,clip)
    if not action:plan.update(changeHold=False,changeLimit=0)
    if 'faceCues' in plan:
        plan['faceCues']=[(t,p,min(smile,18) if head=='克制' and t<at else 0 if tail=='失落' and t>=at-210 else smile)
                          for t,p,smile in plan['faceCues']]
    stresses(clip,plan)


