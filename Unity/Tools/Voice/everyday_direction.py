"""Use both sides of the conversation. Timing, clips and transitions stay in Unity."""
import re
from collections import Counter
from gesture_context import before,after,minimum,compatible
from speech_scenes import guard,forbidden,avoid_contact,touch_intent
from speech_contract import FACE_ID

# Restrict contextual interventions to the speaker's own reaction. Text that
# quotes a different character is handled by the existing reading director.
_LITERAL=re.compile(r'照读|照念|复述|逐字|跟读|造句|翻译|原样|一字不|怎么念|什么意思|只动嘴|不要表演|只回复|只回答|只说这句|读一遍|(?:请|对我)说[“「"]')
_FIXED=re.compile(r'做个动作|做个手势|手放|点头|摇头|挥手|合十|叉腰|背手|鞠躬|伸懒腰|托腮|捂脸|比耶|挠耳|晃手|转动手腕|伸出手|双手(?!接[好住稳牢])|捋头发|来个动作')
_NEUTRAL={6,28,139,29,31,38,144,148,82,117}
# Mood colours must express her own reaction, not a mechanical mirror of the user.
_READINGS=(
 (r'你(?:就是|真是|是|个|这个|这|简直|只会|怎么这么|也太|真|可真|这么|太|确实|好|有点|的|还是|大|小|笨|个|一| )*.{0,3}(?:蠢货|笨蛋|废物|没用|白痴|傻子)|我讨厌你|我对你很失望','恼怒 难过 严肃 无奈',(49,149,114,68,35),'对方在责备你。回应具体不满，可以委屈或认真表达界限，不要说对方在骂自己。'),
 (r'误解我|我问的是|我是问|没听懂我|你说错了|你理解错|你又重复|你刚说过|你怎么老(?:是)?(?:重复|跑题|答非所问|不听|误会)|怎么又是(?:这句|这套|这几句)|你的回答.{0,4}(?:不对|跑题|有误|重复|错误|偏题|不准确)|你根本没(?:听|看|理解|回答)','道歉 苦恼 思考 解释',(142,114,178,25),'简短承认误会，接着补一个具体的新答案，别复述上一句。'),
 (r'逗你的|开玩笑的|骗你的|别当真|虚惊一场|吓唬你的','愉快 俏皮 无奈 玩笑',(608,114,139,62,223),'听懂对方在化解误会，先松口气再回应。'),
 (r'对不起|刚才说重了|我不该|我说过头了|别生我的气','认同 安慰 愉快 平静',(148,28,59,608),'回应对方的道歉，不替对方重复道歉。'),
 (r'^(?:哼|才不|就不|我就不|我偏不|那我偏不|我不嘛|我偏要|就不要|那我就不|偏不)','无奈 俏皮 严肃 好奇',(139,149,49,223,35),'接着上句的事情回应，分辨赌气和玩笑，不重复劝说。'),
 (r'你最讨厌|你.{0,6}讨厌什么|你讨厌的|你最害怕|你最不喜欢|你怕什么','苦恼 思考 无奈 严肃',(178,114,68,149),'说一件符合问题类型的具体事物和理由，不把询问当成责备。'),
 (r'我.{0,4}(?:爱你|喜欢你|好想你)|你.{0,8}(?:真可爱|好可爱|好温柔|真漂亮|真好看|特别可爱|太可爱|最好了)|你是我最(?:喜欢|爱|在乎|想念|珍惜|重要|信赖|信任|亲近)','害羞 愉快 感谢 俏皮',(136,602,608,59,3),'被人夸赞，回应你自己的感受，别把主语颠倒。'),
 (r'我好想你|好久不见|刚下课|下班了|陪我聊|聊聊天|陪我说说|随便聊|有什么新鲜','愉快 倾听 好奇 俏皮 平静',(28,223,59,608,82),'闲聊先接住具体话题，用自然的感受或好奇心继续。'),
 (r'鼓励我|给我.{0,4}(?:打气|鼓励|加油)|帮我打气|支持我|给点信心','认同 自信 强调 愉快',(208,49,38,148),'直接给出具体、真诚的鼓励，避免反复喊口号。'),
 (r'开心不起来|我生气了|我有点不满|心里不舒服|有点不高兴|我很失望|我很烦|我很难过','倾听 担忧 安慰 难过',(117,28,287,68),'接住对方的情绪，不模仿他的怒气，不开玩笑。'),
 (r'怎么才能|怎么变得|能不能教我|该怎么|给点建议|有什么办法|几个方法|几个建议','思考 解释 强调 自信',(178,152,144,25,38,154),'给出可做的事，有多步时把顺序说清楚。'),
)
_READINGS=tuple((re.compile(p),m.split(),a,h) for p,m,a,h in _READINGS)
def reading(user,history=()):
    if _LITERAL.search(user) or re.search('不讨厌|不喜欢你|不爱你|假如|假设|如果|“|”|为什么说|问你一句|不要鼓励|不用鼓励|别鼓励|不是开玩笑|别开玩笑',user):return
    scan=user
    if history and re.fullmatch('(?:那就)?再来(?:一句|一次|一个)?[，,。！! ]*(?:别跟刚才一样[。！!]?)?',user):
        scan=next((x['content'] for x in reversed(history[-6:]) if x.get('role')=='user' and '再来' not in x['content']),user)
    if re.search('逗你的|开玩笑的|骗你的|别当真|吓唬你的',scan):
        _,m,ids,hint=_READINGS[2]
        return m,ids,hint
    from dialogue_intent import directed_jab
    for rx,m,ids,hint in _READINGS:
        if not rx.search(scan):continue
        if m[0]=='恼怒' and not (directed_jab(scan) or re.search('我对你很失望|^你是我最讨厌的',scan)):continue
        if m[0]=='害羞' and re.search('(?:不|没|没有|哪有|并非|算不上|称不上|说不上|谁说|才怪).{0,5}(?:喜欢|爱你|好想|可爱|漂亮|温柔|好看|最好)',scan):continue
        if m[0]=='道歉' and re.search('没有误解|没误解|不是你说错|我不是问|没说你',scan):continue
        return m,ids,hint

def enriched(user,history,act,moods,preferred,expressive,stance,primary,hard):
    import performance as p
    q=reading(user,history)
    if (hard and not q) or sem.fixed_request(user,_FIXED) or p.farewell(user) or p.declining_advice(user) or p.wants_quiet(user) or p.tentative_result(user):
        return moods,preferred,expressive,stance,primary
    if q and (not primary or primary in _NEUTRAL|{49,223,602,136,114,142,149,208,35,59,178}):
        m,ids,hint=q
        ids=tuple(k for k in ids if guard(k,user) and not forbidden(k,user))
        if ids:
            return m,ids,(),hint,0
    if stance and primary:return moods,preferred,expressive,stance,primary
    from gesture_range import scores
    support=scores(user,'')
    ranked=[k for k,val in sorted(support.items(),key=lambda pair:-pair[1])
            if val>=.78 and guard(k,user) and k in p.SPEECH_IDS]
    if ranked and (not primary or primary in _NEUTRAL):
        themes=[m for m,(ks,_) in p.groups.items() if any(k in ks for k in ranked[:2])]
        shortlist=list(dict.fromkeys(list(moods)+themes))[:5]
        if shortlist:return shortlist,tuple(dict.fromkeys(ranked[:4]+list(preferred))),expressive,stance,primary
    return moods,preferred,expressive,stance,primary

# Only strong speaker evidence should override a selected reading.
_SPEECH=tuple((re.compile(x),m) for x,m in (
 ('我(?:真的|也|有点|有些|可|都)?(?:被吓|害怕|吓坏|好怕)|吓(?:死我|了我一跳)|我的心都提','担忧强'),
 ('我(?:才|可|也|真的|已经|现在|有点|有些)?(?:不高兴|生气|恼火|很不爽)|不许你这样|不喜欢你这么说|请别这样说','恼怒中'),
 ('是我.{0,4}(?:误会|弄错|听岔|理解错|没听清|没听懂)|刚才我.{0,5}(?:没说清|说错|答偏)|我刚才.{0,4}(?:误解|答错)|抱歉|对不起','道歉轻'),
 ('(?:我|心里).{0,4}(?:有点受伤|挺难过|有点难过|有些委屈|很伤心)|这话.{0,4}(?:伤人|扎心)','难过中'),
 ('我(?:也|都|真的|有点|有些)?(?:害羞|脸红|不好意思)|被你夸|夸得我|耳(?:朵|尖|根).{0,3}(?:发烫|红了)','害羞中'),
 ('吓我一跳.{0,4}(?:还好|原来)|虚惊一场|那就好|我就放心|总算放心|松了口气|原来是开玩笑','愉快轻'),
 ('我(?:有点|还是|真的|也)?(?:担心|紧张|有点不安|放心不下)|替你捏','担忧中'),
 ('我支持你|我相信你|我看好你|你一定可以|你肯定行|加油呀|你能做到','认同强'),
 ('恭喜你|真替你高兴|为你欢呼|太棒啦|你做到了','庆祝中'),
 ('我在听|继续说吧|慢慢说|我听着呢|不用急着说','倾听轻'),
 ('我想一想|让我想想|我琢磨|容我想|让我想一下|我猜是','思考轻'),
 ('我很好奇|我好奇|我有点好奇|你猜猜|你猜是|你是怎么做到','好奇中'),
 ('服了你|真拿你没办法|你又调皮|又在逗我|又来这招','无奈轻'),
 ('别怕|我会陪|我陪你|别太紧张|别自责|你已经做得很好','安慰轻'),
 ('我也困|我好困|我都要睡着|眼皮.{0,4}打架','困倦轻'),
 ('我保证|包在我身上|交给我吧|我有把握|那当然|我很擅长','自信中'),
 ('换句话说|比如说|先把.{1,26}再|第一步|举个例子|是因为','解释中'),
))
def recovered(user,text):
    """A completed small win after anxiety. Keep unresolved and reported outcomes separate."""
    if not re.search(r'紧张|担心|担忧|以为.{0,4}不|慌|没把握|焦虑|害怕|怕自己',user):return False
    if _LITERAL.search(user) or re.search(r'如果|假如|万一|希望|要是|还没|没能|还不确定|也许|可能|猜的|说不定|要是能|别人|朋友|同学|[他她]说|[“「？?]',user):return False
    tail=re.split(r'其实|结果|没想到|原来|后来|现在|但是|不过|终于|最后|好在|还好',user)
    if len(tail)<2 or not re.search(r'做对了|答对了|做完了|搞定了|弄懂了|学会了|通过了|过关了|完成了|做到了|成功了|拿下来[啦了]|考过了',tail[-1]):return False
    if re.search(r'才对|只对|只做对|还是.{0,6}(?:怕|慌|紧张|担心)|没过|不算|不够|但又|却|失败|不及格|后悔|一点也不|没做对|并没|不是|没通过|很糟',tail[-1]):return False
    return bool(re.search(r'为你开心|替你高兴|恭喜|真棒|做得.{0,5}(?:棒|好|不错)|太棒|你做到了|真厉害|我就放心|松口气|松了口气',text)
                and not re.search('没什么好|别高兴|不是|还没|真可惜|别急着|还是担心|别难过|别再',text))

def shade(user,text,beat):
    import performance as p
    if beat[:2] in ('问候','告别') or _LITERAL.search(user) or re.search('「|“|原话|引述|举例说|假设|如果你说',text):return beat
    if recovered(user,text):return '开心中'
    if re.search('不辛苦|不累呀|很乐意|能陪着你',text) and re.search('谢谢|辛苦你|陪我这么久',user):return '愉快轻'
    if re.search('这话|这么说|这样说',text) and re.search('你个|你是|你就是|你真|蠢货|讨厌你',user):
        if re.search('我.{0,5}(?:伤心|难过|心疼|受伤|委屈)',text):return '难过中'
        if re.search('我.{0,6}生气|不高兴',text):return '恼怒中'
    if re.search('对不起|说过头|刚才我太|别生我',user) and not re.search('不接受|无法原谅|还在生气',text):return '愉快轻'
    if re.search('鼓励|打气|加油|再来一句',user) and re.search('坚信|相信你|一定|挑战自己|肯定行|有勇气|你可以|我看好|你能|潜力|进步|迈出|加油|坚持|做得到|看得见你的努力',text) and not re.search("不要鼓励|不用鼓励|不需要鼓励|别再鼓励",user):return '认同强'
    first=re.split(r'[。；！？!?]|但是|不过|可是',text.strip(),1)[0][:56]
    for rx,m in _SPEECH:
        hit=rx.search(first)
        if not hit or re.search(r'(?:没有|并不|不必|别说|不是|不会|别|不想|不需要|不用|不要).{0,2}$',first[:hit.start()]):continue
        if m.startswith('庆祝') and (p.tentative_result(user) or p.setback(user) or p.pending_result(user)):continue
        if beat[:2] in ('庆祝','激动','感谢','拒绝','介绍','困倦','解释','强调') and not (m.startswith(('道歉','难过','害羞')) or beat[:2]=='介绍' and m.startswith('自信')):return beat
        if m[:2]==beat[:2] and beat.endswith('强'):return beat
        return m
    return beat

def vocal_beats(user,lines,beats,turn):
    if getattr(turn,'narration',None) or _LITERAL.search(user) or sem.fixed_request(user,_FIXED):return beats
    result=[]
    for i,b in enumerate(beats):
        text=lines[i] if i<len(lines) else ''
        b=shade(user,text,b) if text else b
        if i==0 and b[:2] in ('平静','愉快','开心','认同','介绍') and not re.search('别急着|不用鼓励',user):
            q=reading(user)
            if q and q[0][0] in ('道歉','无奈','恼怒','害羞','苦恼','倾听'):b=q[0][0]+'轻'
        result.append(sem.utterance_beat(user,text,b,turn,i) if text else b)
    return tuple(result)

# Broad alternatives are deliberately small gestures. The big ones, contact,
# victory poses and prop work must come from their own scene evidence.
_OPEN={
 '平静':(28,6,139),'倾听':(28,117,139),'安慰':(117,28),
 '严肃':(49,178),'无奈':(139,114,28),'恼怒':(49,139),'生气':(49,),
 '苦恼':(178,114,139),'思考':(178,139),'好奇':(223,59,28),
 '担心':(117,28),'担忧':(117,28),'难过':(117,139),'伤心':(117,139),
 '害羞':(602,136,139),'玩笑':(608,6),'俏皮':(608,6,28),
 '自信':(49,82,38),'得意':(49,82),'道歉':(142,114),'拒绝':(149,35,49),
 '解释':(29,31,144,24,25),'强调':(38,31,144),'介绍':(82,144,29),
 '开心':(608,6,59),'愉快':(28,6,608),'感谢':(142,59,12),'认同':(148,28,6),
}
_RELATIVES=({6,28,139},{24,25,29,31,144},{38,152,154,150},{117,287,289},
            {602,136,11,3,175},{40,41},{99,13,222},{62,5,616},{49,35,149},{59,105})
_STRONG={3,4,5,7,11,13,37,40,41,62,65,68,72,99,102,105,124,147,152,154,175,208,222,287,289,605,616,627}
def _fit(k,user,text,beat,ms,evidence,phase,later,index):
    import performance as p
    from phrase_motion import RESERVE
    if k not in p.SPEECH_IDS or k in p.IDLE_ONLY:return False
    if forbidden(k,user) or not sem.allowed_on_line(k,user,text) or not compatible(k,text):return False
    if k in _STRONG and evidence<.76:return False
    if k in (289,287) and (avoid_contact(user) or (k==289 and not touch_intent(user))):return False
    if k in (13,99,222,5,62,616,608) and (p.setback(user) or p.pending_result(user) or p.tentative_result(user)
        or re.search('我生气|我讨厌你|不想笑|并不好笑|别笑|对不起|太难受|悲痛|痛苦|失去亲人|去世|没通过|别庆祝',user+text)):return False
    if k in (99,222,13) and beat[:2] in ('安慰','倾听','难过','伤心','恼怒','担忧','生气'):return False
    if k==287 and not (re.search('安慰|哄|难受|低落|难过|心慌|不安|委屈|失落|害怕|心累|落选|摔|失败|失眠|压力',user) or evidence>=.91):return False
    if k in (5,62,616) and re.search('难受|丧|悲痛|伤心|不开心|不好笑|别笑',user+text):return False
    if not guard(k,user) and not (k==223 and evidence>=.76 and sem._proposal(k,user,text,'')):
        # The old user-only gate misses changes of subject in the answer.
        if k not in (68,223,3,7,616,5) or evidence<.84 or not guard(k,user+'。'+text):return False
    if k==147 and not sem.MOTIONS[147].situation.search(user) and not re.search('悄悄(?:话|说|讲|告诉|跟)|小声|压低|耳语|轻声|咬耳朵|放轻|凑近|私下|秘密|保密|传出去|不说出去|只.{0,6}(?:告诉|说给|听见)|守口如瓶',user+text):return False
    if k==223 and evidence<.74 and not re.search('猜|好奇|怎么回事|什么情况|为什么|[?？]',text):return False
    if k==114 and evidence<.74 and not re.search('怪我|误会|我错|尴尬|没想到|不好意思|有点|好像|对不起|抱歉',text):return False
    if k==139 and evidence<.65 and ms<2500:return False
    if k in before:return not index and not later and evidence>=(.865 if k==5 and re.search('嘿嘿|噗|哈哈|有趣|好笑',text) else .88) and len(text)<=54
    if k in after:return not later and evidence>=.80
    if phase!=1:return False
    limit=max(minimum.get(k,1250),RESERVE.get(k,2000)-650)
    if k==627:limit=6900
    return ms>=limit

# Speech acts that do not contain a literal motion word. The pose responds
# to what is said in the CURRENT sentence; the user supplies the context.
_ACTS=(
 (r'鼓励|加油|打气|勇气|挑战|考前|给点信心|再来一句',r'挑战自己|我(?:坚)?信|我看好|你能|你可以|一定能|别怕|向前|一起冲|加油|坚持|支持你|尽管去|我给你|肯定行|相信你|努力不会|敢去|你一直|做到|已经很棒', (208,38,49)),
 (r'大家|当众|好看|爱你|喜欢你|你.{0,5}可爱|夸你|温柔',r'不好意思|脸红|害羞|被你|喜欢|夸得|暖暖|心里|谢谢|我也|难为情|开心', (136,602,608)),
 (r'猜|奇怪|为什么|怎么了|哪里|是谁|有什么|居然|发生了|你看|想不想知道',r'怎么回事|怎么啦|什么事|发生了|难道|是不是|告诉我|真(?:的|有)|为什么|怎么了|好奇|没想到|[？?]',(223,59,178)),
 (r'心里|难过|烦|考试|害怕|不想说|紧张|失眠|担心|难受|压力|我生气|失落',r'陪你|愿意听|听着|慢慢|放松|没关系|不要紧|别怕|别担心|没事|怎么啦|累了|听我说|委屈|别急|不容易|别紧张|休息|会好|在这里|不用急',(117,28,142)),
 (r'不喜欢|讨厌什么|害怕什么|具体.{0,6}物|烦什么|最怕|受不了',r'我(?:最|可|也|其实|还)?(?:怕|不喜欢|不太喜欢|讨厌|受不了)|让我|头疼|不舒服|苦恼|发慌|嫌弃',(178,149,114)),
 (r'我不是|没听懂|你说错|你又|刚才说的|误解|没明白|答非所问|误会|我问的是',r'是我|抱歉|刚才|我以为|理解错|没听|会错意|对不起|确实|搞错|原来你|没说清|你说得对',(142,114,178)),
 (r'你好|下课|下班|回家|回来了|聊|一起|陪我|放学|还在吗|早安',r'下课|放学|回来|陪你|今天|最近|想聊|慢慢聊|坐会|你想|好呀|聊聊|休息|喘口气|我在|说来听听',(28,6,59)),
 (r'你的|你最|你会|你觉得|你有|你能|你想|你平时|喜欢什么|你怎么',r'我(?:的|一般|可是|自己|觉得|想|平时|以前|其实|喜欢|最喜欢|会|能|擅长|当然|常常|特别|一直|负责|每天|有时|更喜欢|希望)',(82,178,28)),
 (r'怎么办|建议|讲讲|原因|解释|怎么|为什么|做法|安排|复习|办法',r'因为|原因|相当于|就像|好比|比如|换个说法|这是|其实|说白了|所谓|这样一来|所以|你想想|举个例子',(25,24,31)),
 (r'建议|怎么|最好|复习|提醒|办法|比较|重要|考试|先做',r'最重要|关键|一定要|注意|记得|千万|别忘|最先|首先|首要|重点|主要是|特别是|我建议',(38,144,24)),
 (r'方法|另外|几个|两[条个]|步骤|办法|还有|接下来|怎么|比较',r'第二|第三|其次|还有|接着|再把|另外|最后|接下来|然后|除此之外',(154,31,25)),
 (r'愿不愿意|能不能|我就不|不想|才不|别催|偏不|不行|要不要|对吗',r'别勉强|不用|不要|不行|算了|别急|我不|不会|不用急|不能|不必|不拦|不想|没必要|听你的|决定了',(149,139,28)),
 (r'你.{0,3}蠢|讨厌你|笨蛋|没用|蠢货|我不满意|你太笨|我就不|开玩笑的|你不懂',r'这么说|哪里|可是|这样说|过分|生气|伤心|别这样|我也|没听懂|误会|说清楚|我才|不拦|不敢|别这么|认真|不对|能不能',(49,149,139,35)),
 (r'谢谢|辛苦你|多亏|幸好|真好|陪我这么久|有你在|对不起|我错了|别生气',r'能帮|不用谢|不客气|没关系|不辛苦|我愿意|开心|陪着你|能陪|谢谢|没事|原谅|好啦|和好|不生气|好呀',(608,142,59,148)),
)
import semantic_match as sem

@sem.scoped
def social(user,text,beat,emotion,tag=''):
    from gesture_range import scores,_RISK,_META
    ev=scores(user,text,beat,emotion)
    if sem.meta(user) or _RISK.search(user+text):return ev
    for need,line,ids in _ACTS:
        if re.search(need,user) and re.search(line,text):
            for j,k in enumerate(ids):
                if k==208 and re.search('不想|不用|不要|别再|不需要|没希望',user+text):continue
                ev[k]=max(ev.get(k,0),.82-.055*j)
    if re.search('第一[，、]|首先|第一步',text[:12]) and re.search('办法|步骤|方法|建议',user):
        ev[152]=max(.87,ev.get(152,0))
    tag=tag or sem.context(user).tag
    votes=sem.evidence(user,text,tag,kind='body')[0]
    for k,val in votes.items():
        # Preserve a precise two-sided reading over a vague semantic neighbour.
        ev[k]=max(ev.get(k,0),val)+(.042 if ev.get(k,0)>=.74 and val>=.7 else 0)
    if 139 in votes and re.search('翻篇|不聊|揭过|换个话题|搁在|过去了|结束|换.{0,4}话题',user+text):
        ev[139]=max(ev[139],1.015)
    if 4 in votes and re.search('工位|久坐|肩颈|坐.{0,4}(久|小时)|脖子|颈椎|僵了',user) and not re.search('收工|忙完|伸懒腰',user):
        ev[4]=max(ev[4],1.02)
        if 37 in ev:ev[37]=min(ev[37],.73)
    if 62 in votes and re.search('藏|发现|差点|忍住|憋住|没忍住|捂|噗',text):
        ev[62]=max(ev[62],1.02)
    if 5 in votes and re.search('不能笑|不敢笑|差点笑|忍住|别笑',text) and 62 in votes:ev[5]=min(.59,ev[5])
    if 175 in votes and re.search('耳尖|耳朵|耳根|竖起来',user):ev[175]=max(1.04,ev[175])
    if 68 in votes and re.search('轮到你|你.{0,8}(挑战|试吗|害怕|上台|紧张|敢)',user):ev[68]=max(ev[68],1.02)
    for k in sem.vetoes(user,tag):ev.pop(k,None)
    if tag in ('cause','contact','recap','imagine','uncertain','ask','listen','failed','help','choice','compare','another','correct','example','gift','more','refuse','fresh','cheer','earned','boundary','wish','appreciated'):
        for n,k in enumerate(sem._ANCHORS[tag][0]):
            if k in votes:ev[k]=max(ev.get(k,0),1.015-.11*n)
    return ev

@sem.scoped
def decide(user,text,beat,current,ms,history,phase=1,later=False,index=0,emotion='',nomination=0,tag='',intent=0):
    """Pure scoring, shared by QA and the real first-gesture handoff."""
    import performance as p
    from gesture_range import scores
    if not user or not text or phase!=1 or ms<1450 or _LITERAL.search(user) or sem.fixed_request(user,_FIXED):
        return current
    if (p.wants_quiet(user) and not sem.invite_movement(user)) or p.declining_advice(user) or p.definition(user) and re.search('动作|表情|[“”]',user):return current
    tag=tag or sem.context(user).tag
    veto=sem.vetoes(user,tag)
    if current in veto:current=0
    evidence=social(user,text,beat,emotion,tag)
    if (not index and intent and nomination==intent and intent not in history[-2:]
        and intent not in (6,28,139,148) and intent not in veto):
        # A chosen interpretation confirmed independently on both sides of
        # the conversation should not lose to a generic old default.
        confirmed=sem.evidence(user,text,tag,kind='body')[0].get(intent,0.)
        value=evidence.get(intent,0.)
        if (confirmed>=.75 and value>=max(.755,max(evidence.values(),default=0)-.093)
            and not (beat[:2] in ('严肃','生气','恼怒','拒绝','安慰','倾听','担忧','难过','伤心','道歉') and intent in sem._BRIGHT)
            and _fit(intent,user,text,beat,ms,value,phase,later,index)):
            if current==intent or current not in (40,41,287,289,147,99,605,3,175,4,72) or current not in evidence:
                return intent
    # A long explanation is not in itself an overview. A specific,
    # independently confirmed intention beats an incidental document pose.
    if (not index and current==627 and intent and intent!=current and intent not in history[-2:]
        and intent not in veto and tag!='recap' and not _LITERAL.search(user)
        and not re.search('清单|对照|核对|总结|复盘|串起来|梳理|汇总|回顾|列一下|日程|汇报|过一遍|行程|计划表|逐条|逐项',user)
        and (intent==nomination or tag in ('another','example','compare','choice') or intent==149 and re.search('不代表|未必|不一定|不能一概|并非|不见得',text))):
        support=sem.evidence(user,text,tag,kind='body')[0]
        score=support.get(intent,0.)
        if (score>=.79 and score>=support.get(current,0.)-.05 and
            _fit(intent,user,text,beat,ms,score,phase,later,index)):
            return intent
    top=max(evidence.values(),default=0.)
    from reply_variety import day_question
    if (6 in history[-2:] and day_question(user)
            and beat[:2] in ('愉快','平静','开心','倾听') and current in _NEUTRAL|{24,25,59,0} and not any(k in _STRONG for k in evidence)):
        return next((k for k in (28,139,82) if k not in history[-3:] and _fit(k,user,text,beat,ms,.72,phase,later,index)),current)
    if current==147 and re.search('悄悄(?:地)?(?:把|将|变|地?走|等|想|看|收|放)',text) and not re.search('小声|说给|保密|悄悄告诉|悄悄话|凑近|秘密|只说|只告诉|耳语|别传|放轻|私下|悄悄说|不让别人',user+text):
        return next((k for k in (28,6,139) if k not in history[-2:] and _fit(k,user,text,beat,ms,.7,phase,later,index)),current)
    if current==117 and beat.startswith(('安慰','倾听','无奈')) and top<.8 and current not in history[-2:]:return current
    # Showing the steps of a tutorial and going over a schedule are
    # distinct. A long enough sentence does not make a list a document.
    tutorial=(current==627 and evidence.get(152,0)>=.86 and evidence.get(627,0)<.76
              and re.search('一步步|怎么做|教程|教我|步骤|操作|方法|技巧|怎么弄',user)
              and re.search('第一步|第二步|先.{1,22}再',text)
              and _fit(152,user,text,beat,ms,evidence[152],phase,later,index))
    if tutorial:return 152
    if current in (40,41,627,289,287,147,605,3,175,4,72) and current not in history[-3:]:return current
    if current in (99,136,102,37,117,35,49) and current not in history[-3:] and top<.90:return current
    if beat[:2] in ('问候','告别') and current:return current
    head=beat[:2]; explicit=p.active_scene(user) if not index else None
    if explicit and explicit[0]==current and current and current not in _NEUTRAL and current not in history[-3:] and top<.90:return current
    # The most recent gestures penalize both exact and near repeats. There
    # is no random global "rare action" draw and no reward for irrelevant poses.
    counts=Counter(history[-10:])
    def debt(k):
        result=.074*counts[k]
        if k in history[-1:]:result+=.46
        elif k in history[-3:]:result+=.23
        elif k in history[-6:]:result+=.08
        if history and any(k in group and history[-1] in group for group in _RELATIVES):result+=.072
        return result
    best=current
    bestval=(max(evidence.get(current,0.),.58 if current in _NEUTRAL else .73)
             +(.055 if current and current==nomination else 0)-debt(current)) if current else .36
    pool=dict(evidence)
    if current in _NEUTRAL or not current or current in history[-3:]:
        for k in _OPEN.get(head,()):pool.setdefault(k,.49)
    if re.search('我就不|就不就不|我偏不|怎么还犟|怎么又|到底怎么|我讨厌你|你就是个',user) and head in ('无奈','恼怒','生气','严肃','拒绝','苦恼','难过'):
        for k in (49,149,139,35):pool[k]=max(pool.get(k,0),.64)
    if current and current not in history[-3:] and current not in _NEUTRAL and top<.80:return current
    # Semantic proximity is a tie-breaker inside a vetted set, never a
    # license for a prop, touch, laugh or celebration in an unrelated reply.
    similarity={}
    if len(pool)>=2 and not top>=.9:
        from dialogue_cast import relevance
        similarity,_=relevance(text[:100],'')
    for k,strength in pool.items():
        if k in veto or k==current or strength<.43:continue
        if not _fit(k,user,text,beat,ms,strength,phase,later,index):continue
        fits=k in p.groups.get(head,((),))[0] or k in _OPEN.get(head,())
        if not fits and strength<.82:continue
        if head in ('安慰','倾听','担忧','担心','难过','伤心','道歉') and k in (5,13,62,99,222,616,49,40,41):continue
        if head in ('严肃','生气','恼怒','拒绝') and k in (5,62,99,13,616,608,136,602):continue
        val=strength+(.045 if fits else -.05)+(.055 if k==nomination else 0)-debt(k)
        val+=max(0.,min(.08,(similarity.get(k,0.)-.60)*.44))
        if explicit and k==explicit[0] and not index:val+=.06
        if val>bestval+.012 and val>=.35:best,bestval=k,val
    return best

def opening_only(clip):
    """One recorded exclamation followed by lexically meaningful speech."""
    spans=getattr(clip,'reactions',())
    if len(spans)<2 or not spans[0][1] or any(x[1] for x in spans[1:]):return False
    if spans[0][2]>220 or spans[0][4]>1250:return False
    tail=''.join(x[0] for x in spans[1:])
    return len(re.sub(r'[\W_]+','',tail))>=4

def response_gesture(plan,turn,clip,index,previous):
    # This only selects between complete plans produced by the two existing
    # schedulers. Never stretch a new hand gesture into a brief exclamation.
    if not plan or index or not opening_only(clip) or getattr(turn,'narration',None):return False
    key=plan.get('pick',0)
    if not key or key in (6,28,139,148) or key in previous[-2:] or plan.get('quiet'):return False
    user=turn.user_text
    if _LITERAL.search(user) or sem.fixed_request(user,_FIXED):return False
    hint=getattr(turn,'cue_hint',None) or {}
    picks=getattr(turn,'model_picks',()) or ()
    model=picks[0][1] if picks and picks[0] else 0
    scene=sem.carry_tag(turn,0)
    principal=sem._ANCHORS.get(scene,((),()))[0][:1]
    if key not in (model,hint.get('primary')) and key not in principal:return False
    words=''.join(s[0] for s in clip.reactions[1:])
    if key in sem.vetoes(user,scene) or not sem.allowed_on_line(key,user,words):return False
    if forbidden(key,user) or not compatible(key,words) or not guard(key,user):return False
    if key in (287,289) and (avoid_contact(user,words) or (key==289 and not touch_intent(user,words))):return False
    if key in sem._BRIGHT and (scene in ('failed','listen','uncertain','boundary','refuse') or sem.sober(user)):return False
    if plan.get('phase')==1 and clip.length<minimum.get(key,1250):return False
    if plan.get('phase')==2 and len(getattr(turn,'beats',()))>1:return False
    value=sem.evidence(user,words,scene,kind='body')[0].get(key,0.)
    if value>=.75:return True
    if key==model==hint.get('primary') and key in (40,41,114,223):
        return bool(re.search({40:'好久|回来|来啦|到啦|见面|欢迎',41:'回头|拜拜|再见|先走|明天见|下次见|先忙|路上慢点',
                               114:'露馅|抓包|抓个正着|发现|看穿|识破|瞒不过',223:'猜猜|我猜|好奇|什么呀|是什么|让我想'}[key],words))
    return False

def adjust(plan,turn,clip,index,previous):
    if not plan or plan.get('quiet') or getattr(turn,'narration',None):return plan
    if getattr(clip,'reactions',()) and not opening_only(clip):return plan
    if plan.get('changePick') or getattr(turn,'deferred_wave',None):return plan
    user=turn.user_text; text=clip.text
    from phrase_motion import STILL
    if STILL.search(user):return plan
    proposed=getattr(turn,'model_picks',()) or ()
    nomination=proposed[index][1] if index<len(proposed) and proposed[index] else 0
    later=index+1<max(len(getattr(turn,'plans',()) or ()),len(getattr(turn,'beats',()) or ()))
    current=plan.get('pick',0)
    tag=sem.carry_tag(turn,index)
    if current and current in sem.vetoes(user,tag) and not (sem.fixed_request(user,_FIXED) or _LITERAL.search(user)):
        # A generic pre/post emote must not displace a supported nomination.
        # A short acknowledgement may remain face-only. The replacement, if
        # any, goes through the same duration and phase checks as other picks.
        plan=dict(plan,pick=0,phase=1,leadMs=0,hold=False)
        plan.pop('anchorMs',None)
        plan.pop('loopLimit',None)
        current=0
    if tag not in ('ask','uncertain','failed','listen','help','fresh','appreciated','wish') and not index and plan.get('phase')==1 and current in (287,117,68,28,139,6,49) and recovered(user,text) and not sem.fixed_request(user,_FIXED):
        # A smile and an affirmative nod acknowledge progress without
        # celebrating a final outcome or reaching into the listener's space.
        if clip.length>=1450 and not forbidden(148,user) and guard(148,user) and not re.search('不要动|不用动作|安静陪|只想静静',user):
            k=148 if 148 not in previous[-2:] else 6
            return dict(plan,beat='开心中',expression=28,voiceFace=29,pick=k,hold=False,loopLimit=1,leadMs=0)
    if plan.get('phase')!=1:
        # Resolve only conflicting pre/post choices supported by both sides.
        if current not in (124,608,99,114,65) or _LITERAL.search(user) or sem.fixed_request(user,_FIXED):return plan
        from gesture_range import scores
        evidence=scores(user,text,plan['beat'],getattr(clip,'emotion',''))
        if evidence.get(current,0)>=.85 or max(evidence.values(),default=0)<.90:return plan
    if current==0 and (clip.length<1680 or re.search('安静|别动|别催|不用动|不想听|陪着就|就好|不用安慰',user)):return plan
    k=decide(user,text,plan['beat'],current,clip.length,previous,later=later,index=index,
             emotion=getattr(clip,'emotion',''),nomination=nomination,tag=tag,intent=(getattr(turn,'cue_hint',None) or {}).get('primary',0))
    # Re-evaluate the original proposal where its actual subject is spoken.
    # An introductory greeting may occupy an entire earlier audio segment.
    if not _LITERAL.search(user) and not sem.fixed_request(user,_FIXED) and not re.search('不要|不用|不想|不许|别再|别做|禁止|只动嘴',user):
        proposed_key=proposed[0][1] if proposed and proposed[0] else 0
        pairs=((4,'久坐|活动|筋骨|舒展|伸懒腰|松松','伸.{0,2}懒腰|活动.{0,4}筋骨|舒展肩'),
               (7,'打瞌睡|犯困|哈欠|眼皮打架|困了','好困|眼皮|撑不住|沉甸甸|哈欠|想睡'),
               (82,'职责|负责|介绍|做什么工作|你的工作','我.{0,12}(负责|工作|专门|职责|是个|是一名)'),
               (175,'耳朵|竖耳|耳尖','耳朵|耳尖|竖起来|耳根'),
               (154,'补充|补两|再讲|再说|注意事项|再举','要检查|还要|留意|其次|第一|注意'))
        for key,ask,say in pairs:
            if key!=proposed_key and key!=154:continue
            if key in previous[-2:] or key in sem.vetoes(user,tag) or (index and key!=82):continue
            if not re.search(ask,user) or not re.search(say,text) or re.search('不想|不用|没有|不打算|没在|别让',text):continue
            if key==154 and (current not in (6,38,139,24,154) or clip.length<5370):continue
            if key==4 and clip.length<minimum[4]:
                if later or not re.search('我.{0,6}(伸|活动|舒展)',text):continue
                # Announcing an imminent stretch: play it on the existing
                # post-speech lane instead of cutting it to sentence length.
                k=key
                break
            if clip.length>=minimum.get(key,1800):
                k=key
                break
    if k==current:return plan
    phase=2 if k==4 and clip.length<minimum[4] else 0 if k in before else 2 if k in after else 1
    from phrase_motion import RESERVE
    hold=phase==1 and k not in (148,149,223,99,82) and clip.length>=max(4150,RESERVE.get(k,3000)+990)
    if k==627:hold=clip.length>=9300
    new=dict(plan,pick=k,phase=phase,hold=hold,leadMs=before.get(k,0))
    new.pop('loopLimit',None)
    new.pop('anchorMs',None)
    return new


# Additional candidates at existing word anchors only. _choose checks the
# required clearance before/after each stroke using the existing Reserve table.
_FOLLOW={
 'ask':(223,59,178),'offer':(59,72,82),'affirm':(148,82),
 'cheer':(208,49,38),'soft':(117,28,142),'focus':(38,49,24),
 'step':(152,154,25,24),'example':(25,24,150),'view':(150,102,605,178),
 'path':(102,144),'time':(627,154),'contrast':(150,35,149),
}
def follow(user,fragment,kind,beat,keys,first,room):
    from gesture_range import scores
    if kind=='warn' and first in (40,41) and re.search('晚安|明天见|下次见|先睡|睡觉',user) and re.search('记得.{0,6}(?:睡|休息|盖好|盖被|保暖)',fragment):
        return ()
    if sem.fixed_request(user,_FIXED) or _LITERAL.search(user):return keys
    state=sem.context(user).tag
    denied=sem.vetoes(user,state)
    keys=tuple(k for k in keys if k not in denied)
    if kind=='time' and state in ('relief','fresh','ask','listen','gift','appreciated','failed','uncertain') and not re.search('建议|推荐|选|可以先|要不|照着|值得|办法|方法|该做|方案|步骤|怎么做|怎么弄|诀窍|窍门|得先|最好|日程|行程|安排|[一二三四五六七八九十0-9]点',user+fragment):
        # A temporal connective ("现在终于松口气") by itself is not
        # a request for a recommendation, comparison or tutorial.
        keys=tuple(k for k in keys if k not in (29,31,144,150,152,154,627))
    if kind not in _FOLLOW or room<2350:return keys
    evidence=social(user,fragment,beat,'')
    hits=[k for k in _FOLLOW[kind] if k!=first and evidence.get(k,0)>=.81 and
          _fit(k,user,fragment,beat,room,evidence[k],1,False,1)]
    if not hits:return keys
    return tuple(dict.fromkeys(sorted(hits,key=lambda k:-evidence[k])+list(keys)))

# Record the faces actually sent to Unity. A secondary gesture inherits a
# short-lived expression until there is time for a new beat to register.
_faces=[]
@sem.scoped
def finish(plan,turn,clip,index,previous):
    from performance import recent
    from portrait_range import choose
    if plan.get('quiet'):return
    user=turn.user_text
    def item(p,prefix,first=False):
        def field(t):
            if prefix:return prefix+t
            return t[0].lower()+t[1:]
        return (p,field('Pick'),'expression' if first else field('Face'),field('VoiceFace'),
                field('Text'),field('Beat'),field('Ms'))
    parts=[item(plan,'',True)]
    for tag in ('change','final'):
        if plan.get(tag+'Ms',0)>0:parts.append(item(plan,tag))
    for sub in plan.get('extraGestures',()):parts.append(item(sub,''))
    preserve=(getattr(clip,'reactions',()) and not opening_only(clip)) or getattr(turn,'narration',None) or _LITERAL.search(user)
    scene='' if preserve else sem.carry_tag(turn,index)
    limited=scene in ('listen','ask','uncertain','failed','help','refuse','boundary','correct','wish','appreciated','imagine','fresh','relief','gift','example')
    blocked=sem.excluded_portraits(user,scene) if not preserve else set()
    if not preserve and not sem.fixed_request(user,_FIXED) and (limited or sem._CONTACT_NO.search(user) or any(sub.get(field) in (608,59,82,99,147) for sub,field,*_ in parts[1:])):
        # Phrase suggestions can be based on an elliptical follow-up alone.
        # Preserve the existing face-only cue at its word when its gesture
        # would contradict a boundary from the same conversation.
        veto=sem.vetoes(user,scene)
        for sub,field,*_ in parts[1:]:
            if (limited or sem._CONTACT_NO.search(user) or sub.get(field) in (608,59,82,99,147)) and sub.get(field) in veto:sub[field]=0
    played=[p.get(k) for p,k,*_ in parts if p.get(k)]
    recent[:]=(list(previous)+played)[-10:]
    prior=None
    for j,(p,k,f,v,t,b,m) in enumerate(parts):
        a=p.get(k,0)
        mood=p.get(b,plan.get('beat','平静轻'))
        line=(clip.text if not j else p.get(t,'')) or ''
        mark=p.get(m,0)
        end=clip.length
        if j+1<len(parts):
            nx=parts[j+1]
            rest=nx[0].get(nx[4],'')
            end=nx[0].get(nx[6],end)
            if rest and line.endswith(rest) and len(line)>len(rest):line=line[:-len(rest)]
        current=p.get(v,0)-1 if p.get(v,0)>0 else p.get(f,-1)
        if preserve or (j and not line.strip()):
            if current in FACE_ID.values() and current not in (10,11) and (not _faces or current!=_faces[-1]):
                _faces.append(current)
                del _faces[:-12]
            continue
        prompt=user if not j else ''
        if not j and mood.startswith('开心') and recovered(user,clip.text):
            prompt=re.split(r'其实|结果|没想到|原来|后来|现在|但是|不过|终于|最后|好在|还好',user)[-1]
        ctx=sem.carry_tag(turn,1) if j else scene
        endorsed=()
        if not j and not index:
            proposed=getattr(turn,'model_picks',()) or ()
            requested=proposed[0][2] if proposed and proposed[0] and len(proposed[0])>2 else -1
            nuance=(getattr(turn,'cue_hint',None) or {}).get('nuance')
            endorsed=(requested,nuance)
        face=choose(prompt,line,a,mood,getattr(clip,'emotion',''),current,_faces,ctx,endorsed)
        if face in blocked:
            from portrait_range import _compatible
            face=next((q for q in (current,58,38,60,31,24) if q in FACE_ID.values()
                       and q not in blocked and _compatible(q,a)),face)
        if face not in FACE_ID.values():continue
        if prior is not None and (mark-prior[0]<930 or end-mark<650) and mood[:2]==prior[2][:2]:
            face=prior[1]
        # Zero is a valid face. Zero on the separate voice channel means
        # "no override", hence the +1 used in the Unity transport.
        p[v]=face+1
        if current not in FACE_ID.values() or p.get(f,-1) not in FACE_ID.values() or p.get(f,-1) in blocked:p[f]=face
        if not _faces or _faces[-1]!=face:_faces.append(face)
        del _faces[:-12]
        prior=(mark,face,mood)
