"""Bounded Mandarin phrase prosody, applied once before alignment and playback."""
from dataclasses import dataclass
import math
import re
import numpy as np
import voice_calibration as calibration

# Semitones relative to an everyday reading, accent, ending, dB, time scale,
# time on the accented vowel, comma and sentence breath in seconds.
_SHAPE = {
 '平叙': (0., .38, -.22, 0., 1., .025, .094,.178),
 '讲解': (-.18,.56,-.36, .0,.99,.043,.114,.198),
 '问候': (.25,.82,.25,.34,.985,.060,.095,.16),
 '欣喜': (.58,1.02,-.26,.66,.975,.087,.087,.158),
 '俏皮': (.40,.99,.54,.39,.98,.065,.093,.163),
 '惊喜': (.51,1.08, .47,.46,.99,.082,.109,.196),
 '好奇': (.12,.68,1.16,.12,1.018,.049,.097,.180),
 '羞涩': (-.30,.63,-.59,-.66,1.046,.069,.121,.210),
 '安慰': (-.68,.48,-.52,-.74,1.055,.053,.128,.220),
 '鼓励': (.23,.86,-.35,.44,1.005,.076,.098,.18),
 '担忧': (-.49,.61,-.29,-.52,1.037,.048,.115,.20),
 '失落': (-.86,.34,-.72,-1.12,1.068,.048,.135,.224),
 '释然': (-.18,.64,-.28,-.23,1.02,.047,.106,.192),
 '晚安': (-.90,.33,-.72,-1.32,1.076,.038,.146,.225),
 '认真': (-.33,.66,-.54,.26,1.02,.042,.117,.205),
 '坚定': (-.16,.78,-.64,.55,1.004,.066,.106,.195),
}
_GROUPS = {
 '问候':'问候 招呼', '讲解':'说明 讲解 解释 介绍 思考 讲述 陈述',
 '欣喜':'开心 庆祝 兴奋 激动 愉快 喜悦 雀跃', '俏皮':'玩笑 俏皮 坏笑 撒娇 得意',
 '惊喜':'惊讶 惊喜 惊奇', '好奇':'好奇 疑惑 困惑 询问 疑问',
 '羞涩':'害羞 羞涩', '安慰':'安慰 倾听 温柔 关切 道歉',
 '鼓励':'鼓励 加油 支持', '担忧':'担心 苦恼 紧张 担忧 不安',
 '失落':'悲伤 难过 伤心 低沉 失落', '释然':'无奈 放松',
 '晚安':'困倦 睡意 耳语', '认真':'严肃 拒绝 认真 强调', '坚定':'恼怒 生气 坚定'
}
_TAG = {tag:key for key,words in _GROUPS.items() for tag in words.split()}
_STRESS=re.compile('太棒|好耶|太好|高兴|开心|恭喜|惊喜|喜欢|好厉害|真的|居然|没想到|究竟|什么|为什么|哪里|是谁|一起|陪着你|陪你|别怕|没关系|慢慢来|一定|相信|可以的|能行|加油|做到了|放心|注意|记得|最后|辛苦|休息|晚安|明天见|好梦|不好意思|害羞|难过|失落|担心|抱歉|对不起')
_DISTRESS=re.compile('没能|没过|没考好|想放弃|心情不太好|落选|失败|紧张|难受|难过|心烦|压力|孤单|心情不好|不开心|害怕|安慰|失落|委屈|焦虑|想哭|担心')
_READING=re.compile('照读|朗读|复述|念一遍|原样念|原话|读出来|跟我读|逐字|翻译|只动嘴')
_POS=re.compile('太棒|真棒|好耶|好棒|太好了|为你高兴|替你高兴|恭喜|做到了|好开心|真开心|成功了|好厉害|真高兴|庆祝')
_NEG=re.compile('不(?:太|怎么|是很)?(?:开心|高兴|快乐|喜欢)|开心不起来|高兴不起来|不想笑|假装|才怪|笑不出')
_CARE=re.compile('没关系|别怕|别着急|陪你|陪着你|理解你|我懂|别担心|慢慢来|我在呢|不着急|抱抱|没事的|不用怕|别难过')
_SUPPORT=re.compile('加油|一起试试|再试试看|我相信你|我支持你|一定能|你可以的|再试|能行|为你鼓掌|你最棒|下次我们|给你打气')
_BED=re.compile('好梦|晚安|睡个好觉|早点休息|睡吧|该睡了|早点睡')
_LIGHT=re.compile('早安|早上好|好久不见|你好呀|欢迎回来|嗨呀|下午好')
def _count(s):return len(re.sub(r'[\W_]','',s))
def _tones(lines):
    # Use the same local encoder as the face planner. Lack of an encoder
    # must never prevent speaking or change which words are read.
    try:
        from emotion_flow import _model,_predict
        m=_model()
        if m:return [_predict(m,x) for x in lines]
    except Exception:pass
    return [(0,0.)]*len(lines)

def _kind(t,base,distress,night,prev,model):
    t=t.strip()
    k,p=model
    # Explicit polarity, dialogue role and discourse changes outrank coarse
    # labels. "I think you're sad" is a caring voice, not her own grief.
    if re.search('“|”|「|」|比如说|这个词|的意思',t):return '讲解'
    if re.search('(?:没有|没|不|才没)(?:在|那么|真的)?(?:生气|害怕|担心|难过|伤心|紧张|讨厌)',t):return '释然'
    if re.search('并不是不|不是不|并非不|不一定能|不能保证',t):return '认真'
    if _NEG.search(t):return '失落' if '我' in t and '才怪' not in t else '认真'
    if _BED.search(t) or night and re.search('休息|辛苦|明天见|明天早上见|再见|做梦|明早',t):return '晚安'
    if re.search('放心啦|那我就放心|松了口气|这就好|幸好|总算放心',t):return '释然'
    if re.search('担心你|很担心|不放心|着急了',t):return '担忧'
    if re.search('你.{0,6}(?:失落|委屈|难受|难过|紧张|辛苦|不容易)',t):return '安慰'
    if re.search('我.{0,5}(?:难过|伤心|失落|遗憾|沮丧|好想哭)',t):return '失落'
    if re.search('不好意思|害羞|脸红|难为情|这样夸|夸我|脸都热',t):return '羞涩'
    if _SUPPORT.search(t) and not re.search('不一定|不相信|不能行',t):return '鼓励'
    if _CARE.search(t):return '释然' if prev=='失落' or re.match('(?:不过|其实|但是)',t) else '安慰'
    if re.search('没想到|居然|竟然|不会吧|天哪|哇[，！]|^真的吗',t) and not distress:return '惊喜'
    if _POS.search(t):
        if '？' in t and not t.startswith('哇'):return '好奇'
        return '欣喜'
    if _LIGHT.search(t):return '问候'
    if re.search('对不起|抱歉|是我不好',t):return '安慰'
    if prev in ('鼓励','安慰') and re.search('一起|再试|歇一会',t):return '鼓励' if '试' in t else '安慰'
    if prev=='惊喜' and base=='惊喜' and '？' not in t:return '平叙'
    if distress and base=='失落' and re.search('我也|我自己|我心里',t):return '失落'
    if distress and (base in ('安慰','担忧','欣喜','平叙','俏皮','失落') or prev=='安慰'):
        return '安慰' if prev!='鼓励' else '鼓励'
    if '？' in t and base not in ('担忧','安慰','失落','羞涩','讲解','晚安','认真'):return '好奇'
    if base in ('平叙','讲解','问候','欣喜') and re.match('首先|先把|然后|接下来|最后记得|第二步',t):return '讲解'
    if prev in ('释然','鼓励','欣喜') and base in ('失落','安慰','惊喜','担忧') and not _DISTRESS.search(t):return prev
    if base=='平叙' and p>.72:
        if k==1 and not re.search('再见|拜拜|回头见',t):return '安慰'
        if k==2:return '欣喜'
        if k==5 and re.search('吗|怎么|什么|谁|哪里',t):return '好奇'
        if k==4 and '我' in t and '你' not in t:return '失落'
    return base

@dataclass(frozen=True)
class Phrase:
    kind:str
    strength:float
    focus:float
    question:bool
    pause:float
    end:bool
    ma:bool=False
    performed:float=0.

def _focus(text,kind):
    hits=list(_STRESS.finditer(text))
    if not hits:return .38 if kind in ('欣喜','惊喜','问候') else .55
    match=hits[-1] if kind in ('鼓励','好奇','羞涩') else hits[0]
    pos=(_count(text[:match.start()])+.48*_count(match[0]))/max(1,_count(text))
    return min(.82,max(.16,pos))

def scene_beat(user,text,beat):
    # Don't let a guessing game's label trail into a subsequent goodnight.
    if beat[:2] not in ('好奇','疑惑','惊讶','俏皮','开心','庆祝','平静','思考'):return beat
    if _READING.search(user) or re.search('怎么说|什么意思|例子|造句|翻译|“|”|「|」',text+user):return beat
    if re.search('晚安|去睡了|该睡觉了|睡觉去|准备睡',user) and re.search(
        '晚安|睡个好觉|好梦|安心休息|早点休息|枕头|睡吧|梦里见',text
    ) and not re.search('为什么|要不要|怎么|谁|什么|[？?]',text):
        return '告别轻'
    return beat

# Distinguish the speaker's own feelings from an acknowledgement of the
# other person's feelings. A new clause may contradict the turn-level label.
_TURN=re.compile(r'^(?:不过|可是|但是|只是|其实|好在|幸好|还好|然而|说起来|对了|接下来|那就|这下|后来|现在|等一下|下次)')
_GROUPS_VOICE={
    'bright':'欣喜 愉快 欢笑 惊喜 俏皮 得意 问候',
    'warm':'浅笑 亲昵 安慰 释然 放松 晚安 困倦',
    'care':'担忧 害怕 惊恐 疼痛 晕眩',
    'low':'失落 悲伤 困扰',
    'firm':'冷静 冷淡 认真 坚定 严怒 生气 微恼 警觉 急切 轻蔑',
    'light':'好奇 疑惑 意外 思索 羞涩 傲娇',
    'hope':'鼓励 自信',
}
_FAMILY={n:k for k,v in _GROUPS_VOICE.items() for n in v.split()}

def _meaning(t,prev,decision):
    if re.search('比如说|这个词|的意思|怎么念|怎么读|[“”「」]',t):return '讲解'
    if re.search('不是不|并非不|不能不',t):
        return '担忧' if '担心' in t else '认真'
    # A future wish, an imperative and a denial are not the stated feeling.
    if re.search('我(?:并|也|才)?不相信|不能保证|不一定能|别再这样|下次可别|我们再确认|先核实|先别急.{0,5}确认',t):return '认真'
    if re.search('我(?:才不在意|都等了好久)|你怎么才来',t):return '微恼'
    if re.search('我相信你|你一定能|你可以的|我们再试试',t) and not re.search('不相信|不一定|不能|不是',t):return '鼓励'
    if re.search('我(?:真的|其实|并)?(?:没有|没|不)生气',t):return '释然'
    if re.search('别担心|别着急|不要怕|别害怕|别难过|不用担心|慢慢来|我会一直陪|别紧张|深呼吸',t):
        return '安慰'
    if re.search('我(?:可|真的|已经|也)?(?:没有|没|不再|并不|不)(?:那么|真的|太)?(?:生气|担心|害怕|难过|紧张)',t):
        return '释然'
    if re.search('吓到我了|我吓了一跳|吓了我一跳|吓坏我了',t) and not re.search('别|没有|没吓',t):return '惊恐'
    if re.search('(?:^|我|真|刚才|其实)(?:的)?(?:有点|有一点|有些)生气',t) and not re.search('没有|不是|并不|才没|不生气|没生气|[？?]',t):return '微恼'
    if re.search('我才没(?:有)?(?:害羞|脸红|吃醋)',t):return '傲娇'
    if re.search('你(?:终于|平安)?回来就好|你没事就好|还好你?没事|(?:已经|现在|这下)没事了|见到你就好|幸好你?没事|平安回来了|总算放心|这下放心|终于放心|松了口气|我就放心|幸好没|总算没事',t):
        return '释然'
    if re.search('有点担心|担心你|怕你|我不放心|你没受伤|你还好吗|你有没有受伤|没摔着吧',t):
        return '担忧'
    if re.search('晚安|做个好梦|睡个好觉|早点睡|早点休息|睡吧|好好休息',t) and not re.search('为什么|要不要|怎么|别说',t):
        return '晚安' if not re.search('好好休息',t) or '今晚' in t or prev=='晚安' else '安慰'
    if re.search('早上好|晚上好|中午好|午安|下午好|好久不见',t) and not _BED.search(t):return '问候'
    if re.search('明天见|下次见|回头见',t) and prev!='晚安' and not re.search('没法|不能|不想|恐怕',t):return '浅笑'
    if re.search('委屈你了|都是我的错|对不起|是我的错',t):return '安慰'
    if re.search('陪陪我|我有点想你|我想你了',t):return '亲昵'
    if re.search('下次记得|路上小心|记得慢慢|别走太快|慢慢走|记得带伞',t):return '安慰'
    if re.search('还想再聊|舍不得|再陪我一会',t):return '亲昵'
    if re.search('你已经很努力|你辛苦了|这段时间辛苦|慢慢说|我在这里呢|我会一直听',t):return '安慰'
    if re.search('我相信你|一起(?:再)?试试|咱们再来|你一定能|你可以的|一起去找找|我支持你|加油呀',t) and not re.search('不一定|不相信|没法|不能|不要说',t):
        return '鼓励'
    if prev in ('欣喜','愉快','俏皮') and '再来一次' in t and not re.search('不要|别|不能',t):return prev
    if re.search('一起想想办法|再试一次|一起出发|我会试试|再来一次',t) and not re.search('别|不想|不能|不要|不敢|没法',t):return '鼓励'
    if re.search('怎么会这样|怎么回事|难道是',t):return '疑惑'
    if re.search('我知道啦|我想到了|原来如此|我明白啦',t) and prev in ('思索','疑惑','好奇'):return '愉快'
    if _NEG.search(t):return decision if decision=='微恼' else '失落'
    if _POS.search(t) and not re.search('怎么|为什么|[？?]|要是|如果|假如|没法|不算|不是真的',t):
        return decision if decision in ('欢笑','得意','愉快','欣喜') else '欣喜'
    if re.search('很开心|很高兴|已经很棒|心情真好|我好快乐',t) and not re.search('怎么|为什么|要是|如果|假如|不算|没法|希望|[？?]',t):return '愉快'
    if prev in ('生气','严怒','微恼') and re.search('下次|再这样|希望你|答应我',t):
        return '认真' if re.search('早点|先问|告诉我|希望你|答应我',t) else '生气'
    if re.search('(?:不过|没事啦|其实).*没关系',t) or (prev in ('失落','微恼','担忧','害怕') and '没关系' in t):return '释然'
    if re.search('我(?:有一点|有点|很|也)?(?:失落|遗憾|沮丧)',t):return '失落'
    return None

def _spoken_intent(t,previous,decision,beat,user):
    """Disambiguate the speaker, time pressure and comfort before using a general mood."""
    if re.search('如果|假如|要是|比如|他说|她说|你说过|我听说|并不|未必|不一定|不能说',t):
        return decision
    # A turn about failure can move from care into a practical instruction.
    if (beat[:2] in ('讲解','解释','说明','介绍','讲述','建议') and
        re.match('^(?:先|首先|再|然后|接下来|最后|第一步|第二步|把|我们先)',t) and
        not re.search('别|不要|不用|休息|放心|害怕|难过|担心|没关系|我相信|加油',t)):
        return '讲解'
    if decision=='晚安' and beat[:2]=='告别' and _BED.search(user) and '辛苦' in t:
        return decision
    if re.search('辛苦了|辛苦你了|你.{0,10}努力了(?:好久|很久|那么久)',t):
        return '安慰' if previous not in ('欣喜','惊喜','愉快') else '浅笑'
    if re.search('^(?:大家|我们|咱们|你)?(?:请)?(?:先)?(?:别慌|不要慌|冷静一下|稳住)',t):
        return '冷静'
    if re.search('^(?:请|你)?(?:小心|当心|注意)(?:前面|脚下|身后|台阶|右边|左边|背后|头顶|来车|路面)',t):
        return '警觉'
    if re.search('来不及了|时间不多了|马上就要迟到|快赶不上|就快赶不上|快点儿?走|赶快出发',t) and not re.search('不怕|不会|不用|别急|别催|担心|不必|不着急',t):
        return '急切'
    if re.search('(?:没什么兴趣|没有什么兴趣|不感兴趣|跟我没关系|我没兴趣|我不想参与)',t) and '？' not in t and not re.search('你|他|她|别人',t):
        return '冷淡'
    if re.search('小把戏|这点伎俩|雕虫小技',t) and re.search('骗不了|不过|也就|不屑|瞒不过',t):
        return '轻蔑'
    if not re.search('你|他|她|不疼|不痛|没事|已经好了|吗|？',t) and re.search('(?:我|手腕|胳膊|膝盖|脚踝|肩膀|伤口|脑袋|手指|手臂|腿)(?:这里|还有|还|有)?(?:有点|有些|一点|点|一阵|隐隐|很|好)?(?:疼|痛)',t):
        return '疼痛'
    if re.search('(?:太黑了|这里好黑|我有点怕|我有些害怕|我不敢一个人)',t) and not re.search('别怕|别害怕|不用怕|不怕|我不(?!敢)|你怕|你害怕|吗',t):
        if '我' in t or re.search('怕黑|害怕|好黑|你怕',user):return '害怕'
    if re.search('想多陪你|我也想你|想陪着你|想靠近你|再陪你一会',t) and not _DISTRESS.search(user):
        return '亲昵'
    if previous in ('疼痛','晕眩') and re.search('让我|我想|我先',t) and re.search('歇|休息|坐',t):return '放松'
    if re.search('没关系|没事的|别怕|别急|不用急|先歇一会',t) and not re.search('跟.{0,3}没关系|和.{0,3}没关系|别急着|我没事',t):
        if beat[:2] in ('安慰','担心','倾听') or _DISTRESS.search(user):return '安慰'
    if beat[:2] in ('平静','放松','温柔','愉快') and re.search('吹吹风|晒晒太阳|歇一会儿|放松一会|坐下来休息|慢慢散步',t) and not _DISTRESS.search(user):
        return '放松'
    if beat in ('开心轻','愉快轻','温柔轻') and decision in ('愉快','欣喜') and re.search('喜欢|挺好|很美|好看|不错|很开心',t) and '！' not in t:
        return '浅笑'
    if previous=='警觉' and re.search('路.{0,3}滑|有危险|有辆车|要掉|要摔',t):return '警觉'
    if previous=='害怕' and re.search('陪陪我|陪我一下|陪着我',t):return '亲昵'
    return decision

def _inferred_beat(hint):
    if isinstance(hint,(list,tuple)) and len(hint)>0 and isinstance(hint[0],str):
        return hint[0],hint[1] if len(hint)>1 and isinstance(hint[1],int) else 0
    return '',0

def plan(parts,emotion,user='',beat='',key=0,prior='',hint=None):
    if not parts:return []
    from voice_act import choose
    line=''.join(parts)
    beat=scene_beat(user,line,beat)
    reading=bool(_READING.search(user) or literal(user))
    base=_TAG.get(beat[:2],_TAG.get(emotion,'平叙')) if not reading else '平叙'
    if beat[:2] in ('平静','默认','认同') and emotion in ('平静','默认'):base='平叙'
    strength=1.12 if beat.endswith('强') else .88 if beat.endswith('轻') else 1.
    if reading:strength=.56
    moods=_tones([user[:128]]+parts) if not reading else [(0,0.)]*(len(parts)+1)
    distress=bool(_DISTRESS.search(user)) or (moods[0][0]==4 and moods[0][1]>.82)
    if re.search('不再紧张|不紧张|不担心|别担心|并不难过|不用担心|不害怕',user):distress=False
    if base in ('平叙','问候') and not reading:
        from performance import tentative_result
        if re.search('拿了第一|获奖|我考上了|我赢了|我成功了|我得奖',user) and not distress and not tentative_result(user):base='欣喜' 
        elif re.search('脸红|害羞|你真可爱|你真好看',user):base='羞涩'
        elif re.search('晚安|去睡了',user):base='晚安'
    night=_BED.search(line) or _BED.search(user)
    if night and not reading and beat[:2]=='告别':base='晚安'
    stop=next((i+1 for i,t in enumerate(parts) if t[-1] in '。！？；'),len(parts))
    face=None if reading else choose(parts[:stop],beat,user,key)
    in_quote=False
    hb,hkey=_inferred_beat(hint) if not reading else ('',0)
    prev=prior if not reading else ''
    from spoken_arc import SOUND,contour,JOY_TEARS,AVOIDED,HYPOTHETICAL,recollection
    direction=contour(line,user) if not reading and not hint else ()
    recollect=recollection(line) if not reading and not hint and not HYPOTHETICAL.search(line) else None
    out=[]
    for i,t in enumerate(parts):
        boundary=i>0 and out[-1].end
        quote=in_quote or bool(re.search('[“”「」]|这个词|怎么读|的意思',t))
        for mark in re.findall('[“”「」]',t):in_quote=mark in '“「'
        pivot=bool(_TURN.search(t))
        local=_kind(t,base,distress,night,prev,moods[i+1]) if not reading else base
        kind=local
        if not reading:
            match=face if i==0 else identify(t,beat,user)
            inferred=timbre(match,local,beat)
            meaning=_meaning(t,prev,inferred)
            if night and beat[:2]=='告别' and not quote and (kind=='晚安' or '辛苦' in t):
                kind='晚安'
            elif quote:
                kind='讲解'
            elif meaning:
                kind=meaning
            elif match is not None:
                kind=inferred
                if match==58 and re.search('说到做到|一定会守约',t):kind='坚定'
                if match==57 and re.search('别怕|别害怕|别紧张|别担心|陪着你|努力了|心疼|别难过|理解',t):kind='安慰'
                if match==60 and _SUPPORT.search(t):kind='鼓励'
                if match==44 and night:kind='晚安'
                if match==63 and re.search('我没有生气|我没生气|我不生气',t):kind='释然'
                if match==83 and '担心' in t:kind='担忧'
            elif i and not pivot and not boundary and not (_CARE.search(t) or _SUPPORT.search(t) or _LIGHT.search(t)):
                kind=prev
            if not quote and i==stop and hb and match is None and not meaning and (local in (base,'平叙',prev,'讲解') or pivot):
                suggested=_TAG.get(hb[:2])
                if suggested and not (distress and suggested in ('欣喜','俏皮')) and not _NEG.search(t):
                    kind=timbre(choose([t],hb,user,hkey),suggested,hb)
            if i==0 and beat[:2] in ('疑惑','疑问') and kind=='惊喜' and '？' in t:kind='疑惑'
            if boundary and kind==prev and kind in ('惊恐','严怒','惊喜') and match is None and not meaning:
                kind={'惊恐':'担忧','严怒':'生气','惊喜':'愉快'}[kind]
            if not quote and t.startswith(('好吗','好不好','可以吗')) and prev in ('认真','安慰','担忧','生气','微恼'):kind='安慰'
        if not reading and not quote:kind=_spoken_intent(t,prev,kind,beat,user)
        if not direction and not reading and not quote and not HYPOTHETICAL.search(line):
            if JOY_TEARS.search(t):kind='欣喜'
            elif AVOIDED.search(t) or re.search('再也不怕|不再害怕|如释重负|虚惊一场',t):kind='释然'
        if recollect is not None and not quote:
            offset=sum(len(z) for z in parts[:i])
            if offset<=recollect<offset+len(t):kind='平叙'
            elif offset<recollect:kind='释然'
        if direction and not quote:
            head,tail,at=direction
            before=sum(len(z) for z in parts[:i])
            if before>=at or i==0:
                cue=tail if before>=at else head
                desired=SOUND.get(cue,cue)
                if desired in _SHAPE:kind=desired
        end=t[-1] in '。！？；'
        pause=_SHAPE[kind][-1 if end else -2]
        if _count(t)<=4 and not end:pause-=.014
        if kind=='羞涩' and i==0 and not end:pause+=.032
        weight=strength
        if i==stop and hb and not quote:
            weight=1.12 if hb.endswith('强') else .88 if hb.endswith('轻') else 1.
        if i and not pivot and prev==kind:weight*=.94
        if prev in ('惊恐','严怒','生气','悲伤') and prev!=kind:weight*=.92
        if prev and prev!=kind and _FAMILY.get(prev)!=_FAMILY.get(kind):weight*=.91
        if quote:weight=min(.72,weight)
        if kind in ('安慰','释然','晚安') and not reading:weight=min(weight,1.)
        out.append(Phrase(kind,weight,_focus_local(t,kind),t.endswith('？'),pause,end,ma=bool(re.search('吗[，。！？；、：]?$',t))))
        prev=kind
    return out


@dataclass
class Performance:
    audio:list
    levels:list
    pauses:list
    register:float

# Robust median F0 across five voiced-time windows of the user's own
# daily recordings. Centre each by its own register. Sparse styles
# (two shy and three serious takes) deliberately fall back to related ones.
_CONTOUR = {'开心': [0.83, -0.35, -0.87, 0.28, 0.68], '好奇': [0.74, 0.63, -0.02, -0.32, -1.11], '平静': [0.7, 0.01, -0.15, 0.33, -0.5], '担忧': [0.6, -0.48, 0.03, -0.3, -1.17], '俏皮': [1.1, -0.46, -1.47, -0.24, -0.27], '温柔': [0.62, -0.01, -0.1, 1.02, 0.02], '低沉': [0.79, -0.21, -0.14, 0.2, -1.3]}
_SOURCES={'欣喜':'开心','惊喜':'开心','俏皮':'俏皮','好奇':'好奇','晚安':'低沉','失落':'低沉','担忧':'担忧',
          '安慰':'温柔','鼓励':'温柔','羞涩':'温柔','问候':'俏皮','释然':'温柔'}

# Offset, stress, tail, level, opening, stress width; later values control pauses.
from voice_act import PROFILES,KIND,BEAT_KIND,identify,timbre,literal
_SHAPE.update(PROFILES)
_TAG.update(BEAT_KIND)
_OPEN={
 '平叙':(.03,.23),'欣喜':(.83,.19),'惊喜':(1.02,.15),'讲解':(.15,.21),
 '俏皮':(.54,.15),'好奇':(-.24,.19),'羞涩':(-.68,.22),'安慰':(-.08,.27),
 '鼓励':(.03,.22),'担忧':(.31,.19),'失落':(.15,.24),'晚安':(.00,.27),
 '认真':(-.23,.20),'释然':(.54,.255),'坚定':(.33,.19),'问候':(.51,.21)}
# Different intonation centres; always measured relative to the speaker.
_SOURCES.update({'惊恐':'好奇','害怕':'担忧','微恼':'担忧','严怒':'低沉','生气':'好奇',
    '轻蔑':'俏皮','得意':'俏皮','愉快':'开心','欢笑':'开心','亲昵':'温柔','放松':'温柔',
    '疑惑':'好奇','悲伤':'低沉','意外':'好奇','傲娇':'俏皮','困倦':'低沉','浅笑':'温柔'})
_EMPHASIS={
 '惊恐':'吓坏|吓死|吓得','害怕':'有点|害怕|怕','生气':'生气|恼火|瞪','微恼':'不喜欢|不高兴|别再|有点',
 '严怒':'绝不|休想|不许|气炸|生气|气死','警觉':'当心|小心|仔细|留意|保护','冷静':'冷静|别慌|先',
 '冷淡':'不在乎|无关|没兴趣','自信':'交给我|有把握|包在|没问题|肯定','轻蔑':'才不|鄙视|看不上|看不起|不屑',
 '得意':'厉害|就说|夸夸|猜中|佩服','困扰':'纠结|难办|为难|烦恼','欢笑':'哈哈|好笑|笑得|笑死',
 '疑惑':'不懂|不对劲|不明白|没听错|什么|哪里|怎么','晕眩':'头晕|晕|天旋地转','疼痛':'疼|痛',
 '悲伤':'好难过|伤心|难过|心痛|眼泪|哭','傲娇':'才没|才不|吃醋','羞涩':'脸红|害羞|不好意思|夸我',
 '鼓励':'相信|一定|加油|能行|最棒|可以的','安慰':'别怕|陪着|没关系|慢慢|陪你|在呢'}
def _focus_local(text,kind):
    exp=_EMPHASIS.get(kind)
    m=re.search(exp,text) if exp else None
    if m:return min(.82,max(.15,(_count(text[:m.start()])+.5*_count(m[0]))/max(1,_count(text))))
    # With no explicit stress cue, the attitude of the line determines
    # which syllables carry the pitch accent. Keep lexical cues anchored.
    focus=_focus(text,kind)
    shift={'羞涩':.23,'微恼':.13,'严怒':-.11,'悲伤':.10,'担忧':.21,'惊喜':.11,
           '害怕':.08,'得意':-.10,'轻蔑':-.09,'冷淡':.13,'疑惑':.16}
    return min(.82,max(.15,focus+shift.get(kind,0)))

def _pitch_track(x,sr):
    import parselmouth as pm
    if len(x)<.105*sr:return None
    sound=pm.Sound(x,sr)
    track=sound.to_pitch(.010,125,710)
    hz=track.selected_array['frequency']
    valid=(hz>0)&(track.selected_array['strength']>=.50)
    if valid.sum()<8:return None
    return sound,track.xs()[valid],12*np.log2(hz[valid]/342.)

def register(x,sr,previous=None,*,voiced=None):
    """Track a robust speaking register, not the literal last tone."""
    track=_pitch_track(x,sr)
    if track is None:return previous
    _,times,f0=track
    if len(f0)<9:return previous
    # Reuse Praat's voiced centres when measuring the accepted take. This
    # keeps breaths and trailing digital silence out of level comparisons.
    if voiced is not None:voiced.append(times)
    # Last 0.85 s retains the speaker's recent direction. Avoid chasing a
    # high final particle, a low third tone or a single unvoiced boundary.
    body=f0[times>times[-1]-.85]
    recent=float(np.median(body))
    m=.56*float(np.median(f0))+.44*recent
    if previous is not None and len(f0)<22:m=.6*m+.4*previous
    return float(np.clip(m,-5.,4.))

def _pitch_ok(t,f0,out,sr):
    after=_pitch_track(out,sr)
    if after is None:return False
    _,u,g=after
    step=np.searchsorted(u,t)
    k=np.clip(step,0,len(u)-1)
    j=np.clip(step-1,0,len(u)-1)
    k=np.where(abs(u[k]-t)<abs(u[j]-t),k,j)
    mask=abs(u[k]-t)<.008
    if mask.mean()<.88:return False
    delta=g[k]-f0
    if np.percentile(abs(delta[mask]),95)>1.68:return False
    # Reject octave glitches, new short glides and changes that reverse a
    # clear lexical rise or fall within 70 ms.
    if np.count_nonzero(mask & (abs(delta)>4.))>=2:return False
    near=mask[7:] & mask[:-7] & ((t[7:]-t[:-7])<.079)
    dif=(f0[7:]-f0[:-7])[near]
    alt=(g[k[7:]]-g[k[:-7]])[near]
    if np.any((abs(dif)>1.1)&(alt*dif<0)):return False
    return len(dif)<5 or np.percentile(abs(alt-dif),94)<.87

def _vowel_center(x,sr,times,target):
    # Constrain the linguistic focus to its immediate neighbourhood. Use
    # voiced energy only, never attract the accent to a loud sibilant.
    near=times[np.abs(times-target)<=.086]
    if len(near)<4:return target
    radius=int(sr*.014)
    idx=(near*sr).astype(int)
    idx=idx[(idx>=radius)&(idx+radius<len(x))]
    if len(idx)<4:return target
    samples=x[idx[:,None]+np.arange(-radius,radius)]
    energy=np.sqrt(np.mean(samples*samples,axis=1))
    if not np.isfinite(energy).all() or energy.max()<.008:return target
    weight=np.minimum(energy,np.percentile(energy,82))*np.exp(-((idx/sr-target)/.062)**2)
    return target+float(np.clip(np.average(idx/sr,weights=weight)-target,-.042,.042)) if weight.sum()>1.e-6 else target

def _bend(x,sr,q,prev,retime=False):
    from parselmouth.praat import call
    home,accent,tail,level,opening,width,_,_=_SHAPE[q.kind]
    if q.kind in _OPEN:opening,width=_OPEN[q.kind]
    track=_pitch_track(x,sr)
    if track is None:return x,np.ones(2),prev
    s,times,f0=track
    med=float(np.median(f0))
    spread=float(np.percentile(f0,90)-np.percentile(f0,10))
    start,end=float(times[0]),float(times[-1])
    span=end-start
    if span<.11:return x,np.ones(2),prev
    delivery=calibration.style(q.kind)
    strength=q.strength*delivery.energy
    # Preserve Mandarin vowel tones and avoid overacting short, breathy exclamations.
    strength*=float(np.clip(.78+.26*span,.79,1.))
    warm=q.kind in ('安慰','晚安','亲昵','释然','浅笑','放松','鼓励')
    sharp=q.kind in ('生气','严怒','惊恐','警觉','急切','欢笑','得意','欣喜','惊喜')
    cool=q.kind in ('冷静','冷淡','失落','悲伤','困倦','晚安','轻蔑','认真','严怒')
    # Pitch contour is intentionally slower than syllabic movement. A
    # monosyllable needs room for its own lexical tone before any acting.
    room=float(np.clip((span-.14)/.78,.10,1.))
    dynamics=float(np.clip(1.14-.061*(spread-6),.33,1.))
    tone=strength*room*dynamics
    last=f0[times>=end-.14]
    slope=float(np.median(last[-4:])-np.median(last[:4]))
    if q.question and not (warm or cool or q.kind in ('担忧','疼痛','害怕','羞涩')):
        tail=max(.44,tail)
    if not q.end:tail=max(-.20,tail)
    h=tail*tone*float(np.clip(.82-.14*abs(slope),.14,.77))
    if q.question and slope>1.0:h*=.18
    # A neutral Mandarin particle should not become the point of stress.
    # Let the rise be carried on the syllable *before* ma.
    if q.ma:h=0.
    # Broad register and a decaying bridge, always computed from actual
    # audio. A high-energy opening need not match a low terminal syllable.
    offset=.62*home*strength-.24*float(np.clip(med,-3.5,3.5))
    if med>3.6:offset=min(offset,-.48)
    if med< -4.2:offset=max(offset,.18)
    bridge=0.
    if prev is not None:
        # Take the measured onset into account without chasing a single syllable.
        head=f0[times<start+min(.43,.46*span)]
        onset=np.clip(float(np.median(head))-med,-1.4,1.4) if len(head)>=15 else 0.
        jump=med+offset-prev
        offset-=math.copysign(min(.67,.33*max(0.,abs(jump)-.75)),jump)
        move=jump+.38*onset
        bridge=-math.copysign(min(.60,delivery.bridge*.25*max(0.,abs(move)-.86)),move)
        # Ease a marked register change through the onset, leaving the word accent intact.
        opening*=1.-min(.40,max(0.,abs(move)-1.4)*.14)
    offset=float(np.clip(offset,-.97,.91))
    loud=accent*tone*.81
    width=max(.165,min(span*width,.30))
    center=float(np.quantile(times,q.focus))
    if span>.46:center=_vowel_center(x,sr,times,center)
    if q.ma:center=min(center,max(start,end-.205))
    end_len=max(.165,min(.31,span*.32))
    release=min(end,center+width*(1.45 if sharp else 1.8))
    after=(-.43 if sharp else -.24 if cool else -.12)*tone
    if q.question:after*=.24
    terms=[(bridge,start,min(.33,max(.19,span*.35))),(opening*tone*.58,start,.22),
           (loud,center,width),(after,release,width*1.08),(h,end,end_len)]
    # Keep a distinct broad contour for each mood without piling up
    # multiple competing accents on the final vowel.
    template=calibration.contour(q.kind,_CONTOUR[_SOURCES.get(q.kind,'平静')])
    for j,value in enumerate(template):
        if j>=3 and (q.question or abs(slope)>1.6):continue
        terms.append((value*tone*(.29 if sharp else .21),float(np.quantile(times,(j+.5)/5)),max(.19,min(.36,span*.19))))
    formula=f'{offset-.25*loud:.6f}'+''.join(f' + ({a:.5f})*exp(-((x-{at:.6f})/{w:.6f})^2)' for a,at,w in terms)
    if q.ma:
        formula=f'({formula})*(0.16+0.84/(1+exp((x-{end-.196:.5f})/.043)))'
    out=x
    # Transient or breath-dominated audio keeps its waveform. Use only
    # volume and timing for emphasis when pitch cannot be tracked safely.
    # The *net* pitch movement matters. Avoid resynthesizing a nearly unchanged
    # pitch tier or noisy/discontinuous pitch centres that would cause buzzing.
    net=offset-.25*loud+sum(a*np.exp(-((times-at)/w)**2) for a,at,w in terms)
    if q.ma:net*=.16+.84/(1+np.exp((times-end+.196)/.043))
    adjacent=np.diff(times)<.014
    octave=np.any(adjacent & (abs(np.diff(f0))>7.5))
    reliable=len(times)>=20 and len(times)*.01>=.39*span and not octave
    if span>.25 and reliable and spread<14.2 and np.percentile(abs(net),82)>.31:
        try:
            manip=call(s,'To Manipulation',.010,125,710)
            tier=call(manip,'Extract pitch tier')
            call(tier,'Formula',f'self * 2^((1.09*tanh(({formula})/1.09))/12)')
            call([tier,manip],'Replace pitch tier')
            trial=call(manip,'Get resynthesis (overlap-add)').values[0].astype('float32')
            if len(trial)==len(x) and np.isfinite(trial).all() and _pitch_ok(times,f0,trial,sr):out=trial
        except (ValueError,RuntimeError):
            out=x

    t=np.linspace(0,len(x)/sr,max(20,round(len(x)/sr*125)))
    peak=np.exp(-((t-center)/(width*1.12))**2)
    ending=np.exp(-((t-end)/end_len)**2)
    first=np.exp(-((t-start)/.22)**2)
    levels=strength*(level+(.81+accent*.92)*(peak-.29)+(.22 if q.question else -.79)*ending)
    if sharp:levels+=.51*first-.38*np.exp(-((t-release)/.20)**2)
    if warm or cool:levels-=.35*ending
    if q.kind=='羞涩':levels+=.56*peak-1.72*first-1.21*ending
    if q.kind=='悲伤':levels-=.42*first+.84*ending
    if q.kind=='担忧':levels+=.91*ending-.54*first+.66*peak
    if q.kind=='严怒':levels-=.93*np.exp(-((t-release)/.18)**2)
    if q.kind=='微恼':levels+=.72*peak-.73*ending
    if q.kind=='惊喜':levels+=1.02*ending-.67*np.exp(-((t-release)/.15)**2)
    if q.kind=='惊恐':levels-=.88*ending
    if q.kind in ('冷淡','冷静'):levels-=.41*peak
    # Accent the stressed word with breath energy instead of raising every vowel.
    # Already animated delivery requires less intervention.
    stress=room*dynamics*min(1.12,strength)
    if sharp:
        levels+=stress*(.78*peak-.43*np.exp(-((t-release)/.19)**2))
    elif warm:
        levels+=stress*(.52*peak-.26*first-.18*ending)
    elif q.question and not q.ma:
        levels+=stress*(.38*peak+.32*ending)
    elif q.kind in ('讲解','认真','坚定','好奇','俏皮'):
        levels+=stress*(.62*peak-.24*first)
    # A quiet voice needs more contrast, not more pitch shifting.
    # Ease back after a focal vowel. Keep the original consonants audible.
    if span>.55 and not q.ma:
        contrast=float(np.clip((8.-spread)/5.,0.,1.))*room*strength
        tail_relief=np.exp(-((t-release)/.225)**2)
        levels+=contrast*((.87 if sharp else .48 if warm else .34)*peak-.29*tail_relief)
    levels+=delivery.gain
    if prev is not None:
        levels*=1.-(.26*first*min(1.,abs(jump)/2.4))
    gain=10**(np.clip(levels*(.78+.22*room),-2.60,2.10)/20)
    # Never allow post-processing to erase a syllable or replace a consonant.
    def envelope(y):
        k=sr//100
        return np.sqrt(np.pad(y*y,(0,(-len(y))%k)).reshape(-1,k).mean(1)+1e-9)
    raw=envelope(x);post=envelope(out)
    if (np.any((raw>.014)&(post<.25*raw)) or np.max(abs(out))>max(.30,1.7*np.max(abs(x)))):
        out=x
    return out,gain,register(out,sr,prev)



# Position of the gentle lengthening, width and total time allowance.
# Only add complete pitch periods on stable vowels. Never skip samples,
# stretch a fricative, duplicate an attack or alter a stop consonant.
_VOWEL={
 '羞涩':(.23,.19,.068),'悲伤':(.64,.31,.091),'担忧':(.73,.17,.045),
 '冷淡':(.37,.28,.032),'害怕':(.28,.24,.043),'思索':(.32,.23,.057),
 '微恼':(.46,.16,.033),'严怒':(.22,.12,.025),'惊喜':(.74,.17,.038),
 '疑惑':(.74,.24,.041),'困倦':(.60,.30,.058),'失落':(.54,.29,.053)}
def _vowel_ease(y,sr,q):
    if q.kind not in _VOWEL or len(y)<.83*sr or q.question:return y
    track=_pitch_track(y,sr)
    if track is None:return y
    _,ts,h=track
    valid=np.flatnonzero((np.diff(ts)<.013)&(abs(np.diff(h))<.31))
    if len(valid)<5:return y
    center,width,budget=_VOWEL[q.kind]
    n=round(.009*sr)
    lo,hi=round(.00165*sr),round(.0067*sr)
    step=round(.013*sr)
    energy=np.cumsum(np.r_[0.,y.astype('float64')**2])
    base=(max(.008,float(np.sqrt(energy[-1]/len(y)))*.38)**2)*n
    cap=min(int(len(y)*budget*.27),round(.016*sr))
    points=[]
    for pos in range(max(int(.045*sr),hi),len(y)-int(.07*sr),step):
        rel=pos/len(y)
        importance=np.exp(-((rel-center)/width)**2)
        if importance<.18:continue
        ref=energy[pos+n]-energy[pos]
        if ref<base:continue
        prev=y[pos-hi:pos-lo+n]
        unit=y[pos:pos+n]
        c=np.correlate(prev,unit,mode='valid')
        ener=energy[pos-hi+n:pos-lo+n+1]-energy[pos-hi:pos-lo+1]
        r=c/np.sqrt(np.maximum(1.e-12,ref*ener))
        peaks=np.where((r[1:-1]>=r[:-2])&(r[1:-1]>=r[2:])&(r[1:-1]>.90))[0]+1
        if not len(peaks):continue
        ix=int(np.searchsorted(ts,pos/sr))
        if ix<2 or ix+2>=len(ts) or ts[ix+2]-ts[ix-2]>.046:continue
        band=h[ix-2:ix+3]
        if np.ptp(band)>.72:continue
        period=sr/(342.*2**(np.median(band)/12))
        j=int(peaks[np.argmin(np.abs(hi-peaks-period))])
        if abs(hi-j-period)>.075*period or r[j]<.963:continue
        if not (.7*ref<ener[j]<1.43*ref):continue
        lag=hi-j
        points.append((importance*r[j],pos,lag))
    if not points:return y
    selected=[];added=0
    for _,pos,lag in sorted(points,reverse=True):
        if added+lag>cap or any(abs(pos-k)<sr*.044 for k,_ in selected):continue
        added+=lag
        selected.append((pos,lag))
    if not added:return y
    fade=np.sin(np.linspace(0,np.pi/2,n,dtype=y.dtype))**2
    chunks=[];start=0
    for pos,lag in sorted(selected):
        chunks.extend([y[start:pos],y[pos:pos+n]*(1-fade)+y[pos-lag:pos+n-lag]*fade])
        start=pos+n-lag
    return np.concatenate(chunks+[y[start:]])

def shape(clips,sr,phrases,previous=None):
    if len(clips)!=len(phrases):raise ValueError('invalid phrase plan')
    shaped=[];levels=[];pauses=[]
    for i,(x,q) in enumerate(zip(clips,phrases)):
        if q.performed:
            out,gain=x,np.array([q.performed,q.performed*.99])
            # Short exclamations do not set the pitch of the next words.
        elif len(x)<.25*sr or q.kind=='平叙':
            out,gain=x,np.ones(2)
            previous=register(x,sr,previous)
        else:out,gain,previous=_bend(x,sr,q,previous)
        if out is not x and not q.ma:out=_vowel_ease(out,sr,q)
        shaped.append(out);levels.append(gain)
        gap=q.pause+calibration.style(q.kind).pause_ms*.001
        if i+1<len(phrases):
            nxt=phrases[i+1].kind
            if q.kind in ('安慰','失落','担忧') and nxt in ('鼓励','释然'):gap+=.022
            if q.kind==nxt=='讲解':gap-=.016
            # Recorded sounds have their own categories (e.g. 害羞, 敲门).
            # They already have measured pauses and may have no synthetic contour.
            if not q.performed and not phrases[i+1].performed and _FAMILY.get(q.kind)!=_FAMILY.get(nxt):
                # Leave room for a change in intent, not a full stop at every comma.
                contrast=abs(_SHAPE[q.kind][0]-_SHAPE[nxt][0])
                gap+=min(.027,(.013 if q.end else .004)+contrast*.009)
            if not q.end:
                gap-=.012
                if q.kind==nxt and not q.performed:
                    # A short lead-in joins closely. A long group has a little more room.
                    duration=len(x)/sr
                    gap+=float(np.clip((duration-1.5)*.026,-.019,.024))
                if q.kind in ('安慰','放松','亲昵') and nxt in ('鼓励','坚定'):gap+=.012
            if q.end and q.kind==nxt:gap-=.014
            if not q.performed and not phrases[i+1].performed:
                # Give a long thought room to settle, keep a quick clarification
                # connected. Count only speech, not the decoder's padding.
                span_s=len(x)/sr
                if q.end and span_s>2.3:
                    gap+=min(.026,(span_s-2.3)*.014)
                elif not q.end and q.kind==nxt and span_s<1.25 and not q.question:
                    gap-=min(.014,(1.25-span_s)*.031)
        if q.performed:gap=q.pause
        pauses.append(min(.24,max(.068,gap)))
    # Limit sudden level jumps between voices with different emotional energy.
    # The words and pauses remain untouched, so alignment timings stay valid.
    for i in range(1,len(levels)):
        if phrases[i-1].performed or phrases[i].performed:continue
        if phrases[i-1].kind==phrases[i].kind:continue
        before,after=levels[i-1],levels[i]
        delta=20.*math.log10(max(.1,float(np.mean(after[:8])))/max(.1,float(np.mean(before[-8:]))))
        if abs(delta)<=1.55:continue
        fade=min(len(after),22)
        if fade<4:continue
        db=math.copysign(min(.86,(abs(delta)-1.55)*.45),delta)
        after[:fade]*=10.**(-db*np.cos(np.linspace(0.,np.pi*.5,fade))**2/20.)
    return Performance(shaped,levels,pauses,previous)
