"""Conditional motion and portrait vocabulary for the on-device conversation."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import logging
import semantic_match as sem
import re
from gesture_notes import NOTES as MOTIONS
from portrait_notes import NOTES as FACES
from speech_contract import FACE_NAMES, face_rule
from speech_scenes import clean, forbidden, spoken, avoid_contact, guard
from gesture_context import compatible, minimum, before, after, SCENES

# Expand the parser vocabulary. The sampler receives only context-safe subsets.
EXTRA={
    '惊讶':(66,67,71,72,73,74,68,69,70,0,12,13),
    '好奇':(16,71,72,74),'思考':(16,19,58),'倾听':(37,43,58,32),
    '平静':(24,31,42,43,44,49),'认同':(17,63),'问候':(28,62),
    '告别':(49,61),'感谢':(61,63),'安慰':(58,63),'愉快':(44,49,30),
    '自信':(22,80),'得意':(80,81),'俏皮':(15,80,81,25),'坏笑':(15,22),
    '开心':(27,34,62,63),'庆祝':(29,34,62,68),'激动':(34,45,64,65,67),
    '玩笑':(34,35),'苦恼':(32,46,82),'担心':(16,1,13,45,64),'担忧':(12,16),
    '解释':(19,37,43,76),'强调':(19,16),'害羞':(25,62,80,81),
    '困倦':(44,49,50),'难过':(52,56),'伤心':(54,55,56,39,40),
    '严肃':(16,20,26,41,79),'生气':(3,6,7,79),'恼怒':(3,8,20,81),
    '拒绝':(19,9,18,20,21,23),'无奈':(33,49),'道歉':(53,58)
}
# Strong special-purpose presets require an explicit context for the *actor*.
_RESTRICTED={
    (0,12,13):r'惊恐|吓到你|吓你|吓坏|突然.{0,4}(?:巨响|炸雷|蹦出)|惊慌',
    (1,):r'你.{0,6}(怕|害怕|胆小)|害怕的表情',
    (3,5,6,7,79):r'暴怒|大怒|怒视|威慑|严厉警告|你.{0,8}(?:生气|发火)|气炸',
    (18,20,21,23):r'轻蔑|冷淡|鄙视|不屑|冷冷地',
    (26,41):r'战备|警戒|戒备|严阵以待',
    (39,40):r'演.{0,4}(?:受伤|痛苦|疼痛)|疼痛的表情',
    (45,64,65):r'你.{0,8}(赶时间|赶路|冲刺|跑起来|快跑)|急切地',
    (46,82):r'绕口令|绕晕|听晕|你.{0,5}(晕|眼冒金星)',
    (50,):r'晚安|困不困|睡意|睡觉|闭眼|眼皮|你困',
    (54,55):r'悲痛|永别|去世|伤心欲绝|悲伤的表情',
    (69,70):r'大吃一惊|惊呆|吓一跳|太震惊|大惊失色',
    (75,):r'闭眼|闭上眼',
    (34,35):r'哈哈|笑话|笑出声|笑死|笑喷|好笑|逗乐|捧腹',
    (80,81):r'傲娇|嘴硬|吃醋|不服气|得意|夸你|最喜欢你|偏心',
}
_GATES={i:re.compile(expr) for ids,expr in _RESTRICTED.items() for i in ids}
def allowed_face(i,user):
    if i not in FACES:return False
    if i not in _GATES:return True
    for part in re.split('[，,。；;！？!?]',user):
        if not _GATES[i].search(part):continue
        if re.search('别|不要|不用|不再|并不|不必|不想|不会|不能|不觉得|不许|没有|假如|要是|并非|不算',part):continue
        return True
    return False

@lru_cache(maxsize=1)
def _index():
    try:
        from recall_local import encoder
        import numpy as np
        enc=encoder()
        if enc is None:return None
        with np.load(Path(__file__).with_name('agency_zh.npz'),allow_pickle=False) as data:
            vectors,ids=data['vectors'],data['ids']
        if vectors.shape!=(len(ids),512):return None
        return enc,vectors,ids
    except (ImportError,OSError,ValueError,RuntimeError,KeyError):
        return None

def relevance(user,previous):
    # One shared CPU embedding. Never embed history in isolation or persist queries.
    query=user
    if previous and len(user)<18 and re.match('那|它|这个|这两|还有|然后|后来|刚才|接下来|再说',user):
        query=user+'。上句提到'+previous[:26]
    scores=[{},{}]
    bank=_index()
    if bank is not None:
        enc,matrix,ids=bank
        sim=matrix@sem.encoding(query,enc)
        for (kind,k),value in zip(ids,sim):
            d=scores[int(kind)]
            d[int(k)]=max(float(value),d.get(int(k),0.))
    narrow=re.sub(r'\W','',user)
    for d,notes in zip(scores,(MOTIONS,FACES)):
        for k,(_,terms) in notes.items():
            hit=max((len(word) for word in terms.split('|') if word in narrow),default=0)
            if hit:d[k]=max(d.get(k,0),min(.94,.65+.045*hit))
    return scores

# Conversational intent can change while the subject stays the same.
# Each entry offers several readings. Never put a suggested answer in the prompt.
SCENE_CHOICES=[
 ('别急着.{0,5}(分析|想办法)|只想.{0,5}(听|陪)|听我.{0,2}讲完','倾听 安慰',(117,28),(58,57),'留出空间，不提方案'),
 ('一直.{0,6}(?:没有?收到|没等到|在等).{0,5}(?:结果|回复|回音|回信|消息)|心里.{0,3}没底|还没出结果|忐忑|悬着|等.{0,6}回信','担忧 倾听 安慰',(117,28,287),(83,57),'结果未定，接住不安，别提前庆祝或断言失败'),
 ('(?:松|喘).{0,3}口气|如释重负|缓过来|放下心|放心了','愉快 认同 平静',(6,28,148),(63,49,44),'紧绷刚过去，语气松下来'),
 ('(?:只|就).{0,5}(?:你我|我们俩|咱俩|你知道)|不让.{0,4}知道|不能外传|第三个.*知道|说悄悄话|小秘密','俏皮 强调 倾听',(147,117,28),(16,60,14),'声音放轻，听对方分享，不猜秘密'),
 ('(?<!别)(?<!不)猜.{0,7}[吗呀呢嘛？?]|猜得到|先不告诉|卖个关子','好奇 俏皮 思考',(223,178,59),(47,74,77),'对方请你猜时，给出一个具体猜测，保留悬念'),
 ('(?:两种|这俩|两款|两边|两个).{0,12}(?:各|哪个|对比|区别)|各有.{0,6}(?:特色|感觉|味道|特点)','解释 思考',(150,178,144),(76,58,78),'先分别说特点，再谈取舍'),
 ('(?:多大|尺寸|巴掌|手掌|几厘米|多宽|多长).{0,6}(合适|大小|好|适合|差不多)|比划.{0,4}(大小|宽度)','思考 解释',(605,144,178),(77,58),'从实际大小判断，不虚构测量'),
 ('给你.{0,6}(看看|瞧瞧|尝尝|一份|一张)|寄给你|想收到|递给你|给你留了','好奇 开心 愉快',(72,59,608),(47,62,61),'接住分享的心意，未收到时只表达期待'),
 ('(?:只有|还是|就数|只有你最|果然是)你.{0,4}(懂|理解|明白)|你懂我|对我来说很特别','害羞 愉快 感谢',(602,136,608,59),(25,62,59),'被信任，用自己的感受回应，不复述原句或替对方解释'),
 ('打成了|写成了|看岔|差点闹|闹了个笑话|口误|笔误|打错字','玩笑 愉快 俏皮',(5,62,608),(30,34,14),'轻松接住趣事，别挖苦对方'),
 ('镜头.{0,5}(留|看|笑)|合影|拍张照|拍个照|一起拍','开心 愉快 俏皮',(99,608),(30,28,62),'回应一起留念的邀请'),
 ('我.{0,10}(入选了|通过了|被录取|考上了|拿到证书|成功了|得奖了)|(?:居然|竟然|真的|终于).{0,3}(入选|通过|获奖|被选中)','庆祝 激动 惊讶',(222,99,13,59),(67,27,28),'这是好消息，先惊喜，再真诚祝贺'),
 ('猜错了|被发现了|你露馅','害羞 苦恼',(114,136,175),(32,59),'坦率地承认小尴尬'),
 ('只好|真拿.{1,4}没办法|好气又好笑','无奈 玩笑',(6,114,139),(32,33),'有点无奈，也给对方留余地'),
 ('我回来了|我回来啦|回来咯|久等了|终于见到你','问候 愉快',(40,41,148),(29,62,61),'先欢迎，再简短回应分享的内容'),
]
_SCENES=[(re.compile(p),s.split(),a,f,h) for p,s,a,f,h in SCENE_CHOICES]
_PRIME={k:(m,s) for k,m,s,*_ in SCENES}
def unique(values):return list(dict.fromkeys(values))
def options(p,user,grammar,sc):
    found=p.active_scene(user)
    primary=found[0] if found else 0
    fixed=re.findall(r'"(..)" \[轻中强\]',grammar.split('first ::=')[-1]) if 'first ::=' in grammar else []
    outcome=p.outcome(user)
    if p.farewell(user) or (re.search(p._goodbye,user) and not p._wave_veto.search(user) and not forbidden(41,user)):
        return ['告别','感谢'],(41,148),(44,60,61),'自然告别，挥手留到道别的话',41
    if p.declining_advice(user):
        return ['倾听','安慰'],(117,28),(58,57,60),'他只想说说感受，简短接话，不列举建议，不催促',117
    if p.wants_quiet(user) and primary==139:
        return ['平静','倾听'],(139,28),(38,43,49),'安静陪伴，少说话，不催促',139
    if p.wants_quiet(user) or p.reassure_first(user) or p.setback(user) or outcome=='失落':
        return fixed or ['倾听','安慰'],(117,287,28),(57,58,83),'不代替对方做决定，不催人振作',primary
    if primary in (147,72,608,627) and found and (primary!=608 or found[2]=='害羞'):
        return [found[1],found[2]],{147:(147,),72:(72,59),608:(608,602,136),627:(627,29,31)}[primary],{
            147:(14,60,16),72:(47,62,61),608:(62,63,25),627:(38,58,76)}[primary],'回应现在的感受' if primary==608 else '贴合当前话题',primary
    if p.tentative_result(user) and primary!=99:
        return ['思考','倾听','平静'],(178,28,6),(58,38,76),'结果还没确认，回应假设或疑问，不提前庆祝',0
    if not p.definition(user):
        for regex,moods,actions,faces,hint in _SCENES:
            if not regex.search(user):continue
            if actions[0]==72 and re.search('(?:不想|拒绝|不要|不愿|不希望|别|不打算).{0,6}(?:收|寄|递|给)|怎么寄|填地址',user):continue
            if actions[0]==602 and re.search('你懂我吗|不懂我|不理解我|你真的懂|[?？]',user):continue
            if actions[0]==5 and not re.search('闹.{0,4}笑|差点|看岔|笑话|写错|打错|口误|笔误|搞错|手滑|哈哈|居然.{0,10}(?:打|写)成',user):continue
            if actions[0]==223 and not guard(223,user):continue
            if actions[0]==222 and (p.pending_result(user) or p.tentative_result(user) or forbidden(99,user)):continue
            if actions[0]==147 and re.search('别说|不要说|不用保密|怎么做|如何',user):continue
            if all(forbidden(k,user) for k in actions):continue
            if fixed and primary and primary not in actions and primary not in (6,24,28,29,99,148,608):continue
            safe=tuple(k for k in actions if not forbidden(k,user))
            return moods,safe,faces,hint,safe[0]
    if found:
        return unique([found[1],found[2]]+fixed),(primary,),(),'',primary
    if fixed:return fixed,(),(),'',0
    # Weak neighbours inform the ranking only. Keep ordinary conversation open.
    best=max(sc,key=sc.get,default=0)
    if (best and sc[best]>=.62 and best in _PRIME and guard(best,user)
        and best not in (289,287,222,13,99,72,147,602,5,62,616)
        and (best not in _NEED or re.search(_NEED[best],user))):
        return unique(list(_PRIME[best])+['平静','愉快']), (best,),(),'',0
    return [],(),(),'',0

_NEED={
 3:'发|头饰|辫',4:'久坐|活动|坐太久|拉伸|伸展',7:'睡|困|哈欠|熬夜',11:'当众|捂脸|羞',
 13:'庆祝|赢|成功|夺冠|录取|入选|晋级|欢呼',35:'不肯|不同意|别|拒绝|骗人|撒谎|不能',
 37:'伸|累|肩|放松|舒展',40:'回来|嗨|好久|早|问候|你好|哈喽',41:'招呼|挥手|再见|见啦|告别|拜拜',
 49:'自信|认真|批评|坚定|骄傲|得意|管管',62:'笑|糗|打错|打成|口误',
 65:'绕|晕',68:'你.{0,7}紧张|担心|捏把汗|吓',72:'给你|接|拿|尝|递|收',
 99:'庆祝|镜头|合影|自拍|合照|拍张|成功|入选|获奖|赢了|考过',102:'左|右|方向|哪边|侧',
 105:'祈|愿|祝',114:'露馅|尴尬|发现|说错|猜错|误会',124:'遐想|想象|白日梦|发呆|幻想|如果能',
 147:'秘密|悄|留给你|第三个|只告诉|低声|小声',152:'先后|步骤|怎么做|怎么安排|顺序|流程',
 154:'补充|两条|还有|列举|除此之外',175:'耳朵|耳尖|耳根',208:'打气|加油|支持我|鼓励',
 222:'通过|成功|祝贺|恭喜|入选|录取|赢了|获奖|选上',223:'猜|关子|好奇|谜|到底',
 287:'没底|心慌|不安|难受|失落|安慰|哄|怕|担心|落选|失败|委屈',
 289:'摸摸|牵手|拉手|抱抱|握住|拥抱|抱我|伸手',605:'厘米|大概多|尺寸|巴掌|多大|手掌|比划|宽度|高度',
 627:'出门|出发|行李|旅行|出差|日程|安排|清单|说明书|行程|笔记|信上|流程|备忘录'}
_NEED.update({k:'笑|哈哈|嘿嘿|好玩|逗|打错|糗|口误|打成|段子' for k in (5,616)})
def _rank(items,scores,history,favorites):
    cnt=Counter(history)
    def value(i):
        similar=scores.get(i,0)
        pref=(.53 if i==favorites[0] else .22) if i in favorites else 0
        return pref+similar-.045*min(4,cnt[i])-.18*(i in history[-3:])
    return sorted(items,key=value,reverse=True)


def response_shift(text,history):
    """The listener responds to the current outcome, not to the earlier fear."""
    from spoken_arc import HYPOTHETICAL,blocked,arc,interpret
    if len(text)>112 or blocked(text,text) or re.search('故事|笑话|想听|怎么做|如何|教我|演示|别笑|别庆祝|不要庆祝|别做|加油|安慰我|鼓励我|不要安慰|先别|安静陪|静静陪',text):return ''
    # A question about the listener can follow an already confirmed event.
    fact=re.split('[！!。]',text,1)[0]
    if HYPOTHETICAL.search(fact) or re.search('要是|还没公布|并非|希望|祝我|没准|等结果|还不确定|说不准|听说|要来|明天|但愿|才怪|吗[？?]?$|[？?]$',fact):return ''
    if not re.search('我|自己|刚才|现在|后来|总算|这次|结果|终于|其实',fact):return ''
    if re.search('同学|同事|他[们的]?|她[们的]?|别人|对方|朋友|小[猫狗熊]',fact):return ''
    trend=arc(fact)
    end=trend[1] if trend else interpret(fact)
    if end=='释然' and not re.search('又开始|但仍|还是很|反而更|但现在更',fact):return '释然'
    if end=='欣喜' and not re.search('没拿|没考|没得|没过|没被|没赢|未能|不想|没能|落选了$|失败了$',fact):
        recent=''.join(x.get('content','')[:80] for x in history[-4:] if x.get('role')=='user')
        if trend or re.search('紧张|担心|害怕|害羞|以为|搞砸|失败|没想到|不安',recent):return '报喜'
    if end=='失落' and trend:return '落空'
    if re.search('卡住|卡了|结巴|紧张|出错|搞砸|尴尬|没发挥好|糟透了',fact) and not re.search('不紧张|没搞砸|没出错|并没有|不再|松口气|电脑|手机|画面|游戏|视频|显卡|音频|网速|声音卡|软件',fact):return '自责'
    return ''

_GUIDE={
 '释然':'回应现在放松的心情，说说刚才那件小事的结果。语气轻松柔和，不夸张，不再渲染紧张。',
 '报喜':'之前只是担心，现在有了好结果。直接说出用户取得的成就，祝贺他，肯定他的努力，不归因于运气。',
 '落空':'原本期待好结果，现在有了落差。先听他说，不急着逗笑或讲道理。',
 '自责':'你不在现场，只知道对方说的情况。温柔回应他的自责，肯定他尝试的勇气。不猜别人怎么看，不评价他的能力和准备。'
}

# Put the *difference* between similar readings next to each choice. A small
# decoder otherwise favours short generic labels such as 笑/点头/静听. These
# are optional opening beats only. Audio length and vetoes remain authoritative.
_READINGS={
    24:('解释 强调',(24,25),(38,58,60),'解释现象背后的原因时用左手叉腰右手讲解，用例子类比才换叉腰讲解变体'),
    5: ('愉快 俏皮',(5,62),(30,29,14),'随口逗乐用轻笑，努力忍笑才用掩笑'),
    62:('俏皮 愉快',(62,5),(30,14,61),'怕当场笑出来用掩笑，小玩笑一带而过用轻笑'),
    65:('苦恼 无奈',(65,114),(46,82,32),'听得晕乎乎用头昏，自己说错才挠鼻，不把对方的不适当笑话'),
    144:('解释 平静',(144,29),(60,38,43),'针对喜好选一个并说理由用右手平举讲解，补实用小窍门用右手平腰讲解'),
    150:('解释 强调',(150,144),(76,58,19),'并列说两边的差别用双手平摊讲解，偏向推荐一个才用右手平举讲解'),
    152:('解释 强调',(152,38),(58,38,19),'有先后顺序用连续讲解，只提醒关键一步用右手向上讲解'),
    627:('平静 解释',(627,152),(38,43,76),'根据已有清单梳理和串讲时用展开讲述，逐步教操作才用连续讲解，不编造内容'),
    605:('思考',(605,178),(77,76,58),'说明实际长宽或大小用看右手左手比划，没有依据需要推想才托下巴思考'),
    124:('思考',(124,178),(76,78,58),'想象一幅画面用托脸，推理求解才托下巴思考'),
    40:('问候',(40,41),(62,61,29),'热烈地欢迎归来用向上挥手，普通问候用向前挥手'),
    41:('告别',(41,148),(44,60,61),'真正道别时向前挥手，只是应下约定时点头'),
    208:('认同 激动',(208,148),(17,61,28),'为他打气用前指鼓励，单纯认同时点头'),
    222:('庆祝 激动',(222,13),(28,29,67),'祝贺他的成果用比耶，一起取得突破用雀跃'),
}
_PAUSE=r'别打断|不要打断|先别说|别说话|不用回答|不用回复|先停一下|安静点|不要出声|别出声|不出声|无声|静音|默读|演示|示范动作|只动嘴|不做动作|不要做动作|别做动作|别动手|原样|复述|照着念|念一遍|只回答|逐字|(?:先别|别|不要|不用|不许|不想|不需要).{0,4}(?:手势|肢体|动作|动手)'
def _reading(p,user,k):
    if p.wants_quiet(user) or p.setback(user) or p.reassure_first(user) or p.tentative_result(user):return
    if re.search('别笑|别乐|别取笑|不许笑|不好笑|别开玩笑|不要笑|不想笑|不想听|别推荐|不要推荐|不用推荐|不用讲|不想比|别比|不用比|不要讲|只听|听我说完|别打岔|先别|等一下|稍后',user):return
    if k in (0,5,6,62) and re.search('(?:你|她).{0,10}(?:憋着笑|憋笑|忍着笑|笑场|掩嘴笑|忍俊不禁|捂嘴笑|笑出声)',user):k=62
    if not k and re.search('偷[偷着]?乐|抿.{0,2}嘴.{0,2}笑|跟着乐|嘴角.{0,3}翘',user):k=5
    if k not in _READINGS or not guard(k,user):return
    if k in (5,62) and re.search('生病|疼痛|难过|伤心|委屈|哭了|道歉|抱歉|失败|不开心|嘲笑|笑话我|笑不出|哪里好笑|失落|严肃',user):return
    if k==65 and (not re.search('你.{0,15}(?:晕|糊涂|冒星星|绕|头大|眼冒金星)|绕口令|听晕',user) or
                  re.search('我.{0,5}(?:头晕|晕了|头痛|恶心)|怎么办|为什么|教我|背一|讲一|读一|念一|来一|说一',user) and not re.search('你.{0,6}(?:晕|糊涂|冒星星)|听晕',user)):return
    if k==24 and not re.search('为什么|什么原因|怎么会|怎么形成|什么原理|怎么回事|原因是|背后原理',user):return
    if k==150 and re.search('纠结|不知道选|帮我选|该不该|拿不定|你觉得哪|适合我|更推荐',user):return
    if k==605 and re.search('年龄|几岁|多久|多长时间|多大年纪|多大了|容量|内存|文件|磁盘|概率|多大把握|多大可能|身高多少岁',user):return
    if k==627 and re.search('一两字|几个字|一句话|只需|只说|简单回答|说个数|简短',user):return
    if k in (40,41) and p._wave_veto.search(user):return
    if k==41 and not (p.farewell(user) or re.search(p._goodbye,user)):return
    if k==208 and not p.encourage(user):return
    if k==222:
        if p.pending_result(user) or re.search('朋友|同学|同事|他|她|别人|没|未|不|假如|希望|吗|[?？]',user):return
        if p.outcome(user)!='喜讯' and not re.search('我.{0,6}(?:考过|得奖|获奖|拿到证书|成功|上岸)[了啦]?',user):return
    modes,keys,faces,reason=_READINGS[k]
    if not all(guard(x,user) for x in keys):return
    return modes.split(),keys,faces,reason,k

@sem.scoped
def guide(body,user,history,choices):
    import performance as p
    from voice_act import literal
    grammar=body.get('grammar','')
    if 'plan ::=' not in grammar or not clean(user) or literal(user) or p.definition(user):return
    if re.search(_PAUSE,user):return
    scan=clean(user)
    previous=next((x.get('content','') for x in reversed(history[-4:]) if x.get('role')=='assistant'),'')
    act,face=relevance(scan,previous)
    moods,preferred,expressive,stance,primary=options(p,scan,grammar,act)
    from everyday_direction import enriched
    moods,preferred,expressive,stance,primary=enriched(scan,history,act,moods,preferred,expressive,stance,primary,
                                                         'first ::=' in grammar)
    shift=response_shift(user,history)
    if shift and not (p.wants_quiet(user) or p.tentative_result(user) or p.definition(user) or
                      re.search('抱|摸|挥手|握手|点头|摇头|合影|拍照|保密|晚安|先说|动作|表情|语气|讲解|技巧|解决|建议|帮我|分析|复习',user)):
        if not primary or primary in (6,28,117,139,148,59,616):
            if shift=='释然':
                moods,preferred,expressive,primary=['认同','愉快','平静','安慰'],(148,28,6,59),(63,60,49),0
            elif shift=='报喜':
                moods,preferred,expressive,primary=['庆祝','惊讶','开心','激动'],(59,13,148,208),(61,28,67),0
            elif shift in ('自责','落空'):
                moods,preferred,expressive,primary=['安慰','倾听'],(117,28,6),(57,60,58),0
            stance=''
    else:shift=''
    reading=None if shift else _reading(p,scan,primary)
    if reading:moods,preferred,expressive,stance,primary=reading
    from everyday_direction import _faces
    from semantic_menu import build
    used=[i[1] for i in choices if len(i)>1 and i[1]]
    faces=[i[2] for i in choices if len(i)>2]
    tracking=list(p.recent)[-10:] or used
    faces=list(_faces)[-12:] or faces
    result=build(p,user,scan,history,(moods,preferred,expressive,stance,primary),act,face,tracking,faces)
    if not result:return
    record,rules,wide,keys,portraits,primary,preferred,stance,ctx,nuance=result
    if '\nfirst ::=' in grammar:
        grammar=re.sub(r'(?m)^first ::=[^\n]*',lambda _: 'first ::= '+' | '.join(rules),grammar)
    else:
        head,sep,tail=grammar.partition('\n')
        if not re.search(r'\bplan\b',head):return
        head=re.sub(r'\bplan\b','first',head,count=1)
        grammar=head+sep+tail+'\nfirst ::= '+' | '.join(rules)
    # Preserve the original number of beats, ordinal rules and output parser.
    if wide and '("/" plan)' in grammar:
        grammar=re.sub(r'(?m)^plan ::=[^\n]*',lambda _: 'plan ::= '+' | '.join(wide),grammar)
    body['grammar']=grammar
    # Only the constrained second field sees the playable labels.
    # Keep the system role cacheable. Do not append after the user's actual request.
    content=body['messages'][-1]['content']
    if shift and not ctx.tag:content+=' '+_GUIDE[shift]
    if primary==223 and '猜' in scan and not re.search('不想|猜错|不猜|别猜|不要猜|公布|答案',scan):
        content+=' 不追问，直接给出一个有趣的猜测，说说你为什么这样猜。'
    if not ctx.tag and primary==117 and re.search('没底|忐忑|不安|等.{0,4}(消息|结果)|没收到',scan):
        content+=' 结果还没公布。承认等待时的忐忑，别保证结果，别轻描淡写地说别急。'
    from semantic_stance import note as delivery
    note=sem.speaking_note(ctx,user) or delivery(scan,ctx,primary,nuance)
    if not note and stance and len(stance)<70 and not re.search('表演|动作|预设|手势|台词|第一行|第二行',stance):note=stance
    if note:
        content+='\n本轮依据：'+note
    from semantic_menu import prompt_choices
    brief=prompt_choices(record,primary,nuance,preferred,portraits,scan,ctx)
    body['messages'][-1]['content']=brief+content
    return dict(primary=primary,preferred=preferred,options=record,open=False,stance=stance,scene=ctx.tag,nuance=nuance)

def suggest(body,user,history,choices):
    # The ordinary grammar always remains a complete offline fallback.
    saved=body.get('grammar')
    try:return guide(body,user,history,choices)
    except Exception as err:
        if saved:body['grammar']=saved
        logging.getLogger(__name__).warning("Dialogue cues unavailable %s",type(err).__name__)
        return None

# When the utterance confirms an intentional choice, let it survive generic
# stance substitution. The ordinary scheduler still owns timing, fades and loops.
_CONFIRMS={
    24:r'因为|所以|那是|这是|原理|由于|造成|导致|形成|来自|水汽|遇冷|折射|反射|光线|水滴',
    72:r'递|给我|收下|收到|期待|好呀|好啊|看看|尝|等着|寄来|给你留',
    147:r'秘密|保密|放心|悄悄|只.{0,5}(?:你|咱|我们)|不告诉|小声|藏好|不会说|守住',
    150:r'两|各|相比|比较|更|适合|一个|另外|另一|而|偏|不如|选|则|都',
    605:r'大小|这么|那么|刚好|正好|宽|高|厘米|巴掌|小一点|大一点|合适|装下|尺寸',
    223:r'猜|好奇|是不是|难道|会不会|不会是|莫非|可能|告诉我|悬念|[？?]',
    99:r'一起|合影|比耶|拍|照|镜头|笑一个|留念|咔嚓|纪念|耶|高兴|好棒|真棒',
    117:r'听|陪|等|没事|慢慢|别急|放心|不容易|别慌|理解|辛苦',
    178:r'想想|看看|也许|可能|好像|合适|猜|应该|觉得|大概|不确定|要不',
    59:r'期待|希望|想看|好想|等不及|愿望|快点|盼|真想|好奇|想听',
    136:r'害羞|脸红|不好意思|夸|难为情|耳朵|别看',
    602:r'害羞|脸红|不好意思|夸|谢谢|多谢|暖|喜欢|感动',
    208:r'加油|支持|一定行|打气|可以的|没问题|相信你',
    152:r'首先|先.{1,22}(?:再|然后|接着)|第一步',
    154:r'还有|其次|另外|第二|第三|补充|再说',
    102:r'左|右|侧|那边|这边',
}
def review(turn,index,beat,text,ms,current,recent):
    import performance as p
    picks=getattr(turn,'model_picks',()) or ()
    hint=getattr(turn,'cue_hint',None)
    if index>=len(picks) or not picks[index] or not hint:return current
    raw,k,face,*_=picks[index]
    if k==24 and (hint.get('primary')!=24 or ms<3350 or re.search('步骤|先做|第一步|列举|具体做法|诀窍',text)):return current
    if k==current or k not in _CONFIRMS or k in recent[-2:]:return current
    if current not in (0,6,28,139,148,29,31,144,24,25,38,59,82,178,608,117):return current
    if k not in p.groups.get(beat[:2],((),))[0] or k not in p.SPEECH_IDS:return current
    if ms<minimum.get(k,1750) or not compatible(k,text):return current
    user=clean(getattr(turn,'user_text',''))
    if not user or not guard(k,user) or forbidden(k,text):return current
    if re.search(r'别做|别动|先做|先来|不要动|别碰|别比|别摇|别晃|改天再|不合适|做不到|不能答应|我不愿|我拒绝',user+text):return current
    if not (spoken(k,text) or re.search(_CONFIRMS[k],text)):return current
    if not index:
        options=hint['options'].get(raw[:2])
        if not hint['open'] and (not options or k not in options[0]):return current
        if current==hint['primary'] and k not in hint['preferred']:return current
    elif not spoken(k,text):return current
    if k in _NEED and not re.search(_NEED[k],user) and not spoken(k,text):return current
    if k in (99,59,136,602,223) and (p.setback(user) or p.pending_result(user) or p.tentative_result(user)):return current
    return k

_RELATED=[set(s.split()) for s in (
    '愉快 亲昵 浅笑 欣喜 俏皮','愉快 放松 释然 浅笑 平叙','羞涩 浅笑 亲昵 俏皮',
    '思索 认真 平叙 冷静','好奇 疑惑 意外 思索','惊喜 意外 欣喜',
    '失落 认真 担忧 困扰','微恼 生气','自信 得意 俏皮')]
def related_face(turn,index,mood,current,requested,kinds):
    hint=getattr(turn,'cue_hint',None)
    if not hint or index or not allowed_face(requested,clean(turn.user_text)):return False
    if not hint['open'] and requested not in hint['options'].get(mood,((),()))[1]:return False
    a,b=kinds.get(current),kinds.get(requested)
    return any(a in pool and b in pool for pool in _RELATED)
