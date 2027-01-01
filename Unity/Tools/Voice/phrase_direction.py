"""Line-local speech direction. Keep the story, breath and gesture indices aligned."""
import re
from context_director import BEATS, _hint

# Distinguish a quote boundary from a breath within the quote. Keep punctuation
# on the original words, including ellipses and Chinese closing quotation marks.
_BREAK = re.compile(r'(?:[。！？!?；;]+|…{2,}|\.{3,})[”」』’）》】]*')
def count(s):return len(re.findall(r'\w',s))

def breaths(text,limit=42):
    start=0
    for m in list(_BREAK.finditer(text))+[None]:
        stop=m.end() if m else len(text)
        part=text[start:stop]
        start=stop
        if not part:continue
        while len(part)>limit:
            # Avoid a single stranded closing word, including for a long sentence
            # which originally had the last comma near the end of the clip.
            cuts=[m.end() for m in re.finditer('[，、,：: ]',part[:limit]) if m.end()>=9 and count(part[m.end():])>=7]
            target=len(part)/((len(part)+limit-1)//limit)
            split=min(cuts,key=lambda z:abs(z-target)) if cuts else min(limit-3,round(target))
            yield part[:split]
            part=part[split:]
        if part:yield part

def group_lines(text,kind):
    # Keep quotes and tiny reactions with the line they colour. Never split the
    # audio into a separate TTS job just for a blink or an interjection.
    out=[]
    pending=''
    for piece in breaths(text):
        if pending and len(pending)+len(piece)<=46:
            piece=pending+piece;pending=''
        elif pending:
            out.append(pending);pending=''
        if count(piece)<5:pending=piece
        else:out.append(piece)
    if pending:
        if out and len(out[-1])+len(pending)<=46:out[-1]+=pending
        else:out.append(pending)
    return out

_READINGS=(
 ('安慰轻','没关系|(?<!特)别担心|不用怕|不怕了|别怕|我陪|放心吧|安心|安慰|温柔地|轻轻拍'),
 ('难过轻','难过|失落|伤心|哭了|眼泪|孤独|寂寞|委屈|没有朋友|叹了口气|失望|不开心'),
 ('担忧轻','着急|慌了|吓得|发愁|急坏了|害怕|有点怕|不敢|迷了路|迷路|担心|紧张|怕打扰|打扰大家|摔倒|发抖|不见了|找不到|躲了起来|怎么办'),
 ('害羞轻','脸红|害羞|不好意思|红着脸|红了脸'),
 ('惊讶中','突然|大惊失色|一下子|竟然|忽然|吓了一跳|这时|没想到|出乎意料|愣住|一惊|意外'),
 ('好奇轻','好奇|为什么|是谁|什么呢|发现|一看|谁在|想知道|原来|咦|[？?]'),
 ('思考轻','想了想|决定|心想|琢磨|沉思|思索|想起|总觉得|想了好久'),
 ('激动中','终于成功|欢呼|跳了起来|太好啦|太好了|找到啦|好耶|兴奋'),
 ('愉快轻','开心|高兴|快乐|微笑|大笑|笑了|笑脸|笑眯眯|笑起来|闪闪|喜欢|亮起来|暖暖|发光|露出笑容'),
 ('俏皮轻','调皮|淘气|捣蛋|坏笑|眨了眨|开玩笑|嘿嘿|哈哈|忍不住笑'),
 ('平静轻','偷偷|悄悄|小声|轻声|小心翼翼|秘密|低声|轻轻'),
)
def reading(text,kind,i,n,prior):
    if kind=='story':
        from spoken_arc import story_mood
        result=story_mood(text)
        if result:return result
    if kind=='joke' and i==n-1:return '玩笑中'
    if i==n-1 and re.search('睡着|合上眼|进入梦乡|睡去了|打了个哈欠|睡到',text):return '困倦轻'
    if kind=='story' and i==n-1 and re.search('温暖|怀抱|回家|到了家|团聚|安心|妈妈|终于(?:安全|等到|找到|回家)|再也不怕',text):return '安慰轻'
    if re.search('放回|松了口气|舒了口气|不再害怕|放心了',text):return '安慰轻'
    if re.search('睡着|睡去|闭上.{0,4}眼|合上.{0,3}眼|梦乡|睡熟|晚安|好梦|安静下来|安心地闭眼|睡得|呼噜声|打起了鼾|入睡|睡熟|睡着了|睡了|晚安|休息咯|进入梦|梦境',text):
        return '困倦轻' if i==n-1 or '睡着' in text or '睡得' in text else '安慰轻'
    for mood,pattern in _READINGS:
        if re.search(pattern,text):return mood
    if re.search('鼓起勇气|下定决心|勇敢|挺起胸',text):return '自信轻'
    if kind=='joke':return '好奇轻' if i==0 else '俏皮轻'
    if kind=='story' and (not prior or prior[:2]=='平静') and len(text)>=6:
        from spoken_arc import semantic,MAP,blocked
        m='' if blocked(text) else semantic(text)
        if m:return MAP[m][0]
    if prior and prior[:2] in BEATS and prior[:2] not in ('问候','告别','介绍'):return prior[:2]+'轻'
    return '平静轻'

# Speaking-safe parts of existing clips. No full-body jumps, mouth-covering
# motions, selfie poses or physical contact merely because a story mentions them.
_POOLS={
 '平静':(29,144,31,28,38,150,6),'解释':(144,29,31,38,150,24,25),
 '强调':(38,150,144,29),'介绍':(29,144,31),
 '好奇':(223,59,28,6),'惊讶':(59,223,38,6),'思考':(178,28,223,6),
 '愉快':(59,144,28,6),'开心':(59,38,144,6),'担忧':(117,68,28,6),
 '难过':(117,28,6),'害羞':(136,602,28,6),'安慰':(28,117,6),
 '倾听':(117,28,6),'俏皮':(223,28,6),'玩笑':(223,28,6),
 '困倦':(28,6),'认同':(148,59,6),'拒绝':(149,35,6),'自信':(38,49,28),
 '生气':(49,68,6),'严肃':(49,68,28),'激动':(59,38,144,6),
 '感谢':(59,148,6),'道歉':(142,6),'无奈':(117,28,6),
}
_ALIAS={'难过':'难过','苦恼':'担忧','担心':'担忧','伤心':'难过','得意':'自信','庆祝':'激动','坏笑':'俏皮','恼怒':'生气'}
_FACES={'安慰':(60,63),'困倦':(49,36),'平静':(38,60,43),'解释':(38,60,58),'惊讶':(73,66),'担忧':(83,33),'思考':(76,77),'愉快':(61,29),'玩笑':(14,30),'好奇':(47,48),'难过':(51,57)}
_EMO={'愉快':'开心','激动':'兴奋','开心':'开心','害羞':'害羞','安慰':'温柔','困倦':'温柔','担忧':'温柔','倾听':'温柔','难过':'悲伤','惊讶':'惊讶','俏皮':'开心','玩笑':'开心','生气':'生气','严肃':'严肃'}
def candidates(beat,line):
    tone=_ALIAS.get(beat[:2],beat[:2])
    pool=_POOLS.get(tone,())
    if re.search('悄悄|偷偷|小声|秘密|低声|耳边|轻声',line):pool=(147,)+pool
    if tone=='平静' and re.search('张开|铺开|展开|满天|整片|所有|一大片',line):pool=(150,)+pool
    if tone in ('平静','解释') and re.search('从前|很久以前|有一天|曾经',line):pool=(29,31)+pool
    return pool

def phrase(turn,beat,line,i,n,used):
    from performance import groups
    tone=_ALIAS.get(beat[:2],beat[:2])
    pool=candidates(beat,line)
    faces=_FACES.get(tone,groups[beat[:2]][1])
    face=next((z for z in faces if z not in [p[2] for p in used[-1:]]),faces[0])
    key=next((k for k in pool if k not in [p[1] for p in used[-3:]]),pool[0] if pool else 0)
    return (beat,key,face,1,False)

def arrange(turn,parts):
    """Return the same words, adding line-specific plans only where warranted."""
    kind=getattr(turn,'narration','')
    story=kind in ('story','joke')
    if not story and len(parts)<2:return parts
    old=list(getattr(turn,'plans',()) or ())
    beats=list(getattr(turn,'beats',()) or ())
    if story:
        body=''.join(line for _,line in parts)
        lines=group_lines(body,kind)
        if not lines or ''.join(lines)!=body:return parts
        parts=[('平静',t) for t in lines]
        old=[]
        turn.phrase_hint=None
        turn.model_picks=turn.requested_faces=()
        turn.cue_hint=None
    else:
        # Do not unwrap an explicitly timed in-clip handover.
        if len(old)>=len(parts) and len(beats)>=len(parts):return parts
    fresh=[];plans=[];out=[]
    for i,(tone,line) in enumerate(parts):
        hint=beats[i] if i<len(beats) and beats[i][:2] in BEATS else ''
        if story:
            beat=reading(line,kind,i,len(parts),hint if len(beats)==len(parts) else '')
            if getattr(turn,'bedtime',False) and beat.endswith('中'):beat=beat[:2]+'轻'
            tone=_EMO.get(_ALIAS.get(beat[:2],beat[:2]),'平静')
            if getattr(turn,'bedtime',False) and tone in ('兴奋','惊讶','开心'):tone='温柔'
            if getattr(turn,'bedtime',False) and i==len(parts)-1:tone='温柔'
        elif i<len(old):
            beat=hint or old[i][0]
        else:
            from performance import nuance
            beat=nuance('',line,_hint(line,hint or '平静轻'))
            if beat[:2] not in BEATS:beat=hint or '平静轻'
            if re.match(r'\s*(第[一二三四五六七八九十\d]+|其次|最后|接下来)',line) and beat[:2] in ('平静','认同'):beat='解释轻'
        fresh.append(beat)
        plans.append(old[i] if i<len(old) else phrase(turn,beat,line,i,len(parts),plans))
        out.append((tone,line))
    turn.beats=tuple(fresh)
    turn.plans=plans
    turn.line_start=len(old)
    return out

def local_plan(turn,index,clip,previous,beat):
    """Fit the nomination against actual voiced time, not character count."""
    from performance import SPEECH_IDS,forbidden,compatible,minimum,wants_quiet
    line=clip.text
    user=turn.user_text
    if index>=len(turn.plans) or not beat or beat[:2] not in BEATS:return None
    plan=turn.plans[index]
    if plan[0][:2]!=beat[:2]:plan=phrase(turn,beat,line,index,len(turn.plans),turn.plans[:index])
    ms=clip.length
    pool=candidates(beat,line)
    def fits(k):
        if k not in SPEECH_IDS or not compatible(k,line) or forbidden(k,user):return False
        if k in (24,25) and ms<3950:return False
        if k==28 and ms<2950:return False
        if k==142 and ms<4500:return False
        return ms>=minimum.get(k,{29:1930,31:1930,223:1680,6:1450,148:1050}.get(k,2000))
    keys=list(dict.fromkeys(k for k in (plan[1],)+pool if k and fits(k)))
    if wants_quiet(user) or re.search('不要动|别动|别做动作|不用做动作|不做动作|不要做动作|别做手势|不要做手势|不用做手势|只动嘴',user):return None
    twins={29:31,31:29,24:25,25:24}
    # Look ahead one clause without committing its motion. Save a distinctive
    # pose for an upcoming turn when both clauses would otherwise choose it.
    if index+1<len(turn.plans) and len(keys)>1:
        nxt=turn.plans[index+1]
        if nxt[0][:2]!=beat[:2] and nxt[1] and nxt[1] in keys:
            spare=[k for k in keys if k!=nxt[1] and k not in previous[-3:]]
            if spare:keys=spare+[k for k in keys if k not in spare]
    key=next((k for k in keys if k not in previous[-3:] and twins.get(k) not in previous[-1:]),0)
    if not key:key=next((k for k in keys if k not in previous[-1:]),0)
    if not key and ms>=1550 and 6 not in previous[-1:] and fits(6):key=6
    if not key and ms>=2180 and beat[:2] in ('平静','解释','愉快','玩笑','俏皮','好奇','思考'):
        key=next((k for k in (29,31,144) if k not in previous[-1:] and fits(k)),0)
    # Hold short breaths in the preceding pose and let the face speak.
    return dict(beat=beat,pick=key,expression=plan[2],phase=1,hold=bool(key in (29,31,24,25,144,150,38,117,136) and ms>=4700),
                leadMs=0)
