"""One constrained Qwen response. Only sanitized speech reaches the voice model."""
import re
from context_director import BEATS
from speech_contract import FACE_ID,face_rule
IDLE_ONLY=frozenset([1, 2, 8, 9, 10, 39, 88, 91, 94, 108, 186, 190, 201, 224, 286, 501, 502, 503, 504, 505, 506, 609, 610, 612, 613, 619, 622, 625, 626])
groups={}
def group(keys,ids,faces):
    for name in keys.split():
        groups[name]=(list(map(int,ids.split())),list(map(int,faces.split())))
group('平静','6 28 139 72 59 147 24 25 29 31 38 144 150 102 4 37 175 608 627','38 37 60')
group('倾听 安慰','117 287 289 28 6','57 60 58 51')
group('庆祝 激动','13 99 222 208 148 608','28 30 27 35')
group('开心 愉快','99 616 5 62 608 59 105 6 222','29 61 28 30')
group('害羞','136 3 602 11 114 117 175 139','59 25 14')
group('俏皮 坏笑 玩笑','608 6 5 62 616 223 99 147','14 30 29')
group('惊讶 好奇','59 139 72 175 223 117 6','47 73 48')
group('思考','178 124 175 114 605 139','75 77 78')
group('解释 强调','24 59 25 29 31 38 144 150 152 154 102 208 147 178 72 627','38 60 29')
group('自信 得意','49 38 99 139 82','22 17 14')
group('担心 担忧 苦恼','68 114 175 65 117','83 33 57')
group('难过 伤心 无奈','117 139 114 6','51 53 57 32')
group('生气 恼怒 严肃','49 35 149 68','2 4 58')
group('道歉','142 12 114 117','32 57')
group('拒绝','35 149 49','58 32 4')
group('认同','148 6 59 28 208','60 29')
group('感谢','12 142 59 105','60 29')
group('问候 告别','40 41 148 35 12','29 60')
group('困倦','7 4 37 6','36 50')
group('介绍','82 24 25 29 144 150 40','60 29')
assert set(groups)==set(BEATS)
SPEECH_IDS=frozenset(k for pool,_ in groups.values() for k in pool)
assert not SPEECH_IDS & IDLE_ONLY
labels='003伸手梳发 004起身舒展 005轻笑 006轻晃 007呵欠 011掩面 012鞠躬 013雀跃 024左手叉腰右手讲解 025叉腰讲解变体 028背手 029右手平腰讲解 031平腰讲解变体 035双手挥动拒绝 037伸展 038右手向上讲解 040向上挥手 041向前挥手 049叉腰 059合十期待 062掩笑 065头昏 068胸前握拳 072伸手索取 082贴胸介绍 099合影比耶 102侧指 105祈愿 114挠鼻 117左手握右腕转动 124托脸 136食指对点 139移重心 142背手前倾 144右手平举讲解 147说悄悄话 148点头 149摇头 150双手平摊讲解 152连续讲解 154讲解 175挠耳 178托下巴思考 208前指鼓励 222比耶 223疑惑 287俯身轻抚 289伸手轻触 602背手害羞 605看右手左手比划 608背手弯腰微笑 616笑 627展开讲述'
prompt='\n先辨别谁在经历什么、对方此刻希望你怎样回应，以最后的纠正为准。首行台词直接回答，别附带动作、编号、旁白或无关追问。用第一人称接话。听到坏消息先体谅，明确请求加油才打气。动作说明绝不写进台词。另起一行写表演，依次选情绪、轻中强、已有动作名、·和已有表情名。表情配合自己的台词，有转折才加第二组。'
def focus_text(text):
    # A resolved past feeling should not override the current one.
    text=text or ''
    # If the report switches from another person to the speaker, classify the speaker.
    own=re.search(r'(?:^|[，,。；]|而)(?:但|其实|而)?(我(?:自己|本人|倒是|反而|却|这次|最后)?(?:才是|已经|也|还是|终于|又)?(?:进了?(?:决赛|复赛|下一轮)|晋级|被录取|入选|通过了|没进|没能|没过|没入选|未通过|落选|赢了|输了).*)',text)
    if own and own.start()>0 and re.search('朋友|同学|同事|室友|别人|弄错|看错|听错',text[:own.start()]):text=own[1]
    # Prefer the actual outcome or speaker correction to a past assumption.
    correction=re.split(r'结果(?:却)?|刚(?:刚)?(?:却)?(?:收到|知道|发现|确认|查到|得知)|其实是|实际(?:是|上)|我是说|我自己(?:却)?(?=没|未|落选|输了)',text)
    if len(correction)>1 and len(correction[-1].strip(' ，！。'))>=2:text=correction[-1]
    parts=list(re.finditer(r'(?:但(?:是)?|不过|可是|而是|现在|这(?:次|回)|终于|后来|只是有点|已经(?=不|好|没))',text or ''))
    for m in reversed(parts):
        if len(text[m.end():].strip(' ，。！?？'))>=2:return text[m.start():]
    return text or ''
def definition(text):
    m=re.search(r'[“「《"]([^”」》"\n]{1,15})[”」》"](?:这个词|一词|这个字)?(?:是?什么意思|的意思|怎么理解|指什么)',text)
    if m:return m[1]
    m=re.fullmatch(r'(?:请问|我想问|告诉我|解释一下)?([\u4e00-\u9fff]{1,8}?)(?:这个词|一词)(?:是?什么意思|的意思|怎么理解|指什么)[？?。]*',text)
    return m[1] if m else ''
def setback(text):
    c=focus_text(text)
    c=re.sub('不(?:再|是)?(?:难过|伤心|失望|紧张|担心|生气)|(?:并非|不是|没有)(?:落选|落榜|失落|失败|输了|不开心)|没失败','',c)
    return bool(re.search(r'没(?:有)?(?:能)?(?:拿|得|考|排|评|赢|通过|成功|入选|入围|晋级|进(?:决|复|半决|下一轮))|落榜|落选|失败|输了|失落|没过|难过|委屈|伤心|不开心|没考好',c))
def declining_advice(user):
    return bool(re.search('(?:不是(?:来|想|为了)?|并非(?:来|想)?|不想|不需要|不要|不用|(?:先)?别(?!的|种|样|处|人|家|扭|忘|致))(?:你|再|先|来|要|给|我|听|提|求|找|征求|提供|什么|任何|具体|你的|更多|别的|其他|的){0,6}(?:建议|办法|方案|意见)',user)
                and not re.search('(?:现在|不过|但是|还是|后来|改主意了).{0,5}(?:给我|求|想听|需要).{0,4}(?:建议|方案|办法|意见)',user))

def wants_quiet(user):
    if declining_advice(user):return True
    return bool(re.search('别讲道理|别说教|别分析|别给建议|别给我建议|不用建议|不想听建议|陪我坐|安静.{0,6}(?:陪|坐|待|歇)|静静陪|陪我静静',user))
def reassure_first(user):
    return bool(re.search(r'(?:先|请|能).{0,4}(?:安慰|哄哄|安抚).{0,18}(?:鼓励|加油|打气)',user) and not re.search(r'不用鼓励|别鼓励|不要安慰|不需要安慰',user))
def encourage(user):
    return bool(not forbidden(208,user) and re.search(r'鼓励(?:一下)?我|打打气|(?:给我|来|想听|说)(?:点|一[句点些]|几句)(?:简短的|新的)?鼓励(?!别人|他|她|朋友|同学|小孩)|给我(?:打气|加油|壮胆|点信心|勇气|一点上场的勇气)|(?:为我|给我|帮我).{0,4}(?:打打气|打气|加把劲|壮壮胆|加加?油|打点气)|鼓鼓劲|鼓劲|声援我|为我(?:加油|呐喊)',user) and not
                re.search(r'(?:别|不要|不用|无需|不需要|不必|不想|刚才|刚刚|之前|昨天).{0,5}(?:鼓励|加油|打气|鼓劲|鼓鼓劲|壮胆)|鼓励我(?:的|了)|(?:给我|为我|帮我)加加?油(?:的|了)',user))
def own_loss(user):
    return bool(re.search(r'我(?:自己|本人|却|这次|其实|还是|倒是|最后|也|这回|又|反而){0,3}(?:没有?|未)(?:能|有)?(?:过|通过|入选|拿到|考上|赢|被录取)|我(?:落选|落榜|失败|输了)',focus_text(user)) or
                re.search(r'我(?:自己|本人)(?:却|也|还是)?(?:没过|没能|没入选|没考上|落选|输了)',user))
def tentative_result(user):
    # Keep a hypothetical result separate from a confirmed correction.
    if not re.search('选上|通过|录取|获奖|晋级|入选|拿到|赢|考上|成功|夺冠',user):return False
    clause=re.split('结果却|结果是|后来才知道|更正一下|刚刚才知道|原来|实际上',user)[-1]
    if re.search('但我|可是我|而我|不过我',clause):clause=re.split('但我|可是我|而我|不过我',clause)[-1]
    return bool(re.search('假设|假如|要是|万一|如果|还不确定|会不会|能不能|是否|还没有结果|(?:赢|通过|录取|入选|考上|成功|晋级|夺冠|选上)(?:了|的)?(?:吗|没|了没|了嘛)|不是(?:被|我)?(?:选上|通过|录取|考上|入选|获奖|赢)',clause))

def outcome(user):
    if tentative_result(user):return ""
    if pending_result(user):return ''
    c=focus_text(user)
    if re.search('如果|要是|会不会|能不能|希望|是否|假如|假设|要是|不确定|[？?]',c):return ''
    if own_loss(user) or setback(c):return '失落'
    positive=re.search(r'(?:我|自己|最终|终于|真的|已经|通知).{0,9}(?:入选[了啦]|通过[了啦]|录取[了啦]|晋级[了啦]|进了?(?:决赛|复赛|下一轮)|拿到.{0,3}第一名|赢了|考上了)|^(?:入选了|通过了|录取了|考上了)',c)
    if positive and not re.search('没|未|并非|不是|别庆祝|不要庆祝',c):return '喜讯'
    return ''
def farewell(user):
    return bool(re.fullmatch(r'[，。！!、\s]*(?:(?:晚安|再见|明天见|拜拜|下次见|先睡了|我去睡了)[呀啦哦啊，。！!、\s]*)+',user))
def preference(user):
    return bool(re.search('二选一|选一个|更喜欢哪|为啥选|为什么选|为什么喜欢|刚才选|你喜欢哪个',user))
def context_hint(user):
    # Hints concern the conversational situation; the model still selects
    # intensity and a compatible cue. Audio timing and expression follow later.
    if farewell(user):return '简短道别，别添加昵称。',['告别']
    if definition(user):return '只解释词义。',['解释']
    if reassure_first(user):return '先接住情绪，再给支持。',['安慰','倾听']
    if preference(user):return '按问题说明自己的偏好，直接回答。',['平静','解释','愉快']
    if re.search('按先后顺序|按顺序|按步骤|分步讲|怎么安排|解释怎么|先说.{1,22}然后',user):return '按要求说明先后顺序。',['解释','强调']
    if re.search('什么意思|怎么翻译|解释一下|为什么|怎么写|是什么意思|歌词|怎么理解',user) and not re.search('分.{0,2}步|一步一步',user):return '',[]
    if outcome(user)=='失落' and re.search('朋友|同学|别人|不是我|我自己|别庆祝',user):
        return '以最新更正为准，对方本人没有如愿。只关心他本人的感受，不恭喜、不建议。',['倾听','安慰']
    if wants_quiet(user):
        return ('回应对方的失落，别猜具体名次，不讲道理。' if setback(user) else '简短陪伴，不追问。'),['倾听','安慰']
    if outcome(user)=='喜讯':return '按最新的好结果回应，简短祝贺。',['庆祝','惊讶','开心']
    if re.match('^(早安|早上好|下午好|晚上好)',user) and not re.search('为什么|怎么|[？?]|帮我',user):return '打招呼，简短回应分享。',['问候','愉快']
    if re.search('别(?:再)?(?:庆祝|恭喜)|没有入选|没能入选',user):return '停下庆祝，理解对方。',['倾听','安慰']
    if re.search('(?:分|列出|按|用)[两二三四五2345]个?(步|点|条)|第.{1,2}步是什么',user):
        return '按要求解释步骤。',['解释','强调']
    if encourage(user):
        return '鼓励对方继续尝试。沿用对方说的事，不编造比赛项目或结果。',['认同','自信','安慰']
    if setback(user) and not re.search('分析|怎么办|怎么改|帮我想想',user):return '理解对方没有如愿，不庆祝。',['安慰','倾听','担忧']
    if re.search('你.{0,10}害羞|你.{0,8}可爱|被夸',user):
        return '回应别人对你的夸奖，直接说感受，不岔开话题。',['害羞','得意','愉快']
    if re.search('一句.{0,8}祝福|祝福语',user):return '只给一句祝福。',['平静','愉快','安慰']
    for pattern,hint,moods in [
        ('安慰我|我很难受','先倾听或安慰，不需要给建议。','安慰 倾听 担忧'),
    
        ('好久不见|早上好|下午好|晚上好|^你好|^嗨','问候对方，简短回应。','问候 愉快 开心'),
        (_goodbye,'告别，可以说说下次见面。','告别 平静 愉快'),
        ('一步一步|分.{0,2}步|教我|解释一下|怎么整理','解释实际做法，用连贯的步骤说明。','解释 强调 思考'),
        ('真可爱|好可爱|真漂亮|你好漂亮|我喜欢你','自己被夸了，按你的性格回应。','害羞 得意 开心'),
        ('小秘密|悄悄告诉','俏皮地告诉他一件你自己的小事。','俏皮 玩笑 平静'),
        ('累了吗|伸个懒腰|想睡了','说说你自己是否困倦。','困倦 平静 俏皮'),
        ('通过.{0,6}考试|拿到.{0,4}第一|我赢了|我考上了','为对方取得的成果庆祝。','庆祝 激动 惊讶'),
        ('猜猜|有个惊喜|猜一猜|准备了.{0,3}惊喜','和对方猜猜看。','好奇 惊讶 俏皮'),
    ]:
        if moods.startswith('庆祝') and tentative_result(user):continue
        if re.search(pattern,user):return hint,moods.split()
    return '',[]
def alt(values):return '('+' | '.join('"'+v+'"' for v in values)+')'
_actions={int(x[:3]):x[3:] for x in labels.split()}
_actions[0]='静听'
_action_ids={v:k for k,v in _actions.items()}
_portrait_options={'好奇':(47,48,74),'惊讶':(66,67,73,68),'思考':(76,77,78,75),
    '解释':(38,60,58),'强调':(58,38,17),'倾听':(58,57,60),'安慰':(57,60,83),
    '担忧':(83,1,33),'担心':(83,32,57),'平静':(38,37,43,60),'介绍':(60,61,38),
    '问候':(61,60,29),'告别':(60,44,29),'感谢':(25,62,60),'认同':(60,61,38),
    '生气':(2,4,5,8),'恼怒':(4,9,2),'严肃':(58,19,9),'自信':(17,19,60),
    '道歉':(52,57,32),'开心':(28,61,29,30),'愉快':(29,61,63,60),'玩笑':(15,14,30),
    '困倦':(36,50,49),'得意':(22,17,14)}
def portraits(mood):
    try:from dialogue_cast import EXTRA
    except ImportError:EXTRA={}
    return tuple(dict.fromkeys(tuple(_portrait_options.get(mood,groups[mood][1]))+EXTRA.get(mood,())))
def rule(k):
    ids,faces=groups[k]
    return '"'+k+'" [轻中强] '+alt([_actions[i] for i in ids+[0]])+face_rule(_portrait_options.get(k,faces))
grammar=r'root ::= "台词：" [^\n*｜|丨#【（(/／]+ "\n表演：" plan ("/" plan)?'+'\nplan ::= '+' | '.join(rule(k) for k in BEATS)
def ordered_grammar(base,count):
    # The spoken ordinals also serve as anchors for the clock and later recall.
    if count<2 or count>5:return base
    # A fixed maximum forces punctuation in the middle of words.
    # The prompt asks for concise steps; finish on a predicted boundary.
    unit=r' [一-鿿，、0-9]{3,} '
    template=unit.join('"第'+n+'，"' if i==0 else '"；第'+n+'，"' for i,n in enumerate('一二三四五'[:count]))
    return base.replace(r'[^\n*｜|丨#【（(/／]+',template+unit+'"。"',1)
from speech_scenes import understand, response, spoken, clean, forbidden, conflicts, touch_intent, avoid_contact, pending_result
from gesture_context import from_reply, scene, families, minimum, before, after, compatible, SCENES
assert {k for k,*_ in SCENES}==SPEECH_IDS

# The same forward hand can welcome someone or see them off. These
# phrases are also the anchors for a late greeting in an aligned utterance.
_hello=r'早上好|上午好|中午好|下午好|晚上好|早安|早呀|午安|你好(?!像|看|奇|厉害|漂亮|可爱|棒|好|多|久|温柔|聪明|难)|您好|哈喽|哈啰|嗨|好久不见|欢迎回来|又见面|久等了'
from gesture_context import PARTING_TIME, PARTING_WORD
_goodbye=PARTING_WORD+'|'+PARTING_TIME+'|拜拜|拜了|回见|再会|改天聊|下次聊|告辞|告个?别|道个?别|今晚就聊到这'
_wave_word=r'挥(?:一挥|挥|个|一下)?手|招(?:一招|招|个|一下)?手|摆摆手'
_wave_veto=re.compile(
    r'(?:先别|(?<!告)别再|(?<!告)别|不要|不用|不必|不许|不想|不需要|不准|无需|不是|不说|还没|没让).{0,4}(?:挥|招招?手|摆摆?手|打招呼|问好|说再见|道别|告别|拜拜|再见|离开)|'
    r'(?:再见|拜拜|你好|哈喽|挥手|问候|打招呼|告别).{0,12}(?:是什么意思|怎么说|怎么写|怎么读|怎么翻译|怎么回|怎么答|英文|英语|这个词|这句话|用法|举例|造句|礼仪|的含义)|'
    r'(?:翻译|什么叫|解释|造句|原样|词义|举例|照读|如何|怎么|教我).{0,12}(?:再见|拜拜|你好|挥手|打招呼|告别|道别)|'
    r'(?:他说|她说|朋友说|别人说|跟我说过|给我发来|听到他|听到她).{0,9}(?:再见|拜拜|你好|挥手)|'
    r'(?:几次|几遍|几句|几声|几回|几个|多少次|多少遍|[一二三四五六七八九十\d]+次).{0,5}(?:你好|您好|哈喽|嗨|再见|招呼)|'
    r'(?:你好|您好|哈喽|嗨|再见|招呼).{0,8}(?:几次|几遍|几句|几声|几回|多少次|多少遍)|'
    r'再见(?:到|面|他|她|你们|你一面|一面|过|识)|你好(?:像|看|奇|厉害|漂亮|可爱|温柔|聪明|好|多|久)|再也不见|不要再见|不想再见|不再见|没说再见|还没说再见|'
    r'(?:告别|道别|再见)(?:过去|昨天|曾经|单身|烦恼|童年|拖延|焦虑|这首歌|这部电影)|(?:电影|歌词|歌曲|书名|歌名|小说|片名|演唱|读音|英语|英文).{0,7}(?:再见|告别|你好)')
def wave_scene(user,found):
    if not user or _wave_veto.search(user) or forbidden(41,user) or re.search(
            r'请帮|为什么|请问|帮我(?:查|看|写|想|算|分析|解释)|教我|能不能帮|有什么区别',user):
        return None if found and found[0] in (40,41) else found
    if found and found[0] not in (40,41):return found
    t=clean(user).strip(' ，。！~～!')
    if not t:return found
    # A spoken salutation beats a generic mood, not a question or a quotation.
    explicit=re.search(_wave_word,t)
    if re.search(_goodbye,t) or re.search(r'^(?:好[的啦呀]?[，,])?(?:我先走[啦了啊]?|我下啦|我先撤啦|我走啦|下线啦|先走了|先撤啦|今天就聊到这[儿里]?)$',t):
        return 41,'告别','告别','自然地向对方道别，可约好下次再聊，不引入新话题'
    hello=re.fullmatch(r'(?:[哈嗨嘿呀咦，、,！!~～ ]|洁尔佩塔|小洁)*(?:'+_hello+r')[，。！!~～呀啊啦哦哟呢，,、 ]*',t)
    if explicit or hello or re.fullmatch(r'打(?:个|声|一下)?招呼|问好',t) or re.search(r'(?:向我|和我|跟我|给我|来|打个|打声|打一下)(?:打个|打声|说声)?(?:招呼|打招呼|问好|你好)',t):
        if found and found[0]==40 and not explicit:return found
        return 41,'问候','问候','自然地向对方问好，回应眼前的见面或重逢'
    return found

def active_scene(user):
    if not user or definition(user) or preference(user) or reassure_first(user):return
    if re.search('你(?:自己|平时|平常|闲下来|有空时|最)?(?:最)?(?:喜欢做什么|喜欢干嘛|有什么爱好|的兴趣|喜欢干什么|有什么兴趣)',user):
        return 82,'介绍','愉快','用信使自己的口吻，挑一件你喜欢的日常小事和原因，例如在空中看晚霞'
    if re.search('小猫|小狗|宠物|毛孩子|猫咪|狗狗|生日|家乡',user) and re.search('叫什么|哪天|几月|是哪里',user):
        return
    if re.search(r'(?:举|换|来)(?:一?个|个)?(?:生活中|生活里|日常|实际|身边|简单|生活化|通俗|更具体|具体|日常生活中)(?:中|里)?的?例子',user) and not re.search('别举|不用举|不要举|翻译|什么意思',user):
        return 25,'解释','强调','沿用上文主题，举一个常见的同类现象并说清原因'
    if outcome(user)=='喜讯' and re.search('看错|弄错|同学|朋友|更正',user) and not wants_quiet(user):
        return 13,'庆祝','开心','本人取得好结果，祝贺用户本人，不混淆同伴的结果，不替用户编造成绩'
    if re.search('(?:换个站姿|换个姿势|换一下姿势|换只脚站|换条腿站|移一移重心|站久了)',user) and not re.search('不想|别|不要|不用|合影|拍照|镜头|比耶|什么|怎么',user):
        return 139,'平静','无奈','站久了轻轻换一边承重，顺着当前话题聊'
    # An embedded question can be part of a confidence or a dedication.
    # Read who is offering what before choosing a lecture or a logistics answer.
    line=clean(user)
    if line and not (setback(user) or wants_quiet(user) or pending_result(user)
            or re.search('具体步骤|怎么寄|怎么写|怎么办|如何|流程|攻略|教我|请分析|翻译|不要做动作|只动嘴',line)):
        if (re.search('(?:只|还是|果然是|就数).{0,3}你.{0,3}(?:懂我|懂得我|明白我|理解我)|写给你.{0,8}你懂我',line)
            and not re.search('为什么只有|为什么就|你懂我吗|不懂|不理解|别笑|不必',line) and not forbidden(608,line)):
            return 608,'愉快','害羞','对方在表达被你理解的喜悦。收到这份信任，你也很珍惜。你是听他分享的人，回应你听到时的感受，不重复他的话，不回答嵌入的为什么'
        if (re.search('只.{0,6}(?:你我|我们俩|咱俩|你知道)|不让.{0,4}知道|第三个.{0,3}知道|只想留给你',line)
            and re.search('知道|秘密|说|写|一行字|悄悄|小事',line)
            and not re.search('别说|不要说|不用保密|公开|为什么|制度',line) and not forbidden(147,line)):
            return 147,'俏皮','强调','对方在向你分享小秘密。轻声回应你会认真听，别猜内容，别催问'
        if (re.search('寄给你|送给你|给你寄|想收到吗|给你留了',line)
            and re.search('想收到|想收吗|喜欢吗|要不要|好吗|好不好|寄给你|留给你',line)
            and not re.search('地址|邮费|填写|不能|不想|不打算|别寄|收不到|已经寄|哪[个里]|注意什么',line)
            and not forbidden(72,line)):
            return 72,'好奇','开心','你是收礼的一方。先回答想不想收，再说所期待的细节，不说地址或寄件步骤，不声称已经收到'
        if (re.search('(?:出门|出发|旅行|出差|行李).{0,16}(?:准备|安排|整理|带什么|带哪些|收拾)',line)
            and not forbidden(627,line)):
            return 627,'解释','平静','根据出发时间把要准备的事分清先后，提出简洁实用的建议'
    found=wave_scene(user,understand(user,scene(clean(user))))
    if not found:
        if re.search('(?:没|未)(?:能)?(?:晋级|入围|进(?:决赛|复赛|半决赛|下一轮)|上榜|选上|被选中)',clean(user)) and not re.search('别|不想|不要|不是|建议|怎么办|怎么做|分析|如果|假如|教我|怎么改',user):
            return 287,'安慰','倾听','没能如愿，体谅对方的付出，认真回应，不编造名次'
        return
    k=found[0]
    if k==208 and not encourage(user):return
    if (k in (117,608,12) and re.search(_goodbye,user) and not _wave_veto.search(user)
            and not forbidden(41,user) and re.search('谢谢|多谢|感谢|辛苦|陪我',user)):
        return 41,'告别','感谢','接住对方的感谢，温柔地道别并回应下次见面的时间，不追问' 
    if k in (13,222,99) and tentative_result(user) and not (k==99 and re.search('镜头|合影|自拍|拍照',user)):return
    if k in (3,4,7,11,13,35,37,40,41,59,68,99,102,105,147,175,208,222) and re.search('先(?:帮我|给我|教我|请你|说说|告诉我|回答)',user) and re.search('待会|等下|之后|一会|稍后|以后|先别',user):return
    if outcome(user)=='喜讯' and k not in (13,222,99):return
    if re.search('不是.{0,5}(?:落选|失败|弄丢|没考好)|不再.{0,4}(?:难过|失落)',user) and k in (117,287,289):return
    if wants_quiet(user) and k not in (117,289,139):return
    if (own_loss(user) or setback(user)) and k not in (117,287,289,208):return
    return found

def plan_context(user):
    picked=active_scene(user)
    if picked:
        k,primary,secondary,hint=picked
        # Keep the first choice open to an alternative reading. Limit the
        # gesture vocabulary to relevant peers instead of one dominant smile.
        rules=[]
        family=next((pool for pool in families if k in pool),())
        for mood in dict.fromkeys((primary,secondary)):
            ids=groups[mood][0]
            choices=list(dict.fromkeys(([k] if k in ids else [])+[n for n in family if n in ids]+ids[:2]))
            linked={40:(40,41,148),41:((41,40,148) if primary=='问候' else (41,148)),208:(208,148),35:(35,149),149:(149,35),
                    287:(287,117),117:(117,6),289:(289,117),68:(68,117),
                    99:(99,),222:(222,99),175:(175,136,602),3:(3,136,602),
                    627:(627,29,31,6,28),24:(24,29,31),25:(25,29,31),152:(152,24,29),154:(154,25,31),150:(150,144),
                    102:(102,29),605:(605,178),147:(147,),105:(105,59)}
            if k in linked:
                choices=[n for n in linked[k] if n in ids]
                if not choices and mood!=primary:continue
                if not choices:choices=[n for n in (6,28) if n in ids] or ids[:1]
            if k not in (5,62,616):choices=[n for n in choices if n not in (5,62,616)]
            # Reserve silence for real listening and brief neutral reactions.
            options=choices[:5]
            if mood in ('倾听','平静') or not options:options=options+[0]
            rules.append('"'+mood+'" [轻中强] '+alt([_actions[n] for n in options])+face_rule(_portrait_options.get(mood,groups[mood][1])))
        start=grammar.replace(' plan ("/" plan)?',' first ("/" plan)?',1)
        return hint+'。',start+'\nfirst ::= '+' | '.join(rules)
    hint,tones=context_hint(user)
    if not tones:
        # A request for explanation is distinct from sharing a feeling.
        if re.search('说说原因|为什么|怎么(?:会|理解)|解释|原理|分析一下',user):
            hint,tones='只回答他问的原因或原理，别揣测他的心情。',['解释','思考','强调']
        elif re.search('不知.{0,5}怎么选|纠结|拿不定主意|犹豫|左右为难',user):
            hint,tones='回应他拿不定主意的具体原因，温和地梳理取舍。',['思考','倾听','解释']
        elif re.search('我.{0,6}(?:累了|好累|想睡|筋疲力尽|累死|好困|很累|没精神|疲惫|累坏|有点累)',user):
            hint,tones='他累了，关心他，简短地回应。不要说自己困。',['安慰','倾听','平静']
        elif re.search('我.{0,8}(?:松了口气|缓过来|放心了|安心了|好多了|没事了)',user):
            hint,tones='他已经缓和，回应当下的轻松，不要继续劝慰或大肆庆祝。',['愉快','平静','认同']
        elif re.search('有点失望|被冷落|被误解|挺委屈|没选上|气馁|没上榜|找不到我|好孤独|特别沮丧',user):
            hint,tones='理解他的感受，别虚构细节，别立刻给建议。',['倾听','安慰']
        else:return hint,grammar
    # Leave the second beat open, including a return to neutral.
    start=grammar.replace(' plan ("/" plan)?',' first ("/" plan)?',1)
    return hint,start+'\nfirst ::= '+' | '.join(rule(k) for k in tones)
def parse(header):
    out=[]
    for part in header.strip().split('/'):
        part,sep,name=part.strip().partition('·')
        if sep and (part[:2] not in groups or FACE_ID.get(name) not in portraits(part[:2])):return []
        if len(part)>3 and part[3:] in _action_ids:
            part=part[:3]+('%03d'%_action_ids[part[3:]])
        short=re.fullmatch(r'(\w{2})([轻中强])(\d{3})',part)
        if short and short[1] in groups:
            tone=short[1];key=int(short[3])
            if key not in groups[tone][0] or key not in SPEECH_IDS:key=0
            out.append((tone+short[2],key,FACE_ID[name] if sep else groups[tone][1][0],1,False))
            continue
        m=re.fullmatch(r'(\w{2})([轻中强]) (\d{3}) (\d\d) ([前中后重])([短续])',part)
        if not m or m[1] not in groups:return []
        out.append((m[1]+m[2],int(m[3]) if int(m[3]) in SPEECH_IDS else 0,int(m[4]) if int(m[4]) in FACE_ID.values() else groups[m[1]][1][0],'前中后重'.index(m[5]),m[6]=='续'))
    return out[:2]
def voice_span(result):
    import numpy as np
    audio=np.asarray(result[0],dtype='float32').reshape(-1)
    step=max(1,int(result[1])//100)
    rms=np.sqrt(np.mean(np.pad(audio,(0,-len(audio)%step)).reshape(-1,step)**2,axis=1))
    voiced=np.flatnonzero(rms>=max(.002,float(rms.max(initial=0))*.028))
    return (voiced[-1]-voiced[0]+1)*step/result[1] if len(voiced) else 0.

def suspect_duration(text,seconds):
    count=len(re.findall('[一-鿿]',text))
    return count>=6 and (seconds<count*.096 or seconds>count*.5+2.2)

def quoted_plan(beat,text):
    # A verbatim quote bypasses generation. Give it the same clock and phase rules.
    if re.search('第一步|第二步|首先|其次|解释|重点|最重要|注意|建议|比如|接下来',text):
        beat='解释中'
    elif re.search('困了|好困|打哈欠',text):beat='困倦轻'
    elif re.search('害羞|不好意思啦',text):beat='害羞轻'
    elif re.search('早上好|你好|晚上好|嗨，|欢迎回来',text):beat='问候中'
    elif re.search(_goodbye,text):beat='告别中'
    elif re.search('谢谢|多谢|感激',text) and '不用谢' not in text:beat='感谢中'
    ids,faces=groups.get(beat[:2],groups['平静'])
    key={'平静':6,'解释':24,'安慰':117,'认同':148,'感谢':12,'道歉':142,'困倦':7,'害羞':136,'激动':99,'庆祝':99,'问候':40,'告别':41}.get(beat[:2],ids[0])
    phase=2 if beat[:2] in ('感谢','道歉') else 1
    return (beat,key,faces[0],phase,True)

# 627 always includes entry and release. Unity counts only complete native
# middle cycles and uses hold=False for entry directly into release.
_DOCUMENT_WINDOWS=(minimum[627],8800,12300,15800)

def _document_cycles(ms):
    return sum(ms>=threshold for threshold in _DOCUMENT_WINDOWS[1:])

def _document_anchor(turn,clip):
    raw=clip.text
    chars=re.sub(r'[\W_]','',raw)
    marks=getattr(clip,'marks',())
    if (not len(marks) or len(chars)!=len(marks) or marks[0]<0 or marks[-1]>=clip.length
        or any(a>=b for a,b in zip(marks,marks[1:]))):return 0
    # The hand opens at ~1.58 s. Only delay the entry when the same number
    # of cycles plus a full release will still fit in the voiced interval.
    slack=clip.length-_DOCUMENT_WINDOWS[_document_cycles(clip.length)]
    latest=1580+min(1200,slack)
    def mark(pos):
        i=len(re.sub(r'[\W_]','',raw[:pos]))
        if i<len(marks) and 1280<=marks[i]<=latest:return int(marks[i])
    for accent in getattr(turn,'accents',()):
        if accent and accent in raw:
            at=mark(raw.index(accent))
            if at:return at
    cue=spoken(627,raw)
    if cue:
        at=mark(cue.start())
        if at:return at
    for m in re.finditer('先把|接下来|然后|第一|主要|重点|关键|原因|比如|因为|所以|其实|注意|建议|特别是|早上|下午|晚上|周末|出门|送信',raw):
        at=mark(m.start())
        if at:return at
    # Without a lexical cue use a voiced syllable near the natural stroke.
    levels=getattr(clip,'level',())
    if not len(levels):return 0
    # The offline syllable estimate also excludes silences. Only take a
    # nearby, voiced nucleus, never a large delay on a guessed word.
    exact=getattr(clip,'alignment','')=='fa-zh'
    if not exact:latest=min(latest,2110)
    base=round(getattr(clip,'lead',0.)*100)
    candidates=[]
    for i,t in enumerate(marks[:-1]):
        if not 1510<=t<=latest or chars[i] in '你我的了着是就也和都还在吧呀啊呢':continue
        end=min(t+300,marks[i+1])
        samples=levels[base+round(t/10):base+round(end/10)]
        if len(samples)<5:continue
        power=(sum(v*v for v in samples)/len(samples))**.5
        if power>.055:candidates.append((power-.00025*abs(t-1580),int(t)))
    return max(candidates)[1] if candidates else 0

def _word_beat(clip,chars,at,count,latest):
    """Refine FA-ZH onsets inside one word only. Never retime the PCM or mouth."""
    if getattr(clip,'alignment','')!='fa-zh':return
    levels=getattr(clip,'level',())
    marks=getattr(clip,'marks',())
    if len(chars)!=len(marks) or not len(levels) or at>=len(chars):return
    if marks[0]<0 or marks[-1]>clip.length or any(x>y for x,y in zip(marks,marks[1:])):return
    offset=round(getattr(clip,'lead',0.)*100)
    options=[]
    for i in range(at,min(len(chars),at+min(count,3))):
        onset=marks[i]
        if onset-marks[at]>240 or onset>=latest:break
        end=min(onset+310,marks[i+1] if i+1<len(marks) else clip.length)
        bins=levels[offset+round(onset*.1):offset+round(end*.1)]
        if len(bins)<6:continue
        # A 50 ms median rejects a single consonant spike. Prefer sustained
        # early energy near the vowel, not the trailing silence of a clause.
        # A saturated, flat vowel has no distinct internal peak. Keep its
        # measured onset instead of inventing a constant delay.
        if min(bins)>.065 and max(bins)-min(bins)<.012:
            options.append((float(min(bins))-.095*(i-at),-int(onset)))
            continue
        mid=min(105,(end-onset)*.44)
        energy,lag=max((sorted(bins[j-2:j+3])[2]-.00135*abs(10*j-mid),10*j)
                       for j in range(2,min(len(bins)-2,15)))
        target=int(onset+lag)
        if energy<.05 or target>latest or target-marks[at]>290:continue
        weak=chars[i] in '我你他她把在是的也那这就都个和让给有了还'
        options.append((energy-.25*weak-.095*(i-at),-target))
    if options:return -max(options)[1]
    return 0

def anchor_time(turn,clip,index,key):
    if key==627:return _document_anchor(turn,clip)
    if clip.length<1850 or key==40:return 0
    if key==41:
        # Only anchor an actual salutation, never an arbitrary strong word.
        hit=re.search(_hello+'|'+_goodbye+'|'+_wave_word,clip.text)
        if not hit:return 0
        chars=re.sub(r'[\W_]','',clip.text)
        at=len(re.sub(r'[\W_]','',clip.text[:hit.start()]))
        if at<3 or at>=len(chars):return 0
        marks=getattr(clip,'marks',())
        t=marks[at] if len(marks)==len(chars) else round(clip.length*at/len(chars))
        return max(0,min(int(t),clip.length-520))
    raw=clip.text
    # These continuous stretches need the beginning of the sentence, even
    # if their last clause contains an unrelated term of emphasis.
    if key in (4,37):return 0
    explicit=next((m for m in getattr(turn,'accents',()) if m in raw),None)
    cues='重点|最重要|最关键|首先|其次|第一步|第二步|最后|记住|特别是|注意|建议|关键|一定|尤其|不过|其实|比如|所以|因为|然后|再把|谢谢|感激|抱歉|对不起|放心|别担心|不怕|好消息|太棒|好耶|开心|害羞|不好意思|真厉害|好奇|惊喜'
    pos=raw.index(explicit) if explicit else next((m.start() for m in re.finditer(cues,raw) if m.start()>=3),-1)
    hit=spoken(key,raw)
    if not explicit and hit and hit.start()>=2:pos=hit.start()
    if pos<0 and index<len(getattr(turn,'plans',())) and turn.plans[index][3]==3:
        clause=re.search('[，。！？；]',raw)
        pos=clause.end() if clause else len(raw)//2
    # When the answer has no explicit cue, align the main stroke to the
    # strongest voiced syllable near the semantic centre, never a breath.
    if pos<0:
        marks=getattr(clip,'marks',())
        levels=getattr(clip,'level',())
        chars=re.sub(r'[\W_]','',raw)
        if (key not in (24,25,29,31,38,144,150,152,154,208,68,99,59,136,148,149)
            or getattr(clip,'alignment','')!='fa-zh' or len(chars)!=len(marks) or not len(levels) or clip.length<3150):return 0
        lead=round(getattr(clip,'lead',0.)*100)
        candidates=[]
        for i,at in enumerate(marks[:-1]):
            if chars[i] in '的了呀呢啊吧嘛哦啦嗯也和我你就很这那' or not .21<=at/clip.length<=.62:continue
            start=lead+round(at*.1)
            span=levels[start:lead+round(marks[i+1]*.1)]
            if len(span)<5:continue
            # Normalize for syllable duration. Small timing bias leaves room for release.
            power=sum(z*z for z in span)/len(span)
            score=power**.5-.33*abs(at/clip.length-.40)
            if power<.004 or sum(v>.04 for v in span)<5:continue
            candidates.append((score,i))
        for _,i in sorted(candidates,reverse=True):
            point=_word_beat(clip,chars,i,1,clip.length-800)
            if point:return point
        return 0
    chars=re.sub(r'[\W_]','',raw)
    at=len(re.sub(r'[\W_]','',raw[:pos]))
    marks=getattr(clip,'marks',[])
    if at>=len(chars) or at<2:return 0
    target=marks[at] if len(marks)==len(chars) else round(clip.length*at/len(chars))
    # Avoid a late cue squeezing a long stroke down to the final few syllables.
    reserve=1550 if key in (24,25,28,38,117,144,150,152,154) else 800
    if target>clip.length-reserve:return 0
    if not explicit:
        term=hit if hit and hit.start()==pos else re.compile(cues).match(raw,pos)
        width=len(re.sub(r'[\W_]','',term[0])) if term else 1
        voiced=_word_beat(clip,chars,at,width,clip.length-reserve)
        if voiced is not None:return voiced
    return target

_voice_moods={
    '害怕':'担忧','惊恐':'担忧','着急':'担心','惊喜':'惊讶','失落':'难过','赞同':'认同',
    '高兴':'开心','喜悦':'开心','欢乐':'开心','微恼':'恼怒','认真':'严肃','疑惑':'好奇','欣喜':'开心','欢笑':'开心','讲解':'解释',
    '放松':'平静','释然':'愉快','温柔':'倾听','浅笑':'愉快','平叙':'平静','羞涩':'害羞',
    '自豪':'得意','鼓励':'认同','冷静':'平静','低落':'难过','不悦':'恼怒','严怒':'生气',
    '晚安':'告别','亲昵':'愉快','关切':'担心','轻蔑':'得意','不屑':'得意'}
def director_beat(beat):
    if not beat or beat[:2] in groups:return beat
    tone=_voice_moods.get(beat[:2])
    return (tone or '平静')+(beat[2:] if beat[2:] in ('中','强','轻') else '中')

def nuance(user,line,beat):
    """Resolve ambiguous generic tags against the speaker and current turn."""
    beat=director_beat(beat)
    tone=beat[:2]
    if tentative_result(user) and not (setback(user) or re.search('拍照|合影|镜头|比耶',user)):
        if tone in ('倾听','担忧','安慰','思考','解释','平静','好奇','认同'):return beat
        return '平静轻'
    if pending_result(user) and tone in ('激动','庆祝','开心','得意'):return '平静轻' 
    found=active_scene(user)
    if found and compatible(found[0],line):
        k,main,alt_mood,_=found
        if k in (3,11,136,175,602) and re.search('脸红|害羞|不好意思|被你夸',line):return '害羞轻'
        if k==208:return '认同强'
        if k==287 and re.search('紧张|心慌|焦虑|失落|名单|委屈|选上',user):return '安慰轻'
        if k in (24,25,29,31,38,102,144,150,152,154) and not re.search('不知道|没把握|不清楚',line):
            return ('强调' if k==38 or tone=='强调' and k in (152,154) else '解释')+('轻' if beat.endswith('轻') else '中')
        if k==41:return main+('强' if main==tone and beat.endswith('强') else '中' if main=='问候' else '轻')
        if k==35:return '拒绝中'
        if k==82:return '介绍中'
        if k==49 and '傲娇' in user:return '得意中'
        if k in (117,287,289):return main+'轻'
        if k in (13,222):return '庆祝强' if k==222 else '激动强'
        if k in (40,68,7,4,37,105,65,35,149,148,142,12,147,59,72,102,223,114,3,11,136,175,602,178,124,605,99):tone=main
        return (tone if tone in (main,alt_mood) else main)+(beat[2] if len(beat)>2 and beat[2] in '轻中强' else '中')
    if user:
        if re.search(r'(?:跟我|对我|给我|和我)?(?:道|说)(?:个|一声|一句)?晚安[呀啊啦吧。！! ]*$',user) and not _wave_veto.search(user):return '告别轻'
        if definition(user):return '解释轻'
        if _wave_veto.search(user) and (tone in ('问候','告别') or re.match(r'^(?:再见|拜拜|你好|打招呼|告别)',user)):
            return '解释轻' if re.search('怎么|英语|英文|翻译|什么|为什么|解释',user) else '平静轻'
        if re.search('我.{0,6}(?:累了|好累|想睡|筋疲力尽|累死|好困|很累|没精神|疲惫|累坏|有点累)',user) and not re.search('你也|你呢|怎么|为什么|教我|求助',user):return '安慰轻'
        if re.search('别.{0,3}(?:大笑|笑话|笑我|笑了)|不想笑|不想听笑话',user) and tone in ('愉快','开心','玩笑','俏皮','坏笑'):return '倾听轻'
        if re.search('好在|好起来|松了口气|放心了|现在好多了|我已经好了',user) and not encourage(user) and not setback(focus_text(user)):return '愉快轻'
        if re.search('解释一下|解释下|解释.{0,6}为什么|能.{0,5}讲讲.{0,5}原理',user) and re.search('因为|比如|当.{1,10}时|所以|由于|原理',line):
            return '解释中'
        if reassure_first(user):return '安慰轻'
        if farewell(user):return '告别轻'
        if preference(user):return '平静轻' if len(line)<24 else '解释轻'
        if re.search('按顺序|按先后|分.{1,2}步|怎么整理',user):return '解释中'
        if own_loss(user) and not encourage(user) and not re.search('建议|怎么改|怎么办|分析',user):return '倾听轻' if wants_quiet(user) else '安慰轻'
        if outcome(user)=='喜讯' and not wants_quiet(user):return '惊讶中' if re.search('居然|没想到|不可思议|意外',line) and not re.search('恭喜|棒|高兴|祝贺',line) else '庆祝中'
        if re.search('一句.{0,8}祝福|祝福语',user):return '平静轻'
        if wants_quiet(user):return '倾听轻'
        if re.search('按先后顺序|按顺序|按步骤|怎么安排|解释怎么|先说.{1,22}然后',user):return '解释中'
        if encourage(user):return '认同强'
        if setback(user) and not re.search('怎么办|分析|怎么改|原因|为什么|怎么做|求建议|给我.{0,3}(?:建议|办法|方法)',user):return '安慰轻'
        if tone in ('无奈','难过','伤心','担心','苦恼','好奇','安慰','困倦','惊讶','平静','开心','愉快','玩笑','俏皮'):
            # A follow-up about a preference or weather is not a setback.
            if re.search('怎么|方法|建议|推荐|如何|举例|放在哪|放哪儿',user) and re.search('可以|建议|试试|试着|不妨|比如|首先|先把|最好|记得|开头|放在|不如',line):
                return '解释轻'
            if tone in ('好奇','惊讶') and not re.search('好奇|想听|想知道|没想到|居然|竟然|原来|[？?]',line):
                if re.search('更喜欢|偏爱|喜欢|温暖|温柔|舒服|心安|放松|心情|灿烂|漂亮|好看',line):return '愉快轻'
            if tone in ('无奈','难过','伤心','担心','苦恼','困倦','安慰') and not re.search('难过|担心|伤心|失望|可惜|无奈|不好|难受|失落|有点累|不舒服|不开心|烦恼|委屈|压力|想哭|抱歉|安慰|痛苦',user+line):
                if re.search('舒服|暖暖|喜欢|治愈|爱看|挺好|真好|开心|温柔|惬意|心安|偏爱|放松|好看',line):return '愉快轻'
                if re.search('天气|晴天|雨天|偏好|周末|喜欢|日出|晚霞',user):return '平静轻'
        if not setback(user) and not definition(user) and not wants_quiet(user):
            from speech_scenes import prior_mood
            prior=prior_mood(user,line,tone)
            if prior:return prior
        if re.search('你.{0,10}害羞|你.{0,10}可爱|被夸',user):
            if re.search('脸红|害羞|不好意思|才.{0,2}没有|别夸|被你夸',line):return '害羞轻'
            if re.search('高兴|开心|很快乐',line):return '愉快轻'
        if re.search('我.{0,5}(?:通过了|拿到.{0,3}第一|考上了|赢了)',focus_text(user)) and not pending_result(user) and not setback(user):return '庆祝中'
    if tone in ('平静','开心','愉快','好奇') and re.search('好久不见|下午好|早上好|晚上好',user) and not re.search('为什么|怎么|帮我',user):return '问候中'
    if re.match(r'^(?:嗨|哈喽|你好[呀啊！!，,。 ]|早上好|下午好|晚上好|早安|好久不见)',line):return '问候中'
    if re.search(_goodbye,line) or re.match(_goodbye,user):return '告别轻'
    if re.search('有点困|困了|困倦|想睡|想眯',line) and not re.search('你.{0,3}困|不困|没困|不想睡',line):return '困倦轻'
    if re.search('我也?有点累|飞了.{0,12}有点累|困得|我好困|打个哈欠|伸个懒腰',line):return '困倦轻'
    if re.search('悄悄告诉|小秘密',user) and not re.search('拒绝|不能说|别问|不想说',line):return '俏皮轻'
    if re.search('对不起|我.{0,6}说错了|我.{0,6}没说清楚|是我疏忽|真抱歉|我向你道歉|(?<!不)是我不对|我不该|我的错|我错了',line) and not re.search('(?:不用|别|不必|不要|无需).{0,8}(?:道歉|对不起)|不是我的错|我错了吗',line):
        return '道歉轻'
    if re.search('你困了|你累了|先躺下|你先睡|快睡吧|早点睡|你先休息',line) and not re.search('我也困|我好困|我也累|我也想睡|哈欠',line):
        return '安慰轻'
    if re.search('不想要|不愿意|我不同意|我不认可|我拒绝|我不选|不要这样|我不答应',line) and not re.search('不是不|并非不|怎么会不',line):
        return '拒绝中'
    if re.search('我答应|我同意|我选这个|我明白了|我理解了',line):return '认同中'
    if re.fullmatch(r'\s*[哈呵嘿嘻]{2,}[！!。～~，,\s]*',line):return '开心中'
    if re.search('我(?:真的|有点|好|很|还是|突然)?(?:紧张|忐忑|心慌)',line):return '担心中'
    if re.search('加油|你能做到|我相信你(?:一定|肯定|绝对)?(?:可以|能|行)',line) and not re.search('不客气|不用谢|没事呀|别客气',line[:6]) and not re.search('加油站|加油卡|别给我加油',line):return '认同强'
    if tone in ('倾听','困倦','告别','问候','介绍','道歉','拒绝','生气','恼怒'):return beat
    if re.search('别自责|别难过|陪着你|我在呢|别怕|不怪你|你已经很努力',line):
        return '安慰轻'
    if tone in ('安慰','担心','担忧','伤心','难过') and re.search('难过|不开心|委屈|失眠|压力|输了|失败|沮丧|不舒服',user):
        return beat
    if re.search('害羞|脸红|不好意思啦|别这么夸|别盯着|你这样夸|被你夸|你这么夸',line):return '害羞轻'
    if re.search('恭喜|太厉害了|真为你高兴|替你高兴|好耶|太棒了',line) and not re.search('没过|输了|失利|难过|落榜|没考好|没能|没拿|没赢',user+line):
        return '庆祝强'
    if re.search('我(?:也|真的|觉得|很|挺|特别|好|真|能|非常|超|太){0,5}(?:开心|高兴|快乐)|陪你.{0,8}(?:很|挺)开心',line):
        return '愉快轻'
    if re.search('吓我一跳|没想到|居然|竟然|真的假的',line) and not re.search('输了|没过|难过|生病',user):
        return '惊讶中'
    if tone not in ('平静','开心','愉快','解释','认同','安慰','思考','强调'):return beat
    for pattern,tag in [
        ('交给我吧|包在我身上|放心交给我|我有把握','自信中'),
        ('那当然|厉害吧|小意思|被你发现了','得意中'),
        ('逗你的|开个玩笑|骗你的|嘿嘿|不告诉你','俏皮中'),
        ('让我想想|我想一想|该怎么说|我琢磨|我得想想','思考轻'),
        ('有点紧张|有点担心|我怕|小心点|没受伤吧','担心中'),
        ('好奇|快告诉我|然后呢|什么惊喜|怎么做到的|为什么呀','好奇中'),
        ('太棒了|恭喜|好耶|真厉害','庆祝强'),
        ('没办法|真拿你没办法|我也说不准','无奈轻'),
        ('我在听|慢慢说|听你说','倾听轻'),
        ('说得对|好主意|我同意','认同中')]:
        if re.search(pattern,line):return tag
    if re.search('你好可爱|你真可爱|你真漂亮|你太可爱|喜欢你|你真贴心',clean(user)) and not re.search('不喜欢|讨厌',user):return '害羞轻'
    return beat

# Prefer a different gesture family before simply swapping hands.
_twins={24:25,25:24,29:31,31:29,152:154,154:152,99:222,222:99}
_requires={4:'累|伸展|懒腰',37:'累|伸展|懒腰',7:'困|哈欠|睡',
    5:'哈|嘿|笑|嘻',62:'哈|嘿|笑|呵|嘻',65:'晕|转圈',72:'给我(?:看|尝|瞧|试|吧|呀|啊|一|了)|(?<!可以)(?<!用来)拿来(?:吧|给我)|递给我|借我|让我看看|我接住',147:'悄悄|秘密|小声|保密|只告诉你|重要的事',
    105:'希望|拜托|祝|祈|愿',13:'耶|成功|恭喜|太棒|好耶|赢了|第一名|太好了',
    11:'羞|脸红|不好意思|别看',102:'左边|右边|这边|那边',208:'加油|相信你|你能做到|你可以的|向前|你说得对|我支持你'}
_short={148,149,139,287,289,117,142,35,6,175,59,68,99,223}
_silent={5,7,11,62,65,105,114,124,616}
_last_faces={}
def choose(tone,key,face,phase,length,text,later,index):
    ids,faces=groups[tone]
    def fits(k):
        if k==627:return False  # admitted only after checking the full speech span and intent
        if k in _requires and not re.search(_requires[k],text):return False
        if k in (5,7,11,62,616,13) and index:return False
        if k==139:return False  # explicit weight shifts are admitted at the final scene gate
        if k in (65,105,114,124,608) and later:return False
        if k==222 and index and later:return False
        if k==616 and k!=key and not re.search('笑话|好笑|笑死|哈哈|逗我',text):return False
        if (k==40 and length<1550) or (k==41 and length<(2650 if later else 540)):return False
        if k in (152,154) and length<6250:return False
        if k in (24,25) and length<3950:return False
        if k in (3,28,605) and length<3350:return False
        return True
    pool=[k for k in ids if fits(k)]
    if not pool:return 0,face
    if not key and length<2300:return 0,face
    # Retain a compatible, fresh explicit nomination. Unspecified gestures,
    # conflicting tags and repetitions use the same constrained catalog.
    if key not in pool or key in recent[-4:] or _twins.get(key) in recent[-1:]:
        def cost(k):
            age=recent[::-1].index(k) if k in recent else 20
            short=length<2300 and k not in _short
            return (max(0,9-age)*3+int(_twins.get(k) in recent[-2:])*10+
                    (5 if short else 0)+(8 if k in _silent and phase==1 else 0)+
                    (5 if k in (6,139) and tone not in ('平静','倾听') else 0))
        key=min(pool,key=cost)
    if face not in faces:face=faces[0]
    if recent and face==_last_faces.get(tone) and len(faces)>1 and index==0:
        # Use only adjacent expressions of the same emotion.
        face=faces[1] if face==faces[0] else faces[0]
    _last_faces[tone]=face
    return key,face

def varied(pool):
    # Recent entries are actual clip choices, not emotion names.
    return next((k for k in pool if k not in recent),
                max(pool,key=lambda k:recent[::-1].index(k) if k in recent else 99))

contact_min={k:minimum[k] for k in (117,287,289,175,178)}
def _continuation(tone,previous,length,user):
    # An unplanned second buffer can carry the same thought. Let the
    # previous gesture settle; do not infer an invitation to touch.
    if length<3800 or wants_quiet(user):return 0
    if tone not in ('害羞','开心','愉快','倾听','担心','担忧','安慰','好奇','温柔'):return 0
    pool=[6,28]
    if tone=='害羞' and length>=5000:pool=[602,136,3]
    if tone in ('愉快','开心','温柔') and length>=4800:pool=[28,6]
    options=[k for k in pool if k!=previous and k not in recent[-1:] and not conflicts(k,clean(user))]
    return varied(options) if options else 0

def _companion_pose(tone,current,text,user,length,later,quiet):
    # Alternatives express the same intent. Avoid twins back-to-back,
    # prefer a smaller answer after a broad gesture, never invent contact.
    options=[]
    yes=re.search(r'^(?:嗯|好的|好[啊呀啦，！。]|没问题|当然|是的|没错|说好|对[啊呀，！。]|我在|听见|收到|我记得|记得|我会|我懂|可以[呀啊，。！])',text)
    no=re.search('不行|不可以|不同意|不愿意|不对|不能答应|做不到|不答应|不支持|拒绝',text)
    if tone=='拒绝' or no:options=[149,35] if no or compatible(149,text) else []
    elif quiet:options=([148] if yes else [])+[6,28]
    elif tone in ('解释','强调','介绍'):
        options=([82] if tone=='介绍' else [])+[29,144,31,150,24,25]
        if re.search('关键|重点|特别|注意',text):options.insert(0,38)
    elif tone in ('倾听','安慰','担心','担忧','苦恼','难过','伤心','无奈','道歉'):
        options=([68] if re.search('有点紧张|我担心|我怕',text) else [])+[117,6,28]
        if yes and tone in ('倾听','安慰'):options.insert(1,148)
    elif tone=='害羞':options=[136,602,3]
    elif tone in ('好奇','惊讶','思考'):
        options=[178,124,605] if tone=='思考' else [59,6,117]
        if re.search('怎么会|真的假的|难道|不太懂|好奇怪|怎么回事',text):options.insert(0,223)
    elif tone in ('庆祝','激动') and re.search('太好|耶|成功|棒|祝贺|恭喜|开心|赢|做到了|好消息',text):
        options=[99,222,148,608]
    elif tone in ('自信','得意'):options=[49,82,38]
    elif tone in ('生气','恼怒','严肃'):options=[49,6]
    elif tone in ('认同','感谢'):options=[148,6,28]
    elif tone in ('开心','愉快','俏皮','玩笑','坏笑','平静'):
        if yes:options.append(148)
        advice=re.search('建议|可以先|不妨|要带|记得带|别忘了|推荐|带个|带上|先把|先试|不如|试试看|换成|最好|还可以|也可以|准备好|记得要|记得把',text)
        if advice:
            options=[144,29,31]+([150] if re.search('或者|也可以|两个|两种',text) else [])
        elif re.search('比如|一是|二是|因为|有两|分别|就是|一共|你跟我说了|分成|这样就|还需要',text):
            options.extend([29,31,144,150])
        if re.search('好期待|好想听|快告诉我|等不及',text):options.append(59)
        if tone!='平静' and re.search('真开心|好开心|见到你|太好了|好高兴|好喜欢|真好呀',text):
            options.extend([608,148])
        if not advice or length<2110:options.extend([6,28])
    floors={148:970,149:1100,35:2440,6:2110,28:3210,222:2410,99:2120,
            602:3060,136:2790,223:2110,29:2110,31:2110,144:2230,24:4350,25:4350,
            38:2530,150:2750,117:3900,59:2280,608:3050,49:2410,178:3920}
    allowed=[k for k in options if length>=max(floors.get(k,1450),minimum.get(k,0))
             and not (later and k in after) and compatible(k,text)
             and not forbidden(k,user) and not conflicts(k,clean(user))]
    if not allowed:return 0 if current==139 else current
    # Keep emphatic gestures for the peak; avoid two broad poses in sequence.
    soft=[k for k in allowed if _twins.get(k) not in recent[-1:] and
          not (recent and recent[-1] in (24,25,150,38,99,222,608) and k in (24,25,150,38,99,222,608))]
    return varied(soft if any(k not in recent[-2:] for k in soft) else allowed)

# 006 and 139 read as the same silhouette even when they have different IDs.
# Score only gestures licensed by this reply. Keep the scene-specific pick
# for named actions and preserve deliberate holds on a second audio segment.
def _conversation_pick(tone,key,user,line,ms,later,quiet,scene_key):
    relaxed=tone in ('平静','开心','愉快','俏皮','玩笑','坏笑','认同','介绍')
    if not user or not relaxed or quiet or ms<1450 or scene_key not in (0,6,28,82,139):return key
    if scene_key==139 and key==139:return key
    if scene_key and key==scene_key and key not in recent[-3:] and (key!=6 or 139 not in recent[-2:]):return key
    if key not in (0,6,28,139,148,82,29,31,144,150,608):return key
    if re.search(r'别做|别动|不能动|不要动|只动嘴|不做动作|别晃|不要晃|别摇|别比|别碰|先做|先来|做一个|做个动作|挥手|背手|点头|鞠躬|伸懒腰',user):return key
    if re.search(r'抱歉|难受|对不起|难过|担心|不愿意|不舒服|做不到|无法|不能答应|不可以|不行|不同意|拒绝',line):return key
    cue=clean(user)
    scores={}
    def allow(points,*keys):
        for k in keys:scores[k]=max(scores.get(k,0),points)
    if key in (6,28,148):allow(3,key)
    if key==608 and not later and ms>=3020:allow(5,608)
    allow(2,28,6)
    if re.search('我(?:的|最|平时|一直|更|很|特别|比较|会|喜欢|觉得|也|超爱|想|打算|可|挺)|对我来说|换作我|我选|我爱|我叫',line):
        allow(9,82)
    if re.search('好|是的|对呀|对啊|可以|没问题|当然|记得|答应|同意|明白|嗯|没错|有道理',line):
        allow(8,148)
    if re.search('期待|等不及|想听听|盼着|好想|一定很棒|惊喜',line):allow(11,59)
    if re.search('开心|真好|温暖|温柔|好喜欢|幸福|真美|太好了|真漂亮|好看|暖暖|好棒|舒服|治愈|美好|好高兴',line):
        allow(8,608)
    if re.search('让我想|想一想|我想想|也许|或许|大概|可能是|说不定|猜|难选|不确定|好像|想了想',line):
        allow(10,178)
    if re.search('还是|或者|不如|比起|更喜欢|一边|一方面|两种|两个|相比|一个是|另一',line+user):allow(10,150)
    if re.search('建议|推荐|先试|可以|不妨|比如|就像|像是|因为|所以|适合|记得|最好|试着|开头|这样|有时候|然后|先把|要是|感觉|的时候|就能|特别是|尤其',line) or re.search('怎么|哪种|为什么|如何|举例|推荐|安排|觉得|建议|什么|聊聊|说说|讲讲|哪儿|哪里|适合|怎么看',user):
        allow(7,29,31,144)
        if ms>=4450:allow(6,24,25)
        if re.search('重要|重点|千万|一定|特别注意|最关键|秘诀|最喜欢',line):allow(9,38)
    if re.search('先.{2,24}(?:再|接着|然后)|首先|第一步',line) and ms>=6350:allow(11,152,154)
    if key not in (0,6,28,139,148) and key not in scores and key not in recent[-1:]:return key
    if scene_key in (28,82):allow(10,scene_key)
    if tone in ('俏皮','开心','愉快') and not later and re.search('笑|阳光|温暖|灿烂|甜|暖|真不错|高兴|幸福|快乐|好美|心情|喜欢',line):
        allow(7,608)
    floors={6:2050,28:3140,148:1100,608:3020,82:1930,29:2110,31:2110,144:2200,150:2760,59:2360,178:3900,38:2650}
    possible=[k for k in scores if k in SPEECH_IDS and ms>=max(floors.get(k,0),minimum.get(k,0))
              and not (later and k in after) and not forbidden(k,user) and not conflicts(k,cue) and compatible(k,line)]
    if not possible:return key
    def score(k):
        age=recent[::-1].index(k) if k in recent else 12
        penalty=(45,17,10,6,4,2)[age] if age<6 else 0
        if _twins.get(k) in recent[-1:]:penalty+=13
        if k==6 and 139 in recent[-2:]:penalty+=25
        if k in (6,28) and any(i in (6,28,139) for i in recent[-1:]):penalty+=6
        return scores[k]-penalty-2*recent.count(k)
    return max(possible,key=score)

def _explanation_reply(beat,user,line,ms):
    # The question belongs to the user. A procedural answer can be
    # declarative even when the question supplied a "curious" label.
    if ms<minimum[627] or beat not in ('好奇中','好奇轻','愉快轻','平静轻','平静中'):return beat
    if re.search('？|[?]|吗[呢呀啊]?[。！～]?$|抱歉|担心|我猜|也许|好奇|不一定|不确定|难过|别急|放心|没关系|哈哈|太好了',line):return beat
    if not re.search('怎么|如何|讲讲|教我|详细|举例|顺序|步骤|流程|解释|说明一下|举个例子|举一个例子',user):return beat
    if not re.search('先把|先按|首先|接着|然后|第一步|具体|比如|举个例|按.+分|可以先|我会先|建议',line):return beat
    if not re.search('顺序|步骤|整理|核对|排序|分组|清单|标记|按.{1,10}(?:排|放|分)|这样|再把|首先.{2,30}然后',line):return beat
    if reassure_first(user) or setback(user) or wants_quiet(user) or forbidden(627,user):return beat
    return '解释轻' if beat.endswith('轻') else '解释中'

def _document_turn(beat,key,user,line,ms,scene_key,nominated):
    if ms<minimum[627] or beat[:2] not in ('平静','解释','强调'):return False
    if key not in (0,6,28,29,31,24,25,38,144,150,152,154,148,82):return False
    if scene_key not in (0,6,24,29,31,38,144,152,154,627):return False
    if 627 in recent[-2:] or len(re.findall(r'\w',line))<12:return False
    if forbidden(627,user) or reassure_first(user) or setback(user):return False
    if re.search(r'别动|不要动|只动嘴|动作|手势|挥手|背手|点头|鞠躬|伸懒腰|握住我的手|摸摸头|牵手|抱抱',user):return False
    if re.search('抱歉|对不起|担心|难受|不安|害怕|失落|难过|害羞|恭喜|不愿意|不同意|拒绝|哈哈|好耶|太棒了',line):return False
    if any(_turning_phrase(t) for t in re.split(r'[，。！？；,.!?;]\s*',line)[1:]):return False
    # Tangible detail can motivate the gesture on its own. Broader everyday
    # and explanatory uses leave a longer interval for other speech poses.
    if spoken(627,line):return True
    if 627 in recent[-5:]:return False
    if re.search('今天|明天|早上|上午|下午|晚上|午后|周末|出门|回家|下班|上班|散步|路上|买菜|早餐|晚饭|送信|邮局|寄信|包裹|平时|平常|每天',line):
        return True
    if beat[:2] in ('解释','强调') and re.search('原因|因为|所以|主要|关键|首先|第一步|比如|例如|具体来说|简单来说|也就是说|分别|可以先|先把|接下来|建议|通常|原理|意思是',line):
        return True
    return (nominated or scene_key==627) and bool(re.search('然后|接着|再把|另外|还有|最后|顺便|时候',line))

def resolve(turn,index,beat,text,length,reactions=()):
    plans=getattr(turn,'plans',[])
    user=getattr(turn,'user_text','')
    if re.search(r'别做动作|不做动作|别动手|不用做动作|不要做动作|不要做手势|不用做手势|只动嘴|不要动|别做手势',user):
        return dict(beat=beat,pick=0,expression=groups.get(beat[:2],groups['平静'])[1][0],phase=1,hold=False,leadMs=0,quiet=True)
    # A truncated header can leave a complete sentence without an action.
    # Very short untagged speech must not fall into the generic random
    # gesture bucket. A clear agreement can still fit a single nod.
    if not plans and user and not index and not reactions and 830<=length<1450 and beat[:2] in groups and beat[:2] not in ('问候','告别'):
        nod=(beat[:2]=='认同' and compatible(148,text) and not forbidden(148,user)
             and 148 not in recent[-1:] and re.search('说好|答应|当然|没问题|好呀|赞成|同意|没错|嗯',text))
        if nod:recent.append(148);del recent[:-10]
        return dict(beat=beat,pick=148 if nod else 0,expression=groups[beat[:2]][1][0],
                    phase=1,hold=False,loopLimit=1,leadMs=0)
    if not plans and user and beat[:2] in groups and length>=1450 and beat[:2] not in ('问候','告别'):
        # For visual answers and lists there is no embedded performance header.
        # Keep the first intent as the lead, so subsequent clips pass through
        # the established continuation and contrast logic, not the tag fallback.
        sequence=getattr(turn,'beats',()) or ()
        lead=sequence[0] if index and sequence and sequence[0][:2] in groups else beat
        plans=[(lead,0,groups[lead[:2]][1][0],1,False)]
    if not plans:
        if index or not (beat[:2] in ('问候','告别') or re.match(_hello+'|'+_goodbye,text)):return None
        beat=beat if beat[:2] in ('问候','告别') else ('告别中' if re.match(_goodbye,text) else '问候中')
        plans=[quoted_plan(beat,text)]
    if beat[:2] not in groups:beat=plans[min(index,len(plans)-1)][0]
    if not reactions:
        beat=_explanation_reply(beat,user,text,length)
        if pending_result(user) and beat[:2] in ('庆祝','激动','开心','得意'):beat='平静轻'
        if (beat[:2] in ('安慰','担心','平静','倾听','解释') and length>=2250 and not wants_quiet(user)
                and not reassure_first(user) and re.search('怎么做|怎么改|怎么办|怎么安排|帮我分析|给我.{0,3}(?:建议|办法|方法)',user)
                and re.search('先.{1,20}(?:再|然后|接着)|第一步|我建议|试着|不妨',text)
                and not re.search('别怕|辛苦|心疼|抱抱|别自责|难受|没关系|不用急|别着急',text)):
            beat='解释轻'
    # A neutral continuation of reassurance should not generate a lecture gesture.
    beats=getattr(turn,'beats',()) or ()
    if index and beat[:2] in ('平静','解释'):
        prior=beats[index-1] if index<=len(beats) else plans[min(index-1,len(plans)-1)][0]
        if prior[:2] in ('安慰','倾听','担心','担忧','难过','伤心') and re.search(
                '难受|很不容易|让人难过|让人失落|委屈|你已经|辛苦了|我懂|我能理解|抱抱|陪着你|慢慢来',text
                ) and not re.search('第一步|下一步|首先|具体做法|建议|因为|分析',text):
            return dict(beat='安慰轻',pick=0,expression=60,phase=1,hold=False,leadMs=0)
    # A short salutation and its next breath can be two TTS buffers.
    # Defer the arm once, without extending either buffer or repeating the wave.
    hint=getattr(turn,'cue_hint',None)
    if hint and not reactions and not (_wave_veto.search(user) or _wave_veto.search(text)
            or forbidden(41,user) or wants_quiet(user)):
        pending=getattr(turn,'deferred_wave',None)
        if index==1 and pending and length>=1850 and beat[:2]=='问候' and len(plans)==1:
            plans=list(plans)+[(beat,pending,groups['问候'][1][0],1,False)]
            turn.deferred_wave=None
        if (hint.get('primary')==41 and re.search(_goodbye,user) and re.search(_goodbye,text)
                and not re.search('他说|她说|不是再见|歌词|怎么说|不想说',text)
                and length>=1200 and index+1>=len(beats)):
            beat='告别轻'
            plans=list(plans)
            while len(plans)<=index:plans.append((beat,0,60,1,False))
            plans[index]=(beat,41,60,1,False)
    # Do not consume a turn-wide wish on an introductory "really?".
    # 105 hides the lips. Its speaking companion 059 keeps them clear.
    if (index>=len(plans) and plans and plans[-1][1] in (59,105)
            and not reactions and length>=3700 and beat[:2] in ('开心','愉快','感谢','平静')
            and not any(k in recent[-1:] for k in (59,105))
            and re.search(r'许(?:下|个|一个|个小小的)?(?:心)?愿|祈愿|许愿|心愿|愿望',user)
            and re.search(r'我的(?:心愿|愿望)是|我许(?:下|个|了)|我(?:真心)?(?:希望|祝愿)|愿(?:你|我们|大家)',text)
            and not re.search(r'不用|不想|不许|别许|不愿|不能许|翻译|用英语|说法|别合|不要合|不合十|不要动|别动|只说话',user+' '+text)
            and not any(forbidden(k,s) for k in (59,105) for s in (user,text))):
        recent.append(59);del recent[:-10]
        return dict(beat=beat,pick=59,expression=groups[beat[:2]][1][0],phase=1,
                    hold=length>=4550,leadMs=0,loopLimit=1)
    if index>=len(plans) and length>=2350 and beat[:2]!=plans[-1][0][:2]:
        plans=list(plans)+[(beat,0,groups[beat[:2]][1][0],1,False)]*(index+1-len(plans))
    if index>=len(plans) and length>=3100 and beat[:2] in ('解释','强调','平静'):
        # Continue the same thought with a compact movement. Reserve
        # comparison, direction and counting for clauses that express them.
        pool=[29,31,144] if beat[:2] in ('解释','强调') else [6,28]
        if re.search('分别|相比|另外一|而另一|相比之下|一方面|另一方面',text):pool=[150]+pool
        elif re.search('最后|特别注意|千万|关键',text):pool=[38]+pool
        available=[k for k in pool if not forbidden(k,user) and length>=minimum.get(k,1280)]
        key=varied(available) if available else 0
        if key:recent.append(key);del recent[:-10]
        return dict(beat=beat,pick=key,expression=38,phase=1,hold=True,leadMs=0)
    if index>=len(plans):
        key=_continuation(beat[:2],plans[-1][1],length,user)
        if key:
            recent.append(key);del recent[:-10]
            return dict(beat=beat,pick=key,expression=groups[beat[:2]][1][0],phase=1,hold=False,leadMs=0,loopLimit=1)
        return dict(beat=beat,pick=0,expression=-1,phase=1,hold=False,leadMs=0)
    raw,key,face,phase,hold=plans[index]
    # Reassess the gesture timing too if the spoken words contradict the header.
    if raw[:2]!=beat[:2]:
        phase,hold=1,False
        if beat in ('愉快轻','开心轻'):key=0
    if phase==3:phase=1
    later=index+1<max(len(plans),len(getattr(turn,'beats',())))
    ids,faces=groups.get(beat[:2],groups['平静'])
    if key not in ids and (key or raw[:2]!=beat[:2]):key=ids[0]
    if face not in faces:face=faces[0]
    if beat[:2]=='解释' and key==0:key=24
    if beat[:2] in ('平静','解释') and length>3700 and not key:key=29
    if beat[:2]=='好奇' and '猜' in user and not index and not forbidden(223,user):
        key=59 if re.search('惊喜|礼物|揭晓|期待',user) else 223
    if key in (5,62) and not re.search('哈哈|嘿嘿|嘻嘻|呵呵|好笑|笑死',text):key=6
    if key==616 and not re.search('笑话|好笑|笑死|哈哈|逗我|有趣',text+getattr(turn,'user_text','')):key=6
    if key in (4,37) and not re.search('困|累|懒腰|伸展|休息',text):key=6
    if beat[:2]=='困倦' and re.search('伸个懒腰|伸懒腰',getattr(turn,'user_text','')) and re.search('困|累|懒腰|伸展|休息',text):key=37
    context=text+' '+getattr(turn,'user_text','') if index==0 else text
    if key==147 and not re.search(_requires[147],context):key=29
    if beat[:2] in ('问候','告别'):
        phase=1
    elif key in recent and key and not index:
        alternatives={'害羞':[136,602,3,175],'安慰':[117,287,28,6],'好奇':[59,6,175,223],
            '思考':[178,124,605],'认同':[148,6,28],'困倦':[7,37,6],'感谢':[12,59,142,105],
            '开心':[99,608,6,616],'庆祝':[13,99,222,148],'拒绝':[149,35,49],
            '平静':[6,28,29],'生气':[49,149,35],'担心':[68,117,175]}
        pool=alternatives.get(beat[:2])
        if pool:
            key=varied(pool)
            if key not in (7,12,13,105):phase=1
    if key in (5,7,11,12,13) and key in recent:
        key={5:608,7:6,11:136,12:142,13:99}[key]
        phase=1
    if key in (3,6,13) and length<({3:3300,6:2800,13:1850}[key]) and phase==1:
        key={3:136,6:(6 if length>=2150 else 0),13:99}[key]
    if key in (24,25,29,31,38,144,150,152,154):
        # Fit the sustained gesture to the usable speech, not the longest source take.
        choices=([152,154,24,25,29,31] if length>=6250 else
                 [24,25,29,31,150,144] if length>=5150 else [29,31,24,25,144,150])
        too_long=(key in (152,154) and length<6250 or key in (24,25) and length<5150)
        if key in recent or (too_long and length>=3550 and beat[:2] in ('解释','强调')):
            family={24:25,25:24,29:31,31:29,152:154,154:152}
            choices=[k for k in choices if family.get(k) not in recent[-1:]]+[144,150]
            key=varied(choices)
        hold=length>2200
        phase=1
    # Prefer a grounded cue over a stale plan. Keep ambiguous sentences
    # under the model's control and avoid leading pronouns in the user's text.
    strong=None
    if beat[:2]=='拒绝':strong=149 if re.search('不同意|不认可|不选|不愿意',text) else 35
    elif beat[:2]=='认同':
        strong=208 if re.search(_requires[208],text) and not re.search('加油站|加油卡|别给我加油',text) else 148
    elif beat[:2] in ('担心','担忧','苦恼') and re.search('紧张|忐忑|心慌',text) and not re.search('不紧张|别紧张|不用紧张',text):strong=68
    elif beat[:2]=='介绍':strong=82
    elif beat[:2] in ('解释','强调','平静','思考','好奇','开心','愉快','俏皮','玩笑','坏笑'):
        if re.search(_requires[147],context) and not re.search('不想说|不能说|别问',text):strong=147
        elif re.search(_requires[72],text) and not re.search('不给我|不用给我|别给我',text):strong=72
        elif re.search(_requires[102],text):strong=102
        elif re.search('我好想|我也想|好期待|等不及|想听听',text):strong=59
        elif re.search('第一步|首先|接下来|举个例子|具体来说',text) and length>=4000 and key in (0,6,139,178):
            strong=varied([24,25,29,31])
    if strong in ids:key=strong
    if beat[:2] in ('解释','强调') and (key in (59,72,147,178,102,208,0) and not strong):
        key=varied([24,144,150,29,38,25,31] if length>=4150 else [29,31,38,144])
        phase=1
    if beat[:2]=='害羞' and 2850<=length and (key==136 or raw[:2]!='害羞' or key==11 and length>=3800 and re.search('不好意思|别夸|夸我|脸红|害羞|才.{0,3}没有',text)) and 136 not in recent[-3:]:
        strong=key=136
    previous_key=key
    key,face=choose(beat[:2],key,face,phase,length,text,later,index)
    if beat[:2] in ('解释','强调') and not strong and key in (59,72,147,178,102,208,0):
        key=varied([29,31,38,144,150] if length<5150 else [24,25,144,150,38])
    if key!=previous_key:phase=1
    if later and phase==2:phase=1
    cover={7:4100,11:4150,5:3150,12:2550,13:2350,3:4250,148:1050,149:1450,142:2700,178:2750,136:2600,40:3590,41:3790,608:2600,99:2350,68:2500,82:2500,59:2500,49:2450,117:2550,62:4300,616:2950,602:4090,208:3320,222:2590,4:5870,37:3770,139:2200,38:2550}
    if strong in (148,149,208,35,72,59,147,102,82,68,136) and strong in ids and (not recent or recent[-1]!=strong):
        key=strong;phase=1
    laugh_only=2200<=length<=4800 and 5 in ids and re.fullmatch(r'\s*[哈呵嘿嘻]{2,}[！!。～~，,\s]*',text)
    if laugh_only:
        key=key if key in (5,62) and (not recent or recent[-1]!=key) else varied([5,62])
        phase=1
        hold=key==62 and length>=3350
    elif key in (5,7,11,616):phase=0 if index==0 else 2
    elif key==62:phase=0
    elif key in (65,105,114,124,608):phase=2
    elif key==222:phase=2 if index or phase==2 and not later else 0
    elif key in (147,223,59,148,149,72,102,136,144,150,175,82):phase=1
    elif key==13:phase=1 if re.fullmatch(r'\s*(?:好|呀|啊)?耶+[！!。～~，,\s]*',text) and length>=1850 else 0
    elif key==12:phase=phase if phase in (0,1,2) else 1
    elif key in (6,28,35,24,25,29,31,38,49,68,99,117,139,152,154,605):phase=1
    elif phase==0 and key not in cover:phase=1
    if beat[:2] in ('平静','倾听','安慰') and phase==1 and length<2150 and key in (28,117,139,6,59,37):
        key=148 if length>=1150 and beat[:2]!='平静' else 0
    if key==136 and length<2750:key=175 if length>=1850 else 0
    if key in (24,25,29,31,38,144,150,152,154) and length<1850:key=148 if length>=850 else 0
    if key==222 and not re.search('好耶|太好|兴奋|成功|开心|棒|祝贺|赢|耶|第一',text):
        key=6 if length>=2650 else 0
        phase=1
    if key==68 and beat[:2] in ('担心','担忧','苦恼'):face=83
    if key==208:
        phase=0 if not index and re.search('你说得对|我支持你',text) and not re.search('加油|向前|你能做到',text) else 1
    if key==4 and length<4800 and phase!=0:key=37
    if key in (3,4,6,28,49,59,68,82,136,178) and length>3000:hold=True
    if index>0 and phase==0:phase=1
    if later and phase==2:key=0;phase=1
    if index and recent and key==recent[-1]:key=0;phase=1
    if key==0:phase=1
    if phase==1 and length>=4000 and key in (3,6,24,25,28,29,31,35,38,49,59,68,72,82,99,102,117,136,139,142,144,147,150,152,154,175,178,208,602,605):hold=True
    if key in (148,149):hold=length>=2450 and bool(re.search('嗯嗯|对对|没错|好呀好呀|不不|不要不要|真的不',text))
    if key==114:hold=True
    if phase==1 and length<750:key=0
    if key in (6,28,35,68,99,117,139,144,147,150,175,208,602) and phase==1 and length<1450:key=0
    if beat[:2]=='平静' and not strong and key in (24,25,29,31,38,144,150,59,37,4) and not re.search('给你|拜托|希望|一起|比如|首先|接着|困|伸展|祝|愿',text):
        key=varied([6,28] if length>=3400 else [6]) if length>=2200 else 0
        phase=1
    if beat[:2]=='害羞' and key==602:phase=1
    # Keep the start of a live answer audible. Big silent gestures are
    # reserved for deliberate requests, short exclamations or the release.
    if not index and phase==0 and cover.get(key,0)>1800 and length>=1200 and not re.search(
            '先做|先来|先跳|先笑|伸懒腰|打哈欠|请.*说[“「]|做个动作|鞠躬|悄悄|捂脸|掩面',getattr(turn,'user_text','')):
        if key==13 and beat[:2] in ('庆祝','激动','开心'):
            candidates=[n for n in (99,148,608) if n in ids and (n!=608 or not later)]
            key=max(candidates,key=lambda n:recent[::-1].index(n) if n in recent else 99) if length>=2060 and candidates else 148
            phase=2 if key==608 else 1
        elif key==11 and beat[:2]=='害羞':
            key=136 if length>=3000 else 602 if length>=2100 else 0
            phase=1
        elif key in (5,62) and not laugh_only:
            key=6 if length>=2600 and 6 in ids else 0
            phase=1
        elif key in (7,12,616) and not later and not laugh_only:
            phase=2
    if beat[:2]=='平静' and preference(getattr(turn,'user_text','')) and not strong:
        key=varied([6,28] if length>=3300 else [6]) if length>=2200 else (148 if length>=1000 and 148 not in recent[-2:] else 0)
        phase=1
    # Specific conversational meaning outranks a generic smile. Respect
    # speech-act polarity and actual duration; don't force long poses.
    found=active_scene(getattr(turn,'user_text','')) if not index else None
    if not index and later and reassure_first(user) and beat[:2] in ('安慰','倾听') and length>=1780:
        key=varied(([117] if length>=minimum[117] else [])+[287,6])
        phase=1;hold=key==117 and length>=5350;face=57
    if not found and phase==1 and not strong and not laugh_only:
        reply_pick=from_reply(text,beat[:2],ids,length,recent) or response(text,ids,length,recent)
        if reply_pick and key!=reply_pick and (key in (0,6,28,139,616,148,59) or key in recent[-3:]):
            key=reply_pick
            hold=length>=4000 and key not in (148,149,287,289)
    if found and not laugh_only and (not later or found[0] not in after and found[0] not in before):
        suggested,primary,secondary,_=found
        candidate=plans[index][1]
        peers={24:(29,31),25:(29,31),
               152:(24,29),154:(25,31),602:(136,),136:(602,),149:(35,),35:(149,)}
        if (candidate in peers.get(suggested,()) and candidate in ids and spoken(candidate,text)
            and not spoken(suggested,text) and candidate not in recent[-2:] and compatible(candidate,text)
            and length>=minimum.get(candidate,1700)):
            suggested=candidate
        if (beat[:2] in (primary,secondary) and suggested!=627 and suggested in SPEECH_IDS
            and compatible(suggested,text) and suggested not in recent[-2:]):
            if (length>=minimum.get(suggested,850) or suggested in before or suggested in after
                or (suggested==4 and not later and re.search('站起来|伸展|舒展|松松肩|(?:起身|起来|活动|动动|放松|松一松).{0,5}肩|活动.{0,4}筋骨',user) and not wants_quiet(user))):
                key=suggested
                phase=0 if key in before else 2 if key in after else 1
                if key==13 and re.fullmatch(r'[好呀啊]?耶+[！!。～~，, ]*',text) and length>=1850:phase=1
                if key==12 and length<1900:phase=2
                if key==4 and length<minimum[4]:phase=0
                if key==37 and length<3100:phase=0
                hold=phase==1 and length>=3950 and key not in (40,41,148,149,12,4,37,287,289)
                if phase==0:cover.update(before)
                if key==68:face=83
                elif key==65:face=33
                elif key==147:face=60
                elif key==175:face=59
                elif key==105:face=60
                elif key in (287,289,117):face=57
    if not key:hold=False;phase=1
    # Allow time for the approach, contact and release even for a soft reply.
    if phase in (1,3) and length<contact_min.get(key,0):
        compact=[n for n in (602,6,148) if n in ids and length>=(2050 if n!=148 else 1050)]
        key=varied(compact) if compact else 0
        phase=1;hold=False
    # A bare noun in the user's message is not a licence for a random
    # ear scratch, cheer, directional point, laugh or intimate gesture.
    # Ignore a different person's setback when evaluating the speaker's corrected outcome.
    guard_text=clean(focus_text(user)) if outcome(user)=='喜讯' and not re.search('不想|别再|不要|不必|不需要|别跳|别笑|别庆祝',user) else clean(user)
    matched=found and found[0]==key
    specific={3,4,5,7,11,13,37,59,62,65,68,72,99,102,105,114,124,147,175,208,222,223,605,616}
    invalid=key in specific and not matched and not laugh_only and not (
        spoken(key,text) or key in _requires and re.search(_requires[key],text) or
        key in (99,222,13) and beat[:2] in ('庆祝','激动') or
        key==59 and beat[:2]=='好奇' or key==223 and beat[:2]=='好奇' and '猜' in context or key in (7,4,37) and beat[:2]=='困倦' or
        key==68 and beat[:2] in ('担心','担忧') or key in (124,605) and beat[:2]=='思考' or
        key==3 and beat[:2]=='害羞' and length>=3550)
    if key==72 and not matched and re.search(r'用来|可以拿来|拿来(?:装|做|当|用|放|写)|有什么用',text):invalid=True
    if key in (35,149) and not compatible(key,text):invalid=True
    if key==148 and re.search('不同意|不行|不能答应|不可以|不对|不答应|不支持|拒绝',text):invalid=True
    if key in (13,222,99,616,5,62) and not compatible(key,text):invalid=True
    if user and key in (99,13,222,68,59,7,37,4,616,62,5,208,35):
        if forbidden(key,guard_text):invalid=True
    if invalid:
        key=0;phase=1;hold=False
    if not key and index==0 and length>=1280:
        # Keep short replies consistent with the spoken polarity.
        fallbacks={'拒绝':[149,35],'问候':[40,148],'告别':[41,148],'安慰':[287,6],
                   '倾听':[287,6],'害羞':[602,136],'解释':[29,31,144],'强调':[144,29,31],
                   '认同':[148],'平静':[6,28],'愉快':[6,28],'难过':[6,28],'思考':[178,124,605],'好奇':[59,6,117],'自信':[49,82,38],
                   '庆祝':[99,148],'激动':[99,148],'介绍':[82],
                   '担忧':[68],'担心':[68],'生气':[49],'恼怒':[49],'严肃':[49],'无奈':[6],'伤心':[6]}
        short={602:2300,136:2750,29:2150,31:2150,144:2150,6:2700,28:3100,35:1650,40:1550,41:1550,99:1650,287:2860}
        ok=[k for k in fallbacks.get(beat[:2],[]) if length>=short.get(k,minimum.get(k,1280)) and compatible(k,text)]
        ok=[n for n in ok if not forbidden(n,guard_text)]
        if 68 in ok and not re.search('我.{0,4}(?:紧张|担心|怕|不安|着急|害怕)|心慌|手心|忐忑|吓',text):ok.remove(68)
        if 49 in ok and not re.search('不许|警告|生气|不高兴|认真|严肃|别再|你又|不准',text):ok.remove(49)
        key=varied(ok) if ok else 0
        phase=1;hold=length>=4500 and key in (6,28,29,31,144,136,602)
        if key in after:phase=2;hold=False
    if not index and key and recent and key==recent[-1] and not laugh_only and length>=2500:
        peers={'倾听':[117,28,6],'害羞':[602,136,3],'好奇':[59,6,117],'安慰':[287,117,6],'思考':[178,124,605],
               '庆祝':[99,222,148],'自信':[49,82,38],'平静':[6,28],'解释':[29,31,144],'拒绝':[35,149]}
        choices=[n for n in peers.get(beat[:2],[]) if n!=key and length>=minimum.get(n,1450) and (not later or n not in after) and not forbidden(n,clean(user))]
        if choices:
            key=varied(choices);phase=2 if key in after else 1
            hold=phase==1 and length>=4150 and key not in (148,149,287,289)
    # Bind the reach to the actual reply too. A generic comfort tag,
    # a recent-action substitution or a refusal never implies an invitation.
    contact=touch_intent(user,text)
    quiet=avoid_contact(user,text) or wants_quiet(user)
    if contact and length>=minimum[289] and not quiet and not laugh_only and (not index or spoken(289,text)) and not re.search('不行|算了|做不到|不合适|不可以|抱歉|对不起|无法',text):
        key,phase,hold,face=289,1,False,60
    elif key==289 or (key==287 and (quiet or beat[:2] not in ('安慰','倾听','难过','担心'))):
        key=varied(([117] if length>=minimum[117] else [])+([6,28] if length>=3100 else [6] if length>=2150 else [0]))
        phase,hold=1,key==117 and length>=5100
    if key==142 and phase==1 and length<4520 and not later:
        # A mistaken header is not a reason to put a second large gesture
        # after an already complete apology. Match the spoken correction.
        if raw[:2]!=beat[:2] and beat[:2]=='道歉' and not matched and length>=2350:
            key,phase,hold=12,1,False
        else:
            phase,hold=2,False
    if key==287 and length<minimum[287]:
        key=6 if length>=2150 else 0
        phase,hold=1,False
    if key==287:
        phase,hold=1,length>=5300
    if key==35 and phase==1 and 1100<=length<2450:
        key,hold=149,False
    if not index and beat[:2] in ('激动','庆祝','开心') and outcome(user)=='喜讯' and not quiet and length>=1900 and not forbidden(99,guard_text) and compatible(99,text):
        if key in (0,6,139,148) and 99 not in recent[-2:]:
            key,phase,hold,face=99,1,False,29
        elif key in (13,222) and phase==0 and length>=2400 and 99 not in recent[-2:] and not re.search('先跳|先来|先做|比耶|比个耶|动作|拍照',user):
            key,phase,hold,face=99,1,False,29
    wave_block=bool(_wave_veto.search(user) or _wave_veto.search(text) or forbidden(41,user)) if key in (40,41) or beat[:2] in ('问候','告别') else False
    if (key in (40,41) and wave_block) or (user and conflicts(key,clean(user))):
        # Keep listening or explain at waist level. In particular, don't
        # act out a quoted greeting or a gesture the speaker declined.
        factual=bool(re.search('怎么回|怎么答|建议|帮我|回答|怎么写|怎么做|英文|原理|教我|说明',user))
        need_space=wants_quiet(user) or avoid_contact(user)
        candidates=[6,28] if need_space else [29,31,6] if factual else [6,28]
        ok=[g for g in candidates if length>={29:2210,31:2210,28:3200,6:2630,139:1540}[g] and not conflicts(g,user)]
        key=varied(ok) if ok else 0
        if beat[:2] in ('问候','告别','愉快','开心','害羞','庆祝','感谢','道歉','好奇','严肃','拒绝','激动','俏皮','得意','玩笑','担心'):
            beat='倾听轻' if need_space else '解释轻' if factual else '平静轻'
            face=groups[beat[:2]][1][0]
        phase,hold=1,False
    if not key and index>0 and not quiet and not laugh_only:
        key=_continuation(beat[:2],plans[index-1][1],length,user)
        if key:phase,hold=1,False
    # Resolve this only once, after the scene preference and recent-action
    # checks. Otherwise the explicit scene overwrites a valid repeat request.
    if beat[:2] in ('问候','告别'):
        explicit=re.search(_wave_word,user) if not index else None
        compact=length<1650
        if wave_block or length<540 or (later and length<2650):
            key=148 if length>=1050 and not wave_block else 0
        elif index and recent and recent[-1] in (40,41) and not (
                recent[-1]==40 and beat[:2]=='告别' and hint and hint.get('primary')==41
                and re.search(_goodbye,text)):
            key=148 if length>=1300 else 0
        else:
            # Prefer a quiet forward wave up close, a higher wave for a reunion.
            choice=plans[index][1]
            hinted=found[0] if found and found[0] in (40,41) else 0
            if explicit or compact or beat[:2]=='告别':wanted=41
            elif choice==41 or hinted==41:wanted=41
            elif hinted==40 or choice==40:wanted=40
            else:wanted=key if key in (40,41,148) else 40
            pool=[41,148] if compact else [wanted,41,40,148]
            if not explicit and wanted in recent[-2:]:
                key=varied(list(dict.fromkeys(pool)))
            else:key=wanted
        phase=1
        # Reserve a second pass for a sustained or repeated salutation.
        cues=re.findall(_hello+'|'+_goodbye+'|晚安',text)
        sustained=explicit or re.search(_wave_word,text) or len(cues)>1 or plans[index][4] and beat.endswith('强')
        hold=bool(key in (40,41) and not later and length>=(3600 if key==41 else 4900) and sustained)
    # A change of stance needs its own beat. A short reply or a busy arm
    # is not by itself a reason to shift the weight to the other foot.
    shift=bool(found and found[0]==139 and beat[:2] in ('平静','无奈','倾听') and
               139 not in recent[-6:] and not conflicts(139,user) and length>=1580)
    if shift and key in (0,6,28,139,148):
        key,phase,hold=139,1,length>=4020
    if (key==139 and not shift or
        not index and not laugh_only and beat[:2] not in ('问候','告别') and
        (not key and length>=1200 or key in (6,28,148) and key in recent[-2:]
         or key in (6,28,148) and not matched and beat[:2] in ('平静','愉快','开心','解释','强调') or
         key in recent[-1:] and key in (29,31,144,150,59,49,99,222,602,136,117,35,149))):
        picked=_companion_pose(beat[:2],key,text,user,length,later,quiet)
        if picked!=key:
            key=picked
            phase=2 if key in after else 1
            hold=bool(phase==1 and length>=4150 and key in (6,28,24,25,29,31,38,49,59,68,99,136,144,150,178,602))
            if key==117:hold=length>=5350
            if key in (3,605):hold=length>=4400
    if key==616 and not matched and not re.search('笑话|好笑|哈哈|太逗|逗我|包袱|段子|笑死',text+user):
        key,phase,hold=0,1,False
    if not index and phase!=0 and not laugh_only and not contact and not shift:
        candidate=_conversation_pick(beat[:2],key,user,text,length,later,quiet,found[0] if found else 0)
        if candidate!=key:
            key=candidate
            phase=2 if key in after else 1
            hold=phase==1 and length>=4150 and key not in (148,149,82,178)
    if key==6 and recent and recent[-1] in (6,139) and not index and not shift and not quiet and not laugh_only and not matched and beat[:2] in ('开心','愉快','平静','俏皮','认同'):
        # A short phrase can finish while the hands are still settling.
        # Let it do so instead of launching the same sway twice.
        for alt in (28,148):
            if alt==148 and not compatible(148,text):continue
            if length<(2320 if alt==28 else 1100) or forbidden(alt,user):continue
            key,phase,hold=alt,1,False
            break
    if (not reactions and not contact and not quiet and not shift and phase==1 and not laugh_only
        and _document_turn(beat,key,user,text,length,found[0] if found else 0,plans[index][1]==627)):
        key=627
        hold=_document_cycles(length)>0
        if face not in faces:face=faces[0]
    if (not reactions and not contact and not quiet and not shift and phase==1 and not laugh_only
        and getattr(turn,'cue_hint',None) and getattr(turn,'model_picks',None)):
        from dialogue_cast import review
        target=review(turn,index,beat,text,length,key,recent)
        if target!=key:
            key=target
            hold=length>=4350 and key not in (99,178,223,102)
    # A later variation pass can reintroduce a two-arm refusal. Keep
    # the history consistent with the short shake the player can fit.
    if key==35 and phase==1 and 1100<=length<2450:
        key,hold=149,False
    if (key in (13,222,99) and tentative_result(user)
            and not (key==99 and re.search('镜头|自拍|拍照|合影|比耶',user))):
        key,phase,hold=(28 if length>=2400 and 28 not in recent[-2:] else 0),1,False
    if key not in SPEECH_IDS:key=0;phase=1;hold=False
    if (not index and later and hint and not key and not quiet and not reactions
        and raw[:2]=='问候' and beat[:2]=='问候' and plans[0][1] in (40,41)
        and not wave_block and length<1050):
        turn.deferred_wave=plans[0][1]
    lead=cover.get(key,0) if key and phase==0 else 0
    if key:recent.append(key);del recent[:-10]
    return dict(beat=beat,pick=key,expression=face,phase=phase,hold=hold,leadMs=lead)
recent=[]

# A second intention must have time for a separate preparation and release.
# It reuses the original aligned audio and never resubmits text to the TTS.
# Explicit clauses can soften or change course even in one TTS buffer.
# Keep the first pose through a brief change; only the face gets a new target.
def _turning_phrase(tail):
    for pattern,beat in (
        ('^(?:我相信你|我支持你|加油|你一定可以|你能做到|你可以的)','认同中'),
        ('^(?:可是|但是|不过|其实|现在|那)?(?:我还是|我会|我想)?(?:愿意听|听你说|听听你|在听)','倾听轻'),
        ('^(?:真的很|也|还要|还是|不过|但是)?(?:谢谢|多谢|感谢|感激)','感谢轻'),
        ('^(?:没关系|别怕|别着急|别担心|别难过|不用怕|别生气|我陪你|我会一直陪|我在这里陪|放心吧)','安慰轻'),
        ('^(?:不过|其实|但是)?(?:太厉害|太棒|恭喜|好耶|真棒|太好了)','庆祝强'),
        ('^(?:那就|那你|那)?(?:拜托你|替我保密|帮我保密|不许偷偷)','俏皮轻'),
        ('^(?:不过|其实)?(?:我有点|有点|我还是|我突然|我都)?(?:不好意思|害羞|脸红)','害羞轻'),
        ('^(?:我想听听|我好奇|怎么做到的|快告诉我|让我看看)','好奇中'),
        ('^(?:接下来|下次|下一次|这次)?(?:交给我|我会努力|我一定会|我保证)','自信中')):
        if re.search(pattern,tail):return beat
    return ''

def same_phrase(plans,text):
    """Keep one voice and one preparation for short continuations."""
    if len(plans)!=2 or len(text)>43:return False
    first,second=plans
    a,b=first[0][:2],second[0][:2]
    words=[s.strip() for s in re.split(r'[。！？!?；;]+',text) if s.strip()]
    if len(words)<2:return True
    # Explicit change of speaker intention can justify a second prosody.
    if any(_turning_phrase(s) not in ('',first[0]) or re.match('可是|但是|没想到|话说回来|说到这里|另一个问题|先等等',s) for s in words[1:]):return False
    if a==b or first[1]==second[1] and first[1]>0:return True
    groups=(('开心','愉快','玩笑','俏皮','好奇'),('解释','强调','介绍'),('害羞','愉快','俏皮'),
            ('安慰','倾听','担忧'),('激动','开心','庆祝'),('思考','好奇','疑惑'))
    return any(a in g and b in g for g in groups)

def opening_beat(beat,clip):
    """Keep a clearly stated first reaction when a later clause dominates the tag."""
    # A carried-over feeling can be stale even in a short exclamation.
    line=clip.text.strip()
    head=re.split(r'[！。!?？；;]',line,1)[0]
    if not re.search('并不|太棒了[吗么]|不开心|才怪|反话|讽刺|糟糕|失败|落选|没能|还没|没赢|可惜|难过|[？?]',line):
        if re.match(r'^(?:哇[，,！! ]*)?(?:太棒了|太好啦|真棒|好耶|恭喜你|祝贺你|你太厉害)',line) and beat[:2] not in ('庆祝','激动','开心','问候','告别'):
            return '庆祝强'
        if re.match(r'^(?:我知道你|我理解你|能理解你|我懂你).{0,8}(紧张|心慌|担心|害怕)',head) and re.search('陪你|加油|给你打气|为你鼓掌|鼓励你',line):
            return '安慰轻'
    if re.match(r'^(?:别怕|别害怕|别紧张|别担心|不用怕|不要怕|别着急|不用紧张)[，,。！! ]',line) and beat[:2] in ('平静','激动','庆祝','开心','担心','认同','自信','强调'):
        return '安慰轻'
    if clip.length<3050 or beat[:2] in ('介绍','告别','问候','困倦'):return beat
    marks=getattr(clip,'marks',())
    if not len(marks) or len(marks)!=len(re.sub(r'[\W_]','',clip.text)) or marks[-1]>clip.length:return beat
    for sep in re.finditer('[，。！？；…]+',clip.text):
        head=clip.text[:sep.start()]
        n=len(re.sub(r'[\W_]','',head))
        if not n or n>=len(marks) or marks[n]<1350 or clip.length-marks[n]<1100:continue
        target=_turning_phrase(clip.text[sep.end():].strip())[:2]
        if target=='庆祝' and re.search('居然|竟然|真的|没想到|难以相信',head):return '惊讶中'
        if target=='感谢' and re.search('我.{0,6}(?:难过|伤心|委屈|失落)',head) and not re.search('不难过|别难过|不要难过',head):return '难过轻'
        if target=='安慰' and re.search('我.{0,6}(?:担心|紧张|吓了一跳)|没受伤吧|你还好吗',head) and not re.search('别担心|不用担心|不紧张',head):return '担心中'
        if target=='倾听' and re.search('让我.{0,5}(?:生气|不舒服)|我有点生气',head):return '生气轻'
        if target=='俏皮' and re.search('害羞|不好意思|脸红',head):return '害羞轻'
    return beat

# Keep speech synthesis independent of acting. All times below are on the
# audible clip, after the recording's leading silence has been removed.
_EXPLAIN=(24,25,29,31,38,144,150,152,154)
_PLAIN=('解释','强调','介绍','平静','开心','愉快','俏皮','好奇','思考','自信','认同')
_BRIDGE_FLOOR={3:4870,28:3310,38:2800,59:2620,82:2600,99:2450,117:5720,
               136:3440,142:4620,150:3020,175:5100,178:4260,287:3470,602:3320,605:3670}

def _clause_intent(head,tail,base,primary):
    """Select a second speech act, including a new focus within one mood."""
    if base not in _PLAIN or not tail:return None
    if re.search('落选|失望|伤心|难过|难受|别急|痛苦|安静陪|遗憾|不开心',tail):return None
    if re.match('不(?:要|必|能|用|该)(?:再)?(?:笑|挥|做|说|动|鼓励|伸手)',tail):return None
    if re.match('(?:尤其|特别是|关键|最重要|要注意|记住|千万|记得|别忘|最关键|最后|重点|再核对)',tail):
        return '强调中',(38,144,31,29)
    if re.match('(?:而|反过来|另一|相比|相反|不像|比起|但这|不过这|换成|要是换)',tail) or re.search('则(?:是|要|能|可以|需要)',tail[:10]):
        return '解释中',(150,144,31,29)
    if re.match('(?:比如|比方|举个|举一|就像|打个比方|换句话说|简单来说|好比|它像|那种|用.{1,6}举例)',tail):
        return '解释轻',(25,144,29,31)
    if re.match('(?:因为|所以|这样|那样|毕竟|于是|也就|其实|等到|等它|只要|然后|接着|再把|其次|再看|随后|接下来|直到|直接|第二|第三|因此|这就|才能|就可以|就能|而且)',tail):
        return '解释轻',(29,31,144,24)
    if re.search('期待|想听听|等不及|好奇',tail[:14]) and not re.search('不想|别|不太|没什么',tail):
        return '好奇轻',(59,)
    if re.match('(?:我(?:会|更喜欢|也喜欢|觉得|想要|就想|最爱|喜欢)|对我来说|换作我|我自己)',tail):
        return '愉快轻',(82,)
    if re.search('治愈|温柔|暖洋洋|暖暖|开心|舒服|惬意|心安|安心|喜欢|好看|幸福|放松|慢悠悠|真好',tail):
        return '愉快轻',(6,82,28) if '我' in tail else (6,28)
    if re.match('(?:那时候|这时候|有时候|当时|每次|那时|一阵|看着|听着|看太阳|你看|只管|那种|那片|你可以|还可以|让人|让我|这样一来)',tail):
        return ('愉快轻',(6,)) if primary==82 else ('解释轻',(144,29,31))
    if base in ('解释','强调','思考') and (primary in _EXPLAIN or primary==178) and (
        re.search('是因为|因为|比如|就像|好比|先把|首先',head) or re.search('就是|才能|就能|是为了|就会|可以|要先',tail)):
        return '解释轻',(144,29,31,38)
    return None

def _aligned_steps(plan,clip,pauses,user):
    # Three movements require two genuine speech boundaries. A single hand
    # may otherwise cover a short list more clearly than three starts.
    if clip.length<9650 or plan['beat'][:2] not in ('解释','强调') or plan['pick'] not in _EXPLAIN:return False
    for i,(a,first) in enumerate(pauses):
        if a<2950 or not re.match('然后|第二|其次|接下来|接着|再把|随后',first):continue
        for z,last in pauses[i+1:]:
            if z-a<3400 or clip.length-z<2850 or not re.match('最后|第三|尤其|最重要|记得|别忘|注意',last):continue
            alternate=plan['pick'] in (31,25) or (144 in recent[-4:-1] and 150 not in recent[-4:-1])
            keys=(31,150,38) if alternate else (29,144,38)
            if recent[-2:-1] and keys[0]==recent[-2]:
                keys=(29 if alternate else 31,keys[1],38)
            if any(forbidden(k,user) for k in keys):continue
            plan.update(pick=keys[0],anchorMs=0,hold=False,changeMs=a,changeBeat='解释中',
                        changePick=keys[1],changeText=first,changeFace=plan.get('expression',38),
                        finalMs=z,finalPick=keys[2],finalText=last,finalBeat='强调中',finalFace=60)
            if recent:recent[-1]=keys[0]
            recent.extend(keys[1:]);del recent[:-10]
            return True
    return False

def add_change(plan,clip,user='',hint=None):
    if plan.get('pick')==627:return  # the full take owns both hands; face and voice tracks remain live
    # Only commit a replacement of the opening when the entire handoff fits.
    original=list(recent)
    draft=plan.copy()
    _plan_change(draft,clip,user,hint)
    if 'changeMs' in draft or 'finalMs' in draft:
        plan.update(draft)
    else:
        recent[:]=original

def _plan_change(plan,clip,user,hint):
    if (plan.get('pick') in (608,150) and plan.get('phase') in (1,2)
        and plan['beat'][:2] in ('平静','俏皮','愉快','开心','介绍')
        and clip.length>=5200 and re.match('我(?:觉得|喜欢|超爱|最爱|最喜欢|更喜欢)',clip.text)
        and not re.search('动作|说完|背手|背后|说后|讲完|再做|转身',user)
        and not forbidden(82,user)):
        opening=82
        if 82 in recent[-3:-1]:
            starts=(6,29,31)
            opening=next((k for k in starts if k not in recent[-2:-1] and not forbidden(k,user)),82)
        plan.update(pick=opening,phase=1,anchorMs=0,hold=False)
        if recent:recent[-1]=opening
    if plan.get("phase")!=1 or clip.length<3050 or not plan.get('pick'):return
    marks=getattr(clip,'marks',())
    if len(marks)!=len(re.sub(r'[\W_]','',clip.text)):return
    base=plan['beat'][:2]
    if base in ('困倦','告别') or not len(marks) or marks[-1]>clip.length:return
    if marks[0]<0 or any(a>b for a,b in zip(marks,marks[1:])):return
    if re.search('只动嘴|不要做动作|别做动作|不用做手势|别做手势',user) or wants_quiet(user):return
    from context_director import _hint
    choices=[]
    pauses=[]
    for pause in re.finditer('[，。！？；…!?;～~]+|,(?![0-9])',clip.text):
        n=len(re.sub(r'[\W_]','',clip.text[:pause.end()]))
        if n>=len(marks):continue
        ms=int(marks[n])
        if ms<1350 or clip.length-ms<1100:continue
        tail=clip.text[pause.end():].lstrip()
        if not tail:continue
        head=clip.text[:pause.start()]
        if head.count('“')>head.count('”') or head.count('「')>head.count('」'):continue
        pauses.append((ms,tail))
        explicit=_turning_phrase(tail)
        if base in ('安慰','倾听','担心','担忧') and re.search('给你鼓掌|为你鼓掌|替你加油|给你打气|我为你骄傲',re.split('[，。！？；…!?;]',tail,1)[0]) and not re.search('没能|不想|不能|别给|不要',tail):
            explicit='认同中'
        if base in ('害羞','感谢','俏皮','得意') and re.search('好开心|真让人开心|很高兴|很开心|好高兴|好幸福|特别开心',re.split('[，。！？；…!?;]',tail,1)[0]) and not re.search('不|没|难过|吗|[？?]',tail):
            explicit='开心中'
        context=_clause_intent(head,tail,base,plan['pick']) if not explicit else None
        suggested=()
        if context and ms>=2600 and clip.length-ms>=2380:
            explicit,suggested=context
        # A short nod can introduce praise. Keep the main gesture for the
        # confirmed result, only where both source clips can finish in time.
        if (plan['pick']==148 and base in ('激动','开心','愉快','认同','好奇','惊讶')
            and ms>=2700 and clip.length-ms>=2940 and getattr(clip,'alignment','')=='fa-zh'
            and not explicit and re.search('厉害|真棒|好棒|真好|太棒|了不起|真不错|优秀|真替你',head)
            and re.search('你.{0,18}(?:成功|做到了|完成了|拿到|实现了|坚持下来|获奖|赢了|通过了)',tail)
            and not re.search('如果|要是|万一|希望|祝你|只要|一定会|还没|没能|没成|没拿|没赢|没获|没通过|没有|并不|失败|可惜|落选|不开心|才怪|假如|能不能|会不会',tail+user)
            and not tentative_result(user) and not setback(user) and not wants_quiet(user)
            and not any(k in recent[-3:] for k in (99,222))):
            explicit,suggested='庆祝轻',(222,)
        if hint and not explicit and base in _PLAIN and hint[0][:2] in _PLAIN and ms>=2800 and clip.length-ms>=2550:
            k2=hint[1]
            if k2 in (29,31,38,144,150,82,59,148) and (spoken(k2,tail) or k2==148 and compatible(148,tail)):
                explicit,suggested=hint[0],(k2,)
        full=ms>=2450 and clip.length-ms>=2120
        if not explicit and (clip.length<6100 or ms<3000 or clip.length-ms<2350):continue
        beat=explicit or nuance('',tail,_hint(tail,'平静中'))
        k=beat[:2]
        if k in ('平静',base,'解释','强调') and base in ('强调','解释') and re.match('随后|接下来|最后|然后|第[二三四]|再把|其次|接着|再检查',tail.strip()) and full:
            k='强调' if base=='解释' else '解释'
            beat=k+'中'
            explicit=beat
        if (k in (base,'平静') and not suggested) or k not in groups:continue
        if base in ('伤心','难过','倾听','安慰','担心','担忧','道歉') and k not in ('安慰','感谢','认同','倾听') and not (base=='道歉' and explicit and k=='自信'):continue
        if base in ('安慰','倾听') and k in ('安慰','倾听'):continue
        if base in ('激动','开心','庆祝') and k=='庆祝' and not suggested:continue
        if base in ('生气','恼怒','严肃','拒绝') and k not in ('倾听','安慰','认同','无奈'):continue
        if k in ('玩笑','庆祝','激动','开心') and re.search('没能|没有|还没|并不|没赢',tail):continue
        if 0<plan.get('anchorMs',0)<ms and ms-plan['anchorMs']<900 and not (explicit and (full or not suggested)):continue
        if suggested and (len(re.sub(r'\W','',tail))<6 or len(re.sub(r'\W','',head))<6):continue
        # A clear change in intention takes precedence over an incidental comma.
        score=abs(ms-.50*clip.length)-(1400 if explicit and not suggested else 420 if explicit else 0)
        if pause[0][0] in '。！？!?；;':score-=280
        if n>0:score-=min(220, max(0,ms-marks[n-1]-170))
        if plan['pick'] in (152,154) and full and suggested and ms>=5350 and re.match("最后|记得|别忘|注意",tail):
            score-=1100
        choices.append((score,ms,beat,tail,full,suggested))
    if _aligned_steps(plan,clip,pauses,user):return
    if not choices:return
    _,ms,beat,tail,full,suggested=min(choices,key=lambda z:z[0])
    # '坚持到最后，太棒了' contains a false emphasis just before the
    # pivot. Prepare the opening pose earlier rather than deleting the pivot.
    if full and 0<plan.get('anchorMs',0)<ms and ms-plan['anchorMs']<900:
        plan['anchorMs']=0
    pool={'倾听':[117,6,28],'强调':[38,144,150],'解释':[29,31,150],'感谢':[59,142],
          '安慰':[287,117,6],'惊讶':[59,6,117],'好奇':[59,6,175],
          '思考':[178,605,175],'害羞':[136,602,3],'认同':[148,28],
          '自信':[49,38],'得意':[6,49],'激动':[99,148],
          '俏皮':[99,223],'开心':[99,6],'庆祝':[99,148]}
    if suggested:pool[beat[:2]]=suggested
    options=[x for x in pool.get(beat[:2],[]) if x in SPEECH_IDS and x!=plan['pick'] and x!=_twins.get(plan['pick'])]
    if avoid_contact(user,clip.text) or wants_quiet(user):options=[k for k in options if k!=287]
    if not options and suggested and beat[:2] in ('解释','强调'):
        options=[k for k in (144,29,31,38) if k!=plan['pick'] and k!=_twins.get(plan['pick'])]
    if not options:return
    # A list read in a single voice already has two linked arm accents.
    # Don't replace it with another explanation halfway through a stroke.
    if plan['pick'] in (152,154) and base in ('解释','强调') and beat[:2] in ('解释','强调') and clip.length<9500 and not (full and suggested and ms>=5350 and re.match("最后|记得|别忘|注意",tail)):return
    if full and base in ('解释','强调') and plan['pick'] in (152,154,24,25) and ms<3800:
        plan['pick']=varied([29,31])
        if recent:recent[-1]=plan['pick']
    if full and beat[:2] in ('强调','解释'):
        # A brief last clause needs a compact, complete gesture.
        if clip.length-ms<3150:options=[x for x in options if x in (144,29,31)] or [144]
        options=[x for x in options if x not in (plan['pick'],_twins.get(plan['pick']))] or [144]
        if plan['pick'] in (24,25,38,144):options=[x for x in options if x in (150,31,29)] or options
    # An emotional pivot must never invent a specific non-verbal act.
    if beat[:2]=='认同' and re.search('加油|我相信你|我支持你|你能做到',tail) and clip.length-ms>=2150:
        options=[208,148]
    options=[k for k in options if clip.length-ms>=max(minimum.get(k,0),contact_min.get(k,0)) and
             (k not in (3,175,605) or spoken(k,tail)) and compatible(k,tail) and not conflicts(k,clean(user))]
    if (full and base in ('倾听','安慰','难过','担心') and beat[:2]=='认同'
            and plan['pick']==117 and ms<5510):
        # A short acknowledgement can be a small lean before encouraging
        # the listener. A full wrist turn needs room to let go first.
        if ms>=3710 and not avoid_contact(user,clip.text) and not wants_quiet(user):
            plan['pick']=287
        elif recent[:-1] and recent[-2]==6 and ms>=3350:
            plan['pick']=28
        else:plan['pick']=6
        plan['expression']=57
        plan['hold']=False
        plan['anchorMs']=0
        if recent:recent[-1]=plan['pick']
    if (full and options and base=='惊讶' and beat[:2]=='庆祝' and 2670<=ms<4600
        and plan['pick'] in (117,175,178,605) and not forbidden(59,user)):
        plan.update(pick=59,hold=False,anchorMs=0)
        if recent:recent[-1]=59
    full=full and ms>=_BRIDGE_FLOOR.get(plan['pick'],contact_min.get(plan['pick'],0))
    if full and plan['pick'] in (4,37,40,41,147,152,154) and ms<4700:full=False
    options=[k for k in options if k not in (plan['pick'],_twins.get(plan['pick'])) and
             not forbidden(k,user) and clip.length-ms>=max(0,_BRIDGE_FLOOR.get(k,0)-310)]
    if hint and hint[1] in options and hint[1] not in recent[-3:] and hint[0][:2]==beat[:2]:
        options.remove(hint[1]);options.insert(0,hint[1])
    if suggested and (not options or not full):return
    if len(recent)>=2 and any(k!=recent[-2] for k in options):
        options=[k for k in options if k!=recent[-2]]
    key=varied(options) if full and options else 0
    if key:
        if plan.get('anchorMs',0)>ms-1550 or plan['pick'] in (152,154):plan['anchorMs']=0
        if base=='惊讶' and ms<3500 and plan['pick'] in (175,178,605):
            plan['pick']=59 if ms>=2370 and not forbidden(59,user) else 6
            if recent:recent[-1]=plan['pick']
        recent.append(key);del recent[:-10]
    elif plan.get('anchorMs',0)>=ms-900:
        plan['anchorMs']=0
    # A new beat should be visible on the face even when there is
    # only enough time for one body motion. A new explanatory clause
    # with no emotional turn can legitimately keep its current look.
    candidates=groups[beat[:2]][1]
    face=candidates[0]
    if base==beat[:2] and suggested:
        face=plan.get('expression',face)
    elif beat[:2]=='认同' and base in ('倾听','担心','安慰','难过','伤心'):
        face=29
    elif face==plan.get('expression') and {base,beat[:2]}!={'解释','强调'}:
        face=next((n for n in candidates if n!=face),face)
    plan.update(changeMs=ms,changePick=key,changeBeat=beat,changeText=tail,changeFace=face)

def loop_limit(key,beat,text,ms,hold):
    if key==627:return max(1,_document_cycles(ms)) if hold else 1
    # Upper bounds include the initial stroke. The Unity clock may fit fewer.
    if not hold or ms<2200 or key==289:return 1
    if key==6:return 2 if ms>=5620 and beat[:2] in ('平静','愉快','倾听') else 1
    if key==287:
        return 3 if ms>=7100 and beat[:2]=='安慰' else 2 if ms>=5300 else 1
    emph=beat.endswith('强')
    steps=len(re.findall(r'首先|其次|然后|接着|第[一二三四五]|再把|最后|还有|另外|比如|一是|二是',text))
    # A loop includes a full return. Long silences and simple one-beat
    # acknowledgements are not invitations to repeat a physical gesture.
    if key in (24,25,29,31,38,144,150,152,154,605):
        room={24:5980,25:5980,29:4900,31:4900,38:5200,144:5960,150:6530,
              152:7920,154:7920,605:8210}
        if ms<room[key] or (beat[:2] in ('安慰','倾听','平静') and not steps):return 1
        if key in (24,25,29,31) and steps>=2 and ms>=(8550 if key in (24,25) else 7100):return 3
        return 2
    if key==136:
        return 3 if ms>=7600 and emph and re.search('害羞|脸红|不好意思',text) else (2 if ms>=5050 else 1)
    if key==41:return 2 if ms>=3600 else 1
    if key==40:return 2 if ms>=4900 else 1
    if key in (148,149):return 2 if ms>=(2450 if key==148 else 3100) and re.search('嗯嗯|对对|没错|好呀好呀|不不|不要不要|真的不',text) else 1
    if key==3:return 2 if ms>=6050 and (emph or re.search('发|刘海|马尾|辫子|好看|夸我',text)) else 1
    if key==114:return 2 if ms>=4550 and re.search('发现|尴尬|藏|露馅|不好意思|说漏|猜错|被你',text) else 1
    if key==35:return 2 if ms>=5650 and (emph or re.search('不行|不能|不可以|不应该|拒绝|撒谎|骗人',text)) else 1
    if key==602:return 2 if ms>=7400 and beat[:2] in ('害羞','愉快','俏皮') else 1
    if key==175:return 2 if ms>=6350 and beat[:2] in ('害羞','思考','疑惑','好奇') else 1
    if key==117 and ms>=8550 and beat[:2] in ('安慰','倾听'):
        return 3 if ms>=11500 and re.search('慢慢|不着急|听着|我在听',text) else 2
    if key==28:return 2 if ms>=7900 and beat[:2] not in ('安慰','倾听','难过') else 1
    if key==117:return 2 if ms>=8900 and beat[:2] in ('害羞','担心','好奇') else 1
    return 1

def face_cues(plan,clip):
    """Return (peak ms, emphasis %, smile %) on the original audio clock.
    One envelope per meaningful phrase. No blink/smile events per character."""
    if getattr(clip,'alignment','')!='fa-zh' or plan.get('quiet'):return
    marks=getattr(clip,'marks',())
    raw=clip.text
    chars=re.sub(r'[\W_]','',raw)
    if not chars or len(chars)!=len(marks) or marks[0]<0 or marks[-1]>=clip.length:return
    if any(a>=b for a,b in zip(marks,marks[1:])):return
    levels=getattr(clip,'level',())
    if not len(levels):return
    base=round(getattr(clip,'lead',0.)*100)
    voiced=sorted(v for v in levels if .04<v<=1)
    if not voiced:return
    ref=max(.12,voiced[int(.82*len(voiced))])
    # Mark semantic centres instead of accenting sentence-final particles.
    warm={}
    blocked=set()
    for phrase in re.finditer(r'[\w]+',raw):
        line=phrase.group()
        start=len(re.sub(r'[\W_]','',raw[:phrase.start()]))
        for m in re.finditer('太棒|真棒|最棒|真好看|真好|好棒|好耶|太好了|恭喜|祝贺|开心|高兴|快乐|哈哈|嘻嘻|嘿嘿|好笑|好喜欢|喜欢|好幸福|可爱|谢谢|真好听|暖洋洋|温暖|放心|加油|鼓掌|打气|能行|没关系|笑起来|一起吧|夸奖|好呀|好啊',line):
            idx=start+m.end()-1
            if re.search('没有|不太|别|不|没|哪有|难以|并非|谈不上|开心不|不要|假装|强颜|勉强|强装',line[max(0,m.start()-3):m.start()]) or re.search('吗|才怪|不起来|不了',line[m.end():]) or raw[phrase.end():phrase.end()+1] in ('？','?'):
                blocked.update(range(start,start+len(line)));continue
            strength=94 if re.search('棒|太好|开心|快乐|高兴|恭喜|哈哈|好耶|好幸福',m[0]) else 46 if m[0] in ('放心','没关系','打气','加油','能行') else 70
            warm[idx]=strength
    candidates=[]
    for i,t in enumerate(marks):
        if chars[i] in '的着了呢呀啊吧哦嘛么吗':continue
        end=min(t+325,marks[i+1] if i+1<len(marks) else clip.length)
        bins=levels[base+round(t/10):base+round(end/10)]
        if len(bins)<5:continue
        power=sorted(bins)[len(bins)*2//3]
        if power<.05:continue
        at=int(t+min(118,(end-t)*.45))
        if at<95 or at>clip.length-115:continue
        smile=warm.get(i,0) if i not in blocked else 0
        energy=min(1,power/ref)
        prominence=.70*energy+.16*min(1,(end-t)/210)+.14*(i>0 and t-marks[i-1]>300)
        if not smile and (prominence<.62 or chars[i] in '有我你他她也在就都是这那还很和把给能会我只才'):continue
        candidates.append((prominence+.007*smile,at,round(prominence*100),smile))
    chosen=[]
    for _,at,energy,smile in sorted(candidates,reverse=True):
        if all(abs(at-other[0])>=860 for other in chosen):
            chosen.append((at,energy,smile))
        if len(chosen)>=min(10,max(1,round(clip.length/1150))):break
    if chosen:plan['faceCues']=sorted(chosen)

def speech_pulse(plan,clip):
    '''Find at most two supported stresses, independent of the arm's loop speed.
    FA-ZH times are relative to speech onset, RMS bins include decoder padding.
    '''
    if getattr(clip,'alignment','')!='fa-zh' or plan.get('quiet'):return
    raw=clip.text; chars=re.sub(r'[\W_]','',raw)
    marks=getattr(clip,'marks',())
    levels=getattr(clip,'level',())
    if len(chars)!=len(marks) or len(marks)<4 or not len(levels) or clip.length<1280:return
    if marks[0]<0 or marks[-1]>clip.length or any(x>y for x,y in zip(marks,marks[1:])):return
    offset=round(getattr(clip,'lead',0.)*100)
    key=plan.get('pick',0)
    cue=spoken(key,raw)
    focus=len(re.sub(r'[\W_]','',raw[:cue.start()])) if cue else -1
    ranked=[]
    for i,ms in enumerate(marks):
        if chars[i] in '嗯哦啊呀嘛呃吧了的呢啦着就而这那你我都也和很还':continue
        end=min(ms+340,marks[i+1] if i+1<len(marks) else clip.length)
        samples=levels[offset+round(ms*.1):offset+round(end*.1)]
        if len(samples)<6:continue
        # Use a sustained vowel rather than a transient maximum or a silent breath.
        energy=sorted(samples)[len(samples)*2//3]
        if energy<.065:continue
        at=int(ms+min(135,.45*(end-ms)))
        if not 380<=at<=clip.length-580:continue
        score=energy+.24*(focus==i)+.14*min(1,(end-ms)/235)-.24*abs(at/clip.length-.42)
        ranked.append((score,at))
    if not ranked:return
    best=max(ranked)[1]
    # If the arm already has a measured keyword, keep the upper-body
    # beat on that vowel. Do not transfer it across a change of speaker mood.
    landing=plan.get('anchorMs',0)
    until=plan.get('changeMs') or clip.length
    if (plan.get('phase',1)==1 and not getattr(clip,'reactions',None)
            and 380<=landing<=min(clip.length-580,until-300)
            and any(abs(ms-landing)<=125 for _,ms in ranked)):
        best=int(landing)
    beats=[best]
    if clip.length>=5450:
        other=[r for r in ranked if abs(r[1]-best)>=2180 and r[0]>=.24]
        if other:beats.append(max(other)[1])
    beats.sort()
    plan['stressMs']=beats[0]
    if len(beats)>1:plan['stressNextMs']=beats[1]

def aligned_echo(plan,clip):
    # Use a second beat only when two voiced phrases really support it.
    # Nominal thresholds stay conservative with estimated word timestamps.
    k=plan.get('pick')
    if k not in (3,38,136,287) or plan.get('phase')!=1 or plan.get('changeMs') or plan.get('quiet'):return False
    if getattr(clip,'alignment','')!='fa-zh':return False
    marks=getattr(clip,'marks',())
    chars=re.sub(r'[\W_]','',clip.text)
    if len(marks)!=len(chars) or len(chars)<12 or marks[-1]>clip.length or any(b<a for a,b in zip(marks,marks[1:])):return False
    if clip.length<{3:5720,38:4820,136:4800,287:5110}[k]:return False
    tone=plan['beat'][:2]
    if k==287 and (tone!='安慰' or avoid_contact('',clip.text)):return False
    if k==3 and not re.search('头发|发梢|发尾|刘海|辫子|马尾|发带|发丝',chars):return False
    if k==136 and (tone!='害羞' or not re.search('脸|害羞|夸|发烫|不好意思|难为情',chars)):return False
    if k==38 and (tone not in ('解释','强调') or not re.search('关键|重点|别忘|记住|最需要|注意|要紧|还要',chars)):return False
    for m in re.finditer('[，。！？、；!?]',clip.text):
        z=len(re.sub(r'[\W_]','',clip.text[:m.start()]))
        if z<5 or z>len(chars)-5:continue
        if marks[z]>=1350 and clip.length-marks[z]>=1450 and marks[z]-marks[z-1]<780:return True
    return False

def phrase_accents(plan,clip):
    """Keep each clause on its own measured stress within the shared audio."""
    if (getattr(clip,'alignment','')!='fa-zh' or getattr(clip,'reactions',None)
            or not plan.get('changePick') or plan.get('phase')!=1 or plan.get('quiet')):return
    marks=getattr(clip,'marks',())
    chars=re.sub(r'[\W_]','',clip.text)
    if len(marks)!=len(chars):return
    for stage in ('change','final'):
        suffix=plan.get(stage+'Text','')
        key=plan.get(stage+'Pick',0)
        start=plan.get(stage+'Ms',0)
        end=(plan.get('finalMs') or clip.length) if stage=='change' else clip.length
        if not (key and start and suffix and clip.text.endswith(suffix)):continue
        segment=suffix
        if stage=='change' and plan.get('finalText') and segment.endswith(plan['finalText']):
            segment=segment[:-len(plan['finalText'])]
        match=spoken(key,segment)
        if not match:continue
        first=len(re.sub(r'[\W_]','',clip.text[:-len(suffix)]+segment[:match.start()]))
        reserve=1550 if key in (24,25,28,38,117,144,150,152,154) else 800
        point=_word_beat(clip,chars,first,len(match[0]),end-reserve)
        if point and start<=point<=end-reserve:plan[stage+'AnchorMs']=point

def budget_gestures(plan,clip):
    phrase_accents(plan,clip)
    speech_pulse(plan,clip)
    face_cues(plan,clip)
    split=plan.get('changeMs',0) if plan.get('changePick') else 0
    tail=plan.get('changeText','') if split else ''
    head=clip.text[:-len(tail)] if tail else clip.text
    if plan['pick'] in (287,289):
        plan['hold']=plan['pick']==287 and plan.get('phase',1)==1 and (split or clip.length)>=5300
    if plan['pick']==41:
        start=max(40,plan.get('anchorMs',0)-910)
        if split or clip.length-start<3540:plan['hold']=False
    if plan['pick']==114 and plan.get('phase',1)==2:
        plan['hold']=not split and clip.length>=4550
    plan['loopLimit']=loop_limit(plan['pick'],plan['beat'],head,split or clip.length,plan['hold'])
    if not split and plan['loopLimit']==1 and aligned_echo(plan,clip):
        plan['hold']=True
        plan['loopLimit']=2
    if plan['pick']==114:
        plan['hold']=plan['loopLimit']>1
    if not split and plan['pick'] in (24,25,29,31) and plan['loopLimit']>=2:
        plan['anchorMs']=min(plan.get('anchorMs',0),1350)
    if plan['pick'] in (152,154) and plan['loopLimit']>=2:
        room=split or clip.length
        # 1.11 + 2*2.057 + .655 + 2.18, less .38 of permitted release.
        if room<7740:plan['loopLimit']=1
        else:plan['anchorMs']=min(plan.get('anchorMs',0),1710+min(480,room-7740))
    if plan['pick']==136 and plan['loopLimit']>=2:
        plan['anchorMs']=min(plan.get('anchorMs',0),1250)
    if split:
        ms=plan.get('finalMs',clip.length)-split
        if plan.get('finalMs'):
            tail=tail[:-len(plan['finalText'])]
            plan['finalLimit']=loop_limit(plan['finalPick'],plan['finalBeat'],plan['finalText'],clip.length-plan['finalMs'],False)
        plan['changeHold']=ms>=5300 if plan['changePick']==287 else ms>=4200 and plan['changeBeat'][:2] in ('解释','强调','害羞','思考')
        plan['changeLimit']=loop_limit(plan['changePick'],plan['changeBeat'],tail,ms,plan['changeHold'])
