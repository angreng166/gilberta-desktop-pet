"""Joint Mandarin reading and dialogue portrait cues. Indices are StudioFaces.txt row numbers."""
import re

# Kinds shared by closely related face variants. Attacks 10,11 deliberately absent.
FAMILIES={
 '惊恐':(0,12,13),'害怕':(1,), '生气':(2,3,6,8),'微恼':(4,9),'严怒':(5,7,79),
 '俏皮':(14,15),'警觉':(16,26,41),'自信':(17,),'轻蔑':(18,21,23),'冷静':(19,),'冷淡':(20,),
 '得意':(22,), '平叙':(24,31,37,38,42,43),'亲昵':(25,62),'欣喜':(27,28),'愉快':(29,30,61),
 '困扰':(32,33),'欢笑':(34,35),'困倦':(36,50),'疼痛':(39,40),'放松':(44,49),
 '急切':(45,64,65),'晕眩':(46,82),'好奇':(47,),'疑惑':(48,74),'失落':(51,52,57),
 '悲伤':(53,54,55,56),'认真':(58,),'羞涩':(59,),'浅笑':(60,),'释然':(63,),
 '意外':(66,71,72,73),'惊喜':(67,68,69,70),'思索':(75,76,77,78),'傲娇':(80,81),'担忧':(83,)}
KIND={i:k for k,ids in FAMILIES.items() for i in ids}
assert set(KIND)==set(range(84))-{10,11}

# Pitch centre, accent, terminal movement (semitones), relative gain (dB),
# opening, focus width, comma and sentence rest. The last two are total
# desired quiet times including synthesis padding, not extra empty audio.
PROFILES={
 '惊恐':(.70,1.37,-.78,.42,1.12,.14,.120,.190),
 '害怕':(-.12,.76,.52,-.68,.42,.18,.134,.210),
 '生气':(-.04,1.37,-.98,1.05,.58,.15,.082,.150),
 '微恼':(.07,.94,-.88,.16,.12,.19,.105,.176),
 '严怒':(-.78,1.41,-1.14,1.15,.51,.155,.101,.195),
 '警觉':(.03,1.23,-.35,.39,.78,.15,.109,.156),
 '自信':(.13,.98,-.70,.68,-.21,.21,.086,.160),
 '轻蔑':(-.46,.88,-1.18,-.39,.58,.18,.118,.188),
 '冷静':(-.50,.51,-.31,-.03,.10,.26,.111,.193),
 '冷淡':(-.84,.29,-.51,-.79,-.15,.25,.118,.215),
 '得意':(.31,1.18,.44,.51,.44,.19,.077,.154),
 '亲昵':(.12,.68,.22,-.32,-.28,.23,.104,.183),
 '愉快':(.39,.84,.16,.44,.23,.21,.083,.150),
 '困扰':(-.18,.84,-.35,-.4,.3,.17,.137,.210),
 '欢笑':(.74,1.36,.12,.88,.67,.15,.090,.166),
 '困倦':(-1.02,.32,-.76,-1.16,.13,.28,.139,.236),
 '疼痛':(.14,1.08,-.67,-.26,.92,.13,.131,.215),
 '放松':(-.51,.52,-.37,-.54,-.19,.27,.114,.197),
 '急切':(.38,1.09,-.14,.52,.56,.165,.069,.140),
 '晕眩':(-.45,.72,-.53,-.48,.14,.27,.144,.213),
 '疑惑':(-.23,.91,1.25,-.04,-.43,.18,.125,.207),
 '悲伤':(-.84,.66,-1.08,-1.05,.17,.24,.148,.225),
 '浅笑':(.09,.62,.04,-.03,.02,.24,.106,.164),
 '意外':(.27,.9,.52,.15,.47,.17,.099,.184),
 '思索':(-.36,.68,.25,-.46,-.31,.22,.144,.205),
 '傲娇':(.23,1.23,-.61,.19,.53,.16,.112,.180)}
BEAT_KIND={'恼怒':'微恼','生气':'生气','自信':'自信','得意':'得意','困倦':'困倦','思考':'思索',
           '无奈':'困扰','苦恼':'困扰','伤心':'悲伤','愉快':'愉快','坏笑':'俏皮','严肃':'认真'}
BEAT={'惊恐':'担心强','害怕':'担心轻','严怒':'生气强','生气':'生气中','微恼':'恼怒轻',
      '警觉':'严肃中','轻蔑':'拒绝中','冷淡':'严肃轻','冷静':'严肃轻','得意':'得意中','自信':'自信中',
      '困扰':'苦恼轻','欢笑':'开心强','困倦':'困倦中','疼痛':'担心中','晕眩':'苦恼中','疑惑':'好奇中',
      '意外':'惊讶轻','悲伤':'伤心中','思索':'思考中','傲娇':'俏皮中','惊喜':'惊讶中','羞涩':'害羞中',
      '失落':'难过轻','欣喜':'庆祝中','释然':'平静轻','担忧':'担心轻','俏皮':'俏皮中','急切':'强调中'}
_READ=re.compile('复述|照读|跟读|逐字|原样念|台词|读出来|词义|翻译|只动嘴|造句|念一遍')
_CUE={
 0:'吓坏我|我吓坏|吓死我|我吓得|吓得我',1:'我有点怕|我害怕|我有点害怕|我心里有点怕|我真的有点怕',
 2:'我真的生气|我生气了|我可要生气',3:'我气得闭|气得我闭|我忍住怒气|忍着火|我先闭上眼睛消消气',
 4:'我有点生气|我有点恼|我可有点|别再逗我|再这样我可|我才不想理你|真是的|有点生气了呢',5:'我很生气|我真的很生气|我这次真的生气|我是认真的，别',
 6:'我瞪着|我瞪你|我可要瞪|我正瞪',7:'我气炸了|气死我了|我气得发抖|气得我发抖|我快气炸',
 8:'我很恼火|我快气死|我火大|让我火大|我有点火大|太气人',9:'我不太高兴|我不喜欢这样|我不太喜欢|我不乐意|有点不高兴|我不高兴',
 12:'我好害怕|我好怕|我害怕极了|我真的好怕|我怕得',13:'吓我一跳|我慌了|我慌得|我一下子慌|我有点慌|糟了糟了',
 14:'嘿嘿|我偷偷笑|我在偷笑|我可没偷笑',15:'骗你的|逗你的|逗你玩|上当了吧|被我骗',
 16:'我仔细看看|小心点|仔细看|留意|我得仔细|仔细瞧',17:'我有把握|包在我身上|我肯定能|我有信心|尽管交给我|交给我吧|我能办到',
 18:'我可看不上|我瞧不上|我看不上|也就这点本事',19:'保持冷静|我很冷静|冷静一点|先冷静|理清思路|先别慌|冷静下来',
 20:'我才不在乎|我懒得理|我不在乎|和我无关|跟我没关系|随便你|我没兴趣',
 21:'我鄙视|我最看不起|我真看不起|我打心底看不起',22:'厉害吧|佩服我吧|夸夸我|我就说嘛|我厉害|被我猜中|我就知道我|我是不是很棒',
 23:'我才不屑|我不屑|我才懒得|不值得我|不屑一顾',
 25:'我很喜欢你|最喜欢你|想你了|我好想你|我也喜欢你|我喜欢和你|我会想你',
 26:'我来警戒|我会守住|我来掩护|我来守住',27:'太好啦|好耶|真是太好|好开心啊|好开心呀',
 28:'太棒了|太好了|我好开心|我真开心|我真高兴|恭喜你|真替你高兴',29:'心情真好|我很开心|真让人开心|很高兴|心情都变好|我挺高兴',
 30:'眼睛都笑|笑眯眯|笑得眯|眯着眼笑|忍不住笑|笑得眼睛',
 32:'有点为难|让我为难|我也没办法|我真没办法|这可难办|真拿你没办法',
 33:'我有点纠结|好纠结|好烦恼|真头疼|我该怎么办|我拿不定主意',
 34:'哈哈(?!哈)|我笑出了声|太好笑|真好笑|笑出声',35:'哈哈哈|笑死我|笑得肚子疼|笑得停不下来|笑到肚子疼',
 36:'我有点困|眼皮好沉|有点犯困|眼皮打架',39:'我有点疼|我有点痛|嘶，好疼|哎哟|我摔疼|哎呀，好疼',40:'我疼得|我痛得|我好痛|疼死我|我好疼|疼得我',
 41:'我准备好防守|我来守护|我来保护你|我会保护你|我会守护',44:'歇一会儿|休息一会儿|伸个懒腰|一起歇会',
 45:'我跑过来|我一路跑|跑了好远|喘口气|我赶过去',46:'我晕乎乎|有点晕乎|我晕了',
 47:'我想问问|我很好奇|我有点好奇|你是说|我想知道|我猜',48:'我没听懂|我没弄懂|我不明白|我有点糊涂|我有点迷糊|没太听懂|什么意思呀|我有点不明白',
 49:'放松一下|我放松|舒服多了|真舒服|终于能休息|终于能放松',50:'我困得|我快睡着|我先闭上眼睛|我闭上眼睛休息|我想睡|睁不开眼',
 51:'我不开心|我有点失落|我有一点失落|我高兴不起来|我有点不开心',52:'我有点伤心|我有些难过|我有点难过|我有些伤心|我真的很抱歉',
 53:'我好伤心|我很难过|我真难过',54:'我忍住眼泪|我不敢看|我想哭了|我快哭|我忍着眼泪',
 55:'我好心痛|我悲痛|我心都碎了|我心里好痛',56:'我真的很难过|我真的很伤心|我很伤心|我好难过',
 57:'我也有点难过|我心疼你|我也替你难过|我知道你难受|我懂你的感受',
 58:'我说到做到|我一定会守约|我很认真|我是认真的|这件事很重要|认真听|我会认真|一定要记住',59:'我有点害羞|我脸红|我会害羞|我都不好意思|我都有点不好意思|我有点不好意思|你这样夸我',
 60:'我陪着你|我会陪着你|我一直都在|有我在呢|我在听|我在呢',61:'早上好呀|你好呀|欢迎回来|见到你真好|看见你真好|很高兴见到|见到你就开心',
 62:'心里甜甜|心里暖暖|我心里暖|我心里甜|甜到心里|有你真好',
 63:'已经没事了|好多了|松了口气|松了一口气|放心啦|虚惊一场|总算放心|终于放心|还好没事|那我就放心',
 64:'我得赶路|我得快走|我得赶紧走|我得快点|我得赶过去',65:'我冲过去|我飞奔|我全速|我跑得气喘|我一路飞奔',
 66:'真没想到|真出乎意料|没想到你|出乎我的意料',67:'居然|竟然|怎么会这样|真的吗|真的假的',68:'太不可思议|我震惊|我惊得|简直不可思议',
 69:'我惊呆了|天哪！|我都惊呆',70:'我简直不敢相信|我不敢相信|我简直不敢信|我的天哪',
 71:'咦，|咦？|咦！',72:'诶，|诶？|哎呀，原来',73:'原来是这样|原来如此|原来是你|原来在这|这倒是',
 74:'我没听错吧|这不可能吧|这不对劲|没听错吧|我是不是听错',
 75:'让我闭上眼(?!睛休息)|闭上眼想|静静想|闭上眼睛想|闭着眼睛想',76:'让我想想|仔细想想|让我想一想|我想一想|我在想',
 77:'我想起来了|我记得|左边|往左',78:'我再想想|换个角度|右边|往右',
 79:'我绝不允许|休想伤害|我不会放过|不许伤害|不准伤害',
 80:'我才没有|才不是呢|才没有呢|我才不是',81:'我吃醋了|我有点吃醋|我才没吃醋|我才没在意',
 82:'我头晕|天旋地转|我头有点晕|我有点头晕',83:'我担心|我有点担心|我很担心|我不放心|我有些担心|我真的很担心|有点担心你'
}


CUES=[(k,re.compile(pattern)) for k,pattern in _CUE.items()]
def literal(user):
    return bool(_READ.search(user or ''))
def identify(text,beat='',user=''):
    if literal(user) or re.search('“|”|「|」|原话|例如|比如说|的意思|这个词|才怪',text):return None
    # Speak from the character's point of view, not the listener's.
    if re.search('我一点也不开心|我并不开心|我不怎么开心|我不太开心|我开心不起来|我并不高兴|我不高兴了',text):return 51
    if re.search('我(?:真的|才|其实)?(?:没(?:有)?|不|一点也不|并不)(?:在|那么|真的)?(?:生气|害怕|担心|难过|伤心|紧张|讨厌)|我没事',text):return 63
    if re.search('我才没有吃醋|我才没吃醋',text):return 81
    if re.match('(?:你|大家|请)?(?:先)?(?:别|不用|不要|不必)(?:怕|害怕|难过|担心|生气|紧张|伤心|慌)',text):return 57
    if re.search('我相信你|你一定能行|你肯定行|给你加油|我支持你',text):return 60
    if re.search('我知道你|我能理解|你.{0,5}(?:一定|肯定|应该)(?:很|挺)?(?:紧张|害怕|失落|难过|伤心)',text) and beat[:2] in ('安慰','倾听','担心'):return 57
    if re.search('晚安|好梦|早点休息',text) and not re.search('怎么|什么|是不是',text):return 44
    if re.search('(?:不是不|没有不|并非不|假装|要是我|如果我|以为我|觉得我|问我|当我|说我|别以为我)',text):return None
    matches=[]
    for i,pattern in CUES:
        m=pattern.search(text)
        if not m:continue
        if i in (77,78) and beat[:2] not in ('思考','解释','强调'):continue
        if i==47 and beat[:2] not in ('好奇','思考','惊讶') and '？' not in text:continue
        if i in (2,4,5,6,7,8,9,18,20,21,23,79) and re.search('你(?:会|还|也)?(?:生气|不高兴)|别生气|别难过|你别|怕我|我担心|我怕你',text):continue
        if i in (27,28,29,30,34,35,61,62) and re.search('不高兴|不开心|没那么|开不起|笑不出|高兴不起来|恭喜你个|笑不出来',text):continue
        if i in (0,1,12,13) and re.search('别怕|不用怕|不要怕|别害怕|我不怕',text):continue
        if i==63 and m[0]=='好多了' and '？' in text:continue
        matches.append((m.start(),-len(m[0]),i))
    if matches:return min(matches)[2]
    return None

def timbre(face,fallback,beat):
    if face is None:return fallback
    if face in (57,60) and fallback in ('鼓励','安慰','释然','晚安','问候'):return fallback
    if face in (44,49) and fallback=='晚安':return fallback
    if face in (29,61) and fallback=='问候':return fallback
    if face==63 and fallback=='释然':return fallback
    if face in (24,31,37,38,42,43) and fallback=='讲解':return fallback
    return KIND[face]

def attach(plan,user,clip,beats,key=0):
    # Read the same clause boundaries as synthesis. Never reschedule a body action.
    if literal(user) or plan.get('quiet'):return
    from voice_stability import phrases,words
    parts=phrases(clip.text)
    if not parts:return
    def follow(t):
        pp=phrases(t)
        return identify(pp[0],beats,user) if pp else None
    first=choose(parts,beats,user,key)
    if first is not None:plan['voiceFace']=first+1
    for key in ['change','final']:
        if plan.get(key+'Text'):
            target=follow(plan[key+'Text'])
            if target is not None:plan[key+'VoiceFace']=target+1
    if plan.get('phase')!=1 or plan.get('changeMs') or len(parts)<2:return
    if getattr(clip,'alignment','')!='fa-zh' or not len(getattr(clip,'marks',())):return
    if len(words(clip.text))!=len(clip.marks):return
    candidates=[];n=0
    for j,t in enumerate(parts[1:],1):
        n+=len(words(parts[j-1]))
        if n>=len(clip.marks):break
        ms=int(clip.marks[n])
        if ms<1050 or ms>clip.length-1050:continue
        face=follow(t)
        if face is None or KIND[face]==KIND.get(first) or face==plan.get('expression'):continue
        if face in (24,31,37,38,42,43,45,64,65,26,41):continue
        if face in (60,57) and first in (57,60) and not re.search('相信|加油|一定能',t):continue
        motion=BEAT.get(KIND[face],{60:'认同中',57:'安慰轻',44:'告别轻',29:'愉快中'}.get(face))
        if not motion:continue
        pos=next((m.end() for k,m in enumerate(re.finditer(r'\w',clip.text)) if k==n-1),None)
        if pos is None:continue
        tail=clip.text[pos:].lstrip('，、：；。？！,.!?;: \t')
        if tail:candidates.append((abs(ms-.53*clip.length),ms,face,motion,tail))
    if candidates:
        _,ms,face,motion,tail=min(candidates)
        plan.update(changeMs=ms,changePick=0,changeFace=face,changeVoiceFace=face+1,
                    changeBeat=motion,changeText=tail,changeHold=False,changeLimit=0)


def choose(parts,beat,user,key=0):
    """Specific spoken reactions win. Mood and gesture distinguish neutral variants."""
    if not parts or literal(user):return None
    s=''.join(parts)
    if re.search('“|”|「|」|比如说|的意思|这个词|才怪|怎么说|原话',s):return None
    first=re.split(r'[。！？!?；]',s,maxsplit=1)[0]
    base=beat[:2]
    strength=beat[2:3]
    light= strength=='轻'
    strong=strength=='强'
    a=identify(parts[0],beat,user)
    if a is None:a=identify(first,beat,user)
    if first.startswith('咦'):return 66 if re.search('居然|竟然|没想到|意外',first) else 71
    if a is None and re.search('不开心|不高兴|假装|不要生气|你害怕|你难过|你很生气|你生气|我不怕',first):return None
    if a==2 and strong:return 5
    if a==4 and re.search('等了|迟到|失约|又忘|老是',first):return 9
    if a==49 and base in ('开心','愉快') and not re.search('歇会|终于',first):return 29
    if a==25 and base=='害羞':return 59
    if a==53 and strong:return 56
    if a==71 and re.search('居然|竟然|没想到|意外',first):return 66
    if a==73 and base=='惊讶' and '原来是你' in first:return 73
    if a==75 and re.search('休息|睡|困',first):return 50
    if a==75 and not re.search('闭上眼|闭着眼',first):return 76
    if a==82 and re.search('晃|摇来摇去|打转',first):return 46
    if a==46 and re.search('晕乎乎|我头晕',first):return 82
    if a==80 and re.search('才不是|小气|我才没那么',first):return 81
    if a==60 and base=='安慰' and re.search('努力|难过|伤心|失望|委屈',first):return 57
    if a is not None:return a
    if re.search('不再|不是不|不是真的|才怪|假装|不要以为|以为我|假如|如果我|会不会生气',s):return None
    if re.search('真是吓|吓了我|吓了.*一跳|吓得',first):return 13
    if re.search('很抱歉|真的对不起',first):return 52
    if re.search('虚惊|松口气|放心多了',first):return 63
    if re.search('我.{0,3}心痛|心都碎',first):return 55
    if re.search('还记得|谢谢你一直|多亏你|喜欢你|谢谢你陪',first) and base=='感谢':return 25
    if re.search('我有点担心|我很担心|脸色不太好',first):return 83
    if re.search('我.{0,3}害怕|我.{0,2}怕黑',first):return 1
    if re.search('闭会儿眼|睡一会|我好困',first):return 50
    if re.search('原来|想不到',first) and base=='惊讶':return 73
    if base=='生气':return (9 if key==149 else 4) if light else 5 if strong else 2
    if base=='恼怒':return 8 if strong else 4
    if base=='严肃':return 19 if re.search('核对|确认|停下来|慢慢说|分清|查清|梳理',first) and not re.search('重要|必须',s) else 58
    if base in ('自信','得意'):return 17 if base=='自信' else 22
    if base in ('难过','伤心'):return (56 if strong else 53) if base=='伤心' else 51
    if base in ('担心','担忧'):return 83
    if base=='苦恼':return 33
    if base=='无奈':return 32
    if base=='道歉':return 52
    if base=='倾听':return 58
    if base=='安慰':return 57
    if base=='认同':return 60
    if base=='感谢':return 25 if light else 62
    if base=='告别' and re.search('休息|做梦|睡|辛苦|枕头|晚安',s):return 44
    if base=='害羞':return 59
    if base=='庆祝':return 27 if strong else 62 if key==222 else 28
    if base in ('开心','愉快','激动'):
        if key==616:return 35 if strong else 34
        if key==62:return 30
        return 61 if light else 29 if base=='愉快' else 28
    if base in ('俏皮','坏笑','玩笑'):return 15 if base=='玩笑' else 14
    if base=='惊讶':
        if strong:return 68
        if light:return 66
        return 72 if re.search('这么|那么|原来|已经|这么快',first) else 67
    if base=='好奇':return 48 if re.search('奇怪|怎么会|不懂|到底|弄错|不对|哪里不对',s) else 47
    if base=='思考':
        if re.search('闭上眼|闭着眼',s):return 75
        if re.search('静静|仔细',s) or key==124:return 76
        return 78 if re.search('的话|如果|要不|换个|另一|右边|或者',s) else 77
    if base=='困倦':return 50 if strong else 36
    if base=='平静' and not re.search('不开心|难过|不安|生气|失望|委屈|对不起|喜欢|问候|你好|高兴|开心|晚安|[！?？]|安慰',s):
        if key==139:return 31 if light else 42
        if key==28:return 37
        if key==6:return 38 if light else 24
    if base=='解释' and key in (29,31) and light:return 43
    return None
