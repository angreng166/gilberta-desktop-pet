"""Bidirectional local names for *the constrained choice only*.

Qwen reads a short intent instead of guessing what an opaque asset suffix
means. Acting IDs, parser names, pose variants and all clocks stay untouched.
"""
import re
from functools import lru_cache
from semantic_cards import MOTIONS, FACES

def _table(source, reference):
    rows = [item.split(':',1) for item in source.split()]
    choices = {int(k):name for k,name in rows}
    if len(rows) != len(reference) or choices.keys() != reference.keys() or len(set(choices.values())) != len(choices):
        raise ValueError('Gesture / face aliases out of sync')
    return choices

INTENT = _table("""
3:整理头发 4:坐久活动 5:趣事轻笑 6:轻松闲聊 7:自己犯困 11:被夸掩面 12:郑重致谢
13:一起欢呼 24:说明原理 25:举例打比方 28:应邀陪伴 29:实用小招 31:改用别法 35:坚定拒绝
37:忙完舒展 38:强调重点 40:久别欢迎 41:招呼挥别 49:督促鼓劲 59:期待揭晓 62:忍住笑意
65:绕晕了 68:紧张迎战 72:接过东西 82:自我介绍 99:合影留念 102:指出方位 105:诚心祝愿
114:被发现了 117:耐心倾听 124:想象憧憬 136:被夸害羞 139:放下换题 142:听错改正
144:推荐选择 147:私下分享 148:点头赞同 149:摇头否定 150:两相比较 152:分步讲解
154:补充几点 175:耳朵反应 178:推敲线索 208:为你加油 222:为你庆贺 223:好奇猜测
287:失落安慰 289:应邀亲近 602:亲密交心 605:比划尺寸 608:回应感谢 616:放声大笑 627:梳理清单
""", MOTIONS)

NUANCE = _table("""
0:骤然惊恐 1:胆怯害怕 2:生气 3:压住怒气 4:微微嗔怪 5:严厉生气 6:怒视警告 7:怒不可遏
8:受阻恼火 9:克制不悦 12:持续惊惧 13:出错惊慌 14:卖关子 15:逗你玩
16:仔细观察 17:有把握 18:轻蔑 19:沉着冷静 20:冷淡收场 21:鄙视恶行 22:小得意 23:不屑取巧
24:中性核实 25:心生好感 26:警觉守望 27:如愿开怀 28:真心高兴 29:日常愉快 30:可爱眯笑
31:陪听 32:有点为难 33:犹豫纠结 34:轻快欢笑 35:大笑不止 36:困得眯眼 37:平稳回顾
38:自然平叙 39:轻微吃痛 40:剧痛难忍 41:坚定保护 42:耐心等待 43:随口补充 44:柔声晚安
45:刚跑到 46:有点晕 47:好奇追问 48:没听明白 49:悠闲放松 50:闭眼小睡 51:期待落空
52:歉疚遗憾 53:自己难过 54:强忍眼泪 55:深切悲痛 56:离别悲伤 57:体谅难处 58:郑重认真
59:害羞 60:温柔浅笑 61:友好微笑 62:暖心甜笑 63:如释重负 64:快步赶路 65:全力奔跑
66:意料之外 67:惊讶 68:震惊 69:突然惊喜 70:惊喜难信 71:发现细节 72:突然想起 73:恍然大悟
74:怀疑核实 75:闭目沉思 76:静心推敲 77:努力回想 78:换个角度 79:威严制止 80:嘴硬在意
81:有点吃醋 82:天旋地转 83:担心对方
""", FACES)

@lru_cache(maxsize=1)
def _terms():
    from performance import _actions, SPEECH_IDS
    from speech_contract import FACE_NAMES, FACE_ID
    if SPEECH_IDS!=INTENT.keys() or set(FACE_ID.values())!=NUANCE.keys():
        raise ValueError('Director library changed')
    fields={_actions[k]:label for k,label in INTENT.items()}
    fields.update({FACE_NAMES[k]:label for k,label in NUANCE.items()})
    if len(fields)!=len(INTENT)+len(NUANCE):raise ValueError('Ambiguous source name')
    rule=re.compile(r'"('+'|'.join(map(re.escape,fields))+r')"(?!\s*\[[轻中强]+\])')
    return (rule,fields,{name:_actions[k] for k,name in INTENT.items()},
            {name:FACE_NAMES[k] for k,name in NUANCE.items()})

def encode(grammar):
    pattern,values,_,__=_terms()
    def token(m):return '"'+values[m[1]]+'"'
    return '\n'.join(pattern.sub(token,line) if line.startswith(('first ::=','plan ::=')) else line
                     for line in grammar.split('\n'))

def decode(cue):
    if not cue:return ''
    _,__,moves,faces=_terms()
    def original(pair):
        if pair.count('·')==2:
            left,right,mood=pair.split('·')
            if left in faces:left,right=right,left
            if (len(mood)!=3 or mood[-1] not in '轻中强' or right not in faces
                    or left not in moves and left!='静听'):return ''
            return mood+moves.get(left,'静听')+'·'+faces[right]
        left,sep,name=pair.partition('·')
        # Unknown tokens remain invalid under performance.parse, never map by proximity.
        if not sep or len(left)<4:return ''
        return left[:3]+moves.get(left[3:],left[3:])+sep+faces.get(name,name)
    return '/'.join(original(p) for p in cue.split('/'))


def first_rule(hint):
    """Describe the same valid tuples as the legacy mood-first grammar.
    Reading the more discriminating choice first prevents a generic mood
    from prematurely excluding more specific yet equally natural readings.
    This changes no durations, priorities for later beats, or player data.
    """
    import portrait_range as pr
    from performance import alt, groups, portraits
    options=hint.get('options',{})
    primary=hint.get('primary',0)
    expression_first=hint.get('nuance') is not None and (primary in (0,6,28,117,139,148,178) or hint.get('nuance') in pr._EXPLICIT)
    entries={}
    for mood,(keys,faces) in options.items():
        if mood not in groups:continue
        allowed=portraits(mood)
        for k in keys:
            if k!=0 and k not in groups[mood][0]:continue
            for f in faces:
                if f not in allowed or f not in NUANCE or not pr._compatible(f,k):continue
                a,b=INTENT.get(k,'静听'), NUANCE[f]
                if expression_first:a,b=b,a
                levels='中强' if f in pr._INTENSE else '轻中强'
                entries.setdefault(a,{}).setdefault(b,[]).append((mood,levels))
    # Only merge names when they accept the exact same set of moods.
    chunks=[]
    for label,pairs in entries.items():
        shared={}
        for name,moods in pairs.items():
            shared.setdefault(tuple(moods),[]).append(name)
        choices=[]
        for end,names in shared.items():
            tail=' | '.join('"'+m+'" ['+strength+']' for m,strength in end)
            choices.append(alt(names)+' "·" ('+tail+')')
        chunks.append('"'+label+'" "·" ('+' | '.join(choices)+')')
    return 'first ::= '+' | '.join(chunks) if chunks else ''
