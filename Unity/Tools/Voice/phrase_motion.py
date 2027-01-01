"""Choose speech-compatible gestures on the original TTS clock; keep full contact cycles."""
import os
import re
from dataclasses import dataclass

# Shortest useful spans in ms, including preparation and the safe release.
RESERVE={3:4870,4:5290,6:2740,12:2970,13:3220,24:3380,25:3380,28:3370,29:2750,31:2750,
 35:3280,37:4500,38:2870,40:3130,41:3140,49:3600,59:3140,68:3680,72:3100,82:3120,
 99:3050,102:3340,117:5700,136:3670,139:3540,142:4700,144:3240,147:3780,148:1560,
 149:1820,150:3360,152:5920,154:5370,175:5170,178:4290,208:2900,222:3120,223:2630,
 287:3560,289:3410,602:3980,605:3930,627:7200}
TAIL={6:2300,28:3100,29:2240,31:2240,38:2280,41:2720,59:2710,144:2290,148:1320,149:1810,150:2880,208:2360,223:2000}
RELATED=({24,25},{29,31},{152,154},{40,41},{99,222},{148,149},{28,602})
CLAUSE=re.compile(r'[，,。！？!?；;…～\n]+[ \t]*')
CHARS=re.compile(r'\w')
QUIET=re.compile('安静|静一静|别出声|静静|先听我说|轻轻说|只说答案|只告诉我|简单回|选一个就好|小声点|不想听大道理|只想缓|别急着给我|简短[点一]|直接给答案|不用安慰|不用给建议|只回|只用一[句个]|我明白了[。！]?$|好[，,]那就这么定')
STILL=re.compile('(?:不要|别|不许|不用|不需要|禁止|无需)(?:再|有|做|加|任何|给我|多余的|身体|肢体|手部|什么|大幅度的){0,5}(?:任何动作|动作|手势|动手|动身|乱动)|别动[，。!！ ]|^别动$|只动嘴|一动不动')
QUOTE=re.compile('照念|逐字|念一遍原文|照着读|原样复述|照读|原话复读|不要表演')
BLOCKED=re.compile('哪有|别再|不要再|不想要|不是说|不代表|并不|不是让|不必再|没什么可|没什么好|不要给|不用给')
RULES=(
 ('ask','好奇轻',47,(144,223,59),'有什么.{0,14}(?:想|事|说|聊|问)|快(?:和我|跟我|给我)说|想不想|怎么样[呀呢吗啊？]|你呢[？?]|你(?:更|最)?喜欢哪|你想听|想听听|能告诉我|要不要|愿不愿意|愿意.{0,7}吗|你觉得呢|你猜|吗[？?]|哪(?:个|科|种|一|里).{0,10}[?？]'),
 ('cheer','认同中',29,(208,148),'相信你|相信自己|我看好你|一定能|你可以的|加油[啊呀哦吧，。！!]|为你打气|给你打气|为你骄傲|我支持你|为你鼓掌|继续努力|你能做到|你已经很棒|勇敢去'),
 ('offer','愉快轻',61,(6,148),'迫不及待|真想|好期待|真期待|想拆|想看看|我在这儿陪|我一直在|我会陪|一起加油|我会带|我会留意|下次咱们|别给自己|别有压力|你已经很努力|看着你|难怪我夸|很贴心|真可爱|真难得|不容易|真的很勇敢'),
 ('affirm','认同轻',60,(148,6),'肯定|没错|确实|对极了|一定会|做得很好|好样的|值得|很厉害|真棒|特别棒|很棒|绝对|你说得对|你已经|我也觉得|我懂|我答应|说定了|我记得|还记得|记得住|说得没错|你真|真是太|真为你高兴'),
 ('warn','强调轻',58,(38,31,29),'千万|特别注意|要注意|记住|记得|别忘|关键是|最重要|重点是|一定要|最关键|最需要|核心是|最明显'),
 ('soft','安慰轻',60,(6,28),'放松|别害怕|别担心|不着急|别着急|慢慢来|歇会|好好休息|别急|别灰心|别太紧张|放心|不用怕|别给自己|没关系|别难过|有我在|陪着你|我在听|不必担心|缓一缓|慢下来'),
 ('contrast','解释轻',38,(150,144,31),'^(?:反过来|相反|相比|另一|换个|换成|而且|另一方面|不如|如果|要是|不过|可是|但是|虽然|结果|后来|我猜|但你|但能|前者|后者|或者|若你|而你|不同的是|其实|说不定|哪怕)|对比|区别在|一边.{1,12}一边'),
 ('example','解释轻',60,(29,144,25,31),'比如|比方|就像|举个|好比|换句话|简单来说|想象一下|打个比方|^像.{2,14}一样'),
 ('step','解释轻',38,(144,31,29,38,150),'^(?:首先|然后|接着|再把|再看|最后|第一[，、步]|第二|第三|第四|第五|其次|再来|接下来|随后|试试|试着|先把|先试|先做|我们先|可以先|不妨|现在就|你可以|咱们先|还有|我建议|这时候|这一步|只要|下一步|反复|同时|现在|再试|也可以)'),
 ('reason','解释轻',38,(31,29,144),'^(?:因为|所以|也就是说|这次|复赛其实|决赛其实|这样|这样一来|说明|因此|毕竟|导致|才能|原来|那就|不然|也就|只需要|之所以|这样做|既然|难怪|才会|这就|也能|换位思考|这是)'),
 ('warm','愉快轻',61,(6,28),'暖洋洋|暖暖|开心|幸福|惬意|好高兴|真高兴|喜欢|想和你|我会陪|你这么|心里暖|真好|好可爱|很可爱|好看|治愈|温暖|轻松|舒服|很珍贵|更珍贵|美好|很高兴|幸运|惊喜|心意'),
 ('bye','告别轻',61,(41,),'晚安|拜拜|回头见|下次见|明天见|再见|随时欢迎|等你回来'),
)
RULES=tuple((name,beat,face,keys,re.compile(rx)) for name,beat,face,keys,rx in RULES)

@dataclass(frozen=True)
class Point:
    time:int
    pos:int
    kind:str
    beat:str
    face:int
    keys:tuple
    mark:int
    score:float

def _same(x,y):
    return x==y or any(x in family and y in family for family in RELATED)

# A described scene can move to a new object or action without a
# discourse marker like "then". Only look for these shifts within a
# coherent, explanatory utterance. Quotes and negated phrases stay intact.
DESCRIPTION=re.compile(r'四季|春夏秋冬|变化|风景|经过|怎么|过程|描述|样子|详细|景色|逛逛|哪儿|哪里|场景|从.{1,22}到|介绍|讲清|解释|顺序|说清|路线|什么样|然后|接着|最后|生动|举例|步骤')
SCENE=tuple((kind,beat,face,keys,re.compile(pattern)) for kind,beat,face,keys,pattern in (
 ('time','解释轻',60,(31,144,38,150,29),
  '^(?:到了?|等到|等|待到|而|从|再到|再看|直到|然后|紧接着|最后|接下来)?'
  '(?:春天|春日|春季|夏天|夏季|盛夏|初夏|入夏|秋天|秋季|深秋|金秋|冬日|冬天|冬季|入冬|清晨|早上|早晨|上午|中午|午后|下午|傍晚|黄昏|夕阳|日落|日出|夜晚|夜幕|晚上|夜里|夜深|月光|星光|正午|第二天|起初|后来|最后一站)'),
 ('focus','强调轻',60,(38,144,31),'最(?:重要|特别|关键|有趣|有意思|喜欢|精彩|吸引人|好玩|期待)|特别之处|亮点|不同之处|妙处|秘密'),
 ('view','愉快轻',61,(144,29,31),'^看(?:那|着|向|看|一|老|小|这|河|山|路|海|天)|眼前|路边|映入|看见|看到|望见|迎面|颜色|染上|变成|升起|装满|洒满|铺满|挂满|点缀|长满|摆着|铺着|堆满|贴着|放着|挂着|映着|飘着|开满|装着|摆满|藏着|坐着|排列|站着|闪着|写着|围着|放满|映出|亮着|散发|亮起|左边|右边|对面|旁边'),
 ('example','解释轻',60,(144,29,31),'^像.{1,18}(?:那样|一样)|仿佛|就好像|好似|比作|宛如'),
 ('path','解释轻',38,(29,31,144),'接住|托住|飘过|走过|越过|穿过|绕过|经过|翻过|飞过|顺着|沿着|滑进|穿进|转向|朝着|抬起|跨过|轻轻地?把|拉开|展开|折起|递给|跟着|捧起|放进|移到'),
 ('step','解释轻',60,(38,144,31),'^再(?:将|把|来|让|沿|顺|从|向|朝|用|往|跟|拿|去|轻|慢|给|贴|铺|找|放|转|折|对|把)|^等.{1,12}(?:就|再)|^这样(?:就|才)|^到时候'),
))

def _points(clip,opening,user,story):
    from performance import forbidden,compatible
    text=clip.text
    marks=list(getattr(clip,'marks',()))
    if getattr(clip,'alignment','') not in ('fa-zh','cue+speech','estimate'):return []
    if not marks or len(CHARS.findall(text))!=len(marks) or not 0<=marks[0]<clip.length or marks[-1]>=clip.length:return []
    if any(y<=x for x,y in zip(marks,marks[1:])):return []
    estimated=clip.alignment=='estimate'
    descriptive=(not story and clip.length>=5850 and DESCRIPTION.search(user)
                 and text.count('，')+text.count(',')>=1 and not re.search('[。！？!?；;]',text.rstrip('。！？!?～')))
    opportunities=[]
    boundaries=list(CLAUSE.finditer(text))
    for j,comma in enumerate(boundaries):
        pos=comma.end()
        n=len(CHARS.findall(text[:pos]))
        if not 0<n<len(marks):continue
        at=int(marks[n])
        if at<1300 or clip.length-at<1250:continue
        head=text[:pos]
        if any(head.count(a)>head.count(b) for a,b in [('“','”'),('「','」'),('《','》'),('（','）')]) or head.count('"')%2:continue
        end=boundaries[j+1].end() if j+1<len(boundaries) else len(text)
        fragment=text[pos:end]
        if len(CHARS.findall(fragment))<=2 and not re.match('第[二三四五]|最后|然后|接着|其次|再见|晚安',fragment):continue
        if len(CHARS.findall(fragment))<=3 and j+2<len(boundaries):fragment=text[pos:boundaries[j+2].end()]
        if BLOCKED.match(fragment) or fragment.startswith(('“','「','《')):continue
        strong=bool(re.search('[。！？!？；;]',comma.group()))
        if estimated and not (strong or marks[n]-marks[n-1]>=300):continue
        for kind,beat,face,keys,pattern in (SCENE+RULES if descriptive else RULES):
            hit=pattern.search(fragment)
            if not hit:continue
            if kind in ('cheer','warm','affirm') and re.search('不(?:会|太|肯定|同意|对|行|是|想|敢|能|开心|高兴|喜欢)|没能|难过|伤心|失败|害怕|不相信|别.{0,4}加油',fragment):continue
            if kind=='cheer' and (story or re.search('不给|别.{0,5}鼓励|不用.{0,4}鼓励|别.{0,4}加油',user)):continue
            if kind=='bye' and not (opening in (40,41,148) or re.search('再见|晚安|拜拜|先走|睡觉',user)):continue
            if kind=='ask' and re.search('^(?:不是|难道|怎么可能)|别问|不想问',fragment):continue
            if kind in ('reason','step','example','contrast','warn') and not story and opening in (40,41,68,287,289,117,3,136,175,602,222,99,59):
                if not re.match('试试|试着|可以先|建议|不过|不如|我们先|比如|先把|然后|最后|记得|复赛其实|决赛其实|我猜',fragment):continue
            if kind=='time':
                if re.match('(?:最后|直到|等到|再到)?(?:夜晚|晚上|月光|星光|夜深)',fragment) and re.search('温柔|轻轻|柔和|静|安宁|悄悄|睡|月色',fragment):
                    beat,face,keys='平静轻',60,(6,31,29,38)
                elif re.search('冷|雪|夜|安静|睡|温柔|暮|晚|落叶',fragment) and not re.search('染|灿烂|绚丽',fragment):
                    beat,face,keys='平静轻',60,(31,29,6,38)
                elif re.search('热闹|暖|阳光|热烈|灿烂|明亮|金黄|开花|闪|染',fragment):
                    beat,face,keys='愉快轻',61,(144,38,31,29)
                elif re.search('变|对比|不同|转|换上',fragment):
                    keys=(150,144,31,38)
            if (descriptive and kind=='step' and fragment.startswith(('最后','到时候'))
                and re.search('暖暖|温柔|静谧|悄悄|安静|夕阳|霞光|月色|星光|归途',fragment)):
                beat,face,keys='愉快轻',61,(6,31,29,144)
            if kind=='reason' and len(CHARS.findall(fragment))<6:continue
            if kind=='cheer' and not re.search('你|大家|咱们|加油|相信自己',text[pos:]):keys=(148,6)
            if kind in ('step','example','contrast','reason') and opening in (152,154,150) and at<2900:continue
            if kind=='ask' and re.match('(?:你猜|.*是不是真的|.*真的吗)',fragment):keys=(223,59,144)
            if kind=='warm' and opening in (6,28,3,136,175,602,59,99,222,287):continue
            if kind=='offer' and re.search('我在这儿陪|下次咱们|你已经|难怪我夸|不容易|真的很勇敢',fragment):keys=(148,6)
            if kind=='offer' and re.search('别给自己|压力|我在这儿陪|下次咱们',fragment):beat,face='安慰轻',60
            if kind=='soft' and opening in (287,117,289):continue
            if not story:
                from everyday_direction import follow
                keys=follow(user,fragment,kind,beat,keys,opening,clip.length-at)
            valid=tuple(k for k in keys if not forbidden(k,user) and (compatible(k,fragment) or (k==148 and kind in ('affirm','cheer','offer') and not re.search('不|没能|别再',fragment))))
            if not valid:continue
            loc=n+len(CHARS.findall(fragment[:hit.start()]))
            # In a simile the acting word is the depicted verb, not the
            # connector. Keep the comma time for preparing the arm.
            if descriptive and kind=='example' and hit.start()==0:
                image=re.search('接住|托住|捧起|举起|张开|打开|向上|伸出|落下|飞过|飘过|洒下',fragment)
                # For “like ... in that way, gently hold ...” the final
                # predicate describes the actual movement, not the analogy.
                body=re.search('(?:那样|一样).{0,5}?(托住|捧起|张开|打开|伸出|飞过|飘过|接住|递给)',fragment)
                if body:loc=n+len(CHARS.findall(fragment[:body.start(1)]))
                elif image:loc=n+len(CHARS.findall(fragment[:image.start()]))
            # Reach the described event, not the connector. Keep the subject
            # as anchor when the predicate would be over a second away.
            if descriptive and kind in ('time','step'):
                event=re.search('染红|染上|升起|亮起|降临|落下|爬上|登上|飘下|笼罩|走进|披上|挂上|铺开|流进|照亮|停进|停在|落在|撑开|洒下|绽放|盛开|钻出|冒出',fragment)
                if event:
                    candidate=n+len(CHARS.findall(fragment[:event.start()]))
                    if candidate<len(marks) and marks[candidate]-at<=(1250 if kind=='step' else 1100):loc=candidate
                if kind=='time' and loc==n and fragment.startswith(('最后','直到','等到','再到')) and n+2<len(marks):loc=n+2
            mark=int(marks[min(loc,len(marks)-1)])
            strength=1.1 if kind in ('contrast','warm','reason') else 1.9
            if strong:strength+=.34
            if marks[n]-marks[n-1]>320:strength+=.20
            if kind=='affirm' and re.search('肯定|当然|一定',fragment):strength+=.65
            if descriptive and kind in ('focus','view','path','example','step','time'):
                strength+=.40
            opportunities.append(Point(at,pos,kind,beat,face,valid,mark,strength))
            break
    return opportunities

def _choose(points,opening,length,history,preferred,seed=()):
    # A short beam keeps alternatives with different ending poses, not a fixed count.
    paths=[(0.,seed)]
    for ix,point in enumerate(points):
        old=paths
        extended={}
        for score,path in old:
            last=path[-1][1] if path else opening
            start=path[-1][2] if path else 0
            for rank,k in enumerate(point.keys):
                if _same(k,last) or (len(path)==1 and k==opening):continue
                if path and path[-1][0].kind==point.kind and point.kind not in ('step','example','view','path','time'):continue
                if len(path)>0 and (path[0][2]<(1500 if opening in (148,149) else 2450) or length-point.time<2360):continue
                if last in (148,149) and path:continue
                need=max(3200 if path else (1500 if opening in (148,149) else 2450),RESERVE[last])
                tail=max(2500 if path else 0,TAIL.get(k,RESERVE[k]))
                # Let a forearm prepare just before the clause; do not move the word anchor.
                at=min(point.time,length-tail)
                # With safe free-arm exits a short presentation can already
                # finish at 2.54 s. Never relax a grip, wave or contact minimum.
                if not path and opening in (29,31) and k in (25,29,31,38,144,150):
                    need=2540
                if at<=0 or point.time-at>(330 if not path else 250):continue
                if ix+1<len(points) and k in (29,31,38,144,150):
                    # Prepare a timed explanatory motion before its main word if that
                    # frees the following gesture. The accent stays at the original word.
                    following=next((other for other in points[ix+1:] if other.kind!=point.kind),points[ix+1])
                    target=following.time-max(3200,RESERVE[k])
                    if at-(780 if path else 460)<=target<at and target>=start+need and length-following.time>=2500:
                        at=target
                if at-start<need:
                    # If the meaning-bearing word is inside a long clause, a small
                    # delay from the comma still leaves time to reach it.
                    slack=min(600, max(320, point.mark-point.time-140))
                    if need-(at-start)>slack or point.kind=='bye':continue
                    at=start+need
                if length-at<tail:continue
                if point.kind=='cheer' and last==287 and k==208 and at-start<4650:continue
                if path and len(path)>=2 and k in (41,) and length-at<3550:continue
                penalty=.22*rank+(.5 if k in history[-3:] else 0)
                if k in [t[1] for t in path[-3:]]+[opening]:penalty+=1.25
                if path and path[-1][0].kind==point.kind:penalty+=.32 if point.kind in ('time','view','path') else .75
                if point.kind=='ask' and k==223 and 144 in point.keys and last==40:penalty+=.45
                gain=point.score-penalty+(.44 if preferred==k else 0)-abs(at-point.time)*.0005
                if gain<.32:continue
                option=(score+gain,path+((point,k,at),))
                if k not in extended or extended[k][0]<option[0]:extended[k]=option
        paths=sorted(old+list(extended.values()),key=lambda row:row[0],reverse=True)[:18]
    return paths[0][1]

def _prepare_release(steps,opening):
    # A sustained contact releases later than a small gesture. In a sequence
    # of close beats Unity waits on that release before starting the next arm.
    # Allocate part of the available slack to the preparation, never advancing
    # the word marker, retiming a loop, or cutting the minimum outgoing arc.
    result=[]
    for p,k,at in steps:
        previous=result[-1][1] if result else opening
        start=result[-1][2] if result else 0
        if (previous==59 or len(steps)>1) and k in (6,25,29,31,38,144,150,208) and p.mark>=at:
            lead={6:365,25:365,29:435,31:355,38:320,144:350,150:300,208:410}[k]
            # In free explanatory gestures, part of the exit can be
            # prepared under the preceding syllable. Preserve the body
            # transition window for intermediate gestures and all contacts.
            floor=RESERVE[previous]
            if not result and previous in (29,31):floor=2480 if k==144 else 2540
            earliest=start+max(floor,3200 if result else 2450)
            at=min(at,max(earliest,p.mark-lead,p.time-365))
        result.append((p,k,at))
    return tuple(result)

def _clear(plan):
    for key in list(plan):
        if key.startswith(('change','final')) or key in ('extraGestures','portraitCues'):plan.pop(key)

def _encode(plan,clip,steps,opening):
    from performance import loop_limit
    prior=None
    if plan.get('changeMs') and not plan.get('changePick') and plan.get('changeFace',-1)>=0:
        prior=dict(ms=plan['changeMs'],face=plan['changeFace'],voiceFace=plan.get('changeVoiceFace',0),beat=plan['changeBeat'])
    _clear(plan)
    if prior and min(abs(t-prior['ms']) for _,_,t in steps)>=1150:plan['portraitCues']=[prior]
    room=steps[0][2]
    if plan.get('pick')!=opening:
        plan.update(pick=opening,anchorMs=0)
    if plan.get('anchorMs',0)>room-1750:plan['anchorMs']=0
    if opening in (148,149):plan['anchorMs']=0
    plan['hold']=bool(plan.get('hold')) and room>=max(4950,RESERVE[opening]+1980)
    plan['loopLimit']=loop_limit(opening,plan['beat'],clip.text[:steps[0][0].pos],room,plan['hold'])
    if plan['loopLimit']==1:plan['hold']=False
    for i,(p,k,at) in enumerate(steps):
        end=steps[i+1][2] if i+1<len(steps) else clip.length
        last=steps[i+1][0].pos if i+1<len(steps) else len(clip.text)
        suffix=clip.text[p.pos:]
        span=end-at
        hold=i==0 and k in (29,31,38,144) and span>=5250
        limit=loop_limit(k,p.beat,clip.text[p.pos:last],span,hold)
        anchor=p.mark if at<=p.mark<end-400 else 0
        if k in (148,149) and anchor<=at+160:anchor=min(end-410,at+400)
        if i<2:
            prefix='change' if i==0 else 'final'
            for key,value in [('Ms',at),('Beat',p.beat),('Pick',k),('Face',p.face),('VoiceFace',p.face+1),
                              ('AnchorMs',anchor),('Text',suffix),('Limit',limit)]:
                plan[prefix+key]=value
            if not i:plan['changeHold']=hold and limit>1
        else:
            plan.setdefault('extraGestures',[]).append(dict(ms=at,beat=p.beat,pick=k,face=p.face,voiceFace=p.face+1,
                anchorMs=anchor,limit=limit,hold=False,text=suffix))
    return plan

def _extend(plan,clip,points,history):
    # Preserve native gestures and their timing. Only schedule new clauses
    # after the third motion has had time to settle and release.
    seed=[]
    for key in ('change','final'):
        k=plan.get(key+'Pick')
        at=plan.get(key+'Ms',0)
        if k not in RESERVE or at<1 or (seed and at<=seed[-1][2]):
            return plan,'保留原有分句'
        seed.append((Point(at,0,'native','',0,(k,),at,0.),k,at))
    last=seed[-1][2]
    cues=plan.get('portraitCues') or ()
    candidates=[p for p in points if p.time>last and
                all(abs(p.time-c['ms'])>=1450 for c in cues)]
    seq=_choose(candidates,plan['pick'],clip.length,history,0,tuple(seed))
    if len(seq)<=2:return plan,'保留原生三段节奏'
    # Only the appended tail is encoded here. Do not alter native face cues.
    from performance import loop_limit
    extra=[]
    for i,(p,k,at) in enumerate(seq[2:],2):
        if any(abs(at-c['ms'])<1100 for c in cues):break
        end=seq[i+1][2] if i+1<len(seq) else clip.length
        pos=seq[i+1][0].pos if i+1<len(seq) else len(clip.text)
        extra.append(dict(ms=at,beat=p.beat,pick=k,face=p.face,voiceFace=p.face+1,
                     anchorMs=p.mark if at<=p.mark<end-400 else 0,
                     limit=loop_limit(k,p.beat,clip.text[p.pos:pos],end-at,False),
                     hold=False,text=clip.text[p.pos:]))
    if not extra:return plan,'保留原生表情'
    return dict(plan,extraGestures=extra),'原有收势后继续随句编排'

def _quiet_request(user):
    # A question about when to pause is not a request for silence.
    text=re.sub(r'(?:什么时候|何时|什么情况(?:下)?|为什么)(?:应该|该|需要|可以|要)?(?:保持)?安静(?:下来)?','',user)
    # A preference for a calm place should not mute a recommendation.
    if re.search('推荐|适合|选|喜欢|哪家|哪个好|想住|去哪|哪里|周围|环境|书店|民宿|咖啡|公园|住处|图书馆|房间|风景|海边',text):
        text=re.sub('(?:我(?:比较|更|特别|很)?|比较|更|很|偏)?(?:喜欢|爱|偏爱|偏好|想选|想去|想找|想要|比较|相对|很|格外|足够|更|够|挺)安静(?!点|些|下来|一会|一下|坐|听|陪|待)|安静(?=的?(?:一点的|一些的|又|而且|点的|海边|房间|小区|环境|地方|书店|民宿|城市|海滩|咖啡|小镇|住处|公园|角落|图书馆))','',text)
    return QUIET.search(text)


def _arrange(plan,turn,clip,index,previous):
    """Refine a copy, never modify the original plan or the audio buffer."""
    from performance import forbidden,wants_quiet
    if os.getenv('GILBERTA_PHRASE_MOTION','1')=='0':return plan,'保留旧编排'
    user=getattr(turn,'user_text','') or ''
    reply=clip.text
    first=plan.get('pick',0)
    if STILL.search(user) and not QUOTE.search(user):
        draft=plan.copy()
        _clear(draft)
        draft.update(pick=0,phase=1,quiet=True,hold=False,leadMs=0,loopLimit=0)
        return draft,'用户明确要求静止'
    if plan.get('quiet') or not first or QUOTE.search(user):return plan,'保留原有安静或引用处理'
    if _quiet_request(user) or wants_quiet(user):
        draft=plan.copy()
        if draft.get('changePick'):_clear(draft)
        draft.update(hold=False,loopLimit=1)
        if index>0 or re.search('先听我说|静一静|安静|只想缓|别急着给我',user):
            draft.update(pick=0,phase=1,quiet=True,leadMs=0)
        return draft,'短答或陪伴，避免重复起手'
    # A deferred thinking pose occludes the mouth. For a real explanation
    # or landscape, use a free speaking hand if the voice has room to land.
    free=(not index and plan.get('phase')==2 and first in (124,222)
          and not getattr(turn,'narration','') and getattr(clip,'alignment','')=='fa-zh'
          and not any(plan.get(k) for k in ('reaction','changePick','changeMs','finalPick','extraGestures','leadMs','anchorMs'))
          and not re.search('说完|讲完|之后再|说后|最后再|先说|先做|动作|姿势|手势|托腮|比耶|拍照|想一想|思考一下|不要|不许|别做|不用动',user))
    if (free and first==124 and clip.length>=5850 and DESCRIPTION.search(user)
        and re.search('比如|例如|举例|首先|第一|第二|(?:屋顶|海面|街灯|月亮|晚霞|星空|彩虹|天空|阳光|月光|山顶)',reply)
        and not re.search('抱歉|别怕|安慰|难过|伤心|担心|对不起',reply+user)):
        from performance import compatible
        hands=[k for k in (29,31,38) if not forbidden(k,user) and compatible(k,reply)]
        if hands:
            first=next((k for k in hands if k not in previous[-3:]),hands[0])
            plan=dict(plan,pick=first,phase=1,beat='解释轻',hold=False,loopLimit=1)
    if (free and first==222 and clip.length>=2300 and plan.get('beat','').startswith('庆祝')
        and not forbidden(222,user) and not re.search('别|不太|假的|没过|没通过|不算|还没有|并不',reply)):
        hit=re.search('太棒|真棒|好消息|恭喜|成功|太好了|好耶|好开心|太好啦',reply)
        marks=getattr(clip,'marks',())
        if hit and len(marks)==len(CHARS.findall(reply)):
            at=int(marks[len(CHARS.findall(reply[:hit.start()]))])
            if 450<=at<=min(1800,clip.length-920):
                return dict(plan,phase=1,anchorMs=at,hold=False,loopLimit=1),'庆祝落在喜讯重音'
    # Use a passive pose only when there is no clearly voiced response
    # and no second image worth presenting. Never recast a requested pose,
    # a reaction, a contact, narration or a quote.
    if (first in (28,602,608,139,6) and plan.get('phase') in (1,2)
        and clip.length>=6400 and not index and not getattr(turn,'narration','')
        and not any(plan.get(k) for k in ('reaction','changePick','finalPick','extraGestures','leadMs','anchorMs'))
        and getattr(clip,'alignment','') in ('fa-zh','cue+speech') and DESCRIPTION.search(user)
        and not re.search('背手|背在|背到|背后|叉腰|站着|手放|手背|合十|害羞|难为情|思考|低头|摇头|'
                          '(?<!特)别(?:做|动|点|抬|再|急|去|跟|让|这样)|不要|不许|不想|算了|不必|不用',user+reply[:12])):
        invite=re.match('^(?:(?:咱们|我们|那就|一起|我陪你|我带你)[^，,。！？]{1,10}(?:吧|呀|啦|哦)|'
                        '好[呀啊哇的]|没问题|当然可以)[，,]',reply)
        if invite and clip.length>=8500 and not forbidden(148,user):
            stages=_points(clip,148,user,False)
            if sum(p.kind in ('view','path','time','example','step','focus') for p in stages)>=2:
                path=_choose(stages,148,clip.length,previous,0)
                if len(path)>=2 and path[0][2]<=2750:
                    draft=dict(plan,phase=1,pick=148,beat='认同轻',hold=False,leadMs=0,anchorMs=0)
                    return _encode(draft,clip,_prepare_release(path,148),148),'回应邀约，随描述展开和收势'
        look=re.match('^(?:你快看|你看|快看|瞧瞧|你瞧|看呀|请看)(?:那边|这边|那|这|前面|远处|左边|右边)',reply)
        if look and not re.search('看不|看错|没看|不是|并非|怎样|如何|怎么办|[?？]',reply):
            from performance import compatible
            choices=(102,144,31,29) if re.search('那边|这边|左边|右边',look[0]) else (144,31,29)
            for opening in choices:
                if forbidden(opening,user) or not compatible(opening,reply):continue
                stages=_points(clip,opening,user,False)
                if not stages:break
                path=_choose(stages,opening,clip.length,previous,0)
                if not path:continue
                # Point towards the spoken object, respecting the original syllable clock.
                marks=clip.marks
                n=min(len(marks)-1,len(look[0]))
                if not 260<=marks[n]<=1480:break
                draft=dict(plan,phase=1,pick=opening,hold=False,leadMs=0,anchorMs=int(marks[n]))
                return _encode(draft,clip,_prepare_release(path,opening),opening),'随视线示意，再回应下一处景物'
    if plan.get('phase')!=1 or first not in RESERVE:return plan,'保留话前话后和专属收势'
    if clip.length<3820:return plan,'短句不挤入手势'
    if plan.get('extraGestures') or (plan.get('changePick') and clip.length<(7200 if first in (148,149) else 8150)):
        return plan,'沿用已定分句动作'
    story=bool(getattr(turn,'narration',''))
    if story and clip.length<6100:return plan,'故事短分句保持原有节奏'
    points=_points(clip,first,user,story)
    if not points:return plan,'无独立转折或时标不足'
    if plan.get('finalPick'):
        return _extend(plan,clip,points,previous)
    draft=plan.copy()
    nominations=getattr(turn,'model_picks',()) or ()
    preferred=nominations[index][1] if index<len(nominations) and nominations[index] else 0
    opening=first
    # A long document gesture retains its complete arc when there is no other intent.
    scene=any(p.kind in ('view','focus','path','time') for p in points)
    if (scene and first in (117,602,28,152,154,178,3,4,124) and len(points)>1
        and min(p.time for p in points)<RESERVE[first] and not forbidden(29,user)
        and not re.search('手腕|背手|害羞|不好意思|托腮|难为情|手放|手背|想一想|思考中',user+reply)):
        opening=29
        if not re.match('安慰|关心|担忧',plan.get('beat','')):
            draft.update(beat='愉快轻' if re.search('喜欢|期待|温暖|甜|闪闪|漂亮|好看|好玩',reply) else '解释轻',expression=60,voiceFace=61)
    if first==627 and not re.search('清单|文件|日程|议程|信件|文档|安排表|行程表|展示|拿着|信纸',user):
        if len(points)>=2 or any(x.kind in ('cheer','affirm','soft','ask') for x in points):
            if not forbidden(29,user):opening=29
    if first in (29,31,144,38) and re.search('双手合十|手掌合十|双手相扣',reply[:14]) and not forbidden(59,user):
        opening=59
    if first==102 and len(points)>2 and not re.search('这边|那边|左边|右边|指向|指给|在哪里',user+reply):
        opening=29
    if first==41 and plan.get('beat','')[:2]=='告别' and not forbidden(148,user):
        if any(p.kind=='bye' for p in points) and re.search('休息|晚安|明天|好呀',reply[:20]):
            opening=148
            points=[p for p in points if p.kind=='bye']
    if opening==627:return plan,'保留完整展卷和手部收势'
    # Keep a nominated second motion when it is still on the same clause.
    if plan.get('changePick'):
        from dataclasses import replace
        chosen=plan['changePick']
        points=[replace(pt,keys=(chosen,)+tuple(k for k in pt.keys if k!=chosen))
                if chosen in pt.keys and abs(pt.time-plan['changeMs'])<450 else pt for pt in points]
    if first in (152,154,24,25,150) and preferred not in (152,154,24,25,150) and any(
        p.kind in ('example','step','offer','warn') and 2580<=p.time<RESERVE[first] for p in points):
        if not forbidden(29,user):opening=29
    if first==117 and re.search('夸|真勇敢|勇敢啦|太棒|真棒',reply) and not forbidden(6,user):opening=6
    if first==287 and re.search('好险|真险|幸好',reply) and not forbidden(6,user):opening=6
    if first==41 and opening==148 and points and points[0].time>clip.length-2610:
        from dataclasses import replace
        points=[replace(points[0],time=clip.length-2660)]
    steps=_choose(points,opening,clip.length,previous,preferred)
    if plan.get('changePick') and (len(steps)<2 or plan['changePick'] not in [k for _,k,_ in steps]):return plan,'保留原生动作组合'
    if not steps:return plan,'语义点不足以容纳完整收势'
    steps=_prepare_release(steps,opening)
    return _encode(draft,clip,steps,opening),'转折落在'+'、'.join('“'+reply[pt.pos:pt.pos+5]+'”' for pt,_,_ in steps)





# Conversational turns can be carried by a question followed by an
# observation, even when the user did not ask for a description. Use
# the original character clock; "actually" is rarely the physical accent.
_VISUAL=re.compile(r'(?:路过|途经|走过|经过|走进|回到|绕过|看见|听到|瞧见|抬头|望去|转身|发现|看到|映出|映照|交织|透出|闪烁|浮现|荡漾|洒在|亮起|飘落|吹过|倒映)')
_SENSORY=re.compile(r'景色|风景|景象|色彩|颜色|影子|星空|树|阳光|日光|灯光|光影|云层|天空|水面|雨滴|海浪|浪花|微风|晚霞|月亮|月光|小路|花瓣|樱花|河岸|山顶|雪花|彩虹|落叶|海边|湖面|街角|灯火|夕阳')
_INVITATION=re.compile(r'^(?:看来|那就|不然|要不|不如|下次|明天|改天|等会|回头|之后|咱们|我们|快把|快来|记得把|赶紧把|到时候|有空)')
_INTENTION=re.compile(r'找[个一]|挑[个一]|选[个一]|去(?:试|看|逛|走|玩|听|吃|找|拍)|约(?:好|个)|带上|收好|存进|记下来|记下|写下|画下|拍下|留下|留作|放进|装进|寄出去|收藏|试试看|试一试|分享|带回|出发|拍张|定个|安排|准备好')
def _conversation(plan,turn,clip,index,previous):
    """Second pass for replies lacking a usable speech-time sequence."""
    from performance import compatible,forbidden,wants_quiet
    first=plan.get('pick')
    if (first not in (6,28,29,31,38,144,150,602,608,139) or clip.length<5000
        or getattr(clip,'alignment','') not in ('fa-zh','cue+speech')
        or getattr(turn,'narration','') or getattr(clip,'reactions',False)
        or any(plan.get(k) for k in ('quiet','leadMs','reaction','changePick','changeMs','finalPick','portraitCues','extraGestures'))):
        return
    user=getattr(turn,'user_text','') or ''
    text=clip.text
    if (wants_quiet(user) or STILL.search(user) or QUOTE.search(user) or _quiet_request(user)
        or re.search('背手|背到|背在|手背|背后|摆手|招手|挥手|点头|摇头|伸手|托腮|叉腰|双手|鼓掌|手放|鞠躬|合十|转身|低头|不要|不许|不想|别再|只需|只用|安静|不必|不用|害羞|难为情',user)
        or re.search(r'[“”「」《》()（）"]|别动|没心情|不值得|开玩笑|根本不|并不|并没有|怎么可能|你以为|别以为|哪有|不可能',text)):
        return
    marks=getattr(clip,'marks',())
    if (not marks or len(CHARS.findall(text))!=len(marks) or
        not 0<=marks[0]<marks[-1]<clip.length or any(a>=b for a,b in zip(marks,marks[1:]))):
        return
    # Express a true farewell rather than a future meeting or a quotation.
    goodbye=re.search(r'(?:^|[。！!，,；;～])((?:那就|那|咱们|我们|先|跟你|和你|跟你说声|跟你说一声)?'
                      r'(明天见|下次见|下回见|回头见|晚安|再见|拜拜|明儿见)[哦呀啦啊哟吧嘛呢～~！!。\s]*)\Z',text)
    if (goodbye and first in (6,28,139,602,608) and plan.get('phase') in (1,2)
        and not index and not plan.get('anchorMs') and len(getattr(turn,'plans',()) or ())<=1
        and re.search(r'回家(?:啦|了|喽|吧|去)|我先回|我先走|得走啦|该回去|我要走|该走|再见|拜拜|明天见|回头见|下次见|晚安|先睡|去睡',user)
        and not re.search(r'不.{0,3}(?:回家|走|再见|晚安|拜拜)|没打算|开玩笑|怎么说|什么意思|说过|翻译|[?？]',user)
        and not forbidden(41,user) and not forbidden(148,user)):
        at=marks[len(CHARS.findall(text[:goodbye.start(2)]))]
        enter=min(int(at),clip.length-2750)
        if 1940<=enter and 0<=at-enter<=2180:
            lead=Point(enter,goodbye.start(1),'bye','告别轻',61,(41,),int(at),2.)
            draft=dict(plan,phase=1,pick=148,hold=False,anchorMs=0,loopLimit=1)
            return _encode(draft,clip,((lead,41,enter),),148),'回应告别，在道别词处挥手'
    respond=(first in (6,28,139,602,608) and plan.get('phase') in (1,2)
        and not index and clip.length>=8100 and not plan.get('anchorMs')
        and re.match(r'(?:恭喜|祝贺|干得漂亮|太好了|好棒|好消息|真不错|做得好|太棒了|欢迎回来)',text)
        and not forbidden(148,user))
    # A deferred neutral stance must not hide a later spoken suggestion.
    # Retain explicit post-speech acting, interjections and quiet goodbyes.
    enjoy=(first in (28,139,602,608) and plan.get('phase') in (1,2)
        and not index and clip.length>=5350 and not plan.get('anchorMs')
        and plan.get('beat','')[:2] in ('愉快','开心','庆祝','认同')
        and re.search(r'(?:太|真|特别|好|很|超|真是|真的)(?:漂亮|可爱|美|好看|有趣|开心|高兴|棒|有意思|精彩|好玩|好听|好吃|喜欢)',text[:14])
        and not re.search('不太|没那么|没什么|不怎么|再也不|开玩笑|讨厌|别误会',text)
        and not forbidden(6,user))
    if not respond and not enjoy and (plan.get('phase')!=1 or first not in (6,28,29,31,38,144,150)):return
    opening=148 if respond else 6 if enjoy else first
    points=[]
    if respond:
        # Keep the question intact. No replacement for a nominated resting
        # pose unless the reply contains two separate, playable intentions.
        points=[p for p in _points(clip,opening,user,False) if p.kind=='ask' and 1530<=p.time<=3000]
        if not points:return
    for part in re.finditer(r'[^，,。！？!?；;…～\n]+',text):
        fragment=part[0]
        pos=part.start()
        if (pos==0 or len(CHARS.findall(fragment))<6 or BLOCKED.search(fragment)
            or re.search(r'切勿|不要|没看到|没看见|别去|不会|不能|别把|不该|不再|没法|别再|不想|不可|不愿|并未|不必|无法|没发现|没有|难过|伤心|沮丧|遗憾|着急|害怕|紧张|可怕|危险|难受|糟糕|失望',fragment)
            or (part.end()<len(text) and text[part.end()] in '?？')):continue
        n=len(CHARS.findall(text[:pos]))
        if not 0<n<len(marks):continue
        at=int(marks[n])
        if at<1850 or clip.length-at<2040:continue
        if _SENSORY.search(fragment) and (hit:=_VISUAL.search(fragment)):
            keys,kind,beat,face=(31,144,29),'view','愉快轻',61
        elif _INVITATION.search(fragment) and (hit:=_INTENTION.search(fragment)):
            keys,kind,beat,face=(144,29,31),'step','解释轻',60
        else:continue
        t=int(marks[n+len(CHARS.findall(fragment[:hit.start()]))])
        if t-at>1850 or t>clip.length-900:continue
        choices=tuple(k for k in keys if not forbidden(k,user) and compatible(k,fragment))
        if not choices:continue
        # A meaningful verb may fall well after the punctuation. Allocate
        # the free wrist a preparation, rather than accenting the conjunction.
        points.append(Point(max(at,min(t-380,clip.length-2300)),pos,kind,beat,face,choices,t,2.1))
    if not points or (enjoy and not respond and not any(p.kind=='step' for p in points)):return
    steps=_choose(sorted(points,key=lambda p:p.time),opening,clip.length,previous,0)
    if not steps or (respond and (len(steps)<2 or steps[0][0].kind!='ask')):return
    if any(k not in (29,31,38,144,150,223) for p,k,t in steps):return
    if enjoy and not respond and not any(p.kind=='step' for p,k,t in steps):return
    draft=plan.copy()
    if respond or enjoy:draft.update(phase=1,pick=opening,hold=False,anchorMs=0,loopLimit=1)
    elif plan.get('anchorMs',0)>steps[0][2]-1750:return
    steps=_prepare_release(steps,opening)
    # The invitation can start with an unstressed "now" before the
    # question. Wait for the actual question when the next beat has room.
    # This shifts the whole gesture; it never retimes the source clip.
    if respond and steps[0][0].kind=='ask' and steps[0][1]==144:
        pt,key,start=steps[0]
        latest=steps[1][2]-RESERVE[key]
        timed=min(pt.mark-395,latest,start+550)
        if timed-start>=130:steps=((pt,key,timed),)+steps[1:]
    if any(p.mark<t or p.mark-t>1700 for p,k,t in steps):return
    return _encode(draft,clip,steps,opening),'问答与观察分开起手' if respond else '跟随下一句的观察或提议'

def arrange(plan,turn,clip,index,previous):
    """Preserve each recorded word; give the preceding arm time to release."""
    ready,reason=_arrange(plan,turn,clip,index,previous)
    if os.getenv('GILBERTA_PHRASE_MOTION','1')=='0' or ready.get('quiet'):
        return ready,reason
    if ready is plan:
        more=_conversation(ready,turn,clip,index,previous)
        if more:ready,reason=more
    follow=index+1<len(getattr(turn,'plans',()) or ())
    if follow and ready.get('phase')==1:
        ready=dict(ready,speechContinues=True)
    start=ready.get('changeMs',0)
    marker=ready.get('changeAnchorMs',0)
    key=ready.get('changePick',0)
    first=ready.get('pick',0)
    if (ready.get('phase')!=1 or ready.get('reaction') or not marker or not start
        or first not in RESERVE or ready.get('changeHold') or first in (148,149,627)
        or key not in (6,25,29,31,38,144,150,208) or marker-start>470 or marker<start):
        return ready,reason
    budget=405 if key in (144,150) else 385 if key in (29,31,38,208) else 340
    # 208 has a larger arc than the open-palm gestures. Reserve the
    # complete release of 287 or a free explanation, and give its hand
    # an extra quarter second to approach the spoken encouragement.
    if key==208 and first in (287,29,31,38,144,150) and not ready.get('hold'):
        budget=675
    first_min=RESERVE[first]
    if first==287 and key==208:
        first_min=3620 if not ready.get('anchorMs') and ready.get('loopLimit')==1 else 3760
    if first in (29,31):first_min=2540
    if first in (24,25):first_min=3210
    # Never move an established expression into the relaxation of a
    # contact, or hide the preceding accent to fit a second hand.
    earliest=max(first_min,2450,(ready.get('anchorMs') or 0)+1360)
    for face in ready.get('portraitCues') or ():
        if face['ms']<start:earliest=max(earliest,face['ms']+1070)
    pre=max(earliest,marker-budget,start-(610 if key==208 and budget>410 else 395))
    if start-pre>=60:ready=dict(ready,changeMs=int(pre))
    return ready,reason
