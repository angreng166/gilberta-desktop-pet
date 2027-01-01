"""Dialogue boundaries and existing StudioFaces names. Unity still owns animation playback."""
import re
FACE_NAMES='惊恐 害怕 生气 闭眼生气 微恼 严怒 怒视 暴怒 恼火 不悦 攻击一 攻击二 惊惧 惊慌 坏笑一 坏笑二 小心观察 自信 轻蔑 冷静 冷淡 鄙视 得意 不屑 基础面容 好感 战斗待机 开怀 开心 愉快 眯眼笑 日常待机 困扰一 困扰二 欢笑 大笑 微眯 常态一 自然 疼痛一 痛苦 战备变体 待机变体 自然变体 放松变体 疾跑变体 眩晕变体 疑问 迷惑 放松 闭眼休息 低落 忧伤 难过 伤心闭眼 悲痛 悲伤 淡淡忧伤 认真 害羞 浅笑 微笑 甜笑 释然 快步 疾跑 意外 惊讶 震惊 大惊一 大惊二 小惊一 小惊二 略惊 惊疑 闭眼沉思 静思 向左思考 侧目思考 威慑 傲娇一 傲娇二 眩晕 担忧'.split()
FACE_ID={name:i for i,name in enumerate(FACE_NAMES) if i not in (10,11)}

# A second header sometimes appears inside the generated first line.
# Match field syntax, not a user's ordinary discussion of gestures or emotions.
_header=re.compile(
 r'(?:^|(?<=[。！？!?～~…；;\n]))[ \t]*[【\[（(]*\s*'
 r'(?:'
 r'(?:动作表情绪|表情动作绪)(?=[一二三四\d：:；;])|'
 r'(?:动作|表情|情绪|语气|表演)(?:[ 、与和+/_·，,]*?(?:表情|情绪|语气|动作|神态|表演)){1,4}'
 r'(?:方案|标签|编号|指令|提示|描述|组合)?[ \t]*[一二三四\d]*\s*(?=[：:；;|｜丨=、，,#【\[\n]|$)'
 r'|(?:表演|动作|情绪|表情|神态|语气|舞台)(?:指令|标签|提示|描述|方案|计划|编号)?[ \t]*[一二三四\d]*[ \t]*[：:丨|｜=]'
 r'|(?:第[一二1-2]组)?(?:情绪|动作|表情)[一二1-2][；;、，]'
 r'|(?:平静|安慰|思考|好奇|害羞|愉快|俏皮|解释|强调|开心|激动|庆祝|担忧|生气|问候|告别)[轻中强](?=\s*\d{3}|[\u4e00-\u9fff]{1,10}·)'
 r')')
# Remove only complete, isolated choreography annotations. A dot in a
# real name or a question about a preset is ordinary dialogue.
_cue_pair=re.compile(r'(?:^|(?<=[。！？!?；;～~…\n]))[ \t]*(?:[一-鿿]{1,24})[·•](?:'+
                     '|'.join(map(re.escape,FACE_ID))+r')(?=[。！!；;～~…\n]|$)[。！!；;～~…\n]*')
# A plan may spill into a list of known portrait labels on the spoken line.
# Require an isolated header and a full list, preserving names and quoted examples.
_portrait=r'(?:'+'|'.join(map(re.escape,FACE_ID))+r')'
_cue_list=re.compile(r'(?:^|(?<=[。！？!?；;～~…\n]))[ \t]*(?:表演|动作|表情|神态)[ \t]*[·•][ \t]*'+
                     _portrait+r'(?:[ \t]*[、，,·•][ \t]*'+_portrait+r')+[ \t]*(?:[。！!；;～~…\n]+|$)')
# A model can append the chosen portrait list and its rationale to the
# spoken text. Only recognise this format at a sentence boundary. Keep
# quoted examples, ordinary prose, and a following spoken sentence intact.
_selection=re.compile(
    r'(?:^|(?<=[。！？!?；;～~…\n]))[ \t]*选(?:择|用)?表演[ \t]*[·•][ \t]*'
    +_portrait+r'(?:[ \t]*[、，,·•][ \t]*'+_portrait+r')+[ \t]*'
    r'(?:表情[ \t]*[:：]?[ \t]*'+_portrait+r'[ \t]*(?:→|->)[ \t]*'
    r'(?:'+_portrait+r'(?:[ \t]*[。；;]?[ \t]*理由[ \t]*[:：]?[^。！!？?；;\n]*)?|(?=$)))?'
    r'(?:[。！!；;～~…\n]+|$)')

def speech_units(text):
    """Sentence boundaries for text, TTS, beats and gesture ownership."""
    units=[]
    pending=''
    for m in re.finditer(r'[^。！？!?；;]+[。！？!?；;]*[”’」』】）》]*|[。！？!?；;]+',text):
        part=m.group()
        if re.search(r'[^\W_]',part):
            units.append(pending+part)
            pending=''
        elif units:
            units[-1]+=part
        else:
            pending+=part
    return units

def _remove_selection(m):
    head=m.string[:m.start()]
    if any(head.count(a)>head.count(b) for a,b in [('“','”'),('「','」'),('《','》'),('『','』'),('‘','’')]) or head.count('"')%2:
        return m.group()
    return ''

# Omit isolated internal selections without stripping a real discussion,
# a question, a quoted example, or the rest of a spoken sentence.
_pair_selection=re.compile(
    r'(?:^|(?<=[。！？!?；;～~…\n]))[ \t]*(?:第[一二三四五1-5](?:套|个|组|段|拍|种))?'
    r'动作(?:选用|选择|选|采用|用|设为|是)[ \t]*[一-鿿]{1,14}[，,、][ \t]*'
    r'(?:配合|搭配|配上|配|对应)?表情(?:选用|选择|选|采用|用|设为|是|为)?[ \t]*'
    +_portrait+r'[ \t]*(?:[。！!；;～~…\n]+|$)')
# Occasionally the model flattens both fields and even writes a second
# performance before resuming the spoken line. Keep the following speech.
# This requires *both* a technical heading and evidence of a selection.
_flat_cast=re.compile(
    r'(?:^|(?<=[。！？!?；;～~…\n]))\s*(?=(?:第[一二三123]组)?(?:表演表情|表演动作|表演情绪|表演语气|表情动作|动作表情|表演第[一二三123]组|第二组表情|表演(?:方案|选择)))'
    r'(?=[^。！？!?\n]{1,46}(?:[·•]|第二组|[轻中强]度|待机变体))'
    r'[^。！？!?\n]{1,180}?(?:台词[：:\s]*|(?=[。！？!?]|$)[。！？!?]?)')
_format_echo=re.compile(
    r'(?:^|(?<=[。！？!?；;～~…\n]))[ \t]*(?:心情表演|表演|动作|表情|情绪|语气)(?:[一-鿿]{0,4})轻中强'
    r'(?=[一-鿿]{1,15}(?:动作|表情|点头|待机|体|语气|情绪|微笑|浅笑|背手|自然|[·•]))[^\n]*')
_named_cast=re.compile(
    r'(?:^|(?<=[。！？!?；;～~…\n]))[ \t]*(?=(?:第[一二三123]组)?(?:表演|动作名|表情名|情绪名))'
    r'(?=[^。！？!?；;\n]{0,25}(?:动作名|表情名|情绪名))'
    r'(?=[^。！？!?；;\n]{2,45}(?:表情名|动作名|情绪|轻中强))'
    r'[^。！？!?；;\n]{3,130}?(?:台词[：:\s]*|(?=[。！!]|$)[。！!]?)')
# Keep proper names and literal examples. Only trim a dangling separator
# followed by an actual portrait AND a second, unmistakable control token.
_dangling_cast=re.compile(
    r'(?<=[一-鿿。！？!?～~…])\s*[·•]\s*(?='+_portrait+r')'
    r'(?=[^。！？!?\n]{1,40}(?:左手握右腕|右手握左腕|[左右]手食指|双手交叠|日常待机|待机变体|第二组|表演情绪|动作选择|[·•]表情))'
    r'[^\n]*?(?:台词[：:\s]*|(?=\n|$))')
def _action_names():
    from performance import _actions
    return _actions.values()
_catalogue=None
def _strip_catalogue(text):
    # A bare list of three or more director tokens can appear after the
    # actual sentence. Never mistake a discussion or a quotation for a list.
    global _catalogue
    if _catalogue is None:
        tokens=sorted(set(FACE_NAMES)|set(_action_names()),key=len,reverse=True)
        _catalogue=re.compile(r'(?:'+ '|'.join(map(re.escape,tokens)) +r')')
    def strip(m):
        part=m[0]
        names=_catalogue.findall(part)
        if names and part.startswith(names[0]):
            action=names[0] in _action_names()
            if len(names)>=3 and ('表情配合' in part or '动作说明' in part or '选择表演' in part):
                return _remove_selection(m)
            if action:
                first=part[len(names[0]):]
                intro=re.match(r'(?:着|地)?(?:[一-鿿]{0,6})?(?:对你|向你)(?:眨眼|微笑|点头|挥手|摆手)(?:睛)?(?:说道|说)[，,：: ]+',first)
                second=re.match(r'(?:表情(?:名)?|搭配表情)?'+_portrait,first)
                if intro or (second and (len(names[0])>=3 or '表情' in first[:3])):
                    if _remove_selection(m):return part
                    return first[(intro or second).end():].lstrip(' ，。；：!')
        if len(names)<3 or not part.startswith(names[0]) or ('、' in part and '动作' not in part and '表情' not in part):return part
        rest=_catalogue.sub('',part)
        if not re.fullmatch(r'[、，,。！!~～·• \t]*(?:动作说明绝不写进台词|第二组|第一组|表情|动作|表演|台词|轻中强)?[。，！!~～·• \t]*',rest):return part
        return _remove_selection(m)
    return re.sub(r'(?:^|(?<=[。！？!?\n；;…~～]))[一-鿿][^。！？!?\n；;…~～]{5,350}(?:[。！？!?～~]|(?=$|\n))',strip,text)

# Strip only a leaked final delivery field following a complete sentence.
# A quoted example or an ordinary discussion of the field must survive.
_delivery_tail=re.compile(
    r'(?<=[。！？!?～~…])\s*[”"]?\s*[,，]?\s*[“"]?表演字段[”"]?\s*'
    r'(?:选为|选择|设为|[：:=])\s*[“"]?[轻中强][”"]?\s*[。.!！]?\s*\}?\s*\Z')

def dialogue(text):
    if '表演字段' in text:text=_delivery_tail.sub(_remove_selection,text)
    if '动作说明绝不写进台词' in text:
        text=re.sub(r'(?:^|(?<=[。！？!?～~…\n]))\s*动作说明绝不写进台词[。！! ]?(?=$|[一-鿿])',_remove_selection,text)
    if '轻中强' in text:text=_format_echo.sub(_remove_selection,text)
    if '动作名' in text or '表情名' in text:text=_named_cast.sub(_remove_selection,text)
    if '表演' in text or '表情' in text:text=_flat_cast.sub(_remove_selection,text)
    if '动作' in text and '表情' in text:text=_pair_selection.sub(_remove_selection,text)
    if '选' in text and '表演' in text:text=_selection.sub(_remove_selection,text)
    if '·' in text or '•' in text:text=_cue_list.sub('',text)
    if '·' in text or '•' in text:text=_cue_pair.sub('',text)
    if '·' in text or '•' in text:text=_dangling_cast.sub(_remove_selection,text)
    if len(text)>=6 and re.search('动作说明|表情名|[·•]|轻中强|表演|动作选择|第[一二]组|表情配合',text):
        text=_strip_catalogue(text)
    text=re.split(r'【?仅供第二行选表演|先答话，再看台词表达了谁的什么感受|(?:动作|表情)可选(?=[一-鿿]{1,12}（)|贴合台词时可优先考虑|仅在真实转折时分两拍',text,1)[0]
    match=_header.search(text)
    return text[:match.start()].rstrip() if match else text

def face_rule(ids):
    # Keep the same intent families. Only readable, non-attack presets are selectable.
    return ' "·" ('+' | '.join('"'+FACE_NAMES[i]+'"' for i in ids if i in FACE_ID.values())+')'

def picture_question(history,text):
    """A short follow-up to a one-shot share has its caption, not the pixels."""
    if len(history)<2 or not history[-2]['content'].startswith(('【图片】','【剪贴板图片】','【主屏幕截图】','【窗口截图】')):return False
    question=re.sub(r'[，, ？?。！!]','',text)
    if not re.fullmatch(r'(?:那)?你?(?:能不能|可以|能|再|来)?(?:试着)?(?:猜猜看|猜猜|猜一猜|猜|看看|说说)?(?:图里|照片里|图中|上面|这里|里面)?(?:的)?(?:这位|这个人|这个|这人|那个人|这|那|他|她|人)?(?:是|会是)?谁(?:呀|呢|啊|吗|嘛|吧|来着)?',question):return False
    if re.search('这是我|我叫|这是你|叫做|我朋友|我同学|叫[一-鿿]{2,4}的',history[-2]['content']):return False
    return bool(re.search('人|穿|他|她|衣服|男生|女生|女孩|男孩|正站|人物',history[-1]['content']))

def pictured_line(description):
    if re.search('穿|衣服|衣着|睡衣|外套|裙子',description):
        return '光看衣着我还猜不出来呢。再给我一点提示好不好？'
    return '我还猜不出是谁呢。能再给我一点线索吗？'

def verify(plan,turn,index,clip):
    from performance import SPEECH_IDS,portraits,groups
    # Final boundary also covers optional voice and interjection modules.
    for prefix in ('','change','final'):
        key,face,voice=(prefix+'Pick',prefix+'Face',prefix+'VoiceFace') if prefix else ('pick','expression','voiceFace')
        if plan.get(key) and plan[key] not in SPEECH_IDS:plan[key]=0
        if face in plan and plan[face] not in FACE_ID.values():plan[face]=-1
        if plan.get(voice) and plan[voice]-1 not in FACE_ID.values():plan.pop(voice,None)
    if plan.get('quiet') or getattr(clip,'reactions',()):return
    requested=getattr(turn,'requested_faces',())
    if index>=len(requested):return
    mood,face=requested[index]
    if mood not in groups or mood!=plan.get('beat','')[:2] or face not in portraits(mood):return
    # Never overrule a specific spoken reaction with a generic model pick.
    from voice_act import identify,literal,KIND
    if literal(getattr(turn,'user_text','')):return
    first=re.split('[。！？!?；;]',clip.text,1)[0]
    if identify(first,plan['beat'],turn.user_text) is not None:return
    current=plan.get('voiceFace',0)-1
    if getattr(turn,'cue_hint',None):
        from dialogue_cast import allowed_face,related_face
        if not allowed_face(face,turn.user_text):return
        if current>=0 and KIND.get(current)!=KIND.get(face) and not related_face(turn,index,mood,current,face,KIND):return
    elif current>=0 and KIND.get(current)!=KIND.get(face):return
    if plan['beat'].endswith('轻') and face in (5,35,68):return
    if face==75 and '闭' not in first:return
    plan['voiceFace']=face+1

def sound_cues(plan,clip):
    """Low-amplitude accents for mixed text or a missed FA-ZH deadline.
    Only use broad peaks on the measured audio clock. No inferred phonemes."""
    if getattr(clip,'alignment','')=='fa-zh' or plan.get('quiet') or clip.length<1000:return
    base=round(getattr(clip,'lead',0)*100)
    level=getattr(clip,'level',())[base:base+clip.length//10]
    if len(level)<80:return
    voiced=sorted(float(x) for x in level if x>.035)
    if len(voiced)<24:return
    ref=voiced[int(.86*len(voiced))]
    if ref<.075:return
    # 90 ms averages avoid triggering on plosives. Reject a flat envelope.
    avg=[sum(level[i-4:i+5])/9 for i in range(4,len(level)-4)]
    peaks=[]
    for pos in range(14,len(avg)-20,2):
        v=avg[pos]
        if v<ref*.50 or v<max(avg[pos-6:pos+7])-.008:continue
        contrast=v-.5*(min(avg[pos-14:pos])+min(avg[pos+1:pos+18]))
        if contrast<.19*ref:continue
        score=min(1,(.63*v+.37*contrast)/ref)
        ms=int((pos+4)*10)
        peaks.append((score,ms))
    selected=[]
    for score,ms in sorted(peaks,reverse=True):
        if any(abs(ms-at)<1150 for at,_,_ in selected):continue
        selected.append((ms,int(32+score*31),0))
        if len(selected)>=min(5,max(1,clip.length//1550)):break
    if not selected:return
    plan.setdefault('faceCues',sorted(selected))
    # No hand re-targeting from an estimated accent. Its only job is a
    # gentle phrase pulse in Unity's existing face / head layer.

def refine_cues(plan,clip,turn):
    if plan.get('quiet') or getattr(clip,'reactions',()):return
    if getattr(clip,'alignment','')!='fa-zh':
        sound_cues(plan,clip)
        return
    # Keep existing timing and hand-contact constraints. Move only facial
    # peaks to the voiced part of their vowel, never into a pause.
    cues=plan.get('faceCues')
    if not cues:return
    levels=getattr(clip,'level',())
    base=round(getattr(clip,'lead',0)*100)
    if not len(levels):return
    track=plan.get('emotionTrack',())
    revised=[]
    for ms,force,smile in cues:
        j=base+round(ms*.1)
        candidates=range(max(base+3,j-6),min(len(levels)-3,j+8))
        if not candidates:continue
        at=max(candidates,key=lambda x:sum(levels[x-3:x+4])-.009*abs(j-x))
        if sum(levels[at-3:at+4])<.14:continue
        stamp=int((at-base)*10)
        if not (70<=stamp<=clip.length-90):stamp=int(ms)
        if revised and stamp-revised[-1][0]<640:continue
        for start,end,label,confidence in track:
            if not start<=stamp<end:continue
            if label in (3,4,7) and confidence>=70:smile=0
            elif label==2 and confidence>=80 and plan.get('beat','')[:2] in ('开心','庆祝','愉快','激动','感谢'):
                smile=max(smile,min(46,confidence//2))
            break
        revised.append((stamp,int(force),int(smile)))
    plan['faceCues']=revised
