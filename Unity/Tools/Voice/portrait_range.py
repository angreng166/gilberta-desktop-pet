"""Rank StudioFaces for a reply. All inputs and results use zero-based preset IDs.

Before generation only the listener's situation is known. Once the actor has
spoken, her actual words supersede the prediction. No global conversation state.
"""
import re

from portrait_notes import SCENES, SPOKEN
from voice_act import CUES, KIND, literal


# Neutral alternatives for each tone, in order of preference. Other portraits in
# the parser's vocabulary need a matching scene, a spoken cue or a specific pose.
_USUAL = {
    '平静': (38, 37, 31, 43, 24, 42, 60), '倾听': (58, 60, 37, 57),
    '安慰': (57, 60, 58, 83), '问候': (61, 60, 29), '告别': (60, 61, 29),
    '介绍': (60, 61, 38), '感谢': (60, 61, 62, 25), '认同': (60, 61, 38),
    '解释': (38, 37, 43, 60, 58), '强调': (58, 38, 17, 19),
    '思考': (76, 78, 77, 58), '好奇': (47, 48, 71, 16),
    '惊讶': (66, 67, 73, 71), '愉快': (29, 61, 60, 30),
    '开心': (28, 29, 61, 30), '庆祝': (28, 27, 29, 30), '激动': (28, 27, 67, 30),
    '自信': (17, 60, 19), '得意': (22, 17, 14), '害羞': (59, 62, 25),
    '俏皮': (14, 30, 29, 15), '坏笑': (14, 15, 30), '玩笑': (15, 14, 30),
    '担心': (83, 57, 32), '担忧': (83, 16, 33), '苦恼': (33, 32, 83, 57),
    '难过': (51, 52, 57, 53), '伤心': (53, 51, 57, 32), '无奈': (32, 33, 51, 57),
    '道歉': (52, 57, 32, 58), '严肃': (58, 19, 9), '拒绝': (58, 32, 9, 19),
    '生气': (2, 4, 8), '恼怒': (4, 9, 8), '困倦': (36, 49, 44),
}
_POSES = {
    3:(59, 25), 4:(49, 44), 5:(30, 34), 7:(36, 50), 11:(59, 80),
    12:(52, 60, 62), 13:(27, 28), 24:(38, 58), 25:(38, 43),
    28:(37, 42, 31), 29:(38, 43), 31:(43, 38), 35:(9, 4, 32, 58),
    37:(49, 44), 38:(17, 38), 40:(61, 60), 41:(61, 29), 49:(17, 22, 2),
    59:(47, 62, 28), 62:(30, 14, 34), 65:(46, 82, 33), 68:(83, 58, 2),
    72:(47, 16), 82:(60, 17, 61), 99:(29, 28, 22), 102:(16, 58, 38),
    105:(60, 62, 29), 114:(32, 59, 33), 117:(57, 83, 31, 60),
    124:(76, 77), 136:(59, 25), 139:(31, 42, 38), 142:(52, 60, 62),
    144:(38, 43), 147:(14, 25, 60), 148:(60, 61, 17), 149:(9, 32, 4),
    150:(78, 38), 152:(37, 38), 154:(38, 43), 175:(59, 48, 77),
    178:(76, 78, 77), 208:(60, 17, 58), 222:(27, 28, 30), 223:(48, 47, 74),
    287:(57, 60, 83), 289:(60, 57, 25), 602:(59, 25, 62),
    605:(78, 76), 608:(61, 30, 14), 616:(34, 35, 30), 627:(37, 38, 43),
}
_SMILING = {5, 13, 62, 99, 222, 608, 616}
_BRIGHT = {14, 15, 22, 25, 27, 28, 29, 30, 34, 35, 59, 61, 62, 80, 81}
_INTENSE = {0, 5, 6, 7, 12, 27, 35, 40, 54, 55, 56, 65, 68, 69, 70, 79}
_SOFTER = {0:13, 5:4, 6:4, 7:4, 12:1, 27:28, 35:34, 40:39, 54:52,
           55:52, 56:52, 65:45, 68:66, 69:66, 70:66, 79:58}
_MILD = {1, 4, 9, 29, 31, 36, 39, 44, 46, 51, 52, 57, 60, 66, 71, 72}
_SELF = {0, 1, 2, 3, 5, 6, 7, 8, 9, 12, 13, 36, 39, 40, 45, 46, 50, 51,
         52, 53, 54, 55, 56, 64, 65, 75, 82}
# A request or a similar mood is insufficient evidence that she actually feels
# pain, threatens anyone, runs, etc. Require her reply to confirm the reading.
_EXPLICIT = {0, 1, 3, 5, 6, 7, 12, 13, 18, 20, 21, 23, 26, 39, 40, 41, 45, 46,
             50, 54, 55, 64, 65, 69, 70, 75, 79, 80, 81, 82}
_SITUATION = {18, 20, 21, 23, 26, 41, 79}
_NATURAL = {
    13:'吓了我一跳|好险|糟糕', 14:'暂时保密|不能告诉你|猜猜看',
    16:'得看仔细|看清楚|小心点', 19:'先别急|咱们慢慢理|一步一步来',
    24:'一共[有是]?\\d+|是\\d+|总共[有是]', 25:'我也想你|舍不得你',
    27:'我们赢啦|成功啦|终于等到了', 28:'祝贺你|恭喜呀|为你高兴|替你开心',
    29:'好心情|好开心呢|真不错|好呀', 30:'好可爱|真可爱|好萌',
    31:'你说吧|我听着呢|慢慢讲|继续讲', 33:'两难|好难选|哪个都想要',
    35:'笑死了|笑到停不下来|笑疯了', 37:'最开始|从前|先从.+说起',
    38:'举个例子|简单来说|意思就是|换句话说', 42:'我等你|不着急|慢慢来',
    43:'还有呢|除此之外|再补充|另外[，,]|再说一点', 44:'睡个好觉|明天见|做个美梦',
    47:'快告诉我|然后呢|接下来呢|接着呢|怎么回事呀', 48:'我有点没听明白|我没明白|我听糊涂了',
    49:'歇一歇|休息一下|放松一会', 52:'很抱歉|对不起|我错了',
    57:'辛苦你了|你一定很难受|我能理解|别自责|你受委屈了|我知道你很难过|让我心疼|我知道你伤心',
    58:'答应你|我保证|请记住|记得要|要紧的是|关键是', 59:'耳朵都红了|我害羞了|怪不好意思',
    60:'陪你|我在呢|我听你说|你能做到|你一定可以|加油|你可以的',
    61:'早上好|早安|晚上好|你好[呀啊哦]|欢迎你|见到你很高兴',
    62:'好温暖|暖乎乎|你真好|好贴心', 63:'平安就好|放心了|太好了.{0,3}没事|松了口气',
    66:'没想到|出乎意料|居然会', 68:'我震惊了|这也太离谱了|不可思议',
    71:'^咦', 72:'^诶|^哎呀.{0,2}忘了', 73:'我明白了|难怪|怪不得|原来如此',
    74:'不太对吧|我听错了|这就奇怪了', 76:'容我想想|我琢磨一下|我想一想',
    77:'我还记得|我记起来了|我想起来', 78:'要不试试|反过来想|也有可能',
    81:'我才没有吃醋', 83:'你没事吧|你怎么样|好点了吗|哪里不舒服|还疼吗|我担心的是你',
}
_VOICE = dict(CUES)
_SPEECH = {i: re.compile('|'.join(filter(None, (SPOKEN[i], _NATURAL.get(i),
                _VOICE[i].pattern if i in _VOICE else None)))) for i in KIND}
_PROMPTS = {i: re.compile(hints) for i, hints in SCENES.items()}
_QUOTED = re.compile('“[^”]*”|「[^」]*」|‘[^’]*’|"[^"]*"|《[^》]*》')
_CLAUSE = re.compile('[，,。；;！？!?…\\n]')
_NEGATED = re.compile('(?:别|不要|不用|不必|没有|没|不|并非|不许|不再|不想|不能|不会|不算|假装|以为|并不是|不要演)(?:再|那么|很|让|说|演|真的|我|你|觉得|是|要|去|能|被|装作){0,4}$')
_REPORT = re.compile('假如|假设|要是我|如果|比如说|例如|这个词|原话|才怪|(?:听|你|他|她|别人)(?:刚才)?说(?:过|的)?[：:]?我')
_CORRECTIONS = re.compile('更正一下|说错了[，,]|我是说|(?<!会不会)(?<!也许)(?<!可能)其实是|结果却|而是|改口[，,]')
_VETOES = (
    ('笑|开心|高兴|庆祝|恭喜', _BRIGHT | {60}),
    ('生气|发火|发怒|瞪|威胁', {2, 3, 4, 5, 6, 7, 8, 9, 79}),
    ('害怕|惊恐|吓|惊慌', {0, 1, 12, 13}), ('哭|伤心|难过|悲伤', {51, 52, 53, 54, 55, 56}),
    ('闭眼|闭上眼', {3, 50, 54, 75}), ('跑|赶路', {45, 64, 65}),
    ('痛|疼|受伤', {39, 40}), ('晕', {46, 82}), ('担心|担忧', {83}),
    ('惊讶|震惊', {66, 67, 68, 69, 70, 71, 72, 73, 74}),
    ('吃醋|傲娇', {80, 81}), ('战备|警戒|戒备', {26, 41}), ('困|睡觉', {36, 50}),
)
_BANS = [(re.compile('(?:别|不要|不用|不许|不必|不准)(?:你|再|给我|对我|装|表演|演|表现|得|太|这么|那么|出|一副){0,5}(?:'+words+')'), ids)
         for words, ids in _VETOES]


def _matches(cues, line, speaking):
    hits = {}
    for part in _CLAUSE.split(line):
        if not part or _REPORT.search(part):
            continue
        for i, pattern in cues.items():
            for m in pattern.finditer(part):
                left, right = part[:m.start()], part[m.end():]
                if _NEGATED.search(sem.intent_text(left).removesuffix('是不是')) or re.match('不起来|不了|才怪|不出来', right):
                    continue
                if speaking and i in _SELF:
                    if i == 39 and m[0] == '哎哟' and not re.search('疼|痛|撞|磕|摔', line):
                        continue
                    if (re.search('(?:你|他|她|大家|别人)(?:也|很|又|会|被|都|有点|可能|是不是|现在|还|真的|吓得|感觉|觉得|说){0,5}$', left)
                            or re.search('吗|是不是|会不会|怕你|担心你|别怕|不害怕', part)):
                        continue
                if speaking and i in _SITUATION and re.search('看不起你|鄙视你|瞧不起你|不屑于你|你就这点', part):
                    continue
                hits[i] = max(hits.get(i, 0), len(m[0]))
    return hits


def _compatible(i, k):
    if not k:
        return True
    if k in _SMILING:
        return i in _BRIGHT or i in (17, 60, 63, 67, 68, 69, 70)
    if k in (287, 289):
        return i in (25, 31, 42, 52, 57, 58, 60, 62, 63, 83)
    if k in (7, 4, 37):
        return i in (31, 36, 38, 42, 44, 49, 50, 60)
    if k == 65:
        return i in (32, 33, 46, 82, 83)
    if k in (178, 124, 605, 627, 152, 154, 144, 150, 29, 31, 24, 25):
        return i not in _INTENSE | {3, 34, 36, 39, 45, 46, 50, 64, 82}
    if k in (35, 149):
        return i not in {27, 28, 30, 34, 35, 50, 61, 62, 63}
    if k in (3, 11, 136, 602):
        return i not in _INTENSE | {2, 3, 6, 8, 18, 20, 21, 23, 26, 39, 41, 45, 64, 82}
    return True


_TONE = {
    '开心': {28, 29, 30, 61}, '兴奋': {27, 28, 34, 35, 67, 68},
    '温柔': {25, 44, 57, 60, 62}, '害羞': {25, 59, 80}, '平静': {19, 31, 37, 38, 42, 43},
    '严肃': {16, 19, 58}, '生气': {2, 4, 8, 9}, '无奈': {32, 33, 51},
    '惊讶': {66, 67, 71, 72, 73}, '难过': {51, 52, 53, 57},
}
_RESOLVED = re.compile('(?:已经|终于|现在|总算|后来)?(?:没事了|好了很多|平安到家|问题解决了|解决啦|不再难过|不难过了|找回来了|虚惊一场|不疼了|不晕了|不怕了)')
_HURT = re.compile('(?:我|家人|朋友|他|她|妈妈|爸爸|孩子|同学)?(?:现在|最近|一直|今天|刚才|又|很|有点|好|特别|真的|太|挺|非常|心里){0,4}(?:不舒服|受伤|头晕|头疼|肚子疼|疼得|摔疼|痛得|眩晕|天旋地转|受委屈|失眠|失恋|去世|走丢|好孤独|不开心|伤心|害怕|紧张|焦虑|好难受|想哭|心情很糟|睡不着|压力很大)')
_SUPPORT = {31, 42, 57, 58, 60, 83}
_NO_READING = re.compile('引用|朗读|只回答|只回复|什么意思|这个词|一字不|什么是|词语解释')
_DENIALS = {
    '生气|发火|发怒': {2, 3, 4, 5, 6, 7, 8, 9},
    '害怕|怕黑|怕|惊慌': {0, 1, 12, 13},
    '难过|伤心|失望|想哭': {51, 52, 53, 54, 55, 56},
    '担心|紧张': {83}, '头晕|晕': {46, 82}, '疼|痛': {39, 40}, '困|想睡': {36, 50},
}
_DENIED = [(re.compile('我(?:一点也|并|真的|其实|才|现在|一点都|已经|可|也)*(?:没(?:有)?|不(?:再|会|怎么|是)?)(?:那么|很|太|真的)?(?:'+words+')'), ids)
           for words, ids in _DENIALS.items()]
_SAD = re.compile('我(?:一点也|一点都|并|真的|现在|其实)?(?:没那么高兴|不开心|不高兴|高兴不起来|开心不起来)')
_OTHER = re.compile('(?:你|他|她)[^，。！？、,!?；;]{0,6}(?:疼|晕|痛|害怕|紧张|不舒服|受伤|难过|伤心|气炸了|生气了)')


def _context(user, scene):
    """Classify the listener's situation, with corrections and negation in scope."""
    import performance as p

    focus = p.focus_text(user)
    pending = p.pending_result(user) or p.tentative_result(user)
    if _RESOLVED.search(focus) and not pending:
        return 'resolved'
    if pending and not sem.own_reaction(user):
        return 'pending'
    # Asking about her feelings or acting out a part is different from
    # reporting one's own distress. Laughter can also mention an aching belly.
    if re.search('演一|表演|演出|扮演|做个.{0,4}表情|疼痛的表情', user):
        return ''
    if sem.own_reaction(user):return ''
    if scene.keys() & _SELF and not re.search('(?:^|[，,。])我(?:自己|本人|有点|真的|还|也)?(?:难过|伤心|不舒服|害怕|疼|头晕)', focus):
        return ''
    focus = re.sub('笑[到得]肚子疼|(?:没有|不再|不|没|并非)(?:很|太|那么|觉得)?(?:害怕|难过|伤心|失望|紧张|担心|生气|头晕|不舒服)', '', focus)
    focus = re.sub('(?:你|她|他)(?:也|还|会|一直|是不是|真的|很|有点)*(?:难过|伤心|害怕|头晕|担心|紧张)', '', focus)
    if re.search('(?:没有?|未)(?:被|能|能被)?录取|没考上|失望了|我哭了|我被欺负了|我(?:很|好|快|真的)?(?:气炸了|生气了)', focus):
        return 'hurt'
    if p.setback(focus) or any(not _NEGATED.search(focus[:m.start()]) for m in _HURT.finditer(focus)):
        return 'concern' if re.search('疼|晕|受伤|害怕|紧张|不舒服|担心|焦虑|没消息', focus) else 'hurt'
    return ''


def _evidence(user, line):
    blocked = set()
    for pattern, ids in _BANS:
        if pattern.search(sem.intent_text(user)):
            blocked.update(ids)
    scene = _matches(_PROMPTS, user, False)
    speech = _matches(_SPEECH, line, True)
    for pattern, ids in _DENIED:
        if pattern.search(line):
            blocked.update(ids)
            if not (speech.keys() & ((_SELF | {83}) - blocked)):
                speech[63] = 5
    if re.search('不开心|不高兴|没那么高兴|笑不出来|高兴不起来|不好笑|并不好玩|别庆祝|还没赢', line):
        blocked.update(_BRIGHT | {63})
    if re.search('(?:我|夸得|被你).{0,9}(?:不好意思|害羞|脸红|耳朵发烫|难为情)',line) and not re.search('不害羞|不脸红|别害羞|没有脸红|我没',line):
        speech[59] = 10
    if _SAD.search(line):
        speech[51] = 6
    if re.search('我没事', line):
        speech[63] = 5
    status = _context(user, scene)
    if status == 'resolved':
        blocked.update({51, 53, 54, 55, 56, 83})
        scene[63] = 6
    # A statement about the listener must not turn into the speaker's symptom,
    # even if an earlier stage happened to select the same facial family.
    support = bool(status in ('hurt', 'pending', 'concern') and not (speech.keys() & _SELF))
    if _OTHER.search(line) and not speech.keys() & _SELF and status != 'resolved':
        support = True
        scene[83 if re.search('吗|怎么|还好|担心', line) else 57] = 5
    if support and 59 in speech and re.search('夸我|被你|夸得|脸红|害羞',line) and status!='hurt':
        support=False
    if support:
        blocked.update(_BRIGHT | _INTENSE | {63, 18, 20, 21, 23})
        if status == 'hurt':
            scene[57] = max(3, scene.get(57, 0))
        if status in ('concern', 'pending'):
            scene[83] = max(5, scene.get(83, 0))
    return blocked, scene, speech, support, status == 'resolved'


import semantic_match as sem

@sem.scoped
def _rank(user, text, actions, beat, emotion, current, recent, tag='', endorsed=()):
    # Import lazily: the grammar builder also calls shortlist().
    import performance as p

    mood = (beat or '')[:2]
    if mood not in p.groups:
        mood = '平静'
    strength = (beat or '')[2:3]
    before = text is None
    user = _CORRECTIONS.split(_QUOTED.sub('', user or ''))[-1]
    line = _CORRECTIONS.split(_QUOTED.sub('', text or ''))[-1]
    neutral = (literal(user) or _NO_READING.search(user)
               or (text and not line.strip('。！？!?，, '))
               or re.search('假如我|假设我|如果我说|(?:他|她|你)说[：:]', line))
    if neutral:
        user = line = ''
    blocked, scene, speech, support, resolved = _evidence(user, line)
    tag = tag or (sem.context(user).tag if user else '')
    votes = {} if neutral else sem.evidence(user, line, tag, kind='face')[1]
    if not neutral:
        blocked.update(sem.excluded_portraits(user,tag) if tag in ('refuse','boundary','wish','correct','account','scare','progress','verify') else sem.banned_faces(user))
        if tag in ('ask','uncertain','failed','listen') and not resolved:
            blocked.update(sem._LIGHTFACE | {63,18,20,21,23})
        if sem.real_loss(user):blocked.update(sem.excluded_portraits(user,'failed'))
        if tag == 'relief' and not re.search('又|不过|但是|仍然|还是担心',line):
            blocked.update({0,1,12,13,51,53,54,55,56,83})
    if mood in ('开心','激动','庆祝') and re.search('恭喜|祝贺|真替你高兴|太棒啦|你做到了',line):
        # '逗你的' can introduce real good news. A congratulations
        # clause is not a cue to smirk at the listener.
        blocked.update((14,15))
    softened = set()
    if strength == '轻':
        for face in speech.keys() & _INTENSE - blocked:
            softer = _SOFTER[face]
            softened.add(softer)
            speech[softer] = max(speech.get(softer, 0), speech[face])
    usual = _USUAL[mood]
    pool = list(p.portraits(mood))
    # Spoken reactions can cross a grammar boundary (e.g. relief on a calm
    # beat). Do not expand the grammar before there is an actual reply.
    if not before:
        if neutral:
            pool = [38, 24, 37, 43]
            usual = tuple(pool)
        elif support:
            pool = [i for i in pool if i in _SUPPORT] + [83, 57, 58, 60, 31]
        else:
            pool.extend(i for i in speech if i in _SELF | _SUPPORT | _EXPLICIT
                        or i in (25, 44, 59, 61, 62, 63, 73, 76, 77, 78) or i == current)
            pool.extend(i for i,z in votes.items() if z>=.75 and (i in speech or sem._positive(sem.FACES[i].voice,line)))
            if resolved:
                pool.append(63)
            if blocked & _SELF and not any(i in _SUPPORT for i in pool):
                pool.extend((58, 60))
    history = tuple(recent or ())[-4:]
    # Resolve the cause of a reaction, not just an opening exclamation.
    contrast=set()
    if not neutral and not before and user and line and not re.search('不要|不想|别再|别拿|不要再|别开玩笑',user):
        for fid,scene_rx,reply_rx in (
            (4,'逗你|恶作剧|捉弄|整蛊','坏蛋|过分|讨厌|捣蛋|真坏'),
            (13,'糟了|弄错|错发|寄反|闯祸','没仔细|没核对|搞错|弄反|怎么办|糟糕'),
            (16,'仔细|观察|比对|辨认','纹路|细密|分叉|看清|仔细|细节'),
            (22,'答对|真厉害|真棒|难不倒','没给.{0,4}掉链子|小菜一碟|果然|当然|就说嘛'),
            (29,'刚出炉|早餐|好吃|点心|甜品','暖|香气|香喷喷|真好|美味'),
            (35,'反转|笑话|好笑|笑到','笑.{0,5}(直不起|肚子|停不下|眼泪)'),
            (49,'晒太阳|晒晒|放空|休息|歇会','窝在|放松|暖洋洋|舒舒服服|懒洋洋'),
            (58,'隐私|认真|保密|底线|承诺','会守|保密|不开玩笑|答应|郑重|保证'),
            (66,'猜错|没想到|原来是|其实是','原来是|竟然是|没想到'),
            (68,'冲没|地震|毁掉|坍塌|倒塌|震惊','惊讶|震惊|难以置信|不敢相信|不敢置信'),
            (77,'回想|回忆|还记得|想得起来','记不清|想想|回忆|依稀|想不起来'),
            (80,'嘴硬|不在意|口是心非','明明|我才没|才不是|才没有')):
            if (re.search(scene_rx,user) and re.search(reply_rx,line)
                and not re.search('并不|一点也不|不觉得|不是我|不应该|没有觉得',line)):
                contrast.add(fid)
        pool.extend(sorted(contrast))
    ranked = {}
    for i in dict.fromkeys(pool):
        if i not in KIND or i in blocked:
            continue
        direct, prompt = speech.get(i, 0), scene.get(i, 0)
        if i in contrast:direct,prompt=max(direct,1),max(prompt,1)
        vote = votes.get(i,0.)
        spoken = bool(not before and vote >= .73 and sem._positive(sem.FACES[i].voice,line))
        observed = vote >= .5 and sem._positive(sem.FACES[i].situation,user)
        if observed and not prompt:prompt=1
        if i in _EXPLICIT and not direct and not vote and not (before and prompt):continue
        if strength == '轻' and i in _INTENSE:
            continue
        if i in _SITUATION and not prompt and not re.search('欺负|欺凌|欺软怕硬|虚张声势|争吵|挑衅|诈骗|作弊|投机取巧|警戒|战备|掩护|防守|同伴|队友|坏人|伤害', user + line):
            continue
        if i in _EXPLICIT and not (prompt if before else direct or spoken):
            continue
        if i in (34, 35) and not (prompt or direct or spoken or 616 in actions):
            continue
        if i == 35 and not (direct or spoken or (before and prompt) or 616 in actions and strength == '强'):
            continue
        if i == 75 and not re.search('闭|合上眼|眼睛合上|合拢双眼|合眼',user if before else line):
            continue
        if i in (39, 40) and not (prompt or scene.get(40) or re.search('我.{0,3}(?:疼|痛|撞|磕|摔)|疼死我|磕到我', line)):
            continue
        if i in (46, 82) and not before and not spoken and not re.search('我.{0,5}晕|晕得我|我.{0,3}天旋地转', line):
            continue
        if not any(_compatible(i, k) for k in actions):
            continue
        pose = max((6 - _POSES[k].index(i) for k in actions if i in _POSES.get(k, ())), default=0)
        if not (vote or direct or prompt or pose or i in usual or i in _SUPPORT and support):
            continue
        # Evident speech > scene > tone/gesture. Recent choices decay from the
        # latest turn backwards. Never rotate away from an unambiguous reading.
        score = max(0, 10 - 2 * usual.index(i)) if i in usual else 0
        score += pose + 3 * (i in _TONE.get(emotion, ()))
        score += 7 * (strength == '强' and i in _INTENSE)
        score += 4 * (strength == '轻' and i in _MILD)
        if prompt:
            score += 22 + min(9, prompt)
        if direct:
            score += 65 + 3 * min(10, direct)
        if vote:
            score += (12 if direct else 17 if prompt else 27) * vote
            if spoken and not direct:
                score += 45*vote
                if observed and vote>=.85 and (i in (31,34,39,50,54,56,63,75) or i in sem._ANCHORS.get(tag,((),()))[1]):
                    score += 25
        if observed and spoken and vote>=.8 and i not in sem._LIGHTFACE|{24,37,38,43,57,58,61,83}:
            if i in _EXPLICIT or i==current or prompt and direct:
                score += 18*vote
        if i in (0,12,13,69,70) and spoken and observed and strength!='轻':
            # An interjection alone is ambiguous. Resolve its cause with the
            # listener's information and the line actually spoken.
            if i==0 and re.search('雷|巨响|爆竹|动静|轰|响声|突然.{0,6}声|声响|尖叫|砰|哐|炸响',user) and re.search('吓|惊魂|心.{0,5}嗓子',line):score+=20
            if i==12 and re.search('还在|没走|危险|身后|近在',user) and re.search('还没|还在|没走|发抖',line):score+=17
            if i==69 and re.search('惊喜|突然.{0,4}送',user) and re.search('哇|竟然|天啊|天哪|居然|惊喜',line):score+=24
            if i==70 and re.search('难以置信|不敢相信|像做梦|没听错|没看错|简直不相信',line):score+=23
        if i==61 and observed and spoken and re.search('初次|第一次|你好|早安|认识你|请多关照',user) and re.search('认识|你好|早安|请多关照',line):score+=20
        if observed and spoken and vote >= .755 and i in endorsed:
            # A suggestion is evidence, never an override. Independent evidence
            # in both the original message and this exact phrase is mandatory.
            score += (21 if i==endorsed[0] else 14) + (8 if endorsed.count(i)>1 else 0)
        if observed and spoken:
            # A resolved recollection and an explicit discrepancy have
            # stronger evidence than a vague memory or simply noticing.
            if i==72 and re.search('差点|险些|才想起|想起来|记起来|忘带|还没带',line) and re.search('忘|漏|少了|没带|没放|落下',user):score+=32
            if i==74 and re.search('矛盾|对不上|冲突|再确认|核实|核对|不一致',line) and re.search('又说|前后|两个版本|却说|后面|现在怎么|不一致',user):score+=31
            if i==27 and re.search('终于|等了.{0,5}久|如愿|总算|成真',line) and re.search('盼|等了|梦想|如愿',user):score+=20
        if i in (46,82) and spoken:
            dizzy=bool(re.search('天旋|整个.{0,4}转|眼前.{0,6}转|站不稳|好晕|晕得|晕死|剧烈眩晕',line))
            if dizzy or re.search('轻微|一点点|迷糊|发昏|晕乎|绕口令',line):
                score+=22 if (i==82)==dizzy else -9
        if i == current:
            score += 13 if direct else 6
        if not direct:
            score -= sum(w for n, w in zip(reversed(history), (18, 12, 7, 3)) if i == n)
        if i in softened:score+=22
        ranked[i] = score + (54 if i in contrast else 0)
    if ranked:
        return tuple(sorted(ranked, key=ranked.get, reverse=True))
    if before:
        return ()
    return tuple(i for i in (58, 38, 60) if i not in blocked and any(_compatible(i, k) for k in actions)) or (38,)


def shortlist(user, beat, actions=(), recent=(), limit=4):
    """Scene-appropriate grammar choices, always within the requested mood."""
    return _rank(user, None, tuple(actions or (0,)), beat, '', -1, recent)[:max(0, limit)]


def candidates(user, text, action, beat, emotion, current=-1, recent=()):
    """Return an ordered tuple for one spoken segment, most fitting first."""
    return _rank(user, text or '', (action,), beat, emotion, current, recent)


def choose(user, text, action, beat, emotion, current, recent=(), tag='', endorsed=()):
    return _rank(user, text or '', (action,), beat, emotion, current, recent, tag, endorsed)[0]
