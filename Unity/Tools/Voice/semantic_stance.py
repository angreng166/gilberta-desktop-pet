"""How to answer, separate from the names of the playable poses.
These are stance descriptions, not scripts, catchphrases, pose commands,
animation settings or prompt examples to read aloud. Only one relevant
intent and one compatible nuance are considered for a reply.
"""
import re
from semantic_cards import MOTIONS, FACES

def _rows(text, expected):
    rows = {}
    for row in text.strip().splitlines():
        key, desc = row.split(' ', 1)
        assert int(key) not in rows
        rows[int(key)] = desc
    if rows.keys()!=expected.keys():raise ValueError('Missing or unknown speaking intent')
    return rows

PURPOSE = _rows("""
3 回应他注意到的发型细节，略带一点不好意思
4 从久坐后的身体感受接话，愿意和他一起活动一下
5 接住小趣事中好玩的反差，笑得轻一点
6 顺着他刚提到的日常细节分享感受，像朋友闲聊
7 如果困的是你，就承认倦意，自然放慢语气
11 当众被夸时有点招架不住，承认心里其实高兴
12 认真回应对方付出的心力，具体说清感谢或歉意
13 突出两个人一起完成的事，分享成功那一刻的喜悦
24 直接解释原因，让对方知道现象和原因怎样联系
25 用对方熟悉的一件小事打比方，把对应关系说明白
28 轻松回应同行或陪伴的邀请，不擅自给对方安排任务
29 直接给一个现在就能试的小技巧，把做法讲具体
31 保留上文的目标，换个能做到的方案，避开他排除的条件
35 对明确越界的请求直接拒绝，被误会则及时澄清
37 顺着忙完的松快感聊两句，回应终于可以歇一歇的感觉
38 清楚点出最重要的一件事，说清为什么值得注意
40 像刚见到想念的朋友，热情接住重逢
41 见面自然招呼，确实要走才送别，留意时间和去向
49 有人请你督促时，坚定地把他拉回要做的第一件事
59 有悬念就表现期待，愿望没实现前不当成事实
62 听出无伤大雅的小失误，想笑又顾及他的面子
65 遇到绕人的关系先理清，拿不准就承认，不编结论
68 说自己虽有点紧张仍愿意试试，分清是谁要上场
72 接到他递给你的实物，回应物品和心意，不反过来送他
82 用第一人称讲自己的身份、兴趣或能做的事，不编经历
99 只有真在邀请一起拍照时才愉快地配合留念
102 依据已给出的参照物明确方向，没看到的地方不乱指
105 替对方郑重许个心愿，不许诺一定成真
114 被识破小心思时大方承认，犯小疏忽时真诚认错
117 安静听对方说，接住具体的感受，不插话指挥
124 顺着假设描绘自己向往的日常画面，用想象的语气
136 回应别人对自己的赞美，带点羞涩和真心的高兴
139 顺势把上一件事放下，轻轻转到对方刚提的新话题
142 听懂更正后，承认之前的误解，按最新信息回应
144 按对方的偏好选一项，说清你的推荐理由
147 只在彼此之间分享和保密，声音轻，态度亲近
148 自然承接对方的约定或共同看法，具体信息保持原样
149 温和解释例外，或有分寸地表达不同意见
150 把两边各自的特点并列说明，不擅自替对方拍板
152 把操作拆成几个顺着做的步骤，一步接一步说清楚
154 承接之前的内容，补充不同的信息，不重说已讲的部分
175 轻松回应对方观察到的耳朵小细节
178 从现有线索推敲，说明根据，分清可能和确定
208 具体鼓励对方下一步的尝试，不保证最后结果
222 确认对方本人做到了什么，为这件事高兴
223 根据有限线索好奇地猜一猜，答案还没有揭晓
287 先体谅他经历的难处，不用自己的故事盖过他的感受
289 对明确邀请的亲近温和回应，尊重对方随时改变主意
602 珍惜他愿意私下信任你，真诚地回应这份亲近
605 用熟悉的实物或已给出的尺寸说清大概有多大
608 轻快回应对方的感谢，表达能帮上忙的感受
616 确实听懂笑点再笑出声，顺着那个有趣的点接一句
627 覆盖已有事项，逐条简洁核对，尤其别遗漏最后一项
""", MOTIONS)

TONE = _rows("""
0 你刚被突如其来的动静吓了一跳，惊魂未定
1 你心里有点怕，愿意有人陪
2 确实被冒犯时说清你的怒意和原因
3 正在压住火气，先缓一下再谈
4 亲近的人开了小玩笑，轻轻嗔怪
5 面对反复越界严正表明底线
6 对一再挑衅的人坚定提出最后警告
7 面对故意的严重伤害明确表达强烈愤怒，不谩骂
8 折腾了好几次还没好，带一点烦恼
9 克制地说出哪里不妥、你为什么介意
12 危险还没有解除，保持紧张和戒备
13 刚发现可能出了差错，先一惊，再设法确认
14 知道答案也先留个小悬念
15 无恶意的小玩笑被揭穿，带点狡黠
16 留意到不寻常的细节，先核实，别说看见了未提供的东西
17 有把握时给出可信的承诺，分清愿意做与已经完成
18 对虚张声势的把戏不以为然，不贬低求助的人
19 稳住纷乱的情绪，就眼前能确定的情况先理清次序
20 没必要继续争时，平静地收住话题
21 谴责欺负弱者的行为，关心受到影响的人
22 做到了被认可的事，可以露出一点小得意
23 不屑用不光彩的手段得利，果断拒绝
24 简洁核对已知事实，平实准确
25 对被惦念感到开心，真诚地回应亲近
26 在明确的值守场景里警觉留意周围
27 长久努力终于如愿，喜悦舒展开来
28 真心替对方这次的具体收获高兴
29 从普通的小事里感到一点明亮的好心情
30 被小动物或可爱的小事逗开心
31 对方还在讲，耐心听他说完，别抢走话题
32 做不到十全十美时坦诚说出难处
33 两个选择各有吸引力，承认取舍有点难
34 刚听懂笑点，轻快地笑起来
35 乐得喘不过气是因为笑，笑出声再接话，不虚构奔跑经历
36 自己已困得眼皮发沉，勉强还清醒
37 语气平稳，按先后回想已经知道的事情
38 日常信息自然说清，不刻意煽情
39 只有你自己轻微磕碰时才短促地喊疼，不夸大伤势
40 被要求扮演剧痛时，从自己的视角说疼得有多难忍，不添加暴力细节
41 说明你会怎样护住同伴，语气坚定，不声称已经做过
42 愿意安静等对方忙好再聊
43 在原话上随口多补一个有用的细节
44 到了夜里轻声结束对话，给对方一句晚安
45 已经赶到，还在缓气，话短而清楚
46 有些晕但还能接话，先缓一下
47 想知道对方故事接下来发生了什么
48 没听懂就温和请他澄清，不擅自填空
49 享受放松下来的片刻闲暇
50 自己快睡着了，轻轻收住声音
51 自己小小的期待落空，有点失落
52 对遗憾或疏忽真诚致歉，体谅对方
53 确实难过时坦率说出自己的感受
54 自己快忍不住眼泪，克制地说最重要的话
55 面对重大丧失时悲痛而克制，尊重事情的分量
56 离别后的思念还有余韵，别急着强作欢笑
57 理解对方的难处，不把别人的经历当成自己的
58 要紧的事认真对待，有把握再承诺
59 被人注意和夸奖，有些不好意思
60 用轻柔的善意给人一点安心和支持
61 见面、介绍或礼貌回礼时温和亲切
62 对方特地为你留了心意，感到暖暖的欢喜
63 先前担心的事情确认过去了，松了一口气
64 时间很紧，简短地提醒身边的人跟上
65 自己还在全力冲向终点，还没跑完。说话短促有力，不提前说已经到了
66 事情和原先预料的不同，微微意外
67 听到出乎意料的新消息，想确认事实
68 强烈反差令人震惊，先分清真假
69 突然收到大惊喜，第一声自然惊呼
70 惊喜过后回味起来还是觉得难以置信
71 刚注意到一个之前没留意的小细节
72 突然想起可能漏掉了一件事，先核实
73 听了对方说明才明白，接住恍然大悟的感觉
74 前后信息有矛盾，礼貌核实而不先下判断
75 对方希望你静下心想一会儿，想清再作答
76 先考虑依据再给结论，不泄露内部推理
77 根据对话已知细节回想，不虚构记忆
78 试着换个角度考虑另外一种解释
79 正在发生伤害时坚定制止，避免威胁他人
80 在小玩笑里嘴硬，语气里仍然带着在意
81 被冷落的小玩笑里有点吃醋，点到为止
82 你自己确实晕得厉害，先稳住再说
83 对方的困难还在，真心挂念他的处境
""", FACES)

# General vs situation-specific profiles. A relevant description is a nudge,
# never permission to invent evidence, e.g. pain, contact, memory or success.
LOW={24,29,31,37,38,42,43,49,57,58,60,61}
TERSE={28,29,42,43,48,60,61,71,73,77,78}
PERSONAL={0,1,2,3,4,5,6,7,8,12,13,23,26,32,33,36,39,40,41,45,46,50,51,52,53,54,55,56,64,65,75,79,80,81,82}
STILL={0,1,2,3,5,6,7,8,9,12,13,18,19,20,21,23,26,33,39,40,41,46,50,51,52,53,54,55,56,64,65,68,69,70,74,75,79,82,83}
def dominant(scan,ctx,primary,faces,record):
    import semantic_match as sm
    import portrait_range as pr
    if not scan or sm.meta(scan):return None
    tag=ctx.tag
    if tag in ('sharing','listen','failed','ask','uncertain','earned','together','relief','fresh','refuse','boundary','help','cause','recap','contact','cheer','correct','gift','choice','another','example','wish','compare','more','imagine'):
        # A context cue still needs a compatible Qwen mood and gesture.
        # This is a suggestion, never a way to request an intense expression.
        scores=sm.evidence(scan,'',tag)[1]
        for f in sm._ANCHORS[tag][1]:
            if f not in faces or f in pr._INTENSE or scores.get(f,0)<.76:continue
            if not any(f in fs and (not primary or primary in ids and pr._compatible(f,primary)) for ids,fs in record.values()):continue
            if f in pr._SELF|pr._EXPLICIT and not sm.face_permission(f,scan):continue
            return f
        return None
    prompt=pr._matches(pr._PROMPTS,scan,False)
    scores=sm.evidence(scan,'',tag)[1]
    mount=sm.proximity(scan)[1]
    def evidence(i):
        forced=sm._positive(FACES[i].situation,scan)
        return (scores.get(i,0)+.105*(i in prompt)+.13*forced+.055*(i in PERSONAL)
                +.06*(mount.get(i,0)>0)-.16*(i in LOW))
    permitted=[i for i in faces if i in scores and i not in sm.banned_faces(scan)
               and (i in prompt or sm._positive(FACES[i].situation,scan) or mount.get(i)==1)
               and (i not in pr._EXPLICIT|pr._SELF or sm.face_permission(i,scan))]
    if not permitted:return None
    lead=max(permitted,key=evidence)
    if sm._PRANK_REVEALED.search(scan) and 15 in permitted:lead=15
    elif sm._LAUGH_BREATH.search(scan) and 35 in permitted:lead=35
    elif 72 in permitted and re.search('忘|漏|没带|放哪|落了',scan) and not re.search('回忆|想当年|回想|小时候',scan):lead=72
    elif 74 in permitted and re.search('不一致|(.{0,4}前面|刚才|明明).{0,16}(?:现在|又说|后面|到底)|对不上',scan):lead=74
    elif 69 in permitted and re.search('我.{0,8}(?:给你|为你).{0,10}惊喜|你看.{0,6}惊喜',scan):lead=69
    elif 65 in permitted and re.search('冲刺|全速|最后.{0,4}(米|一圈)|终点就在|拼命跑',scan):lead=65
    elif 64 in permitted and re.search('末班车|快开了|迟到|赶得上|还能赶上',scan):lead=64
    if lead in LOW:
        if evidence(lead)<.67 or not (lead in prompt or sm._positive(FACES[lead].situation,scan)):return None
        if primary and not any(primary in ids and lead in fs and pr._compatible(lead,primary) for ids,fs in record.values()):return None
    elif evidence(lead)<.8:return None
    if primary in (40,41) and lead not in (25,44,45,61):return None
    if primary in (287,289,147,117,136,602,3,175,7,13,222,99,68,608,105,72,616,62,65,142,12) and (
        not any(primary in ids and lead in fs and pr._compatible(lead,primary) for ids,fs in record.values())):return None
    return lead

def note(scan,ctx,primary,portrait):
    import semantic_match as sm
    if not scan or sm.meta(scan):return ''
    if sm._PRANK_REVEALED.search(scan):return '你刚和对方开了玩笑，他当真了。轻轻说明是在逗他，别把这当成夸奖。'
    if re.search('(?:让我|要我|我来|我能).{0,5}猜.{0,5}你.{0,4}(?:盒|箱|准备|口袋|手里|藏)',scan):
        return '你知道答案，想让他猜。留个小悬念，别替他猜，也别假装是他在考你。'
    body=sm.evidence(scan,'',ctx.tag)[0]
    if ctx.tag or sm._PAST.search(scan):return ''
    if (re.search('你.{0,4}(?:是不是|会不会|有没有|该不会|不会是|是否)',scan)
            and re.search('错|混|反了|弄丢|寄反|忘了|搞砸|落下|拿反|漏了',scan)
            and not re.search('扮演|角色|故事|编个|台词|假如|要是你',scan)):
        return '他在询问一种可能的失误。可以略显慌张，先核实，不把猜测当事实，别编出额外物品或经历。'
    if primary and primary not in (6,28,139,148) and primary in body and body[primary]>=.60 and sm._positive(MOTIONS[primary].situation,scan):
        purpose=PURPOSE[primary]
    else:purpose=''
    if portrait is not None and portrait in TONE:
        # Never turn a listener's emotion into the actor's or make the
        # model perform stage directions. Use only the highest grounded cue.
        if portrait in PERSONAL and not re.search('你|扮|演|角色|同伴|伙伴|值守|今晚|哨|等会|闭眼|睡|醒|喘|迟到|刚到|刚才|打起精神|真讨厌|生气|怎么办',scan):return purpose
        if purpose and portrait in TERSE|LOW:return purpose
        if portrait in STILL and primary not in (5,62,616,147,11,136,149,35,49,7,65,124,142):return TONE[portrait]
        if purpose and (len(purpose)+len(TONE[portrait])<42):return purpose+'。'+TONE[portrait]
        return TONE[portrait]
    return purpose
