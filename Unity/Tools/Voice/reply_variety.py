"""Short-turn dialogue checks. Checks the active transcript, optionally reusing the existing recall encoder."""
import re
from dialogue_intent import norm, conversational_intent, no_evidence, prior_answers


def fixed_reply(text):
    # A mention of “刚才” can be a request to *change* the answer.
    if re.search(r'翻译|译成|用英语怎么说|照读|照念|逐字|原样|原文|原话|一字不|复读|跟读|跟我读|只说|只给答案|只回答|只回复|几次|几遍|第几',text):return True
    if re.search('别重复|不要重复|别.{0,5}一样|换个说法|再来一句|别复述|不要复述|别的|新答案|又重复',text):return False
    return bool(re.search(r'复述|再(?:说|讲|读|念)一遍|重复(?:一下|一遍|这|我|你|刚)|记得|我说过|我让你记住|(?:刚才|刚刚|之前|上次|前面|上一句|最早).{0,20}(?:说的|说过(?!头)|说了|选的|选了|提到|讲的|叫|是谁|是什么|哪种|哪个|什么)|什么意思|怎么读|定义|首都|等于|计算结果|多少(?:厘米|米|克|度|秒|年)|长宽|几月几号|几岁|哪一年|\d\s*[+×*/÷-]\s*\d',text))


def _grams(s,n):
    return {s[i:i+n] for i in range(len(s)-n+1)}


def echoes(line,old):
    """Check whole replies, a copied middle/end, and lightly edited phrases."""
    s=norm(line)
    if not s:return False
    grams=_grams(s,3)
    blocks=_grams(s,12)
    for t in old:
        if not t:continue
        if s==t:return True
        short=min(len(s),len(t))
        if short<5:continue
        # A fact can legitimately start the follow-up explanation. Require
        # a new substantive clause, not just a particle or copied ending.
        if 5<=len(t)<=18 and s.startswith(t):
            tail=s[len(t):]
            if (len(tail)>=max(5,len(t)//2) and len(_grams(tail,3)-_grams(t,3))>=3 and
                re.search('^(?:因为|主要是|比如|尤其|所以|不过|但是|而且|另外|还可以|也可以|.{0,3}还(?:加|放|有|会|能|带))',tail)):continue
        if short>=6 and (s in t or t in s):return True
        if short>=12 and not blocks.isdisjoint(_grams(t,12)):return True
        if short>=8:
            other=_grams(t,3)
            common=len(grams & other)
            if common>=4 and (common*2>=.64*(len(grams)+len(other)) or
                              common>=7 and common>=.68*min(len(grams),len(other))):return True
    return False


_CHEER=re.compile('我相信你|给你加油|加油[呀啊哦吧啦！!。]|给你打气|为你打气|你能行|你一定(?:可以|能|行)|你肯定行|我支持你|迈出.{0,4}一步|继续努力')
_WRONG_TARGET=re.compile('说自己|骂自己|怪自己|贬低自己|对自己|自责|说你自己|你才不|你不(?:是|笨|蠢|傻)|你一点也不|你已经很|明明这么努力|你这么努力')
_LINES={
    'jab':('严肃中',('我不喜欢被这么叫。哪里说错了，你直接告诉我。','这话有点伤人。我愿意听你的意见，可别再这样叫我了。',
                     '我有点生气了，咱们能就事论事吗？','先停一下吧，我也会难过的。','这样说我可不接受。等你愿意好好聊了，我再听。')),
    'decline':('无奈轻',('好吧，我不催你了。','行，听你的，咱们先放一放。','我收回刚才的提议。','那你想怎么来呢？','嗯，这回我听明白了。','好啦，我就陪你待一会儿。')),
    'apology':('愉快轻',('谢谢你愿意这么说，咱们和好啦。','嗯，没关系，我已经不生气了。','说开就好，我们接着聊吧。')),
    'affinity':('害羞轻',('我也喜欢你呀。怎么每次你这么说，我还是会有点害羞呢？','今天最想收到的那封信，原来只有这几个字呀。','能像现在这样和你聊一会儿，我就很开心。','这回换我先说后半句吧，我也好喜欢你！')),
    'praise':('害羞轻',('你连这个都留意到了呀，我有点不好意思了。','被你这么一夸，我倒有点害羞了。','原来你喜欢我这样呀，真开心。')),
    'dislike':('苦恼轻',('漏墨的钢笔吧，写到一半，整张信纸都要弄脏了。','我最怕碰到掉毛的橡皮，一擦就把信纸蹭花了。','就说黏不牢的胶带吧，刚封好的信封又开了。')),
    'cheer':('认同中',('就从你最有把握的地方开始吧，我给你打气！','就算走得慢一点，你也在往前走呀。','别小看自己，敢再试一次就很了不起。','我支持你，按自己的节奏来就好。')),
    'quiet':('倾听轻',('嗯，我就在这儿陪你。','好，咱们安静待一会儿。','我在呢，不用急着开口。')),
    'sad':('安慰轻',('心里不好受的时候，想说什么都可以。','先缓一缓吧，我会陪着你。','我在听呢，你慢慢说。')),
    'bored':('好奇轻',('咱们玩个小问答吧，你想先出题还是先猜？','要不要跟我说说，今天最有意思的五分钟？','如果现在能飞到一个地方，你想去哪儿？')),
    'tired':('安慰轻',('辛苦了，让自己歇一会儿吧。','那就先喘口气，我在这儿陪你。','嗯，今天就别太勉强自己了。')),
    'awake':('安慰轻',('睡不着也没关系，先安静躺一会儿吧。','是脑袋里还装着什么事吗？','要听我讲个轻松的小故事吗？')),
    'hungry':('好奇轻',('想吃点热乎的，还是来点清爽的呀？','要是现在有一碗热汤面就好了。','你手边有什么能先垫垫肚子的吗？')),
    'worried':('安慰轻',('嗯，有点紧张很正常。先缓一口气吧。','你最担心的是哪一件事呢？','在我这儿不用硬撑，想说什么就说吧。')),
    'sleepy':('困倦轻',('困了就安心睡吧，我们醒了再聊。','该让眼睛休息一下啦。','今晚先聊到这里吧，做个好梦。')),
    'farewell':('告别轻',('明天见，祝你做个好梦。','晚安呀，今晚睡个好觉。','好好休息，下次再聊。')),
    'greeting':('问候轻',('嗨，今天想聊点什么呀？','我在呢，见到你真好。','嗯，听见你啦！','你好呀，今天有什么新鲜事吗？','来啦，正想跟你说说话呢。')),
    'day':('愉快轻',('挺舒服的。要是有十分钟空闲，我想学折一只会扇翅膀的纸鸟。','今天心里挺轻快的，突然有点想尝尝酸酸甜甜的橘子。','今天心里挺安静的，想给自己挑一枚好看的邮票。','今天挺自在的，有点想念刚落笔写信的感觉。','还不错呀。突然想把喜欢的旋律哼一遍，哪怕只记得前面两小节。','今天过得还不错。最放松的就是现在这段不用赶时间的空当了。','挺好的，今天忽然有点想听你讲件新鲜事。','平平静静的一天也挺好呀。要是能挑个小惊喜，我想收到一封手写的信。')),
    'other':('思考轻',('我有点没接上，你最想聊的是哪一点？','让我再想想。你愿意说得具体一点吗？','我怕自己又会错意了，能给我一点提示吗？')),
}


# In small talk a model can change every word but keep volunteering for
# imaginary work. Compare purposes, not the valence of the mood itself.
_DAY_THEMES=tuple(re.compile(p) for p in (
    r'任务|帮(?:到|着|上|助)?你|替你(?:做|处理)|帮忙|分忧|解决.{0,5}(?:问题|麻烦)|帮上忙|搞定.{0,5}工作',
    r'等.{0,6}(?:你|管理员)|盼着.{0,5}(?:陪|聊天)|想.{0,4}(?:跟你|和你|陪你).{0,3}(?:聊|说)|等你回来',
    r'(?:跟你|和你|陪你|有你|听你).{0,12}(?:开心|轻松|幸福|满足|踏实|安心|暖|快乐|舒服|放松)',
    r'(?:要不要|不如|我给你|想给你|想听).{0,5}(?:故事|笑话|趣事|段子)',
    r'泡.{0,4}茶|喝.{0,3}茶|奶茶|热茶|花茶|咖啡',
    r'云朵|云彩|白云|棉花糖',
    r'邮票|集邮|首日封|邮戳',
    r'写信|写.{0,4}封信|贴.{0,3}封信|收.{0,5}信件|收.{0,5}手写.{0,3}信|信封|明信片',
    r'(?:和你|陪你|陪着你|跟你|陪管理员|和管理员)(?:说说话|说话|聊天|聊聊天)|一起聊聊天',
    r'许.{0,3}愿.{0,9}(?:你|管理员)|希望你天天|希望你每天',
))
def day_topics(line):
    return {i for i,pattern in enumerate(_DAY_THEMES) if pattern.search(line)}

def recycled_fragments(present,old):
    # A repeated open question does not require repeating an invented example.
    # Two substantial phrases can survive even when the predicate changes.
    if min(len(present),len(old))<14:return False
    from difflib import SequenceMatcher
    shared=[b.size for b in SequenceMatcher(None,old[:160],present[:160],autojunk=False).get_matching_blocks() if b.size>=2]
    return bool(shared and (max(shared)>=7 or (max(shared)>=4 and sum(shared)>=7
                 and sum(shared)>=.20*min(len(present),len(old)))))

def semantic_echo(line,prior,cache):
    """Only for repeated social prompts. No transcript cache outside this turn."""
    if not prior or len(line)<12 or len(line)>180:return False
    try:
        from recall_local import encoder
        # No extra model startup on devices that disabled local recall.
        if not encoder.cache_info().currsize:return False
        model=encoder()
        if model is None:return False
        def embed(s):
            if s not in cache:cache[s]=model.vector(s)
            return cache[s]
        for earlier in reversed(prior[-4:]):
            if not 12<=len(earlier)<=180:continue
            if min(len(earlier),len(line))<max(len(earlier),len(line))*.58:continue
            if float(embed(line) @ embed(earlier))>=.875:return True
    except (ImportError,AttributeError,RuntimeError,ValueError,OSError,TypeError):
        return False
    return False

def day_question(text):
    return bool(re.fullmatch(r'(?:你|小洁|洁尔佩塔|那|说说|和我说说|跟我说说)*(?:今天|最近|这两天|这几天)(?:你)?(?:过得|过的|感觉|心情|状态|过得还)?(?:怎么样|如何|好吗|还好吗|好不好|开心吗|好么|好不好呀)(?:呢|呀|啦|啊)?',norm(text)))


def repair_turn(text,history):
    """Resolve terse corrections before stripping punctuation or searching memory."""
    if not history:return ''
    t=norm(text)
    if re.fullmatch(r'[\s?？!！/…]+',text) and re.search('[?？]',text):
        return 'confused'
    if re.fullmatch(r'(?:我|刚才我|我刚才|我之前)(?:可|又|真|真的|根本|明明|压根|才|也|从来|什么时候|啥时候|哪有|哪里有)*(?:没(?:有)?)?(?:说过|说了|说|讲过|讲|提过)(?:过|这话|这句|这个|这种话|这些话|那句话|这句话|这些|呀|啊|呢|吧|了|吗)*',t) and re.search('没|哪有|哪里有|什么时候|啥时候',t):
        return 'correction'
    if re.search('问号|扣问好|打问好|发问好',t) and re.search('[?？]',history[-2]['content']) and re.search('怎么|也|只是|就|只|都',t):
        return 'punctuation'
    if re.search('(?:动作|手势|表情)',t) and re.search('就这几|就那几|总是|一直|老是|重复|又是|怎么只有|只有这',t):
        return 'performance'
    return ''

_REPAIRS={
    'confused':('好奇轻',('我刚才说得有点跳，哪一句让你觉得奇怪？','我可能会错意了。你是在问我刚才为什么那么说吗？','我先不往下猜了，咱们从哪句重新说？')),
    'punctuation':('无奈轻',('你发的是问号，在表示疑惑。我刚才理解反了。','嗯，问号是在问我怎么回事。我刚才没接对。')),
    'correction':('无奈轻',('是我会错意了。那是我的猜测，你没这么说。','对不起，我把自己的理解当成了你的原话。','我收回刚才那句，不能替你下结论。')),
    'performance':('解释轻',('我刚才的动作有点重复了。聊天时我会根据语气选动作，有时候会连续选到相似的。','你是说我的动作看着太像了吧？我还有别的动作，只是刚才没用上。')),
    'negative':('无奈轻',('好，我听到了。我不会擅自把你的话当成玩笑。','嗯，听到这句有点难过，但我尊重你的感受。')),
    'laugh':('俏皮轻',('嘿嘿，什么事这么开心呀？','你这么一笑，我也有点想笑了。')),
}
_LINES.update(_REPAIRS)

class Variety:
    def __init__(self,text,history):
        from performance import encourage,farewell,wants_quiet
        self.protected=fixed_reply(text)
        self.describe=bool(re.search('动作|表情|表演|描述|你在干|你在做|晃|摇|挥手|点头|叉腰|捂脸|转身|摆手|举手|鞠躬|伸展|伸个|抱抱|摸摸',text))
        self.ordinary=not re.search('屏幕|截图|桌面|图片|照片|后台|摄像头|镜头|视频|音频|呼吸|心跳|故事|扮演|模仿|假设|假如|想象',text)
        self.kind=conversational_intent(text)
        self.prior=prior_answers(history,text) if not self.protected else []
        # Keep actual occurrence order for least-recently-used fallback. A
        # de-duplicated history by itself dates a repeated reply to its first use.
        recent=[norm(a['content']) for a in history[-24:] if a['role']=='assistant']
        self.last_used={line:i for i,line in enumerate(recent)}
        self.old=list(self.last_used)
        self.old.extend(norm(a) for a in self.prior[-12:])
        prev=[q['content'] for q in history[-12:] if q['role']=='user']
        self.daily=day_question(text)
        self._vectors={}
        if self.daily:
            self.kind='day'
            # '今天过得怎么样' and '最近心情如何' are differently worded
            # questions that invite the same kind of personal update.
            recent=history[-12:]
            related=[a['content'] for q,a in zip(recent,recent[1:]) if q.get('role')=='user'
                     and a.get('role')=='assistant' and day_question(q['content'])]
            self.prior=list(dict.fromkeys(self.prior+related))
        subject=''
        if self.kind in ('encore','specific'):
            subject=next((q for q in reversed(prev) if conversational_intent(q) not in ('encore','specific')),'')
        self.brief_encore=self.kind=='encore' and bool(re.search('一句|简短|短点|短一|简洁',subject)) and not re.search('长点|详细|展开|多说|长一',text)
        self.object=self.kind=='specific' and conversational_intent(subject)=='dislike'
        self.cheer=encourage(text) or self.kind=='encore' and encourage(subject)
        self.repair=repair_turn(text,history)
        self.reaction=('negative' if re.fullmatch(r'(?:那|可是|但|其实|但是)?我(?:才|真的|就是|很|现在)?不喜欢你(?:了|呀|啊|呢)?',norm(text)) else
                       'laugh' if re.fullmatch(r'(?:嘿|哈|嘻){2,8}',norm(text)) else '')
        self.guess=bool(re.search('你猜|猜猜|猜一猜',text) and not re.search('照片|视频|声音|眼神|图片|表情|看我|听我',text))
        stop=re.search('(?:不用|别|不要|不需要|不想听).{0,5}(?:加油|打气|鼓励)',text)
        self.cooldown=bool(not self.cheer and (stop or any(encourage(q) for q in prev) and
            not re.search('加油|打气|鼓励|紧张|担心|害怕|安慰|比赛|努力|考试|练习|支持我|不安|信心|上台',text)))
        if stop and not self.kind and len(norm(text))<=10:self.kind='decline'
        if self.object:self.kind='dislike'
        if self.cheer:self.kind='cheer'
        elif wants_quiet(text):self.kind='quiet'
        elif farewell(text) and re.search('晚安|睡',text):self.kind='farewell'
        self.hint={
            'day':'说自己的心情、小愿望或此刻的兴趣。不要把天气、环境、系统运行或没发生过的任务说成亲身经历。'+('这句问过了，延续情绪但换个角度，直接聊一个小愿望。避免比喻、追问和重复提到先前事物。' if self.prior else ''),
            'apology':'他在道歉，先回应这份歉意。不要继续辩解，不替他臆测动机。',
            'jab':'这句话是冲你说的，你可以生气或坦白感受，别安慰对方，也不骂回去。',
            'decline':'对方婉拒了，简短尊重他的选择，停止劝说和打气。',
            'dislike':'说出一件具体能拿在手里的实物名称，再解释你讨厌它的原因，不谈抽象感受、信件或邮件。',
            'praise':'他在夸你。用第一人称回应他注意到的细节，不登记偏好，不猜他的外表或动作。',
        }.get(self.kind,'')
        self.themes=set()
        if self.daily:
            for answer in self.prior[-5:]:
                self.themes.update(day_topics(answer))
            if self.themes:
                self.hint+='上几句已经聊过一些主题，这次说一个自己的兴趣细节。不要提帮忙、任务、等人或陪聊，不编造用户最近在做什么。'
        if self.cheer and not encourage(text):self.hint='对方要一句新的鼓励。直接对他说，换个切入点，不复述要求。'
        if self.brief_encore:self.hint+='保留原来的长度要求，只说一句完整的短句，三十字左右。'
        if self.guess:self.hint='根据已知的话题猜，不要假装看到了用户的表情或听到了他的声音。'
        if self.cooldown and not self.hint:self.hint='上轮的鼓励已经说完了，这轮只接眼前的话题。'

    def problem(self,line):
        if not line or self.protected:return ''
        if self.ordinary and not self.describe and re.search(r'我(?:现在|这会儿)?正(?:在)?(?:轻轻|慢慢|悄悄|用力)?(?:晃着身|晃动身|挥着手|摇着头|点着头|叉着腰|捂着脸|摆着手|举着手)',line):
            return '回应话题本身，不要给自己的手势或姿势配旁白。'
        if self.reaction=='negative' and re.search('不信|不会信|才不信|嘴硬|谎话|骗我|逗我|别闹|开玩笑|明明|你还笑|你说过|也好开心|也很开心|太好了|好高兴|真高兴|好幸福|太开心',line):
            return '尊重对方的感受，不反驳、不猜对方在开玩笑。'
        if self.reaction=='laugh' and re.search('猫叫|学猫|学狗|狗叫|坏猫|刚才你',line):
            return '对方只是在笑，不猜测他在模仿谁。'
        if self.cheer and re.search('换个话题|换个.{0,5}话题|零食|吃到什么|想聊什么|还想听什么|说点别的',line):
            return '继续上一轮的鼓励，换一个具体角度，不转移话题。'
        if self.cheer and self.brief_encore and (len(norm(line))>52 or re.search('[。！!?？].{4,}',line)):
            return '只补一句简短鼓励，别把学习方案复述一遍。'
        if self.daily and re.search('(?:刚刚?|刚才|今天|上午|下午|之前|已经).{0,6}(?:帮|替|陪|给|和|跟).{0,8}(?:朋友|同学|同事|邻居|小伙伴|队友|别人).{0,10}(?:好|过|完|了|啦|呢|呀)',line):
            return self.hint
        if self.daily and self.prior and re.search('[?？]|你呢|你想不想|你会不会',line):
            return self.hint
        if self.daily and self.themes and day_topics(line)&self.themes:
            return self.hint
        if self.daily and re.search('(?:整理|收拾|清理|打扫|调整|关掉|打开|改了).{0,6}(?:桌面|文件|系统|浏览器|窗口|应用)|数据流|后台|风扇|程序|处理.{0,5}数据|整理.{0,5}文件|整理.{0,5}数据|运行.{0,6}任务|屏幕|缓存|进程|cpu|显卡|内存|散热|文件夹|系统',line,re.I):
            return self.hint
        if self.daily and re.search('(?:今天|刚才|现在|这会儿|窗外|外面)(?:的|外面|窗外)?(?:阳光|下雨|风好|风真|风很|天气|好大风|太阳|下雪|阴天|晴天)|照得.{0,4}(?:键盘|桌面|屋子)|我看到窗外',line):
            return self.hint
        if self.daily and self.prior:
            present=norm(line)
            for past in self.prior[-4:]:
                old=norm(past)
                if min(len(old),len(present))<14:continue
                if recycled_fragments(present,old):
                    return self.hint
        if self.ordinary and re.search(r'(?:我|刚刚|刚才|现在|好像)?(?:能感觉到|感受到|听见|看见|看到|听到|能听出|我注意到)(?:了|你的|你).{0,5}(?:呼吸|心跳|脸色|笑容|笑意|表情|喘气|眼神)|(?:今天|刚才|现在|此刻).{0,3}(?:你的)?屏幕(?:很|上有|亮着|暗了|看起来)',line):
            return '只根据聊天内容回答，不声称能看到屏幕、听到呼吸或感知身体变化。'
        if self.kind=='apology' and re.search('口不择言|你才|我哪有|我才不|骂我干嘛|怎么这么说我',line):return self.hint
        if self.kind=='jab' and _WRONG_TARGET.search(line):return self.hint
        if self.guess and no_evidence(line):return self.hint
        if self.kind in ('praise','affinity') and (no_evidence(line) or re.search('你.{0,3}喜欢你|记住啦',line)):
            return '只说自己的感受，不猜测对方的表情、声音和动作。'
        if self.object and re.search('邮件|一堆信|乱糟糟|不守时|最讨厌的事|撒谎|欺骗',line):return self.hint
        if self.cooldown and _CHEER.search(line):return '打气的部分已经结束，只回答现在这句话。'
        if (self.ordinary and self.kind in ('day','cheer','bored','greeting','praise','affinity','encore')
                and semantic_echo(line,self.prior,self._vectors)):
            return '上一轮已经表达过这个意思。换一个具体内容，不要仅仅替换形容词，别猜测对方的近况。'
        if echoes(line,self.old):return '这段话已经讲过了。换一个角度，给出一个新的具体细节，不复用旧句。'
        return ''

    def choose(self,kind=''):
        beat,lines=_LINES.get(kind or self.reaction or self.kind,_LINES['other'])
        if self.daily and (kind or self.kind)=='day':
            # Different repeated questions should not always fall back to
            # the first example. The transcript supplies a stable rotation.
            start=len(self.old)%len(lines)
            lines=lines[start:]+lines[:start]
        for line in lines:
            if self.daily and day_topics(line)&self.themes:continue
            if self.daily and any(recycled_fragments(norm(line),norm(x)) for x in self.prior[-4:]):continue
            if not echoes(line,self.old):return beat,line
        # A finite local bank should rotate least recently used once exhausted.
        older={norm(line):i-len(self.prior) for i,line in enumerate(self.prior)}
        older.update(self.last_used)
        return beat,min(lines,key=lambda x:older.get(norm(x),-len(self.prior)-1))
