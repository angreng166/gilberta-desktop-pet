# coding: utf-8
"""Short voiced reactions, kept separate from the words shown and aligned.
Only an entire breath group can be a cue. No arbitrary text becomes a path.
"""
from functools import lru_cache
from dataclasses import replace
from pathlib import Path
import re
import numpy as np

ROOT=Path(__file__).with_name('cue_audio')
# Each row is spelling(s), mood, one or more complete takes, connection time.
# A + means distinct, short impulses within one breath. Never loop a sound file.
CUES={}
def _add(spellings,mood,takes,gap=.119):
    for key in spellings.split():
        CUES[key]=(mood,tuple(takes.split()),gap)

_add('哈','愉快','ah2 ha_in',.092)
_add('哈哈','欢笑','ha2 ha3',.126)
_add('哈哈哈 哈哈哈哈','欢笑','haha laugh ha3',.148)
_add('啊哈哈 啊哈哈哈 哇哈哈 哇哈哈哈','欢笑','ah3+ha3 wa+ha2',.142)
_add('噗 噗嗤 噗呲 扑哧','俏皮','he3 giggle',.104)
_add('噗哈哈 噗哈哈哈','欢笑','laugh',.13)
_add('嘻 嘻嘻','俏皮','xi2 xixi',.098)

_add('嘿','问候','hei hei_low',.093)
_add('嘿嘿','俏皮','hey2 hei2',.11)
_add('嘿嘿嘿','俏皮','hei3 xixi',.124)

_add('呵','浅笑','ha_breath',.14)
_add('呵呵','浅笑','he2 hei_alt',.121)
_add('呵呵呵','浅笑','he3 hehe',.14)
_add('吼','得意','hou_c hou_e',.096)
_add('吼吼','得意','hou_e+hou_f',.104)
_add('吼吼吼','得意','hou_d+hou_e+hou_f hou_c+hou_e+hou_f',.131)
_add('哼','微恼','hm hump',.112)
_add('哼哼','得意','hm2 hm4',.113)
_add('哼哼哼','傲娇','hm_up+hm2 hm+hm4',.135)
_add('嘿咻','愉快','lift2',.12)
_add('嘿哟 嘿呦','愉快','heiyo',.124)
_add('喂','问候','wei wei2',.108)
_add('喂喂','急切','wei2+wei',.116)
_add('喂喂喂','急切','wei3',.13)
_add('哇','惊喜','wa wa2',.116)
_add('哇哇','惊喜','wa+wa2',.115)
_add('哇哇哇','惊喜','wa+wa2+wa_long',.15)
_add('哇偶 哇哦 哇喔 哇噢 哇欧','惊喜','wow wow4',.133)
_add('哇噻 哇塞 哇赛 哇晒','惊喜','wow2 wow3',.126)
_add('哇啊 哇呀 哇啊啊','惊喜','wa_long wa2',.147)
_add('哦豁 噢豁 哦吼 喔吼','意外','ohho',.14)

_add('耶 耶耶','欣喜','ye',.12)
_add('耶耶耶','欣喜','ye+ye+ye',.12)
_add('呀','意外','ya',.112)
_add('咦','疑惑','yi yi2',.132)
_add('诶 欸 哎','意外','ei ei_in',.112)
_add('诶诶 欸欸 哎哎','急切','ei_in+ei',.106)
_add('诶诶诶 哎哎哎 欸欸欸','急切','ei+ei_in+ei',.102)
_add('诶呀 哎呀 欸呀','意外','aiya',.116)
_add('哎呀呀 诶呀呀','意外','aiyaya',.12)
_add('诶呦 哎呦 欸呦 诶哟 哎哟 哎唷 诶唷','意外','ayo aiyo aiyo_alt',.138)
_add('啊','意外','ah3 a3',.115)
_add('啊啊','惊喜','a3+ah3 ah3+a1',.112)
_add('啊啊啊 啊啊啊啊','惊喜','ah3+a3+a1 a3+ah3+a2',.148)
_add('啊哈 阿哈','俏皮','aha',.117)
_add('嗯','亲昵','en en_low',.102)
_add('嗯嗯','亲昵','en2',.113)
_add('嗯嗯嗯','愉快','en_low+en2',.123)
_add('呃 额 呃呃','思索','wu o_low',.171)
_add('喔 哦 噢 嗷','意外','o o_short',.128)
_add('哦哦 喔喔 噢噢','释然','o_short+o',.107)
_add('哦哦哦 喔喔喔 噢噢噢','意外','o_short+o+o_low',.127)
_add('唉 哎唉','失落','ai ha_breath',.19)
_add('呼 呼呼','释然','rx_sigh ha_breath',.167)

_add('哈啾 阿嚏 啊嚏 哈秋','意外','sneeze achoo',.154)
_add('呜 呜呜','失落','sob cry',.154)
_add('呜呜呜 呜呜呜呜','悲伤','woo sob+cry',.176)
_add('嗷呜 嗷呜呜 嗷嗷呜','俏皮','ao',.149)
_add('喵','俏皮','miao',.099)
_add('喵喵','俏皮','miao2',.109)
_add('喵喵喵','俏皮','miao2+miao',.122)
_add('喵呜 喵嗷','俏皮','meow miao_wu',.148)
_add('汪汪','俏皮','woof',.103)
_add('啾啾','俏皮','chirp',.102)

_add('叮叮叮','愉快','ding3',.113)
_add('叮铃铃','愉快','bell2',.11)
_add('咚咚咚','俏皮','knock',.125)
_add('铛铛铛 当当当','得意','ta',.136)
_add('哒哒哒','俏皮','step',.109)
_add('啪嗒','意外','pata',.114)
_add('啪啪啪','欣喜','clap',.12)
_add('砰 嘭','意外','pop',.114)
_add('扑通 噗通','意外','thud',.143)
_add('滴答 嘀嗒 滴嗒','平叙','tock',.113)
_add('嘀嘀 滴滴','愉快','beep',.104)
_add('嘟嘟嘟','俏皮','doo',.102)
_add('咕噜咕噜','俏皮','gulp',.123)
_add('呼噜呼噜','困倦','snore',.156)

_add('诶呦喂 哎呦喂 哎哟喂','意外','aiow',.139)
_add('嚯 嚯哦','意外','huo',.137)
_add('哟 唷','问候','yo2 yo3',.12)

_add('哎哎呀 啊呀','意外','aiya',.109)
_add('噫','疑惑','yi',.129)
_add('呀呀呀','欣喜','ya+ya+aa_end',.114)
_add('哈哈嘿','欢笑','ha2+hei',.115)
_add('唔唔','思索','wu+en_low',.135)
_add('哇塞呀','惊喜','wow2+ya',.115)
_add('啊哟','意外','aiyo',.134)

# Short self-contained sounds only. Context-sensitive forms are resolved in prepare().
_add('欸嘿 诶嘿 哎嘿','俏皮','rx_eh1 rx_ehei_soft rx_eh2 rx_eh3 rx_eh4',.105)
_add('诶嘿嘿 哎嘿嘿 欸嘿嘿','俏皮','rx_eh1+hei rx_eh2+hei',.121)
_add('嘻嘻嘻','俏皮','rx_xixi giggle',.123)
_add('哦耶 噢耶 喔耶 欧耶','欣喜','rx_yeah',.121)
_add('好耶 好诶 好欸','欣喜','rx_yay_ok yay2 yay',.12)
_add('呀吼 呀齁 亚吼','问候','rx_yahoo',.106)
_add('嗨','问候','hai rx_hey_call',.101)
_add('咦惹','意外','rx_re',.128)
_add('啦啦啦 啦啦啦啦','愉快','rx_la',.119)
_add('嗯哼','得意','rx_mhm',.12)
_add('嗯呐 嗯哪 嗯呐呐','亲昵','rx_na',.108)
_add('唔嗯 嗯唔','思索','rx_um',.161)
_add('唔','思索','rx_think wu',.157)
_add('呜哇 呜哇哇','意外','rx_scare',.126)
_add('嘘','冷静','rx_shush quiet',.162)
_add('哎哟哟 哎呦呦 诶哟哟','意外','rx_哎哟哟',.136)
_add('哦哟 喔哟 噢哟','意外','rx_ayo o_short+yo3',.126)
_add('咳咳','认真','rx_kh rx_cough',.16)
_add('呼啊 哈啊 哈啊啊','困倦','rx_yawn',.185)
_add('呼哧呼哧 呼嗤呼嗤','急切','rx_呼哧呼哧',.176)
_add('叮咚','愉快','bell rx_bell',.124)
_add('铛铛 当当','得意','rx_tada',.129)
_add('咔嚓 喀嚓 咔擦 咔嚓嚓','愉快','rx_咔嚓 rx_snap',.106)
_add('咔哒 咔嗒 喀哒','意外','rx_咔哒',.101)
_add('咕咚','意外','rx_咕咚',.112)
_add('咕嘟','俏皮','rx_咕嘟',.115)
_add('啵','俏皮','rx_啵',.115)
_add('啾','俏皮','rx_啾',.106)
_add('嗖 飕','俏皮','rx_嗖',.1)
_add('沙沙沙 沙沙','平叙','rx_沙沙沙',.15)
_add('滴滴答答 嘀嘀嗒嗒 滴滴嗒嗒','平叙','rx_滴滴答答',.122)
_add('滴答滴答 嘀嗒嘀嗒 滴嗒滴嗒','平叙','rx_滴答滴答',.128)
_add('滴咚 嘀咚','愉快','rx_滴咚',.118)
_add('叮当 叮铛','愉快','rx_叮当',.12)
_add('叮铃 叮零','愉快','rx_叮铃',.122)
_add('铃铃铃','愉快','rx_铃铃铃',.11)
_add('叮','愉快','rx_叮',.122)
_add('嘀 滴','愉快','rx_嘀',.099)
_add('嘟','俏皮','rx_du',.1)
_add('嘟嘟','俏皮','rx_嘟嘟',.102)
_add('咚','意外','rx_咚',.124)
_add('咚咚','俏皮','rx_咚咚',.125)
_add('嗒嗒 哒哒','俏皮','rx_嗒嗒',.107)
_add('布谷布谷 布咕布咕','俏皮','rx_布谷布谷',.116)
_add('吱呀 吱丫','意外','rx_吱呀',.135)
_add('啪','意外','rx_啪',.112)
_add('噼啪 劈啪','意外','rx_噼啪',.12)
_add('乒乓 乒嘭','意外','rx_乒乓',.126)

# Entire short questions only, from correctly pronounced longer clauses.
# The original /m/ closure and the vowel stay together. No last-vowel splicing.
QUESTIONS={'好吗':('q0','q12','q16'),'好了吗':('q4','q6','q15'),
 '你好吗':('q19','q28'),'你还好吗':('q17','q18','q20'),
 '真的吗':('q22','q23','q24'),'这样好吗':('q26',)}
_PROTECTED=re.compile(r'拟声词|感叹词|语气词|翻译|怎么念|怎么读|什么意思|是什么音|拼音|写作|造句|这个词|(?<![我你您他她])的意思|这个字|举例|逐字|照读|原样|朗读|复述|跟读')
_PUNC='，。！？、：；!?.,;:…~～ '
def key(t):
    k=t.strip(_PUNC)
    if len(k)>3 and len(set(k))==1 and k[:3] in CUES and k not in CUES:return k[:3]
    return k

def preserve(t):
    return key(t) in CUES or key(t) in QUESTIONS

def separate(t):
    # Split only unambiguous repeated openers. Never split words such as
    # 喂猫, 哼唱, 哈哈镜, 嘿咻声 or tagged quotations.
    found=re.match(r'^([哈嘿嘻呵哼喂啊哇呜咦诶吼])\1{1,5}(?=[我你他她它这那太真快好别天还果难原吓真可才为今刚等看让])',t)
    if not found:
        found=re.match(r'^(?:[诶哎欸]嘿嘿?|嗯嗯|哇[哦噻塞]|哦耶|好耶|咳咳|呀吼|啦啦啦|噗嗤)(?=[我你他她它这那太真快好别天还果难原吓可才为今刚等看让赢成])',t)
    if not _PROTECTED.search(t) and found and found.group() in CUES:return [found.group()+'，',t[found.end():]]
    return [t]

def compact(text):
    # The dialogue cleaner otherwise removes duplicate sentences.
    def fold(m):
        vals=re.findall(r'[哈嘿嘻呵喂哼啊哦嗯诶哇吼呜]',m[0])
        raw=''.join(vals)
        return raw+m[0].rstrip()[-1] if key(raw) in CUES else m[0]
    if _PROTECTED.search(text) or re.search('[“”「」]',text):return text
    return re.sub(r'(?<![一-鿿])([哈嘿嘻呵喂哼啊哦嗯诶哇吼呜])[。！？，!?、,]\s*(?:\1[。！？，!?、,]\s*){1,5}',fold,text)

@lru_cache(maxsize=56)
def _clip(name):
    import soundfile as sf
    x,rate=sf.read(ROOT/(name+'.wav'),dtype='float32')
    if rate!=32000 or x.ndim!=1 or len(x)<2700 or not np.isfinite(x).all():raise ValueError(name)
    return x

def _join(take):
    xs=[_clip(a) for a in take.split('+')]
    if len(xs)==1:return xs[0].copy()
    # Separate attacks follow one arc. Count silence already in the take.
    out=[]
    for i,x in enumerate(xs):
        if i:out.append(np.zeros((850 if i==1 else 470) if take.startswith('hou_') else (440 if i==1 else 240),dtype='float32'))
        out.append(x*([.93,1.,.85][i]))
    return np.concatenate(out)

# The recording and gesture must agree on the intent of the SAME breath.
# Do not borrow a happy ending or a later setback from across a pivot.
def reaction_intent(t,body):
    k=key(t)
    if not body or k not in CUES:return ''
    if t.rstrip().endswith(('？','?')) and k in ('嗯','嗯嗯','嗯哼','啊','咦','诶','欸','哈','哦','噢','哼','喂'):
        return '疑惑'
    head=re.split(r'[。！？!?；;]|(?:[，,]\s*)?(?:不过|可是|但是|然而|接下来)',body[:40],maxsplit=1)[0].strip('，, …')
    if not head or re.search('比如|假如|如果|要是|他说|她说|你刚才说|万一|希望|“|「',head):return ''
    if k.startswith(('嗯','唔','哦','噢','喔','哎','啊','唉','呀','哇','嘿','喂')):
        if re.search(r'别(?:再|太|那么|这么)?(?:怕|害怕|紧张|担心|难过|着急|自责)|不(?:用|要|必)(?:再|太)?(?:担心|怕|害怕|紧张)|有我陪着|我陪着你|慢慢来|深呼吸',head) and not re.search('小心|危险|停下|别动|快跑|好疼|救命',head):
            return '安慰'
    if k in ('嗯','嗯嗯','嗯哼','唔','哦','噢','喔','呃','额'):
        if re.search(r'没听(?:清|懂)|没明白|没看懂|不太明白|不明白|不太懂|我没懂|什么意[思]|再说一遍|真的[吗嘛]|怎么回事',head):
            return '疑惑'
        if re.search(r'不(?:太|敢|能|完全)?(?:同意|赞同|认同|确定是这样)|不是这样|不对[呀啊哦，,]|不能这么说|恕我直言|我有不同[意看]',head) or head.endswith('不对'):
            return '认真'
        if re.search('我想想|我再想想|我想一下|想一想|想一会|捋一捋|怎么说呢|我得想|不太确定|拿不准|有点犹豫|我在想',head):
            return '思索'
        if re.search('好困|我困了|眼皮.{0,3}打架|我要睡|有点困|撑不住了想睡',head):return '困倦'
        if k in ('哦','喔','噢') and re.search('原来如此|我懂了|我明白了|说得对|我知道了',head):return '赞同'
    if k in ('哎呀','啊呀','诶呀','欸呀','哇','啊','呀') and re.search('差点|差一点|险些|好险|还好没有',head):
        if re.search('摔倒|摔跤|撞到|撞上|绊倒|滑倒|摔下|摔坏|跌倒|吓死',head):return '担忧'
    if k.startswith(('嘿','嗨','喂','诶','欸','哎','啊','呀','哟','哇')):
        if k.startswith(('哎','欸','诶','啊','呀')) and re.search('小心脚下|小心台阶|慢点走',head) and not re.search('危险|快停|别动|不小心',head):return '担忧'
        if re.search(r'快停|停下|等一下|别动|小心[点呀啊，,！!]?|慢点[走跑]|快躲|危险|别过去|快回来|别碰|别跑|来不及了',head) and not re.search('不小心|没危险|不危险|小心翼翼|不用等|别担心',head):
            return '急切'
    if k.startswith(('欸嘿','诶嘿','哎嘿','嘿嘿','呵呵','嘻嘻','哈哈','哼')):
        if re.search('别夸|被你发现|被你看穿|被你夸|我都不好意思|我有点不好意思|脸红了|说得我都害羞|真难为情',head) and not re.search('没被你|没脸红|不害羞|没害羞|没发现',head):
            return '害羞'
        if k.startswith(('呵呵','哼')) and re.search('没意思|一点也不好笑|一点都不好笑|真无聊|算了吧|懒得理|不想理',head):return '冷淡'
        if k.startswith('哼') and re.search('太过分|不许再|我生气了|真生气|真的生气|别再这样|真的很烦',head) and not re.search('没生气|不生气',head):return '微恼'
    if k in ('欸嘿','哎嘿','诶嘿','欸嘿嘿','哎嘿嘿','诶嘿嘿','啊','呀','哇','哇哦','哇噻','哇塞','哇偶','啊啊','啊啊啊','啊啊啊啊'):
        if re.search('没能成功|没(?:有)?成功|又输了|失败了|没过关|落选了|没赶上|没考过|没做到',head):
            return '失落'
        if re.search('我[们俩]*赢[了啦]|[你我]做到了|成功[了啦]|太好了|太棒了|过关[了啦]|通关[了啦]|第一名|拿到满分|考过了|好开心|真高兴|好耶',head) and not re.search('不[太是]|并没|不可能|还没|未必|又没|别庆祝|没拿|没考|难道|说不定|吓|害怕|啊呀|救命|可怕|紧张|好痛|好疼|好像|别夸|不好意思',head):
            return '欣喜'
    if k in ('咚','咚咚','咚咚咚','噗通','扑通'):
        if re.search('心跳|心脏|心口|心里.{0,3}跳',head):return '害羞' if re.search('脸红|心动|害羞|看着我|靠太近|靠得太近',head) else '担忧'
        if re.search('脚步|跑步|打鼓|鼓声|楼上|楼下|敲鼓',head):return '听声'
        if k.startswith('咚') and re.search('门外|门口|门铃',head):return '敲门'
    return ''

def prepare(engine,parts,user,beat,emotion):
    """Reserve verified short sounds. Keep the spoken text and its cues intact."""
    body=''.join(parts)
    if _PROTECTED.search(user+body) or re.search('[“”「」]',body):return {}
    if getattr(engine,'_literal',False) and not re.search(r'(?:说|来|笑|叫|喊|模仿|发出|学|表演)',user):return {}
    if not any(preserve(t) for t in parts):return {}
    held={}
    counter=getattr(engine,'_reaction_count',{})
    engine._reaction_count=counter
    for i,t in enumerate(parts):
        k=key(t)
        if k not in CUES and k not in QUESTIONS:continue
        stop=next((j for j in range(i+1,len(parts)) if key(parts[j]) in CUES),len(parts))
        label=beat[:2] if i==0 else ''
        tone=label+' '+(emotion if i==0 else '')+' '+''.join(parts[i:stop])
        bright=bool(re.search('高兴|开心|欣喜|喜悦|欢乐|惊喜|激动|兴奋|庆祝|好棒|太好|成功|好耶|厉害',tone)
                    and not re.search('不(?:太|怎么|是很)?(?:开心|高兴)|没(?:有|能)?(?:成功|通过|赢)|并不|没能|落选|失败|难过|不一定|别庆祝|还没|如果|要是',tone))
        upset=bool(re.search('害怕|吓|生气|着急|恼|紧张|糟糕|坏了|怎么办|疼|小心|别动|别跑',tone))
        soft=bool(re.search('安慰|害羞|温柔|困倦|关心|担心|担忧|难过|不好意思|没关系|别怕|晚安',tone))
        intent=reaction_intent(t,''.join(parts[i+1:min(i+3,stop)]))
        if intent:
            bright=intent=='欣喜'
            upset=intent in ('急切','微恼')
            soft=intent in ('安慰','害羞','困倦','失落','思索')
        q=engine._prosody[i]
        # Keep question and statement variations independent, even when
        # the words alternate (嗯？ / 嗯。).
        count_key=k+('？' if t.endswith(('？','?')) else '')
        ix=counter.get(count_key,0)
        if k in QUESTIONS:
            options=QUESTIONS[k]
            if soft and k=='真的吗':options=('q22',)
            if soft and k=='好吗':options=('q3','q0')
            if soft and k=='好了吗':options=('q4','q5')
            if soft and k=='你还好吗':options=('q18',)
            if bright and k=='真的吗':options=('q23','q24')
            mood='担忧' if k=='你还好吗' else '安慰' if soft and k=='好吗' else '惊喜' if bright and k=='真的吗' else q.kind
            gap=q.pause
        else:
            mood,options,gap=CUES[k]
            if k.startswith('哈哈') and soft and not bright:options=('ha3','ha2')
            if k=='哼':
                if upset:mood,options='微恼',('hm','hump')
                elif bright or re.search('得意|俏皮|撒娇|才没|才不|不理|当然',tone):mood,options='傲娇',('hm_up','hump')
            if k in ('呵呵','呵呵呵') and upset:mood,options='冷淡',('he_dry46',)
            if k in ('嘿','嗨') and soft:options=('hei_low',)
            if k in ('啊啊啊','啊啊啊啊','啊啊'):
                if upset:mood='惊恐'
                elif len(k)>=3:
                    options=('ah3+ah3+aa_end','ah3+ah3+aa_alt')
                    mood='欣喜' if bright else '惊喜'
                elif bright:options=('ah3+aa_end',)
            if k in ('诶呦','哎呦','哎哟','诶哟','哎唷') and '疼' in tone:mood='疼痛'
            if k=='嗷呜' and soft and not bright:options=('ao',)
            if k in ('诶','欸','哎') and re.search('可惜|遗憾|又忘|真是的|算了',tone):mood,options='失落',('ai',)
            if k in ('欸嘿','诶嘿','哎嘿'):
                options=('rx_eh2','rx_eh1','rx_eh4') if bright else ('rx_ehei_soft','rx_ehe_shy','rx_eh3')
            if k=='嗯' and not t.endswith(('？','?')):
                options=('rx_en_soft','en_low') if soft else ('rx_en_clear','en','en_low')
                if '…' in t or '思索' in tone:mood,options='思索',('rx_en_long',)
            if k=='啊' and upset:mood,options='惊恐',('rx_ah_gasp',)
            if k=='啊' and soft and not upset:options=('rx_ah_pleased',)
            if k=='哇' and bright:options=('rx_wa','wa','wa2')
            if k in ('哎','唉') and mood=='失落':options=('rx_sigh','ai')
            if t.endswith(('？','?')):
                item={'嗯':'en_up','啊':'a4','哦':'o_short','诶':'ei_long','欸':'ei_long','哎':'ei_long','哼':'hm_up','喂':'wei'}
                if k in item:options=(item[k],);mood='疑惑'
                if k=='嗯':options=('rx_up','rx_en_ask','en_up')
                if k=='咦':options=('yi','yi2','rx_yi_long')
                if k in ('哈','唔','噫','嗯嗯','嗯哼','噢'):mood='疑惑'
            if intent:
                # Keep the recording's phonemes. Change only between verified
                # performances of this same sound, never synthesize a new vowel.
                mood=intent
                if k=='嗯':
                    if intent=='疑惑':options=('rx_up','rx_en_ask','en_up')
                    elif intent=='思索':options=('rx_en_long',)
                    elif intent in ('认真','困倦'):options=('en_low','rx_en_soft')
                elif k=='嘿' and intent=='急切':options=('hei',)
                elif k=='啊':
                    if intent=='急切':options=('rx_ah_gasp',)
                    elif intent=='安慰':options=('a1',)
                    elif intent=='欣喜':options=('rx_ah_pleased',)
                    elif intent=='失落':options=('a3',)
                elif k in ('欸嘿','诶嘿','哎嘿') and intent=='害羞':
                    options=('rx_ehe_shy','rx_ehei_soft')
                elif k in ('呵呵','呵呵呵') and intent=='冷淡':options=('he_dry46',)
            if t.endswith(('。','！','？')):gap+=.039
            if soft:gap+=.012
            if upset and mood in ('惊恐','急切'):gap-=.024
        if k in ('呵呵','呵呵呵') and mood=='冷淡':
            gap=.145 if not t.endswith(('。','！','？')) else .178
        take=options[ix%len(options)]
        try:
            if take=='he_dry46' and not (ROOT/'he_dry46.wav').is_file():
                take='hehe'
            sample=_join(take)
        except (OSError,ValueError,RuntimeError):continue
        counter[count_key]=ix+1
        if k in CUES:
            # Leave the original accent of a performed reaction intact.
            gain=.84 if soft and not bright else 1.03 if bright or upset else .95
            engine._prosody[i]=replace(q,kind=mood,pause=gap,performed=gain)
        else:
            engine._prosody[i]=replace(q,kind=mood,strength=min(1.,q.strength))
        held[i]=sample
        engine.stats.setdefault('voice_takes',{})[i]=take
    return held
