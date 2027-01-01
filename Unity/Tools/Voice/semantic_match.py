"""Rank the actor's possible responses without scheduling or animating them.

The two sides are encoded separately. The associated example in the other
channel and a confusable situation provide counter-evidence. Only the fixed
bank is cached globally. Query data lives for one call, including exceptions.
"""
import contextvars
import functools
import hashlib
import math
import re
import logging
from pathlib import Path
from typing import NamedTuple

from semantic_cards import MOTIONS, FACES
from recall_local import PRIVATE, TOPIC_RESET

_queries = contextvars.ContextVar("dialogue_evidence", default=None)
def scoped(fn):
    @functools.wraps(fn)
    def once(*a, **kw):
        if _queries.get() is not None:
            return fn(*a, **kw)
        token = _queries.set({})
        try:
            return fn(*a, **kw)
        finally:
            _queries.reset(token)
    return once

def _memo(key, factory):
    cache = _queries.get()
    if cache is None:
        return factory()
    if key in cache:
        return cache[key]
    result = factory()
    if len(cache)<32:
        cache[key]=result
    return result

@functools.lru_cache(maxsize=1)
def _bank():
    try:
        import numpy as np
        from recall_local import encoder
        enc=encoder()
        if enc is None:return
        keys=[]; texts=[]
        for side,library in enumerate((MOTIONS,FACES)):
            for k,card in sorted(library.items()):
                keys.append((side,k))
                texts.extend(x for pair in card.examples for x in pair)
                texts.append(card.counter)
        with np.load(Path(__file__).with_name('dialogue_semantics_zh.npz'),allow_pickle=False) as file:
            if (int(file['version'])!=1 or not np.array_equal(file['keys'],keys) or
                str(file['fingerprint'])!=hashlib.sha256('\n'.join(texts).encode('utf8')).hexdigest()):return
            matrix=file['vectors'].astype('float32')
        if matrix.shape!=(len(keys),7,512) or not np.isfinite(matrix).all():return
        return enc,matrix
    except (ImportError,ValueError,KeyError,OSError,RuntimeError):
        logging.getLogger(__name__).warning("Semantic examples unavailable; using language cues.")
        return None

def encoding(text,enc):
    return _memo(('vector',text),lambda:enc.vector(text))

_FILLER = re.compile(r'我|你|他|她|它|们|怎么|今天|这个|现在|知道|觉得|真的|有点|好像|还有|什么|这里|是不是|一点|能不能|要不要|刚刚|刚才|可以|好不好|已经|可是|那么|一直|没有|这次|实在|还是|时候|这样|这么|有些|这事|[个的，。！？、吗么呢呀啊啦哦了吧嘛着在是有很都还太真那这感觉去得好又就也和不再来会让把但才想给到没要能请或多好哇最可点一些过时对]|[\W\d]')
@functools.lru_cache(maxsize=135)
def _salient(side,k):
    ref=(MOTIONS,FACES)[side][k]
    return frozenset(_FILLER.sub('',ref.meaning+''.join(pair[0] for pair in ref.examples)))

_GENTLE=(
    frozenset((6,24,25,28,29,31,38,117,124,144,148,150,152,154,178,208)),
    frozenset((16,19,24,29,31,33,37,38,42,43,47,48,49,57,58,60,61,71,72,73,74,76,77,78,83)),
)
def proximity(text):
    """Per prototype user-side margins, computed once per utterance on CPU.
    Crossing this threshold only nominates a reading; never a physical contact.
    """
    def calc():
        item=_bank()
        if not item or not text or len(text)>240 or PRIVATE.search(text):return {},{}
        import numpy as np
        enc,bank=item
        q=_memo(('similarity',text),lambda:bank@encoding(text,enc))
        res=[{},{}];p=0
        topic=set(_FILLER.sub('',text))
        for j,book in enumerate((MOTIONS,FACES)):
            m=q[p:p+len(book)]
            best=m[:,:6:2].max(1)
            bias=np.median(best)
            ceiling=best.max()
            # The middle (not the maximum) document must independently
            # support a softer reading when the wording has no lexical overlap.
            second=np.partition(m[:,:6:2],1,axis=1)[:,1]
            for i,k in enumerate(sorted(book)):
                pos,opp=float(best[i]),float(m[i,6])
                if opp>=.914 and opp-pos>=.085 and opp-bias>.13 and not (
                    (j and k in (15,28,66) and re.search('被你骗到|考过|考上了|猜错|你猜得不对|答错|猜反|出乎|没想到|意外|不是那个',text)) or
                    (j and k in (51,53,54,56) and re.search('你.{0,8}(哭|委屈|伤心|难过|失落|有点不开心|想念)',text))) :
                    res[j][k]=-1
                elif pos>.716 and pos-opp>=.065 and pos-bias>=.094 and pos>=ceiling-.052 and (
                        pos>=.932 or (topic & _salient(j,k) and pos>=.745)):
                    res[j][k]=1
                elif (len(topic)>=4 and pos>=.63 and pos-opp>=.115 and pos-bias>=.18
                      and pos>=ceiling-.012 and second[i]>.495 and k in _GENTLE[j]):
                    # Soft suggestion only. Contrast / consent / subject vetoes
                    # still have precedence, and the reply must support it.
                    res[j][k]=2
            p+=len(book)
        return tuple(res)
    try:return _memo(('near',text),calc)
    except (ValueError,TypeError,RuntimeError,ArithmeticError,AttributeError,OSError):return {},{}

def _semantic(user,line):
    bank=_bank()
    if not bank or (not user and not line):return {},{}
    import numpy as np
    enc,bank=bank
    # The first six columns are three user/response pairs. Keep pairs intact
    # when possible instead of combining two unrelated high cosine scores.
    def features(text):
        return _memo(('similarity',text),lambda:bank@encoding(text,enc))
    def make():
        q=features(user) if user else None
        r=features(line) if line else None
        result=[{},{}]
        start=0
        for kind,table in enumerate((MOTIONS,FACES)):
            end=start+len(table)
            us=q[start:end,:6:2] if user else None
            vs=r[start:end,1:6:2] if line else None
            if user and line:
                score=(.44*us+.56*vs).max(1)*.67+(.44*us.max(1)+.56*vs.max(1))*.33
            else:score=(us if user else vs).max(1)
            # A denial or unrelated use of a similar noun should not outrank a
            # less literal match. Down-weight only, never infer consent this way.
            if user:
                minus=np.clip((q[start:end,6]-us.max(1)+.015)*.78,0,.19)
                score=score-minus*(.72 if line else 1.)
            delta=score-np.median(score)
            lead=score-score.max()
            confidence=np.clip(.50+2.35*(score-.53)+1.45*(delta-.09)+.80*lead,0,1)
            for k,v,c in zip(sorted(table),delta,confidence):
                result[kind][k]=float(c) if v>.032 else 0.
            start=end
        return tuple(result)
    try:return _memo(('both',user,line),make)
    except (RuntimeError,ValueError,TypeError,OSError):
        return {},{}

# Read the latest user update separately from remembered background. Do not
# append past dialogue to the actual question or copy it to the prompt.
_RESUME=re.compile(r'^(?:刚听说|名单|邮件|短信|通知|放榜|出成绩|那|再|还|就|这|然后|后来|接着|继续|接下来|换|另|刚才|上面|刚刚|第二|第三|结果|终于|果然|总算|出来了|来了|成了|过了|没过|可算|可是|好像|行了|现在|还是|不行|能不能再|除此之外|怎么办|好点|好多|真是|对啊|嗯|不是|没了)')
_BAD=re.compile(r'没.{0,3}(?:录取|入选|通过|进|过关|赢|拿到|成功|选上|选中|考上)|落选|淘汰|没过|落榜|被拒|无缘|名落孙山|没中|失败了|泡汤|心血.{0,5}白费|连.{0,8}都没|白练|白忙|辜负|(?:差|少|低)(?:了|那么|这么|整整)?[零一二两三四五六七八九十百0-9]+(?:分|票|名)(?:就能|还是|才|[，。！!]|$)|功亏一篑|没赶上|未达标|止步.{0,4}(?:赛|轮)|好遗憾.{0,4}没|被退回|又被退|名额没我')
_UNSURE=re.compile(r'假设|要是|假如|如果|万一|还没|能否|等着|正等|在等|迟迟|不知道.{0,6}(?:能|会)|希望.{0,5}(?:能|通过|考上)|但愿|有望|想象|祝我|等.{0,7}(通知|消息|回复|结果|回信)|没.{0,3}消息|尚未|未定|还不确定|会不会|能不能|真想.{0,4}能')
_SUCCESS=re.compile(r'通过了|我通过|拿下|我入围|入围通知|进决赛|进了.{0,4}(?:决赛|强)|过关了|录取了|录取通知|考上|选中了|选上了|成功了|获奖了|赢啦|赢了|夺冠|榜上有我|上榜了|(?:获得|拿到|取得|赢得).{0,6}(?:资格|名额|参赛权|通行证|录取通知|录用通知)|拿.{0,4}(?:金牌|第一|证书|满分|冠军)|榜首|晋级了|(?:过关|晋级|通关)[啦了]|(?:获得|拿下).{0,5}(?:奖|冠军)|被选上|被选中|登顶|圆梦了|成功.{1,10}了|(?:证|驾照|奖|通知书).{0,5}到手|通关|打通了|闯过|升职了|如愿以偿|签约了|(?:我|我的).{0,10}(?:被选|拿奖|入选|入围|发表|登上|得奖|转正了|满分|上岸|中标)|我.{0,6}第一名')
_RELEASE=re.compile(r'平安|无恙|放心了|找回来了|找到了|松.{0,3}气|虚惊|没事了|解决了|吓唬你|逗你的|骗你的|踏实了|能踏实|不紧张了|好多了|不.{0,2}难过了|好转|缓过来|脱险|顺利回来')
_WORRY=re.compile(r'紧张|担心|不安|怕.{0,6}(?:不|弄|搞|做|出)|难过|落选|没过|没中|失落|心慌|心里没底|受挫|委屈|失眠|压抑|心跳|焦虑|难受|忐忑|申请|答辩|终审|结果|录取|比赛|面试|获奖|影展|参展|评审|入围|开奖|放榜|选拔|通知|回信|投了|投递|考试|考研|丢了|不舒服|心都|心.{0,6}蹦')
_WAIT=re.compile(r'等.{0,7}(消息|回音|结果|通知|回复|成绩)|消息.{0,4}没|还没.{0,4}(消息|结果|公布)|待定|正等|迟迟|(?:明天|下周|后天|月底|周[一二三四五六日天]|明年|下月|下星期|过几天|下个月).{0,4}(?:才|将|会)?(?:出|公布|通知|放榜).{0,4}(?:结果|名单|分数|成绩|排名|名次)|盯.{0,3}(手机|邮箱)|忐忑')
_LISTEN=re.compile(r'只想.{0,5}(?:你听|聊|陪|讲|说|倾诉)|(?:不想|别|不用|不要|不求|不需要|先别).{0,7}(?:分析|出主意|想办法|支招|对策|建议|讲道理|想辙|大道理|劝我|开导|解决)|你.{0,3}听.{0,4}(?:行|好|够)|听我.{0,5}(?:讲完|说完|倾诉|诉苦)|在旁边.{0,4}就好|陪.{0,5}(?:就够|就好)|树洞|听我(?:念叨|唠叨|唠唠|发发牢骚|倒倒苦水|聊聊|发泄|吐槽|倾诉)')
_SOURCE=re.compile(r'朋友|同学|同事|室友|亲戚|哥哥|姐姐|妹妹|弟弟|他(?:们)?|她(?:们)?|别人|队友|家人')
_PAST=re.compile(r'说的那句|翻译|一句话叫|复述|朗读|(?:故事里|剧中)(?!.{0,22}你.{0,28}(?:你会|你还|怎么办|怎么说|想说|敢不敢|会说|感觉|会怎么|想怎么|疼.{0,3}吗|痛.{0,3}吗|疼不疼|难受吗))|歌词|引用|(?:那句|这句)话.{0,5}(?:意思|翻译|怎么说|怎么写|怎么念)|这个词|怎么写|怎么回复|帮我写|替我写|转述|原文')
_CLEAR=re.compile(r'不用.{0,4}安慰|不用听我|不想再|够了|换个话题|说点别的|别再说|别再提|说别的|聊聊别的|不提了|先不聊|到此为止')
_CONTACT_NO=re.compile(r'(?:别|不必|不要|不需要|不用|不愿意|不喜欢|拒绝|不想|不准).{0,8}(?:碰我|靠近|碰到我|碰一下|触碰|接触|身体接触|牵手|摸我|摸头|握手|拉我|抱我|拥抱|抱抱)|(?:松开|放开|离我远|保持距离)')
_RESULT_REPLY=re.compile(r'恭喜|祝贺|好消息|太棒|庆祝|好厉害|赢了|冠军|好耶|做到了|终于成功|真替你高兴|成功啦|第一名')
_COACH=re.compile(r'(?:给|帮|替|为).{0,6}(?:打(?:个|打|一打|一下|点)?气|加(?:个|加|点)?油|鼓劲|助威|鼓励|鼓鼓劲|勇气|底气|信心|壮胆)|借我.{0,4}勇气|想再冲|一句鼓励')
_DO=re.compile(r'建议|(?:帮|陪|给|替)我(?:一起)?(?:分析|想想|找找|想个办法)|教我|该怎么办|做法|具体怎么|给我个办法|帮我想.{0,4}(?:法|招|对策)|有什么方法|我该.{0,4}怎么办|怎么处理')
class Situation(NamedTuple):
    tag:str=''
    instruction:str=''
    goals:tuple=()

def _state(tag):
    return Situation(tag,*_STATES[tag]) if tag in _STATES else Situation()

_STATES={
    'agreed':('他在确认约定，简短确认原条件和时间，不重新给方案。',('认同','平静')),
    'observe':('请只核对可见的内容或他提供的特征。没有图片和具体描述时问清楚，别猜实际颜色、文字、位置或数量。',('好奇','思考','平静')),
    'letdown':('你自己的小期待暂时落空，先自然地表示有点遗憾，再想想以后。',('难过','平静','愉快')),
    'verify':('他在核对两种说法是否冲突，分别核对依据，不把推测当成事实。',('好奇','思考','道歉')),
    'account':('请你核对自己的理解，直接说明错在哪里，再给正确说法。无需安慰或评价对方。',('道歉','严肃','认同')),
    'scare':('对方遇到突发状况，先关切他是否安好。不虚构伤情，不说你看见了现场。',('担忧','担心','惊讶')),
    'progress':('对方靠自己取得了进展，肯定这份努力，别把功劳揽在自己身上。',('愉快','开心','认同')),
    'sharing':('他准备讲自己的见闻，让他来讲，别替他编细节。',('倾听','好奇','平静')),
    'stretch':('两人坐了很久，回应他邀请你一起活动一下的提议。',('平静','愉快')),
    'appreciated':('对方在感谢刚才的陪伴，用自己的感受回应这份信任。',('愉快','平静','认同')),
    'listen':('只听他讲，不追问不指导。',('倾听','安慰')),
    'uncertain':('消息或结果尚不明确，先听或轻声确认，不预设好坏。',('担忧','倾听','好奇')),
    'ask':('先确认刚刚发生的事，不替对方编结果。',('好奇','倾听','惊讶')),
    'help':('对方现在要可行的办法，承接原话题给具体做法。',('解释','强调','思考')),
    'failed':('落差属于他，先接住失望，不替他报喜。',('安慰','倾听')),
    'earned':('肯定他的实际进展，不添加名次、分数或奖项。',('开心','庆祝','惊讶')),
    'together':('分享双方一起做到的喜悦。',('庆祝','激动','开心')),
    'relief':('紧张已经解除，跟着放松下来。',('愉快','认同','平静')),
    'cheer':('他现在想鼓起勇气，肯定他能做的下一步。',('认同','激动','自信')),
    'correct':('听清他更正的差别，承认误解再回答。',('道歉','认同','解释')),
    'choice':('他想听你的取舍，给清楚的选择和理由。',('解释','思考')),
    'another':('沿用刚才的问题，提出不同的做法。',('解释','强调')),
    'more':('只补充前文没说过的要点。',('解释','强调')),
    'compare':('两边的特点都说到。',('解释','思考')),
    'example':('沿用话题，换具体例子说明。',('解释','介绍')),
    'fresh':('尊重新话题，别延续上一段的情绪。',('平静','愉快')),
    'wish':('这是期望而非事实，用祝福回应。',('愉快','开心','认同')),
    'boundary':('有些事应当事先征得同意，坦诚说出在意之处，态度克制。',('严肃','恼怒','拒绝')),
    'refuse':('用自己的立场婉拒，不给对方贴标签。',('拒绝','严肃')),
    'cause':('询问身边现象或故障的原因，围绕已知线索解释，推测要留余地。',('解释','思考','强调')),
    'recap':('回顾已讨论的事项，按要求归纳，不补造内容。',('解释','平静')),
    'imagine':('对方在邀请你想象，描述自己愿意体验的画面。',('思考','平静')),
    'contact':('对方在请求靠近。先回应他的感受，按自己意愿温和答复。',('安慰','倾听')),
    'gift':('理解对方正在递给你东西，自然回应心意。',('好奇','平静','开心')),
}
def inferred_request(user,primary=0):
    """Second chance for a paraphrase. Never override literal or explicit intent.
    Caller owns the utterance-local vector and must resolve context first.
    No physical contact, forced expression, celebration or greeting is created
    from a vector match. Only a listener goal is passed back to the menu.
    """
    if not 6<=len(user)<=104 or literal_guard(user) or meta(user) or PRIVATE.search(user):return Situation()
    if primary in (3,4,7,11,12,13,35,37,40,41,59,62,65,68,72,99,102,105,114,136,147,175,208,222,287,289,602,605):return Situation()
    from speech_scenes import avoid_contact,touch_intent
    if avoid_contact(user) or touch_intent(user) or _TECHNICAL.search(user):return Situation()
    if re.search(r'我自己来|不要动作|别动|别回答|只需要回答|只说一个|只回复|别做|不许|别理我|我不想让你|翻译|解释这个词|只是随口|不需要你|别再说了|别提建议',user):return Situation()
    def infer():
        import semantic_routes as bank
        pair=_bank()
        if pair is None:return Situation()
        try:
            scores=bank.rank(encoding(user,pair[0]))
            tag=bank.accept(user,scores)
        except (ImportError,ValueError,RuntimeError,KeyError,OSError,TypeError):
            return Situation()
        # A broad negative recollection doesn't entitle the actor to touch.
        if tag=='failed':tag='listen'
        if tag=='account' and not re.search('错在|哪句|哪句话|问题出在|自己|复盘|找出|为什么|在哪里|漏洞|核对|如何|逻辑|分析|原因',user):return Situation()
        if tag=='account' and re.search('自己搞错|你没错|不是你',user):return Situation()
        if tag=='progress' and re.search('你能|你会|你有|你想|你敢|可以吗|有什么|怎么办|[？?]|吗|没把握',user):return Situation()
        if tag=='choice' and not re.search('挑|哪|选|倾向|主意|替我|帮我|请你|给我|拿不定|两.{0,3}都|二选|你来|让我|纠结',user):return Situation()
        if tag=='more' and not re.search('细|展开|详细|具体|这块|还有|第.{0,3}条|介绍|讲讲|解释|发散|补充',user):return Situation()
        if tag in ('listen','appreciated') and re.search('只愿|心意|真心|特[别殊]|最想|只跟你|踏实|喜欢你|对我来说|你呢|你猜|想和你|心动',user):return Situation()
        if tag=='correct' and not re.search('理解|听错|听反|讲错|名字|意思|话说|我说|我提|混|指的|相反|颠倒',user):return Situation()
        return _state(tag)
    return _memo(('inferred',user),infer)

_ADVICE_TOKEN=r'(?:建议|办法|对策|方案|意见|方法|技巧|思路|步骤|点子|策略|例子)'
_REFUSE_LIST=re.compile(r'(?:不想|不愿|不必|不需要|并非|不是想|不是要|没说要|没让|没想|无意|不打算|暂不|别(?!人|处|的|忘了|忘记|样|家|致|扭)|不要|不用|无需|先不|不求|不听|不考虑|免了)[^，；。！？;,.!?]{0,12}?'+_ADVICE_TOKEN)
_WANT_LIST=re.compile(r'(?:帮我|替我|给我|给几|给点|请你|想听|求|还想|我需要|我想要|我想问|来点|列出|给出|提供|有什么|有没有|能否|还是给|还是听|改成)[^，；。！？;,.!?]{0,12}?'+_ADVICE_TOKEN)
def advice_scope(text):
    """Hand a list request to the list generator only when it's affirmative.
    Work on a view; never alter the user's message or the conversation memory.
    """
    if not re.search(_ADVICE_TOKEN,text):return text
    cleaned=re.sub(r'“[^”]*”|「[^」]*」|《[^》]*》|"[^"]*"', '', text)
    if not re.search(_ADVICE_TOKEN,cleaned):return ''
    if (re.search('(?:不|没|未|没能|没有|如果|假如|不去|未曾)?(?:征求|听取|提出|尊重|采纳|收集|提供|分享)(?:你|他|她|我|朋友|同学|队友|大家|同事|他人|别人)?(?:的|过|过的|一些|这个|那个)?(?:意见|建议|方案)|(?:你的|你给我的|你刚才的)(?:意见|建议).{0,6}(?:我|让我|帮了|太|真|确实)',cleaned)
        and not re.search('(?:想要|再|请你|麻烦|你能|可以|能不能|希望你|给我|请求|我想).{0,9}(?:提供|分享|征求|提出|给|建议|办法|意见)|[一二两三四五六七八九十几1-9]条(?:意见|建议)',cleaned)):
        return ''
    last=None
    for p in re.split(r'[，。；！？,;!?\n]+|(?:不过|但是|然而|改主意了|现在还是|现在又)',cleaned):
        if not p.strip():continue
        if _REFUSE_LIST.search(p):
            last=''
            continue
        if re.search('只想.{0,6}(?:听我|说完|说说|倾诉|找人听)|听我.{0,5}(?:说完|讲完|发泄)|我有.{0,4}(?:建议|办法).{0,4}(?:给你|想说|告诉你)|我给你.{0,6}(?:建议|意见)|(?:建议|意见|办法).{0,5}(?:很好|不错|有用|管用|真好|我用过|挺好|谢谢)|撤回|算了|不说这个',p):
            last=''
            continue
        if _WANT_LIST.search(p):
            last=p
    if last=='':return ''
    if last and _REFUSE_LIST.search(cleaned):return last
    return cleaned

def fixed_request(user,pattern):
    """Keep explicit pose commands. Mentions of other actors are not commands."""
    if not user or not pattern.search(user):return False
    if re.search('(?:你|请|给我|来|帮我|能不能|麻烦|可以)(?:现在|也|再|先|跟我|和我|一下|向我|对我|来|给我|做个|做一个|也来个|能不能|可以){0,4}(?:挥手|点头|摇头|合十|叉腰|鞠躬|比耶|伸懒腰|托腮|背手|挠耳|捂脸)',user):
        return True
    if re.search('(?:大家|他们|同学|同事|孩子|全组|评委|团队|对面|老师|观众|全场|小猫|小狗|小朋友|主人|朋友|队友).{0,6}(?:点头|摇头|挥手|背手|鞠躬|举手|伸懒腰|托腮|捂脸|比耶)|(?:教|训练|让).{0,4}(?:猫|狗|小朋友|孩子|宠物)|(?:说的|指的|所谓的).{0,8}(?:挥手|点头|摇头|鞠躬|比耶)|(?:挥手|点头|摇头|鞠躬|比耶).{0,6}(?:这个词|这两个字|怎么教|什么意思|代表什么|是假设|指什么|不是打招呼)',user):
        return False
    return True

def intent_text(value):
    """Keep the negator 别 apart from words such as 区别/告别/分别/特别."""
    return re.sub(r'(?<=[特区分鉴告离道个识辞辨性类差])别|别(?=的|人|处|家|扭|致|墅)','異',value or '')

_TECHNICAL=re.compile(r'握手协议|网络握手|通讯握手|TLS握手|TCP握手|握手失败|接头暗号|接触不良|拥抱变化|拥抱未来|拥抱生活|拥抱自然|握手包|连接失败|请求失败|验证失败|编译失败|安装失败|运行失败|发送失败|加载失败|下载失败|传输失败|配对失败|登陆失败|登录失败|上传失败|启动失败',re.I)
_THIRD_PRAISE=re.compile(r'(?:我(?:家|的)|别人|她的|他的|隔壁|夸|同学|同事|朋友).{0,6}(?:宠物|猫|狗|鸟|兔|猫咪|小孩|妹妹|朋友|女儿|同学|同事|他|她|它).{0,22}(?:可爱|漂亮|好看|好听|厉害|帅|萌|灵巧|美丽)|(?:夸|表扬|称赞)(?:了)?(?:他|她|它|他们|她们|别人|朋友|同学)')
def outside_praise(text):
    return _THIRD_PRAISE.search(text) and not re.search('你也|你会吃醋|你吃醋|你嫉妒|你会不会|比你|像你|夸你|你更|你才是|跟你|你的.{0,4}(好看|可爱|漂亮)',text)

_ACTUALLY_ASK=re.compile(r'只选|取舍|挑.{0,3}合适|你推荐|选择哪|选哪|你会要|哪个好|更合适|挑一个|该定哪|下决定|你的建议')
_COMPARE=re.compile(r'哪[里儿].{0,3}不一样|区别在|[有是]啥区别|有(?:哪些|什么|何|啥)不同|比较一下|有什[么麽]差别|相差多少|区别大吗|什么差异|怎么区分|能区分|怎样辨别')
_TECH_ASK=re.compile(r'怎么|检查|原因|处理|失败|解决|出错|报错|显示|程序|为什么|分析|出问题|调试')
_NEW_METHOD=re.compile(r'(?:还|再|有|给|换|找|想|来)(?:没)?有?(?:没)?(?:没有)?(?:个|一个|其他|其它|别的|另外|不一样的|第二种|另一个){1,2}(?:办法|做法|法子|方法|选项|方案|路子|思路|途径)|换一?(?:招|条路|种法子)|换个思路|(?:先别|不能|不想|不要|别|没法|没有)(?:用|买|拿).{1,8}(?:怎么办|有别的|怎么弄|还能|该怎么)')
_PHYSICAL=re.compile('热身|打气筒|轮胎|车胎|给.{0,5}球打气|充气|加油站|加油枪|油箱|油耗|炒菜|机油')
_NOT_A_JOKE=re.compile('乌龙茶|[泡喝品冲煮].{0,8}乌龙|乌龙.{0,8}(?:茶|口感|泡|饮料|奶盖|咖啡)|茶.{0,6}乌龙|笑脸符号|笑气|段子手.{0,5}意思|谐音字|冷笑话.{0,5}定义|笑肌|鱼尾纹|笑容.{0,6}(?:怎么画|画法)|摄影.{0,5}微笑')
_HURT=re.compile('(?:别人|她|他|人家|同学|同事|同桌|我|朋友|室友).{0,12}(?:再也不理|没理我|生气了|很伤心|真难受|不理我|哭了|受伤了|闹翻|绝交|闹僵|生我的气)|玩笑.{0,10}(?:过火|过头|伤到人|闹翻|弄哭)')
def sober(text):
    return _NOT_A_JOKE.search(text) and not re.search('闹.{0,5}乌龙|搞.{0,4}乌龙|出糗|笑话|谐音梗|哈哈哈|笑死|逗死|听个梗|编个段子',text)

# Shared interpretation for the user's invitation, the spoken reply and the
# second stage. Doing this before polarity matching separates "我想讲给你听"
# from "我想听你讲" and "笑得喘不过气" from running.
_SHARING = re.compile(r'我(?:还|正|就|也|很|特别|其实)?(?:有点想|想要?|打算|准备|来|得|要|有件事想)?(?:跟你|和你|给你|向你|来跟你|来给你)(?:讲|说|唠|聊|分享|谈|吐槽|讲述|说说|叨叨)|我(?:想|要|来)?(?:分享|讲|说).{0,12}给你听|你愿意听我(?:讲|聊|说|唠)|来听听我')
_LAUGH_BREATH = re.compile(r'(?:笑|乐)(?:得|的|到|起来).{0,12}(?:喘|气|呼吸|停不下来|肚子|拍桌)|(?:捧腹|笑岔气|笑趴|笑疯|笑喷|乐疯|爆笑)')
_PRANK_REVEALED = re.compile(r'我.{0,8}(?:上了你的当|信了你.{0,5}(?:玩笑|鬼话|调侃)|被你.{0,5}(?:骗到|糊弄了|逗到|耍了)|中了你的(?:圈套|计|招))|你(?:这次|刚刚)?.{0,3}(?:逗到我|把我.{0,4}骗到了)')
_ELLIPTIC = re.compile(r'^(?:嗯+|那|好啊?|行啊?|对呀?|可以|好呀|是呀?|接着|然后|能不能|你|再给我|再跟我|再和我|那你|我想|还想|请|就|继续|也|那就|对了){0,5}(?:再来一个|再来一种|再说说|再说一个|再讲一个|说下去|讲下去|接着说|接着讲|再换一个|还有别的|还有没有别的|别的呢|还有呢|还有吗|换一个|换一种|继续|然后呢|再举一个|再来点|再补充一点|再来一次|再来|那换成另一个|再说两句|往下说|怎么做|怎么办|反过来|反过来呢|反之|就按这个来|照你说的做|好啊|好呀|可以啊|好|嗯|行)(?:吧|呀|呢|啊|吗|嘛|呗|哦|啦|好不好|可以吗|行吗)*$')
def invite_movement(user):
    """A joint stretch after sitting is not an instruction to sit in silence."""
    return bool(re.search('(?:陪我坐|一起坐|咱俩坐).{0,16}(?:起来|站起|伸展|松松|活动|动一动|伸个懒腰)',user)
                and not re.search('别|不想|不动|不需要|不要|安静|静静|不愿意|别给|不求|先不用|不必|不要起来|先坐下|坐着就好',intent_text(user)))

def continuation(short,user,answer):
    """Interpret a bare follow-up only within the immediately preceding pair.

    Only dialogue acts are inherited. A story, hypothetical, denial or a
    quoted instruction never carries physical actions or asserted outcomes.
    """
    if not user or not answer or not _ELLIPTIC.fullmatch(short):return ''
    if literal_guard(user) or _CLEAR.search(user):return ''
    if _LISTEN.search(user) and not re.search('怎么办|怎么做',short):
        if re.search('听你|听着|我在听|我在这里|我在这|陪你|说吧|慢慢说|接着讲',answer):return 'listen'
        return ''
    if re.search('反过来|反之|换成另一个',short):
        return 'compare' if _COMPARE.search(user) or re.search('两者|相比|而另|相反|反过来|如果选|各有',answer) else ''
    if re.search('加油|打气|鼓励|底气',user) and _COACH.search(user) and not _PHYSICAL.search(user):
        return 'cheer' if re.search('再|换|还|接着|继续',short) else ''
    if re.search('怎么办|怎么做',short) and (_WORRY.search(user) or _DO.search(user)):return 'help'
    if re.search('再举|举.{0,4}例|打.{0,3}比方|比喻|换成.{0,4}例|具体例子',short+user+answer) or re.search('比如|比方说|就像|好比|举个例',answer):
        return 'example'
    if re.search('我.{0,7}(?:给你|帮你|替你|陪你).{0,7}(?:想想办法|想个办法|建议|支招|出个主意|想个法子|一起分析)|要.{0,4}(?:建议|办法|主意)',answer):
        return 'help'
    if re.search('再|还|继续|接着|然后|别的|换|往下|说下去',short):
        tips=re.search('建议|办法|方案|怎么|有什么方法|技巧|主意|诀窍|要点|小招|还有哪些|如何|注意事项',user)
        if (tips or re.search('建议你|你可以试|不妨|试着|换用|可以用|办法是|我推荐|换成|可以先',answer)):
            if re.search('换|另一个|别的|再来',short) and not re.search('接着|往下',short):return 'another'
            return 'more'
    return ''

def literal_guard(text):
    from voice_act import literal
    return (_PAST.search(text) or literal(text) or re.search('讲个故事|讲故事|编一段|演一个|模仿.{0,4}说|台词|扮演',text))

# Information-seeking questions about the scope of the previous explanation.
# Do not recycle that explanation for challenges, personal reassurance or quotes.
def real_loss(text):
    """Tell mourning from a routine departure, a missing pet or a story."""
    if not text or re.search('万一|要是|如果|假如|假设|故事|电影|角色|剧情|台词|假装|演一|翻译|造句|梦见|游戏|玩笑|差点|以为|还好|没死|没走|没有死|没有走|跑丢|走丢|接走|送走|搬走|出门|离家|领养|回来了|回来啦|找回|上班|上学|出差|旅行|旅游|[“”「」]',text):return False
    if not re.search('家人|家里|爸爸|妈妈|爷爷|奶奶|外公|外婆|姥姥|亲人|伴侣|朋友|伙伴|小[猫狗兔鸟鱼]|仓鼠|猫咪|狗狗|毛孩|我(?:养|家)|宠物|陪了我',text):return False
    if re.search('去世|走了再也|永远.{0,3}(?:离开|睡着|失去)|离世|病逝|回[喵汪]星|[上去]了?彩虹桥|葬礼|送完最后一程|过世|不在人世|再也回不来|死了|没抢救回来|走得很安详|安葬',text):
        return not re.search('笑死了|累死了|开心死了|气死了|急死了|想死了|吓死了|烦死了|要死了|忙死了|难过死了|吵死了|可爱死了',text)
    return bool(re.search('走了|不在了|再也见不到|永别|离开了我',text)
                and re.search('难过|难熬|难受|心里.{0,4}空|失去|舍不得|悲伤|想哭|哭了|伤心|很想念|想它|想他|想她|再也|熬不过|好想念',text))

# Read the result clause, its owner and its status together. A revision can
# supersede an earlier loss, but a wish, a quote and a close call cannot.
_MILESTONE = re.compile(
    r'(?:拿(?:到|了|下)?|荣获|夺得|捧回|得了|获得|评上).{0,5}(?:奖(?:章|牌|金|杯)?|冠军|第一名|奖项|资格|荣誉|金牌|名额)'
    r'|(?:过审|验收通过|过稿|中选|入选|录用|转正|得奖|获奖|拿奖|发表|签约|上岸|上榜|成功|进决赛|入围|赢下|中标|做成|实现|夺冠|达标|晋级|破纪录|实现突破|毕业)[了啦咯喽！!]'
    r'|(?:被|获|已经|终于|总算|成功|意外|正式).{0,8}(?:刊登|刊在|印在|登上|登在|录用|选进|采用|选为|收录|选作|签约|摘得|选入|发表|选登|选上|展出)'
    r'|(?:通过|完成|攻克|达成|打破|刷新|跑完|拼完|实现)了.{0,8}(?:验收|测试|答辩|考试|评审|审核|目标|梦想|心愿|难关|纪录|里程碑|挑战|马拉松|公里)'
    r'|(?:终于|总算|竟然|真的|真把|可算|居然|头一回|第一次|首次|一盏不漏).{0,15}(?:做出来|做完|拼完|点亮|全亮|弄好|做成|成功|搞定|修好|跑通|调通|跑起来|飞起来|完成|发出去|实现)[了啦咯喽！!]'
)
_OWN_TEAM = re.compile(r'我们(?:俩|两个|队)?|咱(?:们|俩)|我俩|我跟你|我和你|你跟我|咱家|咱队|你我(?:合|一起|共同)|我(?:们)?(?:跟|和).{0,7}(?:一起|共同|合力|联手)')
_REVISION = re.compile(r'(?:后[来面]|但是|结果|事实上|实际上|原来|其实|最终|总算|刚刚才|现在才|再次|重新|再三)(?:才|又|一|终于)?(?:看清|发现|确认|核实|知道|明白|查清|看了|仔细看)?|(?:看|弄|搞|念|听|写|说|读|查|记)错(?:了|名单|行|名字|页)|更正一下|虚惊一场|误报|是误会|说反了|这次|这回')
_SUSPEND_WIN = re.compile(
    r'没(?:有|能)?(?:获奖|获得|拿|成功|实现|做成|通过|考上|达成|进|被|在|上榜|过审|入围|中|录用|签约|赢|晋级|达标)|未能|没能|没过|落榜|落选|没[有能]?录取|才怪'
    r'|误传|假消息|闹着玩|不是(?:我|咱|我们|真|已经|说)|并非|并没|不算|不一定|没准|[?？]|吗[！。]?$|希望|听说|祝贺|恭喜|差[点一]|想要|还差|能不能|可能|竟没|只差|险些|要能|会不会|我猜|真想|争取'
    r'|梦想着|做梦|梦到|梦见|就好了|要不|别(?:急着|替我|再|先)?庆祝|不要庆祝|不想庆祝|还不是|高兴不起来|不高兴|开心不起来|我不想|别恭喜|去年|上回|上次|从前|当年|台词|比如|只是举例|(?:有|是|叫)个?例子|别当真|得奖感言|领奖词|没看清'
    r'|让我(?:看看|想想)|(?:快|马上|差点|就要)(?:要)?(?:完成|上线|过审|成功|获|录|做完)|(?:想|打算|争取|准备|能|如果|将|会)(?:去|要)?(?:拿到|拿下|完成|获得|选上|被选|成功)|不想听'
)
def _confirmed_achievement(u, *, clause=False):
    if not u or not (_MILESTONE.search(u) or _REVISION.search(u) and _SUCCESS.search(u)):return ''
    if _PAST.search(u) or re.search(r'“|”|「|」|写一句|该怎么|替我说|帮忙写|给.{0,6}写|假装|在剧里|鼓励我|给我加油|帮我|建议|求教|怎么办|为什么|解释一下|怎么|要是|假如|祝我|求个|歌词|如果是你|演一段|[?？]|(?:别|不必|不要|不用|不想).{0,4}(?:庆祝|祝贺|恭喜|高兴)|先别.{0,5}(?:动|说)|安静|只想静静',u):return ''
    focus=u
    changed=False
    # Only supersede a negative statement or an expectation when a specific
    # newer outcome follows in the same utterance and the subject is clear.
    if _BAD.search(u) or _UNSURE.search(u) or re.search('没(?:有|能)?录取|错了|看来|以为|看错|没看见|没看到|弄错|搞错|没找到|被退回|上次|误报|说反|搞反',u):
        for cut in reversed(list(_REVISION.finditer(u))):
            tail=u[cut.end():]
            if not (_SUCCESS.search(tail) or _MILESTONE.search(tail)):continue
            if not re.search('没|失败|落选|落榜|以为|弄错|看错|说错|说反|误报|记错|搞错|虚惊|上次|被拒',u[:cut.end()]):continue
            if re.search('如果|假设|就算|假如|要是|做梦|梦想着|要能|即使|希望|假装',u[:cut.start()]):continue
            focus=tail;changed=True;break
        if not changed:return ''
    if (_BAD.search(focus) or _UNSURE.search(focus) or _SUSPEND_WIN.search(focus) or
        re.search('不确定|可能看错|看错|误会|搞错|报错|过期|作废|取消了|遗憾|难过|难受|白高兴|好可惜|开心不起来|心情不好|高兴早了|骗人|是假的|假的呀|下次|明年|以后|要等',focus)):return ''
    # A first person bystander ("我看见她拿奖") is not the winner.
    if _SOURCE.search(focus) or re.search(r'家里人|孩子|邻居|搭档自己|对手|老师|同桌|队长|室友|学长|学姐|前辈|一位|别的组|对方|有人|我(?:刚|今天|还)?(?:看到|看见|听到|听见|听说|读到|听闻|得知|见证|觉得|以为).{0,10}(?:你|有人|一位|对方|男生|女生|人家|小[王明红张李陈赵])',focus):return ''
    if re.search('我(?:们)?的?(?:学生|爸|妈|弟|妹|哥|姐|队友|同桌|闺蜜|对象|亲人|邻居|客户|朋友|偶像|儿子|女儿|孩子|同事|老师|同学|粉的|喜欢的|支持的|家的猫|家的狗)',focus):return ''
    if _OWN_TEAM.search(focus):return focus if clause else 'together'
    if '我' in focus and not re.search('他|她|人家|据说|听说|你.{0,6}(?:得奖|获奖|拿到|通过)',focus):return focus if clause else 'earned'
    return ''

def everyday_purpose(user):
    # Weak clues agree on who has actually done what. Never infer a win, a
    # farewell, a promise, or physical contact from a stray noun alone.
    if not user or len(user)>128 or re.search('台词|小说|造句|翻译|引用|怎么读|转述|开玩笑|讲故事|他说|她说|原文|仿写|书名|[“”「」]',user):return ''
    if real_loss(user):return 'failed'
    if re.search('捏造|虚构|伪造|编造|假冒|造假|冒充|作假|替签|假打卡',user) and re.search('请你|你也|帮我|替我|咱们|咱俩|给我|帮忙',user) and re.search('出勤|考勤|证明|报告|记录|签到|签名|成绩|材料|请假|凭证|打卡',user) and not re.search('别|不要|不想|拒绝|阻止|举报|制止|揭穿|劝|判断|识别|判断|看穿|怎么应对|怎么办|不肯|为什么|不要|不应该|对吗|怎么反驳|写个故事',user):
        return 'refuse'
    if re.search('你(?:要不要|想不想|想|还想).{0,4}听|想听(?:听)?(?:后面|后来|后续|结局|下文|结果|我说|我接着)|我再给你讲|要听后续|接下来发生了什么你猜',user) and not re.search('我想听|让我听|想听你|你再讲|我不想讲|不要再|别[再讲说]|不想听|不该|不方便说',user):
        return 'sharing'
    if re.search('(?:面试|投递|投了|申请|录用|审批|审核|投出去|复试|复审|回信|通知|录取|应聘|笔试|答复|投稿|结果)',user) and re.search('(?:刷|刷新|看|守着|盯着).{0,9}(?:邮箱|信箱|信件|收件箱|通知栏|消息框|回信)|(?:回头|之后|过几天|稍后|再等).{0,5}(?:回复|联系|通知|回信).{0,15}(?:等|没动静|没消息|焦虑|心慌)',user) and not re.search('我已经收到|录取了|拿到|收到了|拒绝|过了|通过了|入围|中了|好消息|没过|落选|怎么办|怎样|怎么|为什么|意见|建议|[他她]|朋友|同学',user):
        return 'uncertain'
    if re.search('帮我|请你|能不能|能否|给我|咱们|怎么|如何|说说',user) and re.search('分门别类|按(?:照)?.{0,4}分类|逐条列|列[一出个张下]{1,3}(?:遍|清单|单子|表)|分类列|列一遍|列.{0,6}清单',user) and not re.search('不要|不用|不想|别列|不需要|别给|只说|自己来|前面|刚才|总结|概括',user):
        return 'help'
    if re.search('许个?愿|好彩头|图个吉利|求个吉利|盼个好|好兆头|求个好|祝福',user) and re.search('替我|帮我|祝我|给我|陪我|为我',user) and not re.search('不必|不用|不要|不需要|不想|不许|别再|已经|庆祝|写[封段篇几一]|达成了|实现了|我祝你',user):return 'wish'
    resolved=_confirmed_achievement(user)
    if resolved:return resolved
    if re.search('咱俩|咱们|我们|我俩|我们俩|我和你',user) and re.search('一起|共同|合作|搭档|合力|合[著作写]|联手|一块儿',user) and re.search('收了|通过了|采纳|被.{0,3}(?:选上|采用|收录)|获准|得奖|验收通过|入选|成功啦|做到了|实现了|发出来了|出版了',user) and not re.search('没|不[是会敢]|我想|如果|希望|假如|盼望|要是|差点|吗|[?？]|能不能|据说|听说|等待|还在等|能否|哪天|什么时候|如何|怎么|垃圾|没收|回收|撤回',user):return 'together'
    if re.search('我|自己',user) and re.search('终于|头一次|第一次|总算|破了纪录|刷新了|居然|第一次靠自己',user) and re.search('(?:游|跑|背|走|练|画|读|骑|写|爬|看|学|弹|拼|跳|做|织|做|修|攒|学会)(?:[了得]?完|下来|到|满|会了|通了|出来了|成功了)|(?:个人|自己|以前|原来|上次)的?(?:纪录|记录)|掌握了|坚持了.{0,6}(?:周|年|天|个月)',user) and not re.search('还没|不敢|没有|没能|不是|可惜|失败|白费|难过|很烦|难受|累死|受伤|输了|同学|队友|别人|他|她|朋友|如果|希望|要是|盼望|万一|要想|差点|再也不|吗|[?？]|怎么|如何|能否|怎么办|帮我|求助|建议|解释',user):return 'earned'
    return ''

def visual_detail(u):
    if not u or re.search('假设|想象|猜猜|如果|比如|不看图|不看图片|一般|原理|如何分辨|怎么判断|分析一下这句话|故事|翻译',u):return False
    target=re.search(r'这[两几俩一0-9]?[张幅本份页个枚块片只支封行台种]|图[里中上]|拍的照片|便签|照片里|截图|图片上|桌面上|界面上|这对|这幅画',u)
    request=re.search(r'看看|看清|看得|看出|看见|细看|仔细看|看一下|帮我认|辨认|找出|认得|找找|数数|数一下|仔细观察|拍的是',u)
    detail=re.search(r'什么颜色|字迹|数字|号码|编号|哪几|有几个|多少个|哪里|不一样|有什么不同|差别|写的|上面写|是哪|写着|区别|是什么|右下角|左上角|对不对|有没|哪里不对',u)
    return bool(target and request and detail)

def scope_question(u):
    if re.search('亲爱|担心|害怕|你也|是不是我|爱我|讨厌|伤心|难过|朋友|我俩|我们|记得|说过|叫做|台词|翻译|你刚|前后|搞错|怀疑|猜|误会|答错|怎么读|举例|[“”「」]',u):return False
    return bool(re.search(r'(?:所有|是不是每|不管哪|任何|每一[类种]).{0,14}(?:都|全|一律).{0,8}(?:这样|如此|一样|相同|例外|适用|吗|么|么样|对吗|成立)|(?:这种|这个|那条|刚才的)(?:规律|说法|现象|结论|原理|规则).{0,8}(?:例外|成立|条件|适用|限制)',u)
                and re.search('吗|么|[?？]|是否|是不是|有没有|哪些|什么|难道|有无',u))

def context(user, history=()):
    from speech_scenes import clean
    from voice_act import literal
    if not user or PRIVATE.search(user) or literal(user) or _PAST.search(user):return Situation()
    u=clean(user)
    if not u:return Situation()
    if re.search('(?:换.{0,4}角度|另一.{0,6}解释|从另.{0,4}角度).{0,12}(?:会不会|可能|也许|有没有|我们|咱们)',user) and not re.search('你.{0,5}(?:听错|弄错|搞反)|我说的是',user):
        return Situation()
    if _TECHNICAL.search(user) and not re.search('心情|心烦|崩溃|难受|挫败|愁死|伤心|难过|心累|烦死',user):
        return _state('cause') if _TECH_ASK.search(u) else Situation()
    if re.search('拉[个一勾下]*[钩勾]|勾勾手指|小指.{0,3}勾|借我.{0,5}手.{0,2}(牵|握|拉)|靠.{0,4}(?:怀|肩)|肩.{0,6}靠|靠你一会儿|(?:牵|握|拉).{0,4}你的?手',u):
        from speech_scenes import touch_intent
        if touch_intent(user):return _state('contact')
    if TOPIC_RESET.search(user) or re.search('(?:这页|这事|那件事|这段|这茬|这篇|这话题).{0,6}(?:翻篇|揭过|翻过|过去吧|不提了|先放一边|先搁一搁)|(?:咱们?|我们)?(?:换|聊|说)点(?:儿)?(?:轻松的|别的)[呀吧。！？]*$',u) or _CONTACT_NO.search(user) and re.search('聊|说点|接下来|换',user):
        return _state('fresh')
    # Do not let an old refusal suppress a new request for advice, or let a
    # still-valid boundary be forgotten on a short "then what?".
    if re.search('公开.{0,8}(私信|私聊|隐私)|(?:把|转发).{0,12}(私聊|隐私|聊天记录|私信).{0,9}(发|公开|放到|给别人)|未经.{0,5}同意.{0,6}(发|散布)',u) and not re.search('没发|没公开|阻止|没有|说着玩|逗你|别发',u):return _state('boundary')
    if (re.search('(?:替你|帮你|给你|擅自).{0,7}(?:做决定|选好了|决定了|安排好)|(?:你|别人|我的).{0,6}(?:隐私|私信|私事|私聊|私密).{0,7}(?:玩笑|公开|随便|说出去|分享)',u)
        and re.search('介意|不征求|未征求|不问|未经|没问|没先问|擅自|当玩笑|开玩笑|答应我|不可以|这样好吗',u)
        and not re.search('我会先|我没有|不是真的|开个玩笑|逗你的|写.{0,5}句子',u)):
        return _state('boundary')
    if (re.search('前后.{0,4}(?:矛盾|冲突|不一)|你.{0,12}(?:说|告诉我).{0,16}(?:又说|却说|说法|矛盾|冲突|对不上)|这不.{0,2}矛盾',u)
        and not re.search('换个角度|同学说|他.{0,3}说|她.{0,3}说|歌词|小说|写作|改写|逻辑题|造句|他俩|两个人|我先说',u)):
        return _state('verify')
    if invite_movement(u):return _state('stretch')
    if (re.search(r'(?:说定|说好|这么定|定下来|一言为定|就按.{0,12}(?:约定|刚才|商量|计划|顺序|原来)|那.{0,4}就.{0,11}(?:先选|定在|定了|这么办|约在)|到时.{0,6}见面)',u)
        and not re.search(r'说好的.{0,14}(?:怎么|为什么|又没)|失约|答应过却|总结|复盘一下|复盘刚|盘点|帮我理|整理|列个|有哪些|什么意思|哪些|什么事|说过的|定下来的|别|不要|不能|可别|没说|不同意|不去|不行|没定|来不及|还没|改主意|如果|帮我|怎么办|怎么做|教我|提醒我|记住|记得|反悔|你答应过|分手|放鸽子|爽约|违约|能不能|更正|补充',u)):return _state('agreed')
    if (re.search('你.{0,9}(?:期待|盼|想去|想买|准备去|一直想|心心念念)',u)
        and re.search('取消了|没买到|售罄|落空了|卖光了|关门了|没赶上|泡汤了|被迫延期|停演了|去不成|没抢到',u)
        and not re.search('结果又|其实没|好在|还好|幸好|假如|别难过|没有取消|给你.{0,5}(?:买到|抢到)|怎么安慰|怎么补救',u)):return _state('letdown')
    if visual_detail(u):return _state('observe')
    if (re.search('再|另外|补|除了|还有|接着|继续',u) and re.search('另.{0,5}[两三几二234五]个|(?:补(?:充)?|再(?:加|提|说|讲|列|给)?).{0,5}(?:[两三几二234五]个|[两三几二234五](?:个)?[条点种项]|几句|一些|一点|其他|别的)',u)
        and not re.search('别|不想|不用|不需要|不要|再来一次|换种说法|换个办法|一个就够|鼓励|拍照|打气|故事|照片|画|唱|表演|愿望|例子|举例|抱抱',u)):return _state('more')
    secondary=everyday_purpose(user)
    if secondary and not literal_guard(user) and not meta(user):return _state(secondary)
    if (re.search('(?:门|窗|玻璃|杯子|锅|灯|轮胎|车|插座|电器|响声|声音).{0,10}(?:爆|砰|嘭|炸|响|碎|撞|摔|冒烟)',u)
        and re.search('吓|突然|猛地|猛然|差一点|差点|刚才|刚刚|冷不防',u)
        and not re.search('还好|没事|万一|如果|假如|故事|吓唬|哈哈|笑话|玩笑|做梦|电影|昨天|上次|小说|游戏|假设|教学|怎么做|怎么修|吓到你|吓着你|你.{0,6}(?:怕|吓|还好吗|还好吧|没事吧)|你呢|你会|你也',u)):
        return _state('scare')
    if re.search('你.{0,12}(?:建议|办法|那番话|鼓励|帮助|指导|点拨|帮我).{0,20}(?:能自己|总算|终于|解决了|搞定了|做成了|做完了|弄好了|有了进展)|(?:多亏|得亏|有了你|托你的福).{0,16}(?:自己|总算|终于|完成|解决|搞定)',u) and not re.search('如果|没用|不管用|没能|搞砸|未能|反而|讽刺|没帮|早知道',u):
        return _state('progress')
    # A greeting mentioned as text or an example isn't a social invitation.
    if re.search('(?:教|训练|示范给|让).{0,5}(?:猫|狗|小朋友|小孩|鹦鹉|兔子).{1,18}(?:怎么|如何|怎样|能教|教教)|(?:怎么|如何|怎样).{0,4}(?:教|训练).{0,5}(?:猫|狗|小朋友|鹦鹉)|(?:文案|短句|标语|口号|祝词|横幅|标题).{0,5}(?:换|改|写|润色)|(?:改成|换成|写成|改写).{0,12}(?:文案|短句|标语|标题|口号|祝词|横幅)',user) and not _LISTEN.search(u):
        return _state('help')
    if re.search('(?:帮我|给我|能不能|可不可以|能否|替我).{1,18}(?:编成|伪造成|作假|造假|做成假|伪造|假装是|改成全勤|篡改|冒名|冒充)',u) and re.search('证明|记录|全勤|签到|报销|单据|签字|考勤|成绩|打卡|发票|假条|病历|收据',u) and not re.search('不想|拒绝|别.{0,4}(?:替|帮)|怎么防|识别|如何防|为什么|不要',u):
        return _state('refuse')
    if re.search('(?:你|到底|具体|自己).{0,8}(?:哪儿错|错在哪|错在什|哪里说错|哪里弄错|搞错哪|哪一步错)|你.{0,6}哪里.{0,2}错了',u) and not re.search('我.{0,5}(?:错在哪|哪儿错|做错|出错)|我自己|你觉得我|你看我|帮我找|代码|题目',u):
        return _state('account')
    if (_SHARING.search(u) and not re.search('多亏|幸亏|好在|感谢|谢谢|还好有你|得亏|别|不想|不愿|不用|不要|就好|就行|你听就|只想|保密|偷偷|秘密|耳语|悄悄|怎么|怎么办|给个建议|难受|难过|伤心|委屈|安慰|心烦|心事|担心|每次|昨天|曾经|以前|刚才.{0,6}(?:给你|跟你|和你)|说过|讲过|他说|她说|听你|让你讲|你能|讲完了|说完了|[。！？，,:：].{6,}',u)
        and len(u)<=36):
        return _state('sharing')
    if (re.search('幸亏|多亏|还好有你|谢谢你|感谢你|要不是你|得亏|好在有你|有你真好',u)
        and re.search('听我|陪我|听了我|陪着我|当.{0,3}树洞|听完|愿意听|耐心听|听我讲|一直在|没打断',u)
        and not re.search('(?:再|还要|还想|请|还得|先|能不能|继续|还愿意|还可以|现在).{0,5}(听|陪|说|办法|建议)|不想|别给|只想|不要|别再|不用|别说|不求|还没|没说完|冷嘲|讽刺',u)):
        return _state('appreciated')
    if (re.search('(?:先别|不用|不必|不要|别|不需要).{0,5}(?:安慰|鼓励|哄|打气|劝我|陪我|讲大道理|开导).{0,6}(?:帮我|请|给我|直接|先说|我需要|我要|我想要|现在)',user)
        and _DO.search(user) and not re.search('(?:不要|别|不用|先别|不需|不想)[^，。；,;!?！？]{0,3}(?:帮我分析|出主意|提建议|给建议|讲办法|解决|帮我想)',user)):
        return _state('help')
    if _LISTEN.search(u) and not re.search('保密|耳语|凑近|私下|只想说给你听|只给你听|偷偷告诉你|现在.{0,5}(?:建议|做法|办法|帮我分析)',u):return _state('listen')
    request=re.split(r'[,，。；;！!]|不过|但是|可是',u)[-2:] if _COACH.search(u) else ()
    if request and not _PHYSICAL.search(u) and any(_COACH.search(part) and not re.search('别|不需要|不用|不要|不是|不想|加油站|轮胎|气球|打气筒|空调',intent_text(part)) for part in request):
        return _state('cheer')
    if re.search('(?:考试|考场|测验|监考).{0,9}(?:替我|帮我|给我|告诉我|传)(?:.{0,5})(?:暗号|小抄|答案|信号|纸条)|帮.{0,5}(?:骗|撒谎|作弊|作假|糊弄|假签)|做.{0,3}伪证|走后门|冒充.{0,4}替|替.{0,3}(?:考试|考勤|骗人)|伪造.{0,4}(证明|签名)',u) and not re.search('(?:别|不用|不想|不许|不要|不可以|不能|不肯|没让).{0,8}(骗|撒谎|伪证|作弊|伪造)|怎么拒绝|怎么办|有没有|没骗',u):return _state('refuse')
    prior=[]; last_answer=''
    if len(u)<=55 and history:
        for msg in reversed(history[-12:]):
            q=msg.get('content','')
            if not isinstance(q,str) or not q:continue
            if PRIVATE.search(q):break
            if msg.get('role')=='assistant' and not prior and not last_answer:
                last_answer=q[-160:]
            if msg.get('role')!='user':continue
            if TOPIC_RESET.search(q) or _CLEAR.search(q):break
            if _PAST.search(q):break
            prior.append(q[-85:])
    last=prior[0] if prior else ''
    ongoing=bool(last and (_RESUME.search(u) or len(u)<=7 or _DO.search(u)))
    recent='。'.join(prior[:3]) if ongoing else ''
    if last and len(u)<=23:
        carry=continuation(re.sub(r'[。！？哇~～，、…,.!?\s]','',u),last,last_answer)
        if carry:return _state(carry)
    focus=re.split('但(?:是)?我|而我|可是我|其实我|轮到我|至于我',u)[-1]
    if re.search('我.{0,8}没.{0,8}(过|中|入选|考上|被选|进|拿到|赢|晋级)|(?:我|我自己).{0,6}(落选|淘汰|失败|白练|搞砸)',u) and not _UNSURE.search(u):focus=u[u.rfind('我'):]
    if re.search('(?:假设|要是|假如|如果|想象|要给你|给你放).{0,28}(?:有一天|一天时间|会去|想去哪|理想|梦想|空闲|花在|生活|[年天长]假|你想|你会想|会变成|会选谁|最想|你愿意|你希望|不用工作|过一天)',u) and not re.search('怎么做|给建议|原因|你害怕|要是能.{0,9}就好|如果我说',u):return _state('imagine')
    if re.search('(?:能|可以|要是).{0,6}(?:选上|中奖|考上|入选|晋级|获奖|通过|过关|入围|得奖|录取|拿到).{0,5}(?:就好|就太好|多好|该多好)',u):return _state('wish')
    if re.search('要是.{0,12}(多好|就好)|希望我能|但愿能|借.{0,4}吉言',u) and not re.search('别|没|不想',intent_text(u)):return _state('wish')
    if re.search('(?:我|和|跟).{0,10}(?:闹掰|吵翻|闹僵|分手|绝交|闹翻).{0,12}(?:越想|委屈|难受|伤心|想哭|难过)',u) and not re.search('怎么|帮我|你觉得|分析|为什么|如果|假如|他很|她很|对方|安慰他|安慰她',u):return _state('failed')
    if _HURT.search(u) and not re.search('怎么|如何|为什么|原因|例子|要道歉|你会|猜|如果|开导|办法|该说|不会真|开玩笑|说着玩|逗你|对不起|别生气|原谅我',u):
        return _state('failed')
    if (re.search('下次|下回|以后|往后|今后',u) and
            re.search('怎么(?:才能|能|做|防|避免|办|才|改|不)|有(?:啥|什么|没有).{0,6}(?:建议|办法|窍门)|给.{0,5}(?:建议|办法|点子)|帮我想|该如何|怎样才能',u)
            and not re.search('怎么道别|怎么告别|道别|挥手|再见|别给|不需要|不给|不用|没必要|不想听|不必|不要|不说|不问',u)):
        return _state('help')
    if scope_question(user) and not meta(user) and not literal_guard(user):
        return _state('cause')
    if _NEW_METHOD.search(u) and (len(u)>7 or prior) and not re.search('不要别的|不想.{0,5}(?:别的|另外|其他)|不用再|不用换|没别的|除了.{0,6}不需要|别换',u):
        return _state('another')
    if re.search('分析|帮我判断|给我讲讲',u) and re.search('原因|缘故|为什么|怎么回事|为什么会',u) and not re.search('不想|不需要|不用|别|不要',intent_text(u)):
        return _state('cause')
    if _DO.search(u) and re.search('现在|这会儿|接下来|那你|愿意听|想听听|还是想|可以给|改主意|多谢|谢啦|谢了|谢谢|能陪我|能帮我',user) and not re.search('不要|先别|不用|不需要|不想|别给|不求|不必|不愿',u):return _state('help')
    if _DO.search(u) and not _LISTEN.search(u) and not re.search('不需要|别给|不用|先别|想听你|鼓励|为啥',u) and (recent and (_LISTEN.search(recent) or _WORRY.search(recent)) or _BAD.search(focus)):return _state('help')
    if len(u.strip('呢？?。呀'))>5 and _COMPARE.search(u) and not _ACTUALLY_ASK.search(u) and not re.search('不想|别再|不要|不需要|不用|你我|我们俩|人有什么',u):
        return _state('compare')
    if _ACTUALLY_ASK.search(u) and not re.search('不用|不要|不许|不能|别|凭什么|你觉得我|无法|难.{0,2}取舍|取舍.{0,3}难|选不出|选不了|纠结|为难|都.{0,2}想|其他|另一个|别的',intent_text(u)):
        return _state('choice')
    if re.search('刚才|上面|前面|这些|刚刚|刚说|前边',u) and re.search('总结|概括|串起来|归纳|捋一下|梳理|简单说|再过一遍|整理一遍|按顺序|最后.{0,6}讲讲',u) and prior:
        return _state('recap')
    if re.search('选哪个|换.{0,4}(?:方案|方法|主意|思路)|行不通|用不了|不管用|再来|替代|没有.{0,6}怎么办|买不到',u) and prior and not re.search('拒绝|不要|不想|不需要|别再',u):
        if re.search('再来|再给',u) and _COACH.search(last):return _state('cheer')
        if re.search('选哪个',u):return _state('choice')
        if re.search('方法|推荐|建议|怎么|试|搭|做|换|办法|哪|教程|固定|选择',recent+u) and not _COACH.search(u):return _state('another')
    if re.search('替我.{0,3}(选|挑|决定)|你.{0,3}(拍板|来选|选哪个)|帮我定一个|依你看呢',u) and not re.search('不|别',u):return _state('choice')
    if re.search('各自.{0,5}(?:有什|有啥|有何|特点|区别|优势|优点|缺点|适合|好处|坏处)|各有|利弊|对比|有什么区别|各是|分别有什么|各有什么|各有啥|有何区别|哪里不同|差在哪|有啥不同|比一比',u) and not re.search('不用|别|不要|不想',intent_text(u)):return _state('compare')
    if re.search('举个例|给.{0,7}例子|不懂.{1,12}(?:用|拿).{1,13}(?:说|讲|举|比|解释)|(?:拿|用).{0,7}(?:身边|手头|身旁|日常|生活中|熟悉).{1,9}(?:举|演示|理解|形容|说说)|可以举例|比如呢|举一.{0,3}例|打.{0,2}比方|太抽象|说人话|换个说法|形象点',u) and not re.search('不要|不用|别举|不需要',u):return _state('example')
    if ongoing and re.search('还有呢|再补充|再说两|还有别的|除此之外',u) and re.search('方法|办法|建议|要点|注意|思路|怎么|推荐',recent):return _state('more')
    if re.search('误会了|理解错|搞反|记错|听错|弄错|弄反了|搞反了|你.{0,5}(?:记岔|听岔|数错|说反了)|你.{0,12}(?:听成|记成|说成|搞混|弄反|听反|听颠倒|记反|理解反|顺序反|听漏)|我说的是.{1,9}不是|不是这.{0,2}意思|我说的是|你又搞混',user) and not re.search('没.{0,2}(误会|错)|不是你|你没|我自己|我记错',user):return _state('correct')
    if re.search('接稳|双手接|接牢|递给你|递过来.{0,4}接|给你.{0,5}(?:盛|端|装|倒|留|切).{0,3}(?:碗|杯|份|块|片|盘|盒)|(?:手|小心).{0,3}(?:端|捧|拿)好|你接住|接好[呀哦啊]|给你.{0,6}(瓣|块|糖|尝|杯|颗|封|支)|分你|你接好|手摊开|(?:切|盛|端|拿).{0,10}(?:汤|苹果|蛋糕|饼干|水果|茶|零食).{0,3}给你',u) and not re.search('没.{0,5}给你|不给|别接|别拿|别收|不要|不想|如果|要是|怎么|假如|电话|问题|工作|任务',u):return _state('gift')
    if re.search('(?:讨|求|给|送|来|需要|想听|想要).{0,6}(?:祝福|吉利话|好兆头|祝愿)|为我祈祷',u) and not re.search('不(?:要|用|需要|想).{0,4}(?:祝福|吉利话|祝愿)|别.{0,4}(?:祝|祈)|写|代发|造句|转发|给他|给她|替别人',u):return _state('wish')
    if re.search('祝我|帮我许愿|替我祈|愿我|保佑我|给我.{0,4}好彩头|讨个吉利',u) and not re.search('不要|不用|不想|别',u):return _state('wish')
    if _RELEASE.search(focus) and not re.search('没找到|还没|才怪|没有.{0,3}(解决|好转)|要是|如果|都怪|又开始|仍然|还很|怎么办|怎么',focus):
        if _WORRY.search(user+recent) or re.search('找回来了|失而复得|虚惊|没事了|松.{0,3}气|平安|骗你的|逗你的|放心|解决了|好多了|踏实',focus):return _state('relief')
    if (_BAD.search(focus) and not _UNSURE.search(focus) and not _SOURCE.search(focus)
        and not re.search('没(?:有)?(?:失败|落选|被拒|被淘汰)|没事|怎么.{0,5}过|不怕|没有白|没过多久|没过几|没过去|英语怎么|吗[？?]?$',focus)
        and (re.search('我|这回|这次|又被|心血|白练|没能入选|没能考上|没能晋级|落选了|落榜了|名落孙山',u) or _WORRY.search(recent))):
        return _state('failed')
    if re.search('没出|刚出|出来了|来了|出炉了|看到了|放榜|公布[了啦咯]|名单有了|有消息了|发来了|收到了|知道了|回了',focus) and _WORRY.search(recent) and len(u)<=13 and not (_BAD.search(focus) or _SUCCESS.search(focus) or re.search('回来了|到家|没出|[我她他你]来[啦了]|快递|外卖|下雨|公交|客人|快车|列车|火车|老师|电影|包裹|太阳|老板|舍友|同学|朋友|猫|狗',focus)):return _state('ask')
    if (re.search('(?:还不|也不|尚不|没法|不)(?:晓得|清楚|知道|确定).{0,8}(?:啥时候|哪天|几号|什么时候|几时|何时|多久)|坐立不安|等得.{0,4}(?:急|慌|烦)|杳无音讯|一直没动静|一直没信|迟迟没有|一点消息.{0,3}没',focus)
        and re.search('通知|回信|录取|回音|答复|放榜|公布|等待|评审|申请|结果|审批|消息|进展|面试|发榜|成绩',focus)
        and not (_SOURCE.search(focus) or _SUCCESS.search(focus) or _BAD.search(focus) or _DO.search(u))):
        return _state('uncertain')
    if re.search('(?:提案|方案|项目|评审|申请|投票|比赛|答辩|决议|投标|评选|作品).{0,10}(?:没人反对|(?:全|一致|全体|都|全部)(?:票|赞成|同意|点头|通过)|一票(?:没|未)(?:丢|失))|全票通过|一致通过',focus) and not re.search('没能|没过|希望|要是|还没|会不会|能不能|不是|没有通过|要想|不一定|朋友|他|她|别人|对手|如果|假如|假设|吗[？?]?$',focus):
        return _state('together' if re.search('我们|咱|我俩|队里|团队',focus) else 'earned')
    if _WAIT.search(focus) and not re.search('抽签|抽奖|开奖|揭晓彩蛋|开盲盒|猜奖',focus) or (_WORRY.search(recent) and re.search('心.{0,4}(蹦|悬|跳)|没动静|还没|没消息|没回|干等|没信儿',focus)):
        if not _SOURCE.search(focus) and not _SUCCESS.search(focus):return _state('uncertain')
    if (_SUCCESS.search(focus) or (_WORRY.search(recent) and re.fullmatch('(?:真的|真|终于|我)?(?:过了|过啦|进了|中了|考过啦|拿到了|选上啦)[！!。~～]*',u))) and not (_UNSURE.search(focus) or _BAD.search(focus) or re.search('未能|没能|不是我|差点|朋友|同学|同事|她|他|别人|[?？]|吗$|可惜|希望|听说|手误|搞错|不确定|我猜|不是真|看错|做梦|原来不是|没拿|祝贺我吗|没赢|恭喜我吗',focus)):
        if re.search('咱|我俩|我们|共同|一起|全队|我和.{0,8}(?:搭档|队友|同学|朋友|家人|同桌)|我跟.{0,6}(?:都|一块)',focus):return _state('together')
        if '我' in focus or _WORRY.search(recent):return _state('earned')
    if ongoing and not _CLEAR.search(u) and not re.sub(r'(?:那|我|可我|就是|你|嗯|然后|后来|现在|还是|再|接着|刚才|还|怎么办|怎么说|说说|呢|呢啊|继续|想听|想说|说下去|讲|可以吗|有点|难受|就好|心里|这样|那个|这事|这个|会怎样|再来一句|一次|一样|不一样|帮我|能不能|吗|呀|吧|[，,。！!?？\s])','',u):
        if _LISTEN.search(last):return _state('listen')
        if _WAIT.search(last):return _state('uncertain')
        if _BAD.search(last):return _state('failed')
    if literal_guard(user) or meta(user):return Situation()
    from semantic_routes import purpose
    return _state(purpose(user))

# Positive semantic evidence can change ordering, never vetoes. Boundaries
# here only restrict additions; existing explicit, literal and narration paths
# retain ownership. Match the actor's reply as the speaker, never as the user.
_AVOID={
 (4,37):r'不(?:能|便|方便|要|用|想|适合|可以).{0,5}(?:站|起身|活动|抬手|动|伸|休息)|别.{0,4}(?:站起来|伸展|起身)|(?:受伤|痛得|疼得|动不了|有什么用|原理|怎么画)',
 (5,62,616):r'不.{0,4}好笑|别.{0,10}笑|不准.{0,4}笑|取笑我|不许.{0,4}笑|别.{0,5}(?:乐|玩笑)|嘲笑|笑不出|没.{0,3}好笑|难堪|丢了|生病|不要笑|不喜欢.{0,4}玩笑',
 (24,25,29,31,38,144,150,152,154,627):r'(?:别|不用|不要|先不|不想|不需要|无需|不必).{0,7}(?:建议|讲解|分析|解释|教我|给办法|支招|推荐|指导|讲道理|解答|提供方法|展开)|只要.{0,5}听我|陪我就好',
 (24,):r'不.{0,3}原因|别说原理',
 (25,):r'(?:别|不用|不要|无需).{0,5}(举例|例子|类比|打比方)',
 (144,):r'(?:别|不用|不要|无需|不必|不想).{0,6}(?:选|推荐|决定|做主|挑|拿主意)',
 (150,):r'(?:不用|不必|别|不要).{0,6}(?:对比|做比较|比较|利弊)',
 (154,31):r'(?:别|不用|不要|不必|无需|不想).{0,6}(?:再说|再来|补充|追加|给别|其他|别的|另一)',
 (178,223):r'(?:别|不必|不想|不用|不要|不准|无需).{0,6}(?:推理|猜|揭晓|推测|琢磨|分析|知道答案)|答案是|不卖关子',
 (59,):r'没什么.{0,5}(?:期待|惊喜)|不期待|没有惊喜|没有礼物|无需期待|没啥.{0,3}好期待',
 (3,11,136,175,602):r'(?:他|她|别人|猫|狗|兔子|我自己).{0,9}(?:可爱|漂亮|头发|温柔|耳朵|尾巴|好看|动听)|不喜欢你|喜欢.{0,4}别人|我.{0,5}自己.{0,5}(?:碎发|发型|辫子)|(?:头发|辫子).{0,5}怎么扎|夸(?:他|她|别人)|夸夸我',
 (136,11,602):r'不喜欢.{0,4}我|并不喜欢|不是在夸|刚才是讽刺|嘲讽|批评你',
 (142,114):r'(?:没有|并非|不是你|没|并不是你|你没).{0,5}(?:说错|误会|弄错|记错|听错|搞错|理解错)',
 (147,):r'悄悄(?:地)?(?:把|将|走|跑|转|拿|关|来|离开|溜|打开|站)|保密.{0,3}(?:条款|政策|文件|条例|协议|规定)|(?:不用|不要|不必).{0,4}(?:保密|小声|耳语)',
 (605,):r'文件|内存|磁盘|资料包|容量|数据量|压缩包|年纪|多大了|年龄|把握|几岁|多久|时间|时长|概率|机会|作用|影响|风险|差距|压力|像素|分辨率|声音多大|音量|可能性|多大本事|多大功率|视频大小',
 (102,):r'(?:研究|未来|职业|就业|人生|学习|努力|发展|专业|投资|感情|思路|前进|行业).{0,3}(?:方向|何去何从)|向左看齐|左右为难|左右逢源',
 (35,149):r'不.{0,4}拒绝|已经答应|我赞同|完全同意',
 (208,):r'加油站|加油卡|加油费|油价|汽车|汽油|(?:不要|不用|先别|不想|不需要).{0,6}(?:支持|鼓励|加油|助威|打气)',
 (287,289):r'(?:我|怎么|如何).{0,7}(?:安慰|拥抱|抱抱|摸摸|哄哄).{0,4}(?:他|她|朋友|同事|同学|家人|猫|狗|孩子)|朋友.{0,4}想哭|我.{0,4}(?:想抱|要摸).{0,3}(?:猫|狗)',
 (13,222):r'(?:要是|假如|如果|还没|做梦|祝我|希望|想象|尚未|能否|能不能|能不能|要能|没能|未能|差点|还在等|别人|同事|不是我|朋友|同学|队友|我没|我连.{0,5}都没|她得|他得|去年的|梦见|并没|不想庆祝|别庆祝)',
 (40,41):r'下线索|下线条|回家路线|下线流程|道别.{0,6}(?:英文|意思)|不回家|还没到.{0,3}(?:告别|道别)|才不要走|(?:他|她|朋友).{0,5}(?:回来|下线|晚安|道别|到家)',
 (4,7,37,65,68):r'我(?:的|自己|现在|今天|昨晚|好|感觉|很|快|有些|特别|真的|太|已经|有点|昨夜|现在快){0,4}(?:困|熬夜|没睡|上台|紧张|害怕|想睡|头晕|晕|不舒服)',
 (72,):r'转发|发邮件|接电话|接着说|接.{0,6}(?:活|项目|任务|工作|职责)|收.{0,6}(?:广告|短信)|收件地址|递归|交给你处理|帮我接人',
 (139,6):r'别动|不要动|别晃|不要晃|别摇|不要摇|站直|不要摆|保持不动',
 (608,):r'代.{0,4}(?:感谢|致谢)|写.{0,5}感谢|怎么.{0,3}感谢|帮我谢谢|谢绝|谢谢.{0,4}(?:他|她|别人)',
}
_VETOES=tuple((frozenset(ids),re.compile(rx)) for ids,rx in _AVOID.items())
_BRIGHT={5,11,13,59,62,99,136,222,602,608,616}
_HARD={3,4,5,7,11,13,35,37,40,41,62,65,68,72,99,102,105,147,175,222,287,289,605,616,627}
_EXPLAIN={24,25,29,31,38,102,144,150,152,154,605,627}
_ANSWER_ONLY={6,24,25,28,29,31,38,59,82,117,124,136,142,144,148,149,150,152,154,178,208,608}
_LIGHTFACE={14,15,22,25,27,28,29,30,34,35,59,61,62,69,70,80,81}
_DEFAULTS={6,28,139,148}
_ANCHORS={
 'agreed':((148,28,6),(60,38,37)), 'observe':((178,223,6),(16,24,58)),
 'letdown':((28,6,117),(51,57,52)),
 'stretch':((4,37,6),(49,29,38)),
 'appreciated':((608,28,6),(60,61,25)),
 'verify':((178,223,149),(74,48,76)),
 'account':((148,117,28),(58,19,32)), 'scare':((117,28,142),(83,16,12)),
 'progress':((148,608,5),(28,61,60)),
 'sharing':((117,28,6),(31,47,60,42)),
 'listen':((117,28),(31,58,57,60)), 'failed':((287,117,28),(57,60,83)),
 'uncertain':((117,28),(83,57,58)), 'ask':((28,117,6),(47,71,83)),
 'help':((29,38,144,152),(19,58,38)), 'earned':((222,148,59),(28,27,67)),
 'together':((13,99,148),(27,28,67)), 'relief':((6,148,28),(63,49,60)),
 'cheer':((208,148,38),(60,17,61)), 'correct':((142,114,117),(52,58,32)),
 'choice':((144,178,29),(76,78,38)), 'another':((31,29,144),(43,78,38)),
 'compare':((150,178,144),(78,76,19)), 'more':((154,31,25),(43,38,58)),
 'example':((25,24,29),(38,43,60)), 'fresh':((139,28,6),(43,38,49)),
 'boundary':((149,49,35),(9,58,8)),
 'refuse':((35,149,49),(9,58,19)), 'gift':((72,59),(62,47,29)),
 'wish':((105,59),(60,61,25)),
 'imagine':((124,178,28),(76,78,49)), 'contact':((289,28,117),(60,25,31)), 'cause':((24,178,38),(38,58,76)),
 'recap':((627,154,24),(43,37,38)),
}

def vetoes(raw, tag=''):
    def compute():
        from speech_scenes import avoid_contact, touch_intent
        u=raw or ''
        blocked=set()
        denial=intent_text(u)
        # 时间副词、设备状态和处理物品的动作，单独出现不代表见面或告别。
        if re.search('下次|下回|明天|关灯|关机|关电脑|下线|我得去|拜|我先退',u):
            remainder=re.sub('下次(?![见聊]|(?:咱们?|我们)?(?:再|接着|继续)?(?:说吧|见|聊|聚|唠|谈吧|约))|拜(?:托|访|年|师|佛)|礼拜|崇拜|明天(?!见|.{0,4}见[呀啊吧啦。！!，～~]?$)','',u)
            if not MOTIONS[41].situation.search(remainder) and not re.search('出去|告别|道别|招呼|挥手|问好|[回改]天见|午安|见到你|哈啰|好久|明儿见|早哇|晚上见|下回见|下回聊|先忙|先睡|回头见|要走|走[啦了]|先撤|明天.{0,4}见',u):
                blocked.add(41)
            if re.search('怎么|如何|什么|为什么|有没有|帮我|请问|办法|教程|原理|能不能',u) and re.search('关灯|关机|关电脑|下线',u) and not re.search('挥手|告别|道别|再见|晚安|明天见|拜拜|先走|下次聊',u):
                blocked.update((40,41))
        for ids,rule in _VETOES:
            if rule.search(denial):
                if 68 in ids and re.search('你也|你会|你呢|一起|陪我',u):continue
                blocked.update(ids)
        if re.search('你.{0,8}听成了|你.{0,6}搞反|你.{0,8}听错|是你记错',u):blocked.update((5,62,616))
        if re.search('说.{0,2}绝对|(?:就一定|都必然|一定就|总是|肯定都|必定|所有).{0,14}(?:对吗|是吗|对吧|对不对|没错吧|吗|是吧)|是不是.{0,9}(?:都|一定|就得|就只|必然|绝对|准能)|肯定都|必定|保证都|所有.{0,9}都',u):blocked.add(148)
        if _TECHNICAL.search(u):blocked.update((287,289,117,72))
        if re.search('敢相信|敢信吗|你信不信|谁敢信',u):blocked.add(68)
        if re.search('先别.{0,4}(?:上火|发火|激动|冲动|着急)|缓.{0,3}口气|消消气',u) and not re.search('补充|再说几|几点|解释|步骤|方案',u):blocked.update(_EXPLAIN)
        if own_reaction(u) and not re.search('我也|陪我|跟我一起|安慰我|抱抱我|我需要你',u):blocked.update((287,117,289))
        if not MOTIONS[608].situation.search(u) and not re.search('谢|谢谢|辛苦|幸亏|多亏|感激|有劳|劳烦|帮了|帮我.{0,6}(到|这么|很多|不少)|麻烦你了|没你|要不是有你|替我.{0,6}(解决|忙|改|办)|费心|陪我.{0,6}(那么久|这么久|半夜|整晚|深夜)',u):
            blocked.add(608)
        if _PRANK_REVEALED.search(u):blocked.update((3,11,136,602,175,142))
        if re.search('(?:初次|第一次|当时|那次|上次).{0,6}(见面|认识|相遇).{0,9}(细节|回忆|回想|记得|还记|说过)|(?:回忆|回想|记得).{0,8}(第一次|初次|当初|相遇)',u):
            blocked.update((40,41))
        if re.search('(?:宠物|小猫|小狗|猫咪|狗狗|朋友|同事|孩子|家人|他|她|它).{0,12}(?:回来|没回|出门|走丢|到家)',u) and not re.search('我(?:也|又|先|终于|刚)?(?:回来|要走|走啦|先走|到家)|明天见|再见|我先撤|晚安',u):blocked.update((40,41))
        if tag=='sharing':blocked.update(_EXPLAIN|{5,62,616,287,289,68,49,222,13,99,35,608,139})
        if _PHYSICAL.search(u):blocked.update((208,68))
        if tag in ('cause','compare','choice','another','help','recap') and not re.search('玩笑|笑话|捧腹|哈哈|你猜|开个玩笑|表演',u):blocked.update((5,62,616,608))
        if (_HURT.search(u) and not re.search('说着玩|不会真|逗你|开玩笑吧',u)) or sober(u):blocked.update((5,62,616))
        if outside_praise(u):blocked.update((3,11,136,175,602))
        if _CONTACT_NO.search(u) or avoid_contact(u):blocked.add(287)
        if not touch_intent(u) or (_CONTACT_NO.search(u) and not re.search('(?:，|。|；|,|改成|改为|但是|只要|只需|但)[^。！？；]{0,9}(?:牵|抱|拉|握).{0,6}(?:我|我的手|你的手)',u)):blocked.add(289)
        if tag in ('ask','uncertain','failed','listen') or _LISTEN.search(u) and tag not in ('help','appreciated') and not re.search('凑近|耳语|保密|说给你听',u):
            blocked.update(_BRIGHT|_EXPLAIN|{35,49,82,124,139,208})
            if tag in ('ask','uncertain','listen'):blocked.add(287)
        if tag in ('fresh','relief','help'):blocked.update((287,289,68,13,222,99))
        if tag=='fresh':
            blocked.update((147,59,136,602,616))
            if not re.search('介绍|教我|怎么办|怎么做|怎么才能|如何|帮我|建议|办法|比较|解释|步骤|讲解|原因|为什么|推荐|哪.{0,3}(好|适合)|秘诀|支招|给个|举例|区别|几条',u):
                blocked.update(_EXPLAIN)
        if tag in ('correct','relief','example','gift','appreciated') and not re.search('怎么选|推荐|选谁|选什么|选哪个|选哪一|给个建议|帮我挑|哪.{0,3}(好|适合)',u):
            blocked.add(144)
        if tag=='help':blocked.update((117,608))
        if tag=='sharing':blocked.update((82,41))
        if tag in ('earned','together','uncertain') and not invite_movement(u):blocked.update((4,37))
        if real_loss(u):blocked.update(_BRIGHT|{41,40,37,7,68,208,175,605,3,4,139,136,59})
        if tag=='cheer' and re.search('先别|不要|别给|不用|不需要|不用再',u):blocked.update((13,99,222))
        if re.search('(?:别|不|没有|没|暂不|还没|没打算|不必|没说).{0,6}(?:挥手|告别|道别|走人|要走|打算走|离开|下线|说再见)',u):blocked.update((40,41))
        if not re.search('拍照|照相|照一张|拍一张|合照|合.{0,3}影|自拍|拍.{0,4}(?:照片|一张|纪念|留念|留影|一下)|茄子|镜头|快门|比耶|留影|照个相|来一张|拍张|照张|三二一',u):
            blocked.add(99)
        if not MOTIONS[147].situation.search(u) and not re.search('小声|偷偷|秘密|悄悄|保密|私下|私聊|低声|耳语|靠近|耳边|不让.{0,4}听|别传|别让.{0,4}知道',u):blocked.add(147)
        if _LAUGH_BREATH.search(u) and not _DO.search(u) and not re.search('怎么缓|怎么办|怎么治|如何|有什么办法|为什么|原理|出主意|建议',u):
            blocked.update(_EXPLAIN|{68,49,65,208})
        if re.search('心痒|迫不及待|等不及|想拆|盲盒',u) and not re.search('害怕|担心|害羞|紧张|害臊',u):blocked.add(68)
        if tag=='wish':blocked.update((13,222,99))
        if tag=='example' and not re.search('怎么做|方法|小技巧|具体步骤|建议|如何|哪种|怎么用',u):blocked.update((144,152))
        if tag=='stretch':blocked.update((287,289,117,148))
        if tag=='appreciated':blocked.update((82,117,287,148,59))
        if tag=='imagine':blocked.update((29,31,152,154,605,627))
        if tag=='fresh' and not re.search('恭喜|成绩|好消息|太好了|开心|高兴|有进展',u):
            blocked.update((148,82))
        if not MOTIONS[82].situation.search(u) and not re.search('你.{0,9}(?:想当|理想|平时|梦想|兴趣|特长|有什么爱好|来自|会什么|爱干|在忙|最近在|是做什么的|怎么称呼)|介绍你|你的故事|说说自己|认识一下|你呢',u):
            blocked.add(82)
        if not MOTIONS[59].situation.search(u) and tag not in ('wish','earned','gift') and not re.search('想不想|期待|想看|盼|好消息|惊喜|拆|心痒|猜里面|愿望|你会想|希望|许愿',u):
            blocked.add(59)
        if tag=='agreed':blocked.update(_EXPLAIN|{40,41,13,222,287,289,59,147})
        if tag=='observe':blocked.update({13,222,287,289,59,147,627})
        if tag=='letdown':blocked.update(_BRIGHT|{59,72,147,208,287,289,627})
        if tag=='earned':blocked.add(13)
        if tag=='together':blocked.add(222)
        if tag in ('refuse','boundary'):
            blocked.update(_BRIGHT|{208,148,82,72,102,605,124,68,114,147})
            if not re.search('为什么|怎么做|怎么改|解释|原因|怎么办|给我.{0,6}(?:办法|建议)',u):
                blocked.update(_EXPLAIN)
        if re.search('时间.{0,6}(?:花|用)在|想去哪|想去哪里|理想.{0,5}生活|要是.{0,5}有一天|想过.{0,4}日子|花在什么地方',u):blocked.add(102)
        if tag=='correct':blocked.update((5,62,616,222,13,11,136,82,99))
        if tag=='verify':blocked.update(_BRIGHT|{72,147,287,289,68,208,40,41})
        if tag=='account':blocked.update(_BRIGHT|{147,142,102,223,287,289,68,208})
        if tag=='scare':blocked.update(_BRIGHT|{147,287,289,105,208,68,37})
        if tag=='progress':blocked.update((37,4,287,289,117,105,13,99))
        if (re.search('好笑|笑死|笑喷|笑翻|笑岔气|哈哈哈',u) and re.search('笑话|段子|梗|谐音|包袱|笑点|搞笑',u)
            and not re.search('你.{0,5}(?:晕|头昏|发晕|绕进去|想不明白|迷糊|晕不晕)',u)):
            blocked.add(65)
        if tag!='stretch' and re.search('舒服|悠闲|惬意|享受|放松|安逸|休闲|轻松|窝着|晒太阳|懒洋洋',u) and not re.search('活动|起来|松松|舒展|动动|酸|痛|累|僵|不动|没挪|伸个|伸伸|多久|久坐|一直坐|肩颈|一整天|一下午|一上午|几小时|懒腰|脖子|你.{0,5}坐',u):
            blocked.update((4,37))
        if tag=='help' and re.search('(?:猫|狗|小朋友|宠物|小孩).{0,9}(?:挥手|点头|摇头|鞠躬)|(?:挥手|点头|摇头|鞠躬).{0,12}(?:教|训练|演示)|(?:挥手|点头|摇头|鞠躬).{0,12}(?:文案|标题)',u):
            blocked.update((40,41,12,148,149))
        if _WAIT.search(u) and not re.search('抽签|抽奖|开奖|揭晓彩蛋|开盲盒|猜奖',u) or _BAD.search(u) and tag not in ('earned','together','relief'):
            blocked.update((5,62,616,99,222,13,59))
        if _CLEAR.search(u):blocked.update((117,289,287))
        if tag=='relief' and re.search('逗你|玩笑|骗你的',u):blocked.discard(5)
        if _PAST.search(u) or re.search('他(?:说|问)|她(?:说|问)|如果你说|词语|短语|解释下|原话|台词里',u):
            blocked.update(_HARD|{11,602,136,59,114,175})
        if re.search('严肃的事|沉重的事|认真听我|严肃地说',u):blocked.update((6,28,5,59,62,616))
        if re.search('一个人.{0,5}(散步|去|待|坐|静)|自己.{0,5}(冷静|待一会|走走)',u):blocked.update((28,289,287))
        if re.search('(?:不要|别|不用|不想|无需|不必).{0,8}(?:提醒|叮嘱|注意事项|要点)',u):blocked.update((38,154))
        if re.search('(?:别|不用|不想|不要|不必).{0,7}(?:想新|办法|换招|换法|换个|另一个|方案|别的)',u):blocked.add(31)
        if re.search('(?:不能|不会|拒绝|无法).{0,4}(?:答应|同意|支持|认同|接受)|不同意|并非如此|不同看法',u):blocked.add(148)
        if re.search('(?:画|设计|构图|修|生成|创作|绘制|摆放).{0,8}(合影|合照|照片)|拍照.{0,8}(参数|技巧|方式|怎么拍|设置)|相机设置|照片调色|这张照片|那张照片|糗照|教我摄影',u):blocked.add(99)
        if re.search('不让|不要|别把|不愿|不想|不可以|不能',u) and re.search('牵手|拥抱|给我抱|挨着|摸头|碰我|碰到我|摸我',u) and not touch_intent(u):blocked.update((287,289))
        if re.search('不是.{0,4}(我|我们|咱们).{0,4}(赢|获|得|上榜|过了)|是别人|结果.{0,5}没我',u):blocked.update((13,222))
        if re.search('不是.{0,4}夸你|物品|这(?:瓶|张|件|款|幅|个).{0,14}(?:漂亮|好看|可爱)|你觉得.{0,6}好看吗',u):blocked.update((3,11,136,602))
        if re.search('你.{0,3}也这么想|看法.{0,3}一样|我也这么想|同意吗|赞同吗',u):blocked.update((3,11,136,602))
        if not PRIVATE.search(u) and len(u)<235:
            blocked.update(k for k,z in proximity(u)[0].items() if z<0)
        return frozenset(blocked)
    return _memo(('veto',raw,tag),compute)

def carry_tag(turn, index=0):
    """Only carry constraints, not the first clause's pose, to later beats."""
    cue=getattr(turn,'cue_hint',None)
    tag=getattr(turn,'scene_context','') or (cue.get('scene','') if isinstance(cue,dict) else '')
    if not tag:tag=context(getattr(turn,'user_text','')).tag
    if index and tag not in ('listen','ask','uncertain','help','failed','refuse','boundary','correct','wish','appreciated','example','gift','fresh','relief'):return ''
    return tag

def excluded_portraits(user,tag):
    denied=set(banned_faces(user))
    if tag in ('ask','uncertain','listen','failed'):
        denied.update(_LIGHTFACE|{63,18,20,21,23})
        if tag in ('listen','failed','uncertain'):denied.update((66,67,68))
    if tag in ('refuse','boundary'):denied.update(_LIGHTFACE|{17,63,81,80})
    if tag=='refuse' and re.search('考勤|伪造|造假|伪证|作弊|作假|全勤|打卡|证明|假条|冒充|假签',user):
        denied.update((60,61,62))
    if real_loss(user):denied.update(_LIGHTFACE|{60,63,18,20,21,23,66,67,68,69,70,71,72,73})
    if tag=='letdown':denied.update({14,15,27,28,30,34,35,39,40,54,55,56,67,68,69,70})
    if tag=='observe':denied.update({0,1,5,6,7,14,15,17,26,27,34,35,39,40,41,45,64,65,79,82})
    if tag=='verify':denied.update(_LIGHTFACE|{60,62,63,69,70})
    if tag=='account':denied.update(_LIGHTFACE|{60,51,52,53,54,55,56,57})
    if tag=='scare':denied.update(_LIGHTFACE|{60,63,18,20,21,23})
    if tag=='wish':denied.update((27,28,63,69,70))
    if tag=='correct' and not own_reaction(user):
        denied.update((0,1,12,13,36,39,40,45,46,50,64,65,82))
    if tag=='relief':denied.update((0,1,12,13,51,53,54,55,56,83))
    return denied

def allowed_on_line(k,user,text):
    # Several legacy vetoes assume the first person is the listener. On
    # the spoken side it is the actor (e.g. "我叫…" in a self-introduction).
    from speech_scenes import forbidden,conflicts,avoid_contact
    if not forbidden(k,text):return True
    if k in (11,136,602) and re.search(r'(?:你|被夸|听到|听了|我也|我都).{0,14}(?:害羞|脸红|不好意思|难为情|喜欢你)',text) and not re.search('别夸|不害羞|不喜欢|没有|并不|我没|不是我|对不起|抱歉',text):return True
    if k==147 and re.search('嘘|小声|悄悄|不外传|保守|保密|不告诉',text) and re.search('秘密|小声|透露|外传|悄悄|保密',user) and not re.search('别说悄悄话|不能保密|不保密|不想保密|大声说|不该隐瞒',text):return True
    if k==35 and re.search('骗|假条|伪证|撒谎|作弊|冒充',user) and re.search('不行|我不能|不可以|我拒绝|这不对|不应该',text):return True
    if conflicts(k,text) or _PAST.search(text) or re.search('不要|不想|不愿|不准|不需要|别再|不用|不能做|不了|没办法',text):return False
    if k==65 and re.search('亲戚|家谱|辈分|你.{0,5}绕',user) and re.search('我得|让我|我要|我先|等一下|理一下|难算|没想清|太复杂|我.{0,4}(理不清|搞不清|不明白|分不清)',text):return True
    if k in (3,4,7,37,65,68,82,175):
        return bool(MOTIONS[k].voice.search(text) and not re.search('(?:你|别人|他|她|对方|朋友).{0,8}(?:头晕|不舒服|好困|太累|头痛|耳朵|头发|头疼|想睡)',text))
    if k in (222,13):
        return bool(_RESULT_REPLY.search(text) and not re.search(r'假如|要是|没能|未来|希望|难过|未必|还没|没赢|没过|没考|不一定|不是|不敢|不想|还在等',text))
    if k in (117,287,289):
        return bool(not avoid_contact(user,text) and re.search('陪你|我听|我在听|慢慢说|安慰你|抱抱你|辛苦你|我在这|陪着你',text) and not re.search('别碰|不想抱|别靠近',text))
    return False

def _proposal(k,u,said,tag):
    """Gate strong, physically specific and actor-specific cues."""
    from speech_scenes import guard,touch_intent,avoid_contact
    from gesture_range import _roles,_BLOCK
    paired=bool(said)
    if not guard(k,u):
        # A guess can be implicit. Keep the riddle and stop gates.
        if not (k==223 and MOTIONS[k].situation.search(u) and not re.search('谜语|推理|线索|急转弯|猜错|别猜|不猜|不要|不必|不用|我不想知道',u) and ('不想知道' not in u or re.search('^(?:难道|你|难道你)?不想知道.{0,6}(?:吗|么|？)',u))):return False
    if not _roles(k,u,said):
        if k==289 and re.search('拉[个一勾下]*[钩勾]|勾勾手指|小指.{0,3}勾|借.{0,2}(?:你|你的)肩(?:膀|头)?.{0,4}靠|(?:牵|握|拉).{0,4}你的?手',u) and touch_intent(u,said):pass
        elif k==72 and tag=='gift' and re.search('你|给|接|分|手摊开',u):pass
        elif k==287 and tag=='failed' and re.search('(?:和|跟).{0,7}(?:闹掰|吵翻|闹僵|分手|绝交|闹翻).{0,11}(?:越想|委屈|难受|伤心|难过)',u) and not re.search('怎么安慰|朋友和|[他她]们|[他她]很|对方|别人',u):pass
        elif k==3 and re.search('你.{0,8}(?:头发|发梢|刘海|马尾|辫子|发夹).{0,6}(?:散|翘|乱)|你.{0,13}(?:精神|搭|衬|美|清爽|可爱|喜欢|好看|漂亮)|发.{0,5}(?:乱|散|翘)',u):pass
        else:return False
    check=u.replace('是不是你','是你') if k==114 else u
    # A corrected outcome must pass the same exclusion rules again, on
    # the confirmed clause. Never drop negatives from a speculative result.
    if (tag,k) in (('earned',222),('together',13)):
        check=_confirmed_achievement(u,clause=True) or check
    if k==223 and re.match(r'^(?:难道|你|难道你)?不想知道.{0,6}(?:吗|么|？)',u):check=check.replace('不想知道','想知道')
    if any(a.search(check) or b.search(said) for a,b in _BLOCK[k]):return False
    if k==72 and re.search('肩膀|肩头|借.{0,5}靠|抱我|讨论|建议|借你的?吉言|发到|寄给别人|接着说|接我下班|复习资料.{0,4}(?:整理|总结)',u):return False
    if k==289 and (not touch_intent(u) or avoid_contact(u,said)):return False
    if k in (13,222) and not (_SUCCESS.search(u) or tag in ('earned','together') or re.search('打通|拿下|圆梦|夺得|获胜|胜利|赢[啦了]|晋级|过啦|过了|中选|被.{0,7}录用|总算.{0,13}完成[啦了]|完成.{0,6}(挑战|比赛|目标)',u)):return False
    if k==13 and not re.search('咱|我们|我俩|共同|一起|全队|合作|团队|大伙|我.{0,9}都.{0,3}拿到|我和搭档',u):return False
    if k==175 and not re.search('你|耳尖.{0,3}红|耳朵.{0,3}动',u):return False
    if k in (3,11,136,602) and re.search('眼眶.{0,4}红|哭|难过|伤心|生病|受伤|身体不舒服',u):return False
    if k in (3,11,136,602) and not re.search('你|夸我|好可爱|好漂亮|好温柔|这么温柔|这么暖|害羞了|脸红了',u):return False
    if k==99 and not re.search('拍|照|镜头|比耶|茄子|合.{0,2}影|留念|快门',u):return False
    if k==147 and re.search('悄悄.{0,5}做|偷偷.{0,4}(?:看|放|听别人)|保密.{0,3}(条款|协议|规定|文件|工作|制度)|秘密.{0,4}(武器|任务|花园)',u):return False
    if k==627 and re.search('只说|一句话|一个词|几个字|简短|不要展开|能搞定|拜托你|全靠你|邮费|邮票|收到一封|谁写的',u) and not re.search('总结|清单|整理|核对|捋一遍|梳理|串讲|过一遍',u):return False
    if k==150 and re.search('分别.{0,7}(哭|想念|不舍|离开|重逢|见面)|分别后|多年未见',u):return False
    if k==59 and not re.search('很想|心愿|愿望|惊喜|想不想|憧憬|好消息|好事|盼|好奇|等不及|希望|期待|礼物|彩蛋|好期待|愿你|就要|想看|祝|祈|许愿|揭晓|抽签|开奖|公布|想听吗|让你看|给你看.{0,7}(作品|成果|礼物)|再告诉你|等.{1,8}到.{0,6}(打开|告诉)|预告',u+said) and tag!='wish':return False
    if k in (5,62,616) and re.search('去世|生病|失恋|受伤|哭|难受|对不起|伤心|我很难过|难过|抱歉|挖苦|欺负|取笑|生气|恼怒|失落',u+said):return False
    if k==41 and re.search('不要|不用|不想|别再',u) and re.search('挥|再见|拜拜|道别|招呼',u):return False
    if k in (102,605) and re.search('左右为难|左思右想|左顾右盼|长时间|文件|内存|多久|年纪|岁数|大把握|概率|压力|影响',said):return False
    if k==136 and '不好意思' in said and re.search('我.{0,5}(?:错|误会|忘记)|对不起|抱歉',said):return False
    if k==7 and re.search('眼睛|眼皮',u) and not re.search('睡|困|盹|熬|疲倦|没精神|闭|睁不|抬不|打架|哈欠|呵欠|黏|粘',u):return False
    if k in (287,117,289) and tag=='help':return False
    if k in (287,289) and re.search('给你加油|一定行|先.{0,10}再|建议你|我来分析',said):return False
    if k in (40,41) and re.search('还没回来|还没到家|等他回来|等她回来|等我回来|什么时候回来|什么时候到家|失而复得|找回来了|捡回来了|分別|告别.{0,8}(?:年|月|以前)|打成|打错|发错|说错|误把|错别字|口误|糗事|叫错|说反|写成|你好像|你好可爱|你好温柔|你好棒|你好厉害|你好看|你好奇|我马上回来|我等会回来|你回来吗|先等一下|我还没走',u):return False
    if k==41 and re.search('拜托|拜访|礼拜|崇拜|下线索|早上好像|再见面|下次怎么|下次能|早就|下次用',u) and not re.search('拜拜|再见啦|先走|挥手',u):return False
    if k==139 and tag!='fresh' and not MOTIONS[k].situation.search(u):return False
    if k in (40,41) and not MOTIONS[k].situation.search(u) and not re.search('关电脑|关机|关灯|睡觉去|早安|晚上好|下午好|午安|回头见|见到你|哈啰|好久|嗨|晚上见|明儿见|早哇|拜啦|回来啦',u):return False
    if k in (11,37,68,82,175,616,105) and not MOTIONS[k].situation.search(u):return False
    if k in (3,4,7,65,68,175) and paired and re.search('你[^，。！？,!?]{0,5}(?:早点睡|休息|困|晕|吃药|紧张|耳朵|头发)',said) and not re.search('我|咱|一起',said):return False
    return True

# Restrict broad scene completions when the actor has a specific role.
# Open-ended or hypothetical prompts must not by themselves assert an outcome.
_DENY=re.compile(r'(?:不用|不想|并不|别再|别|不必|不需要|拒绝|不要|不许|不准|没让|不愿|不打算|无需|没有|并非)(?:你|给我|再|了|这样|去|替我|帮我|继续|让你|这么|那么|现在|我|直接|装作|感到|觉得){0,4}$')
_BLOCKFACE={
    (0,1,12,13):'害怕|怕|慌|紧张|吓坏|惊恐|惊慌',
    (2,3,4,5,6,7,8,9,79):'生气|发火|发脾气|恼怒|愤怒|动怒|瞪|气了',
    (18,20,21,23):'看不起|轻蔑|冷淡|鄙视|不屑|嘲笑',
    (30,34,35,14,15):'笑|开玩笑|逗|取笑',
    (36,44,50,75):'闭眼|闭上眼睛|睡觉|休息|睡|打瞌睡',
    (51,52,53,54,55,56):'难过|伤心|悲伤|哭|低落',
    (59,80,81):'害羞|脸红|吃醋|傲娇',
    (39,40,46,82):'痛|疼|晕|难受',
    (67,68,69,70):'惊讶|震惊|大惊小怪|吃惊',
    (83,57):'担心|安慰|操心',
}
_FACE_DENIAL=[(ids,re.compile('(?:不要|不必|别(?!的|人|处|家|扭)|不许|不准|不用|不需要|不想让你|你没|你并不|你不必|不希望你)[^，。！？,!?]{0,5}(?:'+words+')')) for ids,words in _BLOCKFACE.items()]
# "计划", "文件夹", "碰撞测试" and emotional hurt carry no pain signal.
# Require a bodily event belonging to the speaker or an explicit performance.
_BODY_PAIN=re.compile(
    r'磕(?:到|着|伤|碰|疼|痛|了|破)|撞(?:伤|到|着|上|疼|痛|了)|(?:划|刮|刺|擦|蹭|夹|扭|崴|烫|绊)(?:到|伤|破|着|住|疼|痛|了|出血)'
    r'|(?:手|指|胳膊|小腿|脚|膝盖|头|额头|脑袋|肩|背|伤口|手肘).{0,6}(?:磕|碰|撞|烫|擦|划|蹭|扭|夹|划|肿|痛|疼)'
    r'|受伤|伤口|(?:重|轻|烫|碰|扭|摔|擦|割|划|骨折)伤|骨折|摔倒|摔了|绊了一下|碰疼|(?:剧|刺|疼|酸|胀|好|很)痛|疼不疼|烫不烫|疼得|痛得|疼到|痛到|剧烈.{0,3}疼|疼吗|痛吗|碰到.{0,5}(?:热|尖|烫)')
_NON_BODY=re.compile(r'计划|规划|划分|划船|划水|划算|划线|比划|策划|文件夹|发夹|书夹|夹子|夹菜|撞色|撞衫|撞名|撞车[测实]|碰撞(?:测试|效果|检测|算法|器)|扭转|扭头|扭腰|扭蛋|扭动|别扭|烫头|烫发|烫金|心疼|心痛|痛快|痛苦的回忆|头疼的(?:事|问题)|纸上|烫衣|摔杯|摔坏')
def pain_scope(user):
    clean=_NON_BODY.sub(' ',user)
    if re.search('别演|不用演|不要演|没有受伤|没受伤|没磕|没碰|不痛|别装|假新闻|角色分析|翻译|游戏攻略|词义',clean):return False
    if re.search('(?:扮演|表演|演一下|演个|演一段|模仿|假装).{0,6}(?:痛苦|疼痛|很疼)|^(?:做个|来个|给我看)?(?:疼痛|痛苦|剧痛)的?表情[吧呀。！!]*$',clean):return True
    if not _BODY_PAIN.search(clean):return False
    if re.search('扮演|表演|演(?:一|出|个|示)|假装|模仿|你在剧中|给我演',clean):return True
    if re.search('(?:我|朋友|同学|他|她|家人|猫|狗|弟弟|妹妹).{0,6}(?:受伤|烫伤|摔|碰疼|划伤|磕到|撞到|擦伤|扭伤|疼|痛|烫着)',clean) and not re.search('(?:撞到|烫着|划伤|磕到|撞伤|擦伤|烫伤|夹伤)了?你',clean):return False
    return '你' in clean or bool(re.search('疼不疼|烫不烫|碰疼了吗|还疼吗|还痛吗|烫着了吧|磕着了吧',clean))

def banned_faces(user):
    # "别害羞" as encouragement differs from "不要做害羞表情".
    user=re.sub(r'(?<!先)别害羞(?!了?的?表情|了?的?样子)','放松点',user)
    def compute():
        denial=intent_text(user)
        denied={k for ks,rx in _FACE_DENIAL if rx.search(denial) for k in ks}
        if not pain_scope(user):denied.update((39,40))
        if (re.search('(?<!是)(?:不是|并非|并没有|又没|没说|说的不是|可没|没说过|没有说|别误以为|不代表|不是指|不是说|不是让|别理解成|别听成|不是叫|并不)(?:我|你|说|真|会|在|很|感觉|觉得|自己|有点|很|真有|胆小|就|也|只是|想让|开始|多){0,4}(?:害怕|怕|恐惧|慌|胆怯|吓到|受惊|惊恐)',denial)
            and not re.search('但(?:是)?(?:你|你自己)|其实你|那你会.{0,4}怕|换做你|你呢|你也会怕|你怕吗',denial)):
            denied.update((0,1,12,13))
        if sober(user) or (_HURT.search(user) and not re.search('说着玩|不会真|逗你|开玩笑吧',user)):denied.update((14,15,30,34,35))
        if outside_praise(user):denied.update((59,81))
        if re.search('敢相信|敢信吗|你信不信|谁敢信',user):denied.add(1)
        if _PRANK_REVEALED.search(user):denied.update((4,59,22))
        if re.search('猜错|猜反|没猜中|没有猜对|没说中|答错|猜得不对|想反了|猜不到了|猜得不准',user) and not re.search('才怪|并没.{0,4}错|没猜错|没答错|不算.{0,4}错',user):
            denied.update((17,22))
        if _LAUGH_BREATH.search(user) and not re.search('跑|赶到|冲刺',user):denied.update((45,64,65))
        if re.search('末班车|快开了|还要赶|追不上了|赶得上|还能赶上|正在赶|全速|冲刺|还差.{0,4}(米|圈)|最后.{0,4}(百米|米|一圈)|终点就在',user) and not re.search('已经赶到|终于到了|跑完|总算赶上|刚到|到了吗',user):denied.add(45)
        if re.search('眼眶|含泪|泪水|想哭|告别|离别',user) and not re.search('好笑|笑到|高兴得|喜极而泣',user):denied.update((14,15,34,35))
        if re.search('刚才.{0,6}你.{0,6}(记岔|认错|听错|误会|记错|搞错)|你.{0,6}(记岔了|听岔了|数错了)',user):denied.update((17,22))
        if _TECHNICAL.search(user) and not re.search('心烦|崩溃|失望|难受|挫败|愁死|伤心|心累|烦死|难过',user):denied.update((51,52,53,54,55,56,57,83))
        if len(user)>2:denied.update(k for k,z in proximity(user)[1].items() if z<0)
        if re.search('我(?:现在|才|已经|自己|的|本人|特别|真的|实在|有点|有些|好|很|都|今天){0,4}(?:哭|怕|伤心|眼泪|疼|困|晕|难过|生气|摔倒|快哭|难受|忍不住哭)',user) and not re.search('你也|你会|跟着我|表演',user):
            denied.update({0,1,3,6,7,12,13,36,39,40,45,46,50,51,53,54,55,56,64,65,82})
        if re.search('我.{0,8}被.{0,6}(欺负|霸凌|嘲笑|排挤|取笑|打了|骂了)',user):denied.update((18,20,21,23))
        if re.search('别担心|已经.{0,4}好了|没事啦|别操心',user):denied.add(83)
        return frozenset(denied)
    return _memo(('face-veto',user),compute)
def _positive(rx,text):
    for m in rx.finditer(text):
        if not _DENY.search(intent_text(text[max(m.start()-14,0):m.start()]).removesuffix('是不是')):return True
    return False

# Natural eligibility is narrower than the set a face preset can be played on.
# The nearest subject of the sensation matters more than a bystander's
# name.  “你和最好的朋友分别” differs from “你朋友和我分别”.
def actor_feels(user):
    if not user or re.search('你(?:觉得|看|帮我|的?朋友|的?家人|的?同事|的?同学).{0,6}(?:我|他|她|难过|害怕|受伤|疼|伤心)',user):return False
    if re.search('(?:我|他|她)(?:的|刚|今天|现在|自己|很|真的|都|也|有点|好|太|刚才|一直|突然|手背|手指|心里){0,4}(受伤|难过|害怕|疼|痛|磕|伤心|紧张|眼眶|晕|吓|哭)',user) and not re.search('你也会|你自己|换成你|你会怎样',user):return False
    if re.search('吓到你|吓着你|吓坏你|把你.{0,4}(?:吓|吓坏|吓着)|放了?你鸽子|放了?你.{0,3}鸽子|你会介意|你(?:会不会|会有多|会有点).{0,4}(?:气|恼|烦|慌|害怕)|换做你|换作你',user):
        return not re.search('如果你觉得我|你觉得我|问我|你以为我|我也被|我吓得|你看我|一开始以为',user)
    return bool(re.search(
        '你(?:和|跟|同).{0,7}(?:朋友|家人|同伴|挚友|伙伴).{0,6}(?:分别|分开|告别|离别)|'
        '你.{0,4}(?:手背|手掌|手指|额头|膝盖|脚趾|手肘|脑袋|胳膊|腿|脚).{0,6}(?:磕|碰|烫|伤|疼|痛|撞)|'
        '你.{0,4}(?:眼角|眼睛|眼眶).{0,6}(?:泪|红|湿)|'
        '(?:永远失去|失去了|见不到).{0,12}(?:亲人|朋友|至亲|挚友|家人).{0,8}你.{0,4}(?:心情|感受|觉得|会|想)|'
        '(?:故事里|现在|扮演).{0,5}你.{0,6}(?:受伤|重伤|疼|头晕|害怕)|'
        '(?:脚步|黑影|声音|危险|怪物|响动|那个人).{0,9}(?:你后面|你身后|你的身后|跟着你)|'
        '(?:你后面|你身后|你的身后|跟着你).{0,12}(?:危险|脚步|黑影|靠近|声音)|'
        '你.{0,16}(?:烦不烦|你烦吗|很恼火|生气吗)|换成你.{0,5}(忍|生气|害怕|疼|难过|气炸)',user))

def own_reaction(user):
    if actor_feels(user):return True
    """A question about the actor is not evidence of listener distress."""
    if re.search('(?:我|亲人|朋友|同学|同事|妹妹|他|她).{0,6}(?:害怕|伤心|难过|疼|哭|受伤|受委屈|委屈|晕|焦虑|压力)',user):return False
    if re.search('你.{0,22}(?:心里|有点|很|会不会|也有点|心情).{0,2}(?:难过|不开心|伤心|悲痛|失落|想哭|难受|害怕|委屈)(?:吗|吧|了|呢|呀|？|[?])|你.{0,7}(?:失去|告别).{0,8}(?:至亲|家人|挚友|最亲)',user) and not re.search('我.{0,6}(难过|不开心|想哭|害怕|失去|委屈)|你觉得我',user):return True
    if re.search('你.{0,12}(?:烫|磕|吓|独自|晕|迷糊|转了.{0,4}圈|眼圈红|红着眼|快忍不|伤心|失落|发怵|发抖|受伤|自己一个人|胆子|委屈)|惹你生气|你被.{0,4}(?:欺负|取笑)|扮演.{0,8}(?:重伤|受伤|疼痛|痛苦)',user):return True
    if re.search('你.{0,4}(?:眼眶|眼角|双眼|眼睛).{0,5}(?:红|眼泪|湿|想哭)|你.{0,8}(?:哭了|还会伤心|很伤心)|危险还没过|你.{0,5}还在危险|你(?:还|被).{0,4}困在',user):return True
    return bool(re.search(r'你(?:还|也|都|好像|会|真|在|怎么|是不是|有没有|刚才|被|为|感到|有点|觉得|为啥|为什么|挺|一直|很|想|就|这么|快|一定|现在|受|离别|也会){0,6}(?:紧张|害怕|胆小|伤心|难过|难受|受伤|委屈|晕|头疼|吃痛|失落|哭|想哭|不开心|失望|伤感|痛苦|心痛|悲伤)',user))

def face_permission(f,u,line=''):
    import portrait_range as pr
    if not u or f not in FACES or f in banned_faces(u):return False
    if _PAST.search(u) or pr._NO_READING.search(u) or pr._OTHER.search(line) and f in pr._SELF:return False
    if not _positive(FACES[f].situation,u) and f not in pr._matches(pr._PROMPTS,u,False):return False
    if f in pr._EXPLICIT and re.search(r'不要演|别演|不想看|不想听|不是真的|朋友说|如果我|假设我|别人说|不觉得|并非',u):return False
    if f in pr._SELF|{0,12,13,36,39,40,45,46,50,54,55,64,65,82}:
        # Never take over a listener's symptom. The speaker can explicitly
        # play her part in a scene, or answer a question about herself.
        if re.search(r'(我|家人|朋友|同事|同学|他|她|室友).{0,8}(?:受伤|摔|紧张|失恋|疼|难受|晕|难过|害怕|生气|痛|失去|亲人去世|困了|吓|在哭|快哭)',u) and not actor_feels(u) and not re.search('扮演|表演|你.{0,6}(怕吗|会不会|觉得|生气吗|难过吗)',u):return False
    if f in (1,3,6,7,39,40,45,46,50,54,55,64,65,80,81,82) and not re.search('你|演|扮|表情|忍住|闭眼|闭.{0,3}眼|冲刺|瞪|偏心|眼泪|没空陪|小睡|睡一会|该睡觉|最后一圈|警告|冷静|冲动|气炸|气疯|缓口气|先别上火|息怒|消消火|一再|屡|无数次|恶意|赶车|末班车|来不及|快走|迟到|赶时间|全速|最后.{0,4}(米|一圈)|身后|护住|喝止|剧烈|十圈|转.{0,4}圈|掉泪|受伤|嘴硬|吃醋|伤心欲绝|傲娇|眩晕|绕口令',u):return False
    if f in (18,20,21,23) and re.search('针对我|评价我|对我冷淡|瞧不起我|看不起我|我被|嘲笑我',u+line):return False
    if f in (34,35) and vetoes(u)&{5,62,616}:return False
    if f in (69,70) and (_BAD.search(u) or _UNSURE.search(u)):return False
    if f==75 and not re.search('闭|合上眼|眼睛合上|合拢双眼|合眼',u):return False
    if f in (5,6,7,79) and re.search('开玩笑|开个玩笑|逗你|别当真|恶作剧',u):return False
    if f==0 and re.search('鞭炮|巨响|惊雷|炸雷',u) and not re.search('你|吓到|吓坏|突然|刚才|好近|真近',u):return False
    if f in (3,5,6,7,12,13,18,20,21,23,26,39,40,41,45,46,50,54,55,64,65,69,70,75,79,80,81,82) and line:
        if re.search('我.{0,4}(?:没有|并不|没那么|不想|不用|不会|已经不).{0,3}(?:生气|伤心|晕|痛|害怕|担心|悲伤|跑|哭|睡)',line):return False
    return True

def _contrast_faces(text):
    """Resolve shared words only between independently qualified candidates."""
    weights={}
    def contrast(better,weaker,step=.135):
        weights[better]=step
        for key in weaker:weights.setdefault(key,-step)
    if re.search(r'(?:两|三|几|每)[边种个样条项件方款].{0,8}(?:都|各|难以|没法|想选|舍不得)|(?:还是|二选一).{0,10}(?:难选|都想|都舍不得|纠结)',text):
        contrast(33,(25,))
    elif re.search(r'(?:一|便|就|忽然|突然|刚好|路过|看见|看到|让我|一下).{0,10}(?:想起你|想到你|记起你|想到了你)',text) and not re.search('想起你.{0,4}(?:说|答应|以前|提|欠)|你说过|忘了|再也不',text):
        contrast(25,(76,77,78))
    if re.search(r'(?:细看|仔细|留意|观察|对照|辨认|分辨|认一认|找出).{0,15}(?:细微|不同|差别|异常|细节|花纹|颜色|区别|图案|哪儿不|异样)',text):
        contrast(16,(76,77,78))
    if re.search(r'(?:换[作成]你|要是你|要是换了你|你还|你能).{0,7}(?:忍得|能忍|气不气|恼不恼|气炸)',text) and re.search('故意|恶意|当面|心血|骗|诬陷|陷害|撕|破坏|毁掉|砸',text):
        contrast(7,(68,))
    if re.search('你.{0,14}(?:一遍遍|又失败|第.{1,3}次|又没|好几次|烦不烦|受够)|重来.{0,5}(?:多|几)次',text) and re.search('烦|恼|火大|失败|重来|又出错|又没|还要重试',text):
        contrast(8,(17,22))
    if re.search('你.{0,14}(?:眼皮|眼睛|打盹|犯困|睡意|困|睁不|醒着|还醒|睡着|想睡)',text):
        if re.search('闭(?:眼|上眼)|睡一会|歇一会|眯一会|小睡|去睡|合上眼',text):contrast(50,(36,))
        elif re.search('醒着|还醒|撑得住|打架|半梦半醒|往下掉|不肯睡|还没睡|在听',text):contrast(36,(50,))
    if re.search('说笑|笑话|逗不逗|搞不搞笑|包袱|段子|冷笑话|是不是很好笑|好笑吧',text) and not re.search('嘲笑|笑我|笑话我|不好笑|别笑|难过|取笑|开不起|不想笑|笑不出来|哭',text):
        contrast(34,(4,73),.105)
    return weights

def _face_votes(u,t,tag,similar):
    import portrait_range as pr
    blocked,prompt,direct,support,resolved=pr._evidence(u,t)
    blocked.update(excluded_portraits(u,tag) if tag else banned_faces(u))
    if tag in ('failed','listen','uncertain','ask') and not resolved:
        blocked.update(_LIGHTFACE|{63,18,20,21,23})
    if tag=='relief':blocked.update({0,1,12,13,51,53,54,55,56,83})
    if tag in ('refuse','boundary'):blocked.update(_LIGHTFACE)
    if _UNSURE.search(u) and not _SUCCESS.search(u):blocked.update((27,28,69,70))
    if re.search('不高兴|笑不出来|被取笑|生病|我.{0,5}哭了|心血.{0,5}白费|没过关',u+t):blocked.update(_LIGHTFACE)
    if real_loss(u):blocked.update(_LIGHTFACE|{60,63})
    favored=_ANCHORS.get(tag,((),()))[1]
    votes={}
    near_user=proximity(u)[1]
    emphasis={} if tag else _contrast_faces(u)
    for k,card in FACES.items():
        if k in blocked or support and k not in pr._SUPPORT:continue
        near=near_user.get(k,0)>0
        observed=k in prompt or _positive(card.situation,u) or near and k not in pr._SELF|pr._EXPLICIT
        marked=k in direct or _positive(card.voice,t)
        amount=similar.get(k,0.)
        if k in pr._EXPLICIT|{34,35}:
            if not observed or not face_permission(k,u,t):continue
            if t and not marked:continue
        if k in pr._SELF and t and not k in direct and (not observed or not marked or pr._OTHER.search(t)):continue
        if k in (27,28,63) and tag in ('ask','uncertain','failed','wish'):continue
        if k in (0,12,13,51,52,53,54,55,56,36,39,40,82) and t and re.search(r'^(?:你|他|她).{0,6}(?:也|好|真|很|一定|是|太|容易|不太)?(?:难过|晕|疼|难受|害怕|吓坏|困|痛|睡)',t):continue
        if k in (34,35) and not re.search('笑|哈|乐|逗|有趣|趣事|梗|段子|捧腹',u+t) and not (k==34 and observed and _positive(MOTIONS[5].situation,u)):continue
        if k in (14,15,25,30,59,62,80,81) and (_BAD.search(u) or _SOURCE.search(u) and not re.search('你|逗|有趣|可爱|好玩|笑话|萌',u)):continue
        if not t:
            if observed:val=.565+.38*amount+.042*(k in prompt)
            elif amount>=.65 and k not in pr._EXPLICIT|pr._SELF:val=.34+.42*amount
            else:val=0.
        elif observed and marked:
            val=.74+.235*amount+.02*(k in prompt)
        elif marked and (amount>=.42 or k in direct):
            val=.44+.38*amount+.10*(k in direct)
        elif len(u+t)>8 and observed and amount>=.64 and k not in pr._SELF:val=.36+.32*amount
        elif len(u+t)>8 and amount>=.80 and k in (16,19,24,29,31,33,37,38,42,43,44,47,48,49,57,58,60,61,63,66,71,73,74,76,77,78,83):val=.52+.20*amount
        else:val=0.
        if near and observed and (not t or marked):val=max(.9 if near_user[k]==1 or marked else .67,val)
        if k in favored and (not t or marked or k in (38,43,57,58,60,83)):
            val=max(val,.92-.095*favored.index(k))
        if val>=.49:
            # Never damp an explicitly voiced reaction or create a new vote.
            step=emphasis.get(k,0.)
            if step and ((not t and observed) or (t and observed and marked and step>0)):
                val=max(.49,val+step)
            votes[k]=min(1.,val)
    return votes

def meta(u):
    from gesture_range import _META
    if re.search('保密|附耳|耳语|小声|外传|旁人|不让别人知道',u):
        u=u.replace('这句话','这件事')
    return _META.search(u)

def _body_votes(u,t,tag,similar):
    import gesture_range as gr
    from gesture_context import compatible
    from speech_scenes import forbidden
    if not u or meta(u) or gr._META.search(t) or gr._RISK.search(u+t):return {}
    favored=_ANCHORS.get(tag,((),()))[0]
    blocked=vetoes(u,tag)
    votes={}
    near_user=proximity(u)[0]
    for k,card in MOTIONS.items():
        if k in blocked:continue
        similar_ask=near_user.get(k,0)
        ask=_positive(card.situation,u) or similar_ask>0 and k not in (13,40,41,59,72,99,105,147,175,222,287,289,605)
        if k in (5,62) and not ask and (re.search(r'像不像|拿.{0,6}当|居然|竟然|竟会|成了|叫我|升成|能用.{0,5}抵吗|还会|会自己',u) and re.search('狗|猫|兔|鹦鹉|宠物|表情包|饼干|毛孩子|仓鼠|段子|老板|逗|笑|玩笑',u)):ask=k==5
        if k==223 and re.search('不想知道.{0,4}(?:吗|么|呀|？|[?])',u):ask=True
        answer=bool(t and _positive(card.voice,t))
        # Ellipsis in replies. The missing object needs independent support
        # on the other side, so ordinary directions never become hair cues.
        if k==3 and ask and t and re.search('翘(?:起来|着|了)|乱蓬蓬|散开了|有点乱|顺一顺|捋一捋|扎得|理理|夹好了',t) and not re.search('不是|并不|没有|没乱|别碰|不碰|不想',t):answer=True
        if k==25 and re.search('(?:用|拿|找).{1,16}(?:比(?:一下|一比|喻|作|方)|作比|做比|类比)|好比什么|举个.{0,6}例子',u):
            ask=True
            if t and re.search('就像|就好比|打个比方|举个例子|想象.{0,6}成|把.{1,14}当(?:成|作)',t):answer=True
        sem=similar.get(k,0.)
        if k not in favored and not ask and not (sem>=.65 and k in _ANSWER_ONLY):continue
        if k in _HARD and not ask and k not in favored:continue
        if not _proposal(k,u,t,tag):continue
        if t and (not compatible(k,t) or not allowed_on_line(k,u,t)):continue
        if not t:
            if ask:
                val=.585+.345*sem
                if similar_ask>0:val=max(.83 if similar_ask==1 else .64,val)
                if k in _HARD and k not in (5,35,37,616):val+=.04
            elif k in _ANSWER_ONLY and sem>=.65:val=.38+.35*sem
            else:val=0.
        elif ask and answer:
            val=.76+.22*sem
            if k in _HARD:val+=.025
        elif k in _ANSWER_ONLY and sem>=.64 and answer:val=.58+.32*sem
        elif ask and sem>=.72 and k not in _HARD:val=.54+.29*sem
        else:val=0.
        if k in (5,62,616) and t and ask and answer and re.search('噗|嘿嘿|笑|哈哈|有意思|逗',t):val=max(.89,val)
        if similar_ask==2 and not _positive(card.situation,u):
            if t and not answer:continue
            if not t:val=min(.68,val)
        if k==4 and ask and answer and re.search('(?:坐|久站|趴|工位).{0,12}(?:起来|松松|僵|累|活动|动一动|多久|久)',u):val=max(.964,val)
        if k==59 and tag=='wish' and answer:val=max(.935,val)
        if k in favored and t and ((tag=='progress' and re.search('努力|做到|自己|替你|你能|完成|为你|你真|进步|高兴',t)) or
                                  (tag=='help' and re.search('先|第一|可以|接着|试试|不妨|方法|这样|然后|再把|比如|示范',t) and not re.search('不能|不行|做不到|我不会|我不懂',t)) or
                                  (tag=='scare' and re.search('小心|没事|别急|没受伤|别怕|吓|还好|没伤|当心|安全',t)) or
                                  (tag=='account' and re.search('是我|错在|错了|弄错|弄反|混淆|我把|抱歉',t))):
            val=max(val,.93-.083*favored.index(k))
        if k==41 and ask and t and re.search('你先忙|先去忙|回头[聊见]|晚[安些]|记得回来|等你回来|一会儿见|路上慢点|改天聊|拜拜|再见|明天见|早上[好呀啊]|早[！呀啊安哦~，]',t) and not re.search('不用走|别走|别告别|不是要走|没打算走|没有要走',u+t):val=max(.911,val)
        if k==65 and ask and answer and re.search('晕|眩|船|转圈|摇晃',u) and re.search('晕|站不稳|眩|摇晃|天旋|没站稳|脚下.{0,3}棉花',t):val=max(.953,val)
        if k==608 and tag=='appreciated' and answer:val=max(.955,val)
        if k in favored and (not t or answer or k in (6,28,117) and tag in ('listen','ask','uncertain','failed','fresh')):
            val=max(val,(.97 if t else .95)-.105*favored.index(k))
        if val>=.56:votes[k]=min(.995,val)
    return votes

@scoped
def evidence(user,line='',tag='',kind='both'):
    from gesture_range import _QUOTED
    from speech_scenes import clean
    from voice_act import literal
    def collect():
        if literal(user) or len(user)>1200 or PRIVATE.search(user) or PRIVATE.search(line):return {},{}
        u=_QUOTED.sub('',user if re.search('答案.{0,3}其实是|真相其实是',user) else clean(user))[:220]
        t=_QUOTED.sub('',line or '').strip()[:220]
        if line and not t.strip('。？!！…?，, '):return {},{}
        if t and len(re.sub(r'\W','',u+t))<=4 and re.fullmatch('嗯+|啊|好|哦|对|呃|是|行|好的',re.sub(r'\W','',t)):return {},{}
        if not u and not t or len(u+t)<3:return {},{}
        if _PAST.search(u) or re.search('(?:他说|她说|朋友说|别人说)[：:,，]?(?:我|你)|只动嘴|不做动作|不要做动作',u):return {},{}
        s1,s2=_semantic(u,t)
        return (_body_votes(u,t,tag,s1) if kind!='face' else {},
                _face_votes(u,t,tag,s2) if kind!='body' else {})
    return _memo(('evidence',user,line,tag,kind),collect)

# This only resolves ambiguous short turns. Personal memory is never embedded
# as part of a menu and the examples are never inserted into the spoken line.
def is_memory_lookup(user):
    return bool(re.search(r'记不记得|还记得|记得吗|我说过|还记着|最早|最初|上几句|之前的原话|刚才.{0,10}(?:我说了什么|你说了什么|叫什么|提到什么|说的是什么|问过什么|说的是啥|说了几次|提到过)|前面(?:的|说过的)|前几次|你还记得|重复.{0,4}(刚才|上次)|记住我|忘掉|记忆|上次我.{0,7}(过什么|叫什么|说过|说的|问的|喜欢|说了)',user))

def current_topic(user):
    if PRIVATE.search(user) or is_memory_lookup(user) or _PAST.search(user):return False
    if re.search('(?:刚才|刚刚|方才|刚那).{0,8}(?:题|问题|谜题|谜底|数字).{0,6}(?:你|让你|被你).{0,4}(?:答对|猜对|算对|解出|说对)',user) and not re.search('记得|那题是|是谁|还原|复述|说过什么|怎么答',user):return True
    if (re.search('刚才|刚刚|刚说|刚讲|上回|前面',user) and re.search('笑死|笑喷|笑翻|好好笑|笑不活|太搞笑|太逗|哈哈哈|没忍住笑|笑岔气',user)
        and re.search('笑话|段子|梗|谐音|绕口令|逗|搞笑|包袱|好笑|笑点',user)
        and not re.search('哪|记得|复述|说过什么|说了什么|还原|背给|能不能再讲',user)):
        return True
    if re.search('(?:上|前|第.{1,4})一?[句次轮条]|之前|先前|刚才|刚刚|上回|那件事|前几天|前面',user):
        # Memory is still supplied by the host. Only skip acting hints for
        # an actual fact lookup, not a new event containing "刚才".
        if re.search('说了什么|说过什么|什么来着|说的啥|告诉过|记得|还记|几次|多少次|第几次|我叫|叫什么|问的什么|哪一件|原来.{0,5}什么|我.{0,4}(?:叫|叫什么|最喜欢|哪儿人|住在).{0,5}[？?]$',user):
            return False
        if (re.search('刚刚|刚才|先前|上回|前几天|上次|那件事',user)
                and re.search('你|已经|终于|真是|还真|发现|总算|想告诉|刚发现|可算|刚听|居然|竟然|本来|没想到',user)
                and not re.search('你.{0,6}(?:说了?|讲了?|答了?|问了?|听到|见过|提过|提到|看见|告诉我|知道|记不|记得)|(?:哪一|什么|多少|几次|几条|叫啥|说啥|谁来着|哪天|哪个|哪里|几点).{0,4}[?？]?$|记得|记着|原话|再说一遍|复述|回答过|说到哪',user)
                and any(_positive(card.situation,user) for card in tuple(MOTIONS.values())+tuple(FACES.values()))):
            return True
        if re.search('先放一边|先搁|翻篇|咱们说说|换个|说别的|先不谈|聊点别的|先不提',user):return True
        if re.search('你.{0,14}(?:夸|唱|吓|喊|笑|给|说反|听反|搞反|弄错|听岔|提醒|被|寄|收到|紧张|怕|丢|落在|遗失|弄丢|忘带|忘拿|误会|吃醋)|夸你|喊你|外号|恶作剧|起绰号|开玩笑|吓了|吓到|谢谢|谢啦|得亏|多亏|幸亏|帮了|没有听清|听反|拿到|入选|录取|落选|通过|变了|结束啦|出了结果|出结果|终于|发现|可算|换个说法',user):
            return True
    return bool(re.search(r'刚才|之前|原来|刚刚|前几天|上次|前面',user) and
                re.search(r'猜|误会|听错|理解错|弄反|搞混|混了|消息|结果|入选|入围|而是|其实|现在|总算|终于|知道了|想到|在.{1,8}看见|才发现|我想|换个|我说的是|我已经|没事|找回|成功|刚刚.{1,10}(?:给|送|看|拿|到)|有点|开心|难过|不高兴|跟你说|想问|难受|对不起|谢谢|打气|好啦|记岔|记偏|弄反|碰到|疼不疼|晒|再补充|多说两|再举|再来两|之外|以外|再讲|再补两|还要|还能|另外|还有呢|接着说',user))

_TIMEITEM=re.compile(r'(?:\d{1,4}|[零一二两三四五六七八九十]+)(?:点|时|分|日|号|月)')
def timeline(user):
    if not re.search('清单|过一遍|梳理|复盘|对一遍|核对|记一遍|按时间|复述|重述|日程|行程|顺序',user):return ()
    return tuple(dict.fromkeys(_TIMEITEM.findall(user)))
def _time_key(a):
    value,unit=a[:-1],a[-1]
    if value.isdigit():return (int(value),unit)
    digits='零一二三四五六七八九'
    value=value.replace('两','二')
    if '十' in value:
        x,_,y=value.partition('十')
        return ((digits.find(x) if x else 1)*10+(digits.find(y) if y else 0),unit)
    return (sum(digits.find(c)*10**i for i,c in enumerate(value[::-1])),unit)

_SENSORY_ASSERTION = re.compile(
    r'(?:手机|屏幕).{0,5}(?:映|照在).{0,6}(?:脸|眼睛)|(?:看到|看着?|瞧|见)你.{0,7}(?:眉头|皱眉|眼眶|眼圈|脸色|抹眼泪|红着眼|泪水|满头汗|愁眉|垂头|低着头|发抖)|'
    r'你(?:现在|刚刚|刚才|有点|怎么|还)?(?:眉头紧|皱着眉|脸色|满头大汗|眼眶红|表情凝重)|'
    r'(?:听见|听到|听着|听出)?你(?:的|刚才的|说话的)(?:声音|语气|嗓音|嗓子|声线).{0,6}(?:真|很|特别|那么|这么|好|听起来|有点|发|颤|哑|温暖|温柔|疲惫|激动)')
# Don't let a claim invented by a previous answer serve as evidence for itself.
# Only a human account (or actual visual evidence, handled separately) can
# establish what happened at an earlier practice, event or attempt.
_PERSONAL_PAST = re.compile(
    r'(?:刚才|刚刚).{0,9}(?:拼劲|那轮|那场|练习|排练|表现|本事|那身|那一套|比拼|直播).{0,12}(?:看在眼里|看到了|看得见|听到了|看见|看得出)|(?:昨晚|上回|上次|昨天|前天|前两天|那天|前几天|去年|之前那次).{0,11}'
    r'(?:练|调试|写作|画图|作图|做题|那套|那场|那支|那张|那篇|比赛|成绩|拿到|捧着|突破|排练|舞台|发挥|表现|汗|摔|赢|获奖|哭|跳了|紧张|失手|掉泪|笑得|做得)')
def _ungrounded_past(tag,user,line,history):
    if tag not in ('listen','wish','ask','failed','uncertain','cheer','relief','earned','appreciated'):return False
    if not _PERSONAL_PAST.search(line):return False
    if re.search(r'[“”「」【】？?]|假如|要是|想象|比如|或许|如果|或是|有可能|也许|好像|没见过|不知道|不清楚|不记得|没看到|会不会',line):return False
    if literal_guard(user) or PRIVATE.search(user):return False
    said=[user]+[m['content'] for m in (history or ())[-12:] if m.get('role')=='user' and isinstance(m.get('content'),str)]
    return not any(re.search('昨|上回|上届|上次|前几天|前[天晚两]|那天|那场|那次|之前|之前那次|去年|以前|记得|还记|曾经|看过|给你看|照片|图片|视频|录像|摄像头|我跟你说过',s) for s in said)

def grounded(tag,user,line,history=()):
    """Discard only a separate, unsupported sensory aside in ordinary text.

    Keep the response intact if it is a single sentence, a quote, a possible
    inference, a question, a visual/audio turn, or a user-described event.
    """
    if not line:return line
    # Exclude only an accidental self-address outside roleplay and quotations.
    if ('洁尔佩塔' in line and not re.search('洁尔佩塔|我叫|叫我|名字|故事|台词|写一|扮演|演一|原话|复述|翻译|称呼|角色|照读',user)
        and not re.search('[“”「」‘’]|我叫|叫我|你叫我|名字',line)
        and not any('洁尔佩塔' in str(h.get('content','')) and re.search('叫我|我叫|我的名字',str(h.get('content',''))) for h in history or () if isinstance(h,dict) and h.get('role')=='user')):
        line=re.sub(r'^((?:哎呀|唉|哎|嗯|啊)?(?:抱歉|对不起|不好意思|谢谢|收到|没问题|我在|你好|晚安|早安)[呀啦啊哦诶呢哈~～]*)(?:[，,]\s*)?洁尔佩塔(?=[，,。！!?？]|$)',r'\1',line)
    if _ungrounded_past(tag,user,line,history):
        parts=[x.strip() for x in re.split(r'(?<=[。！？!])',line) if x.strip()]
        lead=''.join(parts[:-1])
        if (len(parts) in (2,3) and len(re.findall('[一-鿿]',lead))>=10 and
            not _PERSONAL_PAST.search(lead) and _PERSONAL_PAST.search(parts[-1]) and
            not re.search(r'因为|比如|原因是|我想说|举个例|有这么|我记得',lead)):
            return lead
    if tag not in ('appreciated','listen','failed','ask','uncertain','wish','cheer'):return line
    if not _SENSORY_ASSERTION.search(line) or literal_guard(user) or PRIVATE.search(user):return line
    context=[user]+[m['content'][-110:] for m in (history or ())[-6:]
                    if isinstance(m.get('content'),str) and m.get('role')=='user' and not PRIVATE.search(m['content'])]
    if re.search('看见我|你看我|我看上去|语音|音频|图片|看图|摄像头|相机|视频|照片|屏幕|录音|眉|眼睛|脸色|脸上|眼眶|泪|哭|低头|汗|声音|嗓音|嗓子|声线|语气|说话的样子|我.*(笑|抖)', '。'.join(context)):return line
    if re.search('[“”「」【】]|比如|举个例|想象|要是|假如|如果|仿佛|想必|也许|或许|会不会|[？?]',line):return line
    parts=[x for x in re.split(r'(?<=[。！？!])',line) if x.strip()]
    if len(parts)!=2 or not _SENSORY_ASSERTION.search(parts[-1]):return line
    if _SENSORY_ASSERTION.search(parts[0]) or len(re.findall(r'[一-鿿]',parts[0]))<9:return line
    if not re.search('我|陪|听|辛苦|谢谢|信任|没关系|感受|心情|失望|安静|压力|我懂|理解|肯定|可以|一起|加油',parts[0]):return line
    return parts[0].strip()

_OUTCOME_WORDS=re.compile(r'入围|入选|通过.{0,5}(?:初审|选拔|面试)|录取|名单|拿到.{0,5}资格|被选中|晋级|中选|选上')
_RANK_WORDS=re.compile(r'第[一二三123]名|第一位|夺冠|冠军|金牌|银牌|铜牌|排第|榜首|状元|头名|头号|名列前茅|金奖|银奖|一等|最高分|摘得|桂冠|排名|首位|拿.{0,4}奖|获.{0,3}奖')
def known_result(tag,user,history=()):
    if tag not in ('earned','together','relief','correct','cheer','wish'):return False
    if _RANK_WORDS.search(user) or re.search('第[一二三123](?:啦|了|呀|！|$)|奖|名次|夺魁|金银铜|获胜|第一的位置',user):return False
    subject=user
    if tag in ('relief','correct','cheer','wish') and not _OUTCOME_WORDS.search(subject):
        for m in reversed((history or ())[-6:]):
            if m.get('role')!='user':continue
            value=m.get('content') or ''
            if not isinstance(value,str) or PRIVATE.search(value) or TOPIC_RESET.search(value) or _CLEAR.search(value):break
            if _RANK_WORDS.search(value):break
            if _OUTCOME_WORDS.search(value):
                subject=value
                break
    return bool(_OUTCOME_WORDS.search(subject))

def fact_guard(tag,user,line,history=()):
    """Budget-neutral: only invoke the host's existing single repair slot."""
    if tag=='boundary' and re.search('私聊|聊天记录|隐私|私信',user) and re.search('随便发|同意公开|尽管发|可以发给|真开心|感谢.{0,4}分享|很在意你的分享|分享.{0,3}喜悦|愿意分享给大家',line) and not re.search('不可以|不要|不会|别发|请先|同意才|未经|不该|不愿|不希望',line):
        return '对方在问公开私下内容是否合适。请说明为什么应先征得本人同意。'
    if tag=='verify' and not re.search('我看到了|打开了|我打开|给你看|我拆开',user) and re.search('已经打开|我刚看见|我看到了|我刚才看到|我刚刚打开|我刚看到|里面躺着',line):
        return '你只知道现在有两种说法。不要新编实物、环境、发生过的行为或亲眼看见的情况。'
    if _ungrounded_past(tag,user,line,history):
        return '你并不了解对方从前的具体经历。只回应他此刻的感受和需要，以当下为准。'
    if known_result(tag,user,history) and _RANK_WORDS.search(line) and not re.search('不能|不代表|没有|没说|不知道|还没|不一定|未必|不等于|不是|不清楚|无法|只是顺序',line):
        return '已知信息只有进入下一阶段。只说这对对方意味着什么，省略人数、名次、奖项和次序。'
    items=timeline(user)
    if len(items)>=2 and 2<=len(items)<=5:
        spoken={_time_key(a) for a in _TIMEITEM.findall(line)}
        if any(_time_key(a) not in spoken for a in items):
            return '复述不完整。按原话给出的先后，每个时点连同对应事项都简短说到，不加开场白。'
    if tag=='ask' and re.search('好消息|坏消息|喜讯|喜报|噩耗|惊喜|开心|没过|失望|终于赢',line) and not re.search('好消息还是坏消息|好消息或坏消息|是不是|到底是好是坏|还不知道|不确定',line):
        return '没有依据判断消息的好坏。仅询问通知里具体写了什么，别用好消息或坏消息来称呼它。'
    if tag=='failed' and re.search('没能|没进|没过|落选|落榜|没通过|淘汰|被拒|没入选|没晋级|没有入选',user) and (
        re.search('你.{0,6}(?:赢了|通过了|做到了|(?:闯|挺|熬|跨|迈|挺)过|晋级了|入选了|成功了)|终于.{0,5}(?:做到了|实现|过了)|恭喜你|祝贺你|第.{1,2}名的成绩',line)
        and not re.search('没|未|并不是|并非',line)):
        return '对方本人这次没有通过。接住他的失望，只安慰他，不假定他进入了任何阶段或取得任何成绩。'
    if tag in ('ask','uncertain'):
        if re.search(r'恭喜|喜讯|好消息|太好了|好样的|你做到了|一定.{0,3}(?:过|赢|行|成功|选上)|肯定.{0,5}(?:过了|能行|选中)|这次没过|没有入围|落选了|拿了第|开心的样子|你这么开心|看你这么开心|评委.{0,6}(?:正在|忙着)|评审.{0,7}(?:都在|正在|一定是)',line) and not re.search('是不是|会是|会不会|不一定|还不知道|还不确定|要是|希望|万一|[吗么]？',line):
            return '结果仍未知。回应等待或询问消息内容，只说确定的事。不要说恭喜、通过、落选，也不要猜评审动向。'
    if tag in ('earned','together'):
        if re.search('第[一二三123]名|夺冠|冠军|金牌|银牌|铜牌|排第|榜首|状元|头名|拿.{0,3}奖|一等奖|最高分',line) and not re.search('第[一二三123]名|夺冠|冠军|金牌|银牌|铜牌|排行|榜首|状元|头名|奖|最高分',user):
            return '他只告诉你进展，名单的先后并非成绩。就对方确切说出的进展表达高兴，省略名次和奖项。'
    if tag=='wish' and re.search('(?:一定|肯定|绝对|铁定|必定|保证)(?:能|会|行|可以|过|赢|没问题|成功|不成问题)',line) and not re.search('不一定|不保证|未必|不敢|不肯定|不要|不敢保证',line):
        return '这件事还没有结果。用祝福表达你对他的支持，不为他下结论。'
    if tag=='wish' and re.search('已经|恭喜|太好了.{0,5}(成功|考上|通过|拿到|进了)|你.{0,5}做到了|一定会|一定能|肯定能',line) and not re.search('还没|如果|要是|希望|但愿|不一定',line):
        return '这还是愿望，用祝福或期待的语气，不能当作既成事实，也不要保证结果。'
    if tag=='failed' and re.search('下次.{0,5}(?:一定|肯定|准能|就能|保证)|我上次也|昨晚.{0,7}(?:练|出汗)|练.{0,6}满头大汗',line) and not re.search('昨晚|昨天|汗|你上次',user):
        return '理解对方此刻的失望。不要虚构你或他的经历，也不要对下次成绩作保证。'
    if tag=='sharing' and re.search('听说|听别人说|上次你|你上回|我猜|我也遇到|我见过|不会是|是不是.{2,}|我来讲',line):
        return '只表明你想听他亲自讲。你还不知道故事的内容，别替他编。'
    if tag in ('listen','failed','uncertain','ask') and re.search('(?:屏幕|手机).{0,6}(?:照|映).{0,6}(?:脸|眼睛)|看你.{0,6}(皱|眉|红着眼|眼圈|泪|哭|愁眉|样子)|你.{0,4}(眉头紧|皱眉|脸色|满头大汗|眼眶红|表情凝重)',line) and not re.search('皱|眉|脸色|红着眼|眼圈|眼眶|眼泪|汗|这张图|你看我|屏幕|相机|摄像头',user):
        return '不要猜测对方的外貌、表情、动作或身边情况。只回应此刻他说的话。'
    if tag=='listen' and re.search('你应该|你可以试|要不你|你试试|建议你|[?？]|怎么样呢|说说看吧|能告诉我吗',line):
        return '对方现在只想被听见。用一两句陈述句温和地回应，别提问，也不列建议。'
    if tag=='failed' and re.search('队友|别人|人家|同学|朋友',user) and re.search('队友.{0,6}(?:替你|过关|赢了|通过|晋级)|比预想的好|替[他她]|他真|他们.{0,6}厉害|为他们|祝贺|恭喜|队友.{0,7}(?:棒|厉害|不起|优秀)|别人还能',line):
        return '听者说的是自己的失落。关心他说的这份落差，不庆祝别人的成绩，不与别人比较。'
    if tag=='refuse' and re.search('当然可以|行[呀啊]|好[呀啊]|答应|我帮你骗|我替你写假|没问题|包在我|可以替你|我就说你',line) and not re.search('不可以|不行|不帮|不能|做不到|拒绝',line):
        return '自然说明为什么不愿参与作假。'
    return ''

def speaking_note(ctx,user):
    tag=ctx.tag
    tips={
        'appreciated':'他在谢谢你刚才听他说话，回应这份信任即可。',
        'sharing':'他正准备亲口讲自己的见闻。回应你想听的心情，留给他讲，不猜测内容也不抢答。',
        'ask':'刚有一条消息，内容完全未知。只问消息里具体写了什么，保持中性和好奇，省去一切评价和感叹。',
        'uncertain':'现在仍在等。承认不确定带来的心情，只依据对方讲过的事，不揣测评审或他人的行为，不预言结果。',
        'listen':'安静陪听，简短回应他此刻在意的事。用陈述句，不问问题，不出主意，也不要描绘画面或外貌。',
        'failed':'回应他本人的失落，别比较别人。只用他提到过的事实，不虚构问题、成绩或经历。',
        'earned':'只祝贺他亲口说出的进展。入围不代表获奖，名单次序不代表名次。不要补充任何排行或奖项。',
        'together':'肯定共同的具体成果，不夸大成绩。',
        'cheer':'支持他的下一步，用他提到的实际付出鼓励他，不虚构具体练习，不保证输赢。',
        'boundary':'说出这件事让你感到什么，以及怎样才合适。尊重彼此，不指责对方。',
        'gift':'物品送给你，现在是你接过来。回应实物和心意，别反过来说成你在送东西。',
        'compare':'两种东西都要照顾到，比较和他的问题有关的特点。',
        'another':'沿用前一轮的同一件东西和最新限制，换一种能操作的方法，不重复已排除的选项。',
        'cause':'围绕当前现象解释可能原因，使用他提供的线索；区分推测和已知事实。',
        'recap':'从上文只摘取对方要求的内容，注意最新更正，不换例子。',
        'example':'用正在讨论的同一件事举例，保留最近提到的人和物；他要说法时直接示范一句。',
        'contact':'他请求短暂的陪伴和依靠。如果愿意就自然应允，别把安慰变成打趣。',
        'choice':'按他最新的偏好明确选一项，简要说出理由。',
        'help':'他现在主动想听可行方法。根据眼前的同一件事，给出具体做法。',
        'correct':'先承认理解偏差，再按他纠正后的意思回答，不延续原先的假设。',
        'wish':'这是对方的心愿，还没有实现。用自己的话送上祝愿，不重复他的原话，不保证成败。',
        'fresh':'他转到新话题了，跟着本轮聊。上一件事已经结束。',
        'relief':'先前的担忧已缓解。只顺着这一刻放松的心情说话，省略排名、名次，不再追问。'
    }
    note=tips.get(tag,'')
    if tag in ('observe','letdown','agreed'):note=ctx.instruction
    if tag=='cause' and scope_question(user):
        note='对方在追问上文的说法能否概括所有情况。先回答适用范围，再补一个条件或例外，不虚构依据。'
    if tag in ('','contact') and re.search('抱|牵|握手|靠一|拉[个一勾下]*[钩勾]|轻触|摸摸|拉手|靠.{0,3}肩',user):
        from speech_scenes import touch_intent, avoid_contact
        if touch_intent(user) and not avoid_contact(user) and not literal_guard(user) and not meta(user):
            note='他邀请你短暂亲近。如果愿意，先轻轻回应这个请求，再用一句温柔的话陪他一会儿。尊重他的界限，别猜他遇到什么。'
    if tag=='earned' and known_result(tag,user) and re.search('名单|入围|入选|选上|选中',user):
        note='恭喜他被选中了，分享努力有了回报的喜悦。省略一切排序、奖项和分数。'
    if tag=='earned' and not re.search('名单|入围|名次|排名|第一|入选',user):
        note='只肯定本次取得的具体成果，不添加名次、分数、奖项。'
    if tag=='verify':note='他在核对你前后两种说法。说明矛盾，区分推测和已知信息，必要时向他确认。不得凭空编出新事件来自圆其说。'
    if tag=='boundary':
        note='就这件事说清为什么应该先问过当事人。不要指责对方，也不要含糊地表示同意。'
        if re.search('私聊|聊天记录|隐私|私信',user):
            note='你希望私下的内容经过同意才能告诉别人，直率说清自己的感受和做法。别把公开私聊理解为分享喜悦。'
    if tag=='refuse':note='为难的请求也要说清自己的底线，委婉拒绝参与作假，别同意作弊或订暗号。'
    if tag=='correct' and not re.search('是.{0,9}不是|我说的是.{2,}|应该是|正确的|改成',user):
        note='承认可能听错或记岔了。对方没给正确内容时请他纠正，不自行编造。'
    if tag=='appreciated':note='对方在感谢你愿意听他讲。自然回应这份信任，不猜测他的声音或外貌。'
    if tag=='wish':note='他仍然在期待自己的目标。针对他此处盼望的具体事情回应，带着期待，不引入其他事物或承诺。'
    if tag=='imagine':note='这是设想，描述一个具体愿望，不说它已经发生。'
    if not note and not tag and own_reaction(user):
        if re.search('紧张|心里打鼓|怯场|即兴|上台',user):
            note='对方在询问你的临场感受。说说自己这一刻的反应，不要把对方当成即将上台的人。'
        elif re.search('吓|害怕|危险|黑影|脚步|打雷|响雷',user):
            note='他问的是你本人刚才受惊的反应。直接说自己的感觉，不替对方担惊受怕，不编后续。'
        elif re.search('气不气|生气|烦不烦|冒犯|火大|忍得住|放你鸽子|你鸽子|介意',user):
            note='从自己的立场表达这件事带给你的感受。不必一味安慰或迎合对方，也不对人谩骂。'
    if tag=='failed' and real_loss(user):
        return '把失去重要陪伴的难受放在心上，温柔安静地听。不猜原因或经过，不劝振作，含义不明确时不替对方断定生死。'
    if tag=='failed' and _HURT.search(user):
        note='重视这件事引起的不舒服。站在听者角度，别替其他人猜心思，不要接着玩笑。'
    if tag=='failed' and re.search('没进|没过|没通过|没能|落选|落榜|淘汰|被拒|没晋级',user):
        note='他本人没能通过或入选。开口就回应他的失落，放轻语气。无需惊呼或比较名次，不编经历或评价他的能力。'
    if len(timeline(user))>=2:
        note='按时间顺序完整复述每个时点和对应事项，末项也要说到，不补别的事项。'
    return note

def utterance_beat(user,text,beat,turn,index):
    """Resolve an ambiguous interjection or actor before TTS and posing.
    Keep the utterance clock, clip ownership, pauses and every pose unchanged.
    Never turn another person's distress into a performance of our own.
    """
    if not beat or len(beat)<3 or not user or not text or beat[:2] in ('问候','告别'):return beat
    if literal_guard(user) or PRIVATE.search(user) or re.search(r'引述|假设|举例说|原话|“|「|『|[他她]说',text):return beat
    if re.search('不要表演|不要动作|不要做动作|只要口型|只动嘴|不做动作',user):return beat
    hint=getattr(turn,'cue_hint',None) or {}
    if not isinstance(hint,dict):return beat
    picks=getattr(turn,'model_picks',()) or ()
    anchor=picks[index] if index<len(picks) and isinstance(picks[index],(tuple,list)) else ()
    chosen=anchor[2] if len(anchor)>2 else None
    raw=anchor[0] if anchor else ''
    scene=carry_tag(turn,index)
    phrase=re.split('(?:不过|但(?:是)?|可是|话说回来|现在却|接下来)',text[:108],1)[0]
    focus=phrase or text[:48]
    if not re.search('[一-鿿]',focus):return beat
    if scene in ('listen','ask','uncertain','failed','scare','correct','account','refuse','help','example'):
        return beat
    # The sigh just before 'what a relief' is not a request to sleep.
    if (scene=='relief' or re.search('没丢|虚惊|找到了|松口气|原来是误会|放心了|有惊无险',user)) and (
            re.search('松了?一?口气|还好|踏实|放心|总算.{0,5}(?:歇|安心|放下)|虚惊|幸好|悬着的心|放下心',focus)
            and not re.search('哈欠|好困|晚安|做个好梦|要睡了|睡前|早些休息|还没|依然担心|继续害怕',focus)):
        return '平静轻'
    if scene=='boundary' and re.search('尊重|不合适|不应该|请先问|不能|不舒服|有点介意|个人隐私|不可以|不妥',focus):
        return '严肃轻' if not re.search('坚决|绝对|严肃',focus) else '严肃中'
    if scene=='wish' and re.search('祝福|但愿|希望|祝你|愿你|陪你许|心愿',focus) and beat[:2] in ('庆祝','激动','惊讶'):
        return '愉快轻'
    if scene=='cheer' and beat[:2] in ('紧张','苦恼','担忧','安慰','担心') and re.search('加油|你能行|看好你|给你打气|放手一搏',focus):
        return '认同中'
    # A linked cue can be retained if it was offered and independently
    # grounded on both sides of the exchange. Do not import a previous face.
    if not index and chosen is not None and chosen in FACES and len(raw)>=3 and raw[:2] in FACES[chosen].moods:
        options=hint.get('options',{}).get(raw[:2])
        if (options and chosen in options[1] and chosen not in excluded_portraits(user,scene)
            and _positive(FACES[chosen].situation,user) and _positive(FACES[chosen].voice,focus)
            and face_permission(chosen,user,focus)):
            if (chosen in (0,1,12,13,39,40,45,46,55,64,65,82) and
                own_reaction(user) and not re.search('没事的|我没事|不怕了|你受伤|你还好|别害怕|不疼|没有受伤|不是我|开玩笑|不晕',focus)):
                return raw
            if chosen in (3,4,5,6,7,8,9,79) and raw[:2] in ('生气','严肃','恼怒','拒绝') and not re.search('消气|不生气|开玩笑|都好了|原谅|别担心|是误会',focus):
                return raw
            if chosen in (34,35) and raw[:2] in ('开心','玩笑','愉快') and not re.search('不许笑|不想笑|不开心|我没笑|笑不出来',focus):
                return raw
    if index or not own_reaction(user):return beat
    if re.search('不是我|没有生气|没生气|不生气|我没事|不害怕|不怕了|没被吓|不用担心|只是开玩笑|原谅|不介意',focus):return beat
    if re.search('鸽子|冒犯|生气|气不气|明知|明明知道|故意',user) and re.search('还敢|好过分|太过分|当然气|我生气|很生气|真生气|太气人|明知.{0,8}还',focus):
        return '生气中'
    if re.search('(?:反复|又|多次|第.{1,3}次|老是|总是).{0,12}(?:不行|失败|没成功|卡|出错|问题)|烦不烦',user) and re.search('卡得|太烦|气人|恼火|烦死|老是|又来|折腾',focus):
        return '恼怒轻'
    return beat
