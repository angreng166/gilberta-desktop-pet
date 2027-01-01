"""Qwen's per-turn vocabulary. No scene overrides the motion clock or pose."""
from collections import Counter
import re
import semantic_match as sem
import semantic_stance as manner
import portrait_range as pr
import gesture_range as gr
from speech_contract import face_rule
from speech_scenes import guard, forbidden
from semantic_cards import MOTIONS, FACES

def unique(items):
    return list(dict.fromkeys(items))

# The online parser remains a strict subset of performance.groups. Generate
# paired productions, so choosing a face cannot invalidate the chosen gesture.
def pairs(p,mood,ids,faces):
    by_faces={}
    for key in ids:
        valid=tuple(f for f in faces if pr._compatible(f,key))
        if valid:by_faces.setdefault(valid,[]).append(key)
    if not by_faces:return '',(),()
    def choices(intensity, mild=False):
        chunks=[]
        for fs,keys in by_faces.items():
            portraits=[f for f in fs if not mild or f not in pr._INTENSE]
            if portraits:chunks.append(p.alt([p._actions[i] for i in keys])+face_rule(portraits))
        if not chunks:return ''
        chunk=chunks[0] if len(chunks)==1 else '('+' | '.join(chunks)+')'
        return '"'+mood+'" ['+intensity+'] '+chunk
    # Never offer a combination that the existing strength gate would demote.
    levels=([choices('轻',True),choices('中强')] if pr._INTENSE.intersection(faces)
            else [choices('轻中强')])
    return (' | '.join(filter(bool,levels)),
            [i for i in ids if any(i in row for row in by_faces.values())],
            [f for f in faces if any(f in row for row in by_faces)])

def _sort(scores):
    return sorted(scores,key=scores.get,reverse=True)

def _proximity(value):
    return max(0.,min(.18,(value-.50)*.58))

def _cool(history):
    counts=Counter(history[-10:])
    def cost(i):
        return min(.18,.047*counts[i])+(.25 if i in history[-1:] else .14 if i in history[-3:] else 0.)
    return cost

def build(p,user,scan,history,seed,act,face,tracking,seen):
    """Find supported alternatives first. Penalise repetition inside this set."""
    import dialogue_cast as dc
    moods,preferred,expressive,stance,primary=seed
    ctx=sem.context(user,history)
    if p.farewell(user) or primary in (40,41) and not ctx.tag:
        ctx=sem.Situation()
    elif not ctx.tag and not p.wants_quiet(user) and not p.declining_advice(user):
        alt=sem.inferred_request(user,primary)
        if alt.tag:
            supported=sem.evidence(user,'',kind='body')[0]
            if not any(k in sem._HARD and value>=.74 for k,value in supported.items()):
                ctx=alt
    tag=ctx.tag
    veto=sem.vetoes(user,tag)
    mv,fv=sem.evidence(user,'',tag)
    prior=gr.scores(scan,'')
    # Old role-specific readings and new paired examples can both contribute.
    body={}
    for k in unique(list(mv)+list(prior)+list(preferred)):
        if k in veto or k not in MOTIONS or forbidden(k,scan):continue
        if k not in mv and not guard(k,scan):continue
        if k in (99,13,222) and p.tentative_result(scan) and not (k==99 and re.search('镜头|合影|自拍|拍照',scan)):continue
        if k in (59,627,150,13,222,99,289,287,147,3,7,11,72,175,102,605,62,616,5,602,136,68,208,105,114,40,41):
            if not sem._proposal(k,scan,'',tag):continue
        if k in (59,139) and k not in mv and k not in prior and not (primary==k and k==139 and p.wants_quiet(user)):continue
        score=max(mv.get(k,0),prior.get(k,0)*.95)
        if k in preferred:
            if k in (5,62,616,35,59,68,147,72,102,605,287,289,13,222,99,175) and not score and not re.search(dc._NEED.get(k,'(?!)'),scan):continue
            score=max(score,.71 if k==primary else .46)
        if score:
            if k in prior and k in mv:score+=.085
            if k==primary:score+=.055
            if k not in mv and k not in prior and tag:score-=.14
            body[k]=score
    if tag and tag not in ('fresh','relief','correct'):
        for pos,k in enumerate(sem._ANCHORS.get(tag,((),()))[0]):
            if k in body:body[k]=max(body[k],1.08-.125*pos)
    # Avoid promoting a generic response to a more specific scene with no
    # independent evidence. The body and face are ranked separately, then paired.
    for strong,weak in ((40,(41,)),(608,(117,12)),(289,(208,117,287)),(105,(59,)),(223,(59,)),
                         (11,(136,)),(175,(3,136)),(3,(136,)),(62,(616,5)),(616,(5,)),(114,(147,)),
                         (25,(24,)),(150,(144,)),(152,(29,)),(31,(29,)),(627,(152,154)),(147,(62,5,117))):
        if body.get(strong,0)>=.64:
            for k in weak:
                if k in body:body[k]=min(.56,body[k])
    if 82 in body and re.search('你.{0,10}(?:还会|平时|平日|做什么|干些什么|擅长|能做|爱好)|(?:平日|平常|平时).{0,8}你',scan):
        body[82]=max(body[82],1.18)
        if 154 in body:body[154]=min(.55,body[154])
    if 149 in body and re.search('绝对|一定都|是不是.{0,7}(?:肯定|准能|一定|都)|必然|无论如何',scan):
        body[149]=max(body[149],.98)
    if 41 in body and re.search('先[搁放]这|先到这里|我得赶|我先撤|我先去|我得走|去上课啦|我走咯',scan) and not re.search('别|不是|还没|不想|没打算',sem.intent_text(scan)):
        body[41]=max(body[41],.91)
    if 59 in body and re.search('彩蛋|礼物|小惊喜|等不及|倒计时|盼着|心痒|快拆|想拆',scan) and not tag and not re.search('失望|没收到|不想|别|不够|不期待',sem.intent_text(scan)):
        body[59]=max(.94,body[59])
    if tag=='correct':body.pop(114,None)
    if 289 in body:body.pop(72,None)
    if tag=='gift' and 72 in body:body.pop(59,None)
    if sem._PRANK_REVEALED.search(scan):
        for k in (3,11,136,602,175,142):body.pop(k,None)
    if tag=='sharing':
        for k in (117,28):
            if k in body and k not in veto:body[k]=max(body[k],.71)
    if tag=='imagine':body.pop(102,None)
    if sem.own_reaction(scan) and not tag and not any(q in body for q in (3,4,7,68,175)) and any(f in fv for f in pr._SELF):
        for k in (28,117,287,289):body.pop(k,None)
    if 114 in body and 114 not in mv and not re.search('你.{0,5}(偷|瞒|说漏嘴|露馅|穿帮|承认|忘|搞错)|猜错|藏在身后|说错|心虚|撒谎|我可瞧见',scan):body.pop(114)
    if tag=='earned' and 222 in body:body.pop(59,None)
    if tag=='compare' and 150 in body:body.pop(144,None)
    if tag=='choice' and 144 in body:body.pop(150,None)
    if 147 in body and re.search('凑近|保密|外传|不能说|不能让|漏出去|第三个|小秘密|旁人|只.{0,5}(?:告诉|说给)',scan):
        for k in (5,62,616,223,59):body.pop(k,None)
        if not re.search('谢谢|感激|费心|道歉|致歉|辛苦|对不起|帮我很多',scan):body.pop(12,None)
    if body.get(175,0)>.75 and '你' in scan:body.pop(5,None)
    if body.get(223,0)>.7 and re.search('猜|关子|后续',scan):body.pop(59,None)
    if sum(z>=.58 for z in body.values())>1 and max(body.values())>.78:
        for k in (6,28,148,139):
            if k in body and k not in sem._ANCHORS.get(tag,((),()))[0] and k!=primary and body[k]<max(body.values()):body[k]=min(body[k],.51)
    avoid,avoidface=_cool(tracking),_cool(seen)
    def rankbody(k):
        return body.get(k,0.)+_proximity(act.get(k,0))-.7*avoid(k)
    best=sorted(body,key=rankbody,reverse=True)
    if not tag and primary in (40,41) and primary not in body:primary=0
    if primary not in body or tag or best and body.get(best[0],0)>.75 and rankbody(best[0])>rankbody(primary)+.13:
        primary=best[0] if best and body[best[0]]>=.53 else 0
    preferred=tuple(k for k in best if body[k]>=.45)[:6]
    banned=sem.excluded_portraits(user,tag)
    def eligible(f):
        if f in banned or f not in FACES:return False
        if f in pr._EXPLICIT|{34,35}:return f in fv and sem.face_permission(f,scan)
        return dc.allowed_face(f,scan) or f in fv and sem.face_permission(f,scan)
    faces_ok={i for i in FACES if eligible(i)}
    looks=[f for f in _sort(fv) if f in faces_ok and fv[f]>=.56]
    start=[]
    if tag:
        start.extend(ctx.goals)
        if tag=='listen' and 31 in fv:start.append('平静')
        if tag=='correct' and (73 in fv or 74 in fv):start.extend(('惊讶','好奇'))
        if tag=='relief' and 4 in fv:start.append('恼怒')
        if tag=='relief' and 12 in body:start.append('感谢')
        stance=ctx.instruction
        expressive=sem._ANCHORS[tag][1]
    elif primary in (40,41) and moods:
        start.extend(moods)
    else:
        if primary and body.get(primary,0)>=.57:
            start.extend(MOTIONS[primary].moods[:1 if primary==148 else 2])
        start.extend(moods[:3])
        if not primary and not moods:stance=''
    if not tag:
        for f in looks[:4]:
            if primary in (40,41) and not (f in (25,45) and fv[f]>.79):continue
            if fv[f]>=.56 and (sem.FACES[f].situation.search(user) or fv[f]>=.605):
                start.append(FACES[f].moods[0])
        for k in preferred[:3]:
            if body[k]>=.55 and (primary not in (40,41) or k!=41 or '告别' not in moods):start.append(MOTIONS[k].moods[0])
        start.extend(moods)
    if not start:
        start.extend(('平静','愉快','好奇','倾听','思考','认同'))
    elif not tag and primary not in (40,41) and (not moods or len(set(start))<2):
        start.extend(('平静','倾听') if not primary else ('平静',))
    if primary==40:
        start=['问候']+[m for m in start if m in ('介绍','害羞','激动','愉快','开心','惊讶')]
        stance='他刚来，回应见到他的心情。'
    elif primary==41:
        closing=not re.search('你好|早上好|哈喽|早安|嗨|好久不见|久违|欢迎|回来了',scan) and re.search('再见|告别|拜拜|晚安|下线|下次|明.{0,6}见|先走|改日|回见|先去|再聊|改天|先[搁放]这|先到这里|我得赶|我先撤|我得走|去上课啦|我走咯|有空再',scan)
        start=['告别','感谢'] if closing else ['问候','愉快']
    else:
        start=[m for m in start if m not in ('问候','告别')]
    if primary in (223,147,289,72,175,105,605,627,150,144,152,208,25,222) and body.get(primary,0)>=.69:
        # Keep the alternative intent, not an unrelated popular mood.
        aligned={223:(178,28),147:(117,28),289:(117,28),72:(12,),175:(136,3),105:(59,148),605:(178,102),
                 627:(152,154,144),150:(178,24),144:(178,29),152:(38,29),208:(148,38),25:(24,29),222:(148,)}
        meaningful={f for f in looks if f in pr._matches(pr._PROMPTS,scan,False) or FACES[f].situation.search(scan)}
        start=[m for m in start if m in p.groups and
               (any(k in p.groups[m][0] for k in (primary,)+aligned[primary]) or
                any(f in p.portraits(m) and (f in meaningful or f in pr._EXPLICIT and fv.get(f,0)>=.78) for f in looks) or
                any(k in p.groups[m][0] and mv.get(k,0)>=.57 for k in preferred))]
        if not start:start.extend(MOTIONS[primary].moods[:2])
    if tag=='gift' and 72 in body:
        start=[m for m in start if m in p.groups and 72 in p.groups[m][0]] or list(MOTIONS[72].moods[:2])
    if tag=='correct' and 142 in body and '道歉' not in start:start.insert(0,'道歉')
    if len(start)>8 and looks:
        required=[FACES[f].moods[0] for f in looks if f in pr._EXPLICIT or f in pr._matches(pr._PROMPTS,user,False)]
        if required:start=start[:2]+[m for m in required if m in start]+start[2:]
    first=unique(start)[:8]
    # A small ordinary movement or a face alone is a legitimate choice. In
    # particular there is no universal default "expectation" or weight shift.
    allowed={k for k in body if body[k]>=.38}
    soft={6,28,148,178}
    if tag in ('listen','failed','ask','uncertain'):soft={28,117}
    if tag in ('compare','choice','more','another','help','example'):soft={178,29,24,144}
    if tag in ('refuse','boundary','correct'):soft={149,35} if tag in ('refuse','boundary') else {142,178}
    if primary in (40,41):soft={41,148} if primary==41 else {40,41,148}
    soft={k for k in soft if k not in veto and guard(k,scan)}
    allowed.update(soft)
    if not allowed and 28 not in veto and guard(28,scan):allowed.add(28)
    # Second beat can follow what was actually said (e.g. "but here is how").
    # Physical contact, highly specific poses and large reactions do not get
    # an unrestricted second chance after a veto.
    more=allowed|{k for k in (6,28,117,178,148,149,24,25,29,31,38,144,152,154,142,82,208)
                  if k not in veto and guard(k,scan) and (k not in (208,82,142,117) or k in body)}
    if primary in (40,41) or tag in ('listen','ask','uncertain','failed','refuse','boundary'):more=allowed
    def rankface(f):
        return fv.get(f,0)+_proximity(face.get(f,0))+.11*(f in expressive)-.75*avoidface(f)
    def production(m,second=False):
        # Confidence is also available as a facial cue on encouragement.
        # A pointing reminder needs an actual instruction, not just courage.
        if (not second and tag=='cheer' and m=='自信' and primary==208 and 208 in allowed
            and 208 not in tracking[-2:] and any(208 in p.groups[q][0] for q in first if q!=m)
            and not re.search('提醒|注意|别忘|记住|小窍门|秘诀|叮嘱|建议|要点|怎么做|做法|准备什么|要领|重点|诀窍|嘱咐',user)):
            return '',(),()
        group=p.groups[m][0]
        ids=sorted([k for k in group if k in (more if second else allowed)],key=rankbody,reverse=True)
        if not second:
            close=[k for k in ids if k in preferred]
            if close:
                # Favor actions justified by a reading over defaults, unless
                # it is a repeat and a lower-key response is appropriate.
                if close[0] in tracking[-2:] and len(close)==1:close+= [i for i in ids if i not in close][:1]
                # A firm, actor-specific event can license several moods,
                # but a generic nod must not win each one by habit.
                role={'earned':222,'together':13,'cheer':208}.get(tag)
                if (role and role==primary and role in close and 148 in close
                    and role not in tracking[-2:] and body.get(role,0.)>=.90
                    and not re.search('对不对|是不是|你也|同意|对吧|好吗|赞成|点头|说定|安静|低调|轻轻|别激动|不要太|先别',user)):
                    close=[k for k in close if k!=148]
                ids=close
            elif (primary in (40,41,289,147,72,605,99) or tag and m not in ctx.goals) and not any(f in p.portraits(m) for f in looks):return '',(),()
            ids=ids[:4]
        if not ids or second or m in ('倾听','平静') and not primary:
            ids=ids+[0]
        known=[i for i in p.portraits(m) if i in faces_ok]
        if not known:return '',(),()
        if not second:
            matched=pr.shortlist(scan,m,ids,seen,6)
            # Direct prompt evidence and independent votes beat lexical
            # resemblance. Repetition is only a tie-breaker.
            fs=sorted(known,key=lambda i:rankface(i)+(.32-.04*matched.index(i) if i in matched else 0),reverse=True)
            reliable=[f for f in fs if f in fv or f in matched or f in expressive]
            if reliable:fs=unique(reliable+fs[:2])
            if tag=='together' and m in ('激动','庆祝') and 27 in known and 27 not in fs[:4]:
                fs=unique(fs[:3]+[27]+fs[3:])
            if len(fs)>4:fs=fs[:4]
            if any(f in looks and not any(pr._compatible(f,k) for k in ids) for f in fs) and 0 not in ids:ids.append(0)
        else:fs=known
        if not ids or not fs:return '',(),()
        return pairs(p,m,ids,fs)
    record={};rules=[]
    for mood in first:
        if mood not in p.groups:continue
        rule,ids,fs=production(mood)
        if rule:
            record[mood]=(ids,fs)
            rules.append(rule)
    if not rules:
        for m in ('平静','倾听'):
            rule,ids,fs=production(m)
            if rule:record[m]=(ids,fs);rules.append(rule)
    if not rules:return None
    # Resolve a concrete purpose before adding an unrelated generic mood.
    # Keep close rivals (especially a different face expressing genuine
    # ambivalence), an earlier preference on a repeat and deliberate stillness.
    if primary not in (0,6,28,148,139,117,178,35,59) and not (p.wants_quiet(user) or p.declining_advice(user)) and body.get(primary,0)>=.69:
        linked={k for k in preferred if k==primary or (k in mv and body[k]>=body[primary]-.16)}
        if tag in ('choice','compare','example','contact','gift','cheer','another','recap','imagine') and primary not in tracking[-2:]:
            linked={primary}
        active=[m for m,(ids,_) in record.items() if primary in ids]
        if active:
            ok={i for m in active for i in record[m][1]}
            # A close noun alone (e.g. "热饭" vs "你特意买来的热饭")
            # cannot replace a confirmed speech act by a different mood.
            direct=pr._matches(pr._PROMPTS,scan,False)
            near=sem.proximity(user)[1]
            focused={f for f in faces_ok if f not in ok and
                     (f in direct or sem._positive(FACES[f].situation,scan) or
                      (near.get(f,0)>0 and fv.get(f,0)>=.78))}
            selected=[];kept={}
            for (m,(ids,fs)),rule in zip(record.items(),rules):
                if (linked.intersection(ids) or focused.intersection(fs) or any(body.get(k,0)>=.55 and k not in (6,28,148,139) for k in ids) or
                    primary in tracking[-2:] and any(k in preferred and k!=primary for k in ids) or
                    m in ctx.goals and tag in ('listen','ask','failed','uncertain','relief','correct','refuse','boundary')):
                    selected.append(rule);kept[m]=(ids,fs)
            if selected:record,rules=kept,selected
    wide=[rule for m in p.groups if (m not in ('告别','问候') or m in first) and (rule:=production(m,True)[0])]
    pool=unique(k for ids,fs in record.values() for k in ids if k)
    portraits=unique(k for ids,fs in record.values() for k in fs)
    motions=sorted(pool,key=rankbody,reverse=True)[:6]
    faces=sorted(portraits,key=rankface,reverse=True)[:7]
    if primary not in pool:primary=0
    nuance=manner.dominant(scan,ctx,primary,faces,record)
    if nuance is not None:faces=[nuance]+[i for i in faces if i!=nuance]
    # One precise interpretation should not be diluted by several unrelated
    # defaults. Always retain a modest expression, a distinct grounded reading
    # and the main movement when supported. Do not narrow the second beat.
    if (nuance is not None and nuance not in manner.LOW and fv.get(nuance,0)>=.58
            and not sem.meta(scan)):
        matches={m for m,(ids,fs) in record.items() if nuance in fs}
        strong=bool(matches and (nuance in pr._EXPLICIT or fv.get(nuance,0)>=.82))
        if strong:
            close={i for i in looks if i!=nuance and fv[i]>=max(.61,fv[nuance]-.14)
                   and sem._positive(FACES[i].situation,scan)}
            new={};branches=[]
            for m,(ids,fs) in record.items():
                if (m not in matches and not close.intersection(fs)
                    and not any(k in body and k not in (6,28,139,148) and body[k]>=.7 for k in ids)
                    and (not primary or primary not in ids) and m not in ctx.goals and nuance not in seen[-2:]):
                    continue
                if nuance in fs:
                    modest=[i for i in fs if i!=nuance and i not in pr._INTENSE]
                    alt=[i for i in fs if i!=nuance and i in close]
                    # Preserve an adjacent intensity as an alternative even
                    # when the user did not specify how strongly to respond.
                    family=next((g for g in ((0,1,12,13),(2,3,4,5,6,7,8,9),(27,28,29),(34,35),(36,50),(39,40),(45,64,65),
                        (46,82),(51,52,53,54,55,56),(66,67,68,69,70),(71,72,73),(75,76,77,78)) if nuance in g),())
                    siblings=[i for i in fs if i in family and i!=nuance and (i in fv or i in pr._matches(pr._PROMPTS,scan,False))]
                    fs=unique([nuance]+alt+siblings+modest[:1]+([i for i in fs if i not in seen[-2:]][:1] if nuance in seen[-2:] else []))
                rule,ids,fs=pairs(p,m,ids,fs)
                if rule:new[m]=(ids,fs);branches.append(rule)
            old={k for ids,_ in record.values() for k in ids if k==primary or body.get(k,0)>=.67}
            if new and old.issubset({k for ids,_ in new.values() for k in ids}):
                record,rules=new,branches
                motions=[k for k in motions if any(k in ids for ids,_ in record.values())]
                faces=[i for i in faces if any(i in fs for _,fs in record.values())]
    return record,rules,wide,motions,faces,primary,preferred,stance,ctx,nuance

def prompt_choices(record,primary,nuance,preferred,portraits,scan,ctx):
    """Static library text only. Do not inject the user's past messages, raw
    filenames, clip IDs, training replies or example scripts into the prompt."""
    from semantic_labels import INTENT,NUANCE
    if not scan or sem.meta(scan) or sem._PAST.search(scan):return ''
    items=[]
    supported,tones=sem.evidence(scan,'',ctx.tag)
    offered=unique(k for ids,_ in record.values() for k in ids if k)
    capable=unique(i for _,fs in record.values() for i in fs)
    def option(ids,readings,labels):
        # Give the model the mood under which an expression/action is
        # actually selectable. No invented pairing of independently ranked IDs.
        def describe(k):
            motion=readings is MOTIONS
            modes=[m for m,(acts,looks) in record.items() if k in (acts if motion else looks)]
            wanted=(nuance if motion else primary)
            pairs=[m for m in modes if wanted in record[m][1 if motion else 0]
                   and pr._compatible(nuance if motion else k,k if motion else primary)]
            modes=pairs or modes
            mood=next((m for m in readings[k].moods if m in modes),modes[0])
            return labels[k]+'（'+mood+'，'+readings[k].meaning+'）'
        return '、'.join(describe(k) for k in ids[:2])
    if primary and primary in offered and (supported.get(primary,0)>.56 or ctx.tag):
        moves=[k for k in unique([primary]+list(preferred)) if k in offered and (k==primary or supported.get(k,0)>=.6)]
        items.append('意图可选'+option(moves,MOTIONS,INTENT))
    if nuance is not None and nuance in capable:
        expressions=[i for i in unique([nuance]+list(portraits)) if i in capable and (i==nuance or tones.get(i,0)>=.7)]
        items.append('神态可选'+option(expressions,FACES,NUANCE))
    return ('只供表演字段选用，按实际回答选择贴近的含义。'+'。'.join(items)+'。\n') if items else ''

# The speech and the internal choice share one completion. A terminating
# speech quote is a valid prediction even when Qwen would rather stop than
# write a second line. Keep the original plan, intensity and ordinal rules.
def envelope(grammar,user="",hint=None):
    head,sep,tail=grammar.partition('\n')
    if not sep or not head.startswith('root ::= "台词：') or r'"\n表演："' not in head:
        return grammar
    head=head.replace('"台词：',r'"{\"回答\":\"',1).replace(r'"\n表演："',r'"\",\"表演\":\""',1)
    grammar=head+r' "\"}"'+'\n'+tail
    # Prevent an escaped slash, quote or raw JSON control character inside
    # any speech span. A genuine Chinese or foreign name can contain a dot.
    grammar=grammar.replace(r'[^\n',r'[^\x00-\x1F\"\\')
    # Keep ordinary Mandarin openings local. Do not constrain mixed text,
    # technical questions, names, literal quotations or the user's language.
    if user and not re.search(r'[A-Za-z]|英文|外语|英语|翻译|字母|单词|缩写|专有名词|如何写|怎么拼|照读|原样|原文|复述|代码|型号|品牌|英文歌|名叫|全名|姓名|拼音|函数|网页|网址|密码',user):
        grammar=grammar.replace('line ::= [一-鿿a-zA-Z0-9]', 'line ::= [一-鿿0-9]')
        grammar=grammar.replace(r'"{\"回答\":\"" [一-鿿0-9a-zA-Z', r'"{\"回答\":\"" [一-鿿0-9')
        grammar=grammar.replace(r'"{\"回答\":\"" [^\x00-\x1F\"\\*｜|丨#【（(/／]+',r'"{\"回答\":\"" [一-鿿0-9…“「《] [^\x00-\x1F\"\\*｜|丨#【（(/／]*',1)
        grammar=grammar.replace(r'"{\"回答\":\"" [^\x00-',r'"{\"回答\":\"" [^a-zA-Z\x00-')
    # Curly braces occasionally echo the transport framing under truncation.
    # Allow them for programming, formulas, verbatim text and explicit requests.
    if not re.search(r'[{}]|[a-zA-Z]|符号|括号|数学|集合|公式|算式|原话|原文|照读|复述|代码|编程|函数|格式|标点|输出|字符串|转义',user):
        grammar=grammar.replace(r'\x00-\x1F\"\\',r'\x00-\x1F\"\\{}')
    # The short-turn and counted-turn grammars use different leading classes.
    # Guard inline markup in both, without changing literal/code replies.
    if user and not re.search(r'[{}<>＜＞=]|[a-zA-Z]|大于|小于|等于|符号|括号|数学|集合|公式|算式|原话|原文|照读|复述|代码|编程|函数|格式|标点|输出|字符串|转义|命令|前缀|逐字|朗读|翻译|算符|比较大小',user):
        grammar=grammar.replace(r'\x00-\x1F\"\\',r'\x00-\x1F\"\\<>')
    from semantic_labels import encode, first_rule
    grammar=encode(grammar)
    if (hint and hint.get('options') and hint.get('nuance') is not None and hint.get('nuance') not in manner.LOW and
        (hint.get('primary',0) in (0,6,28,117,139,148,178) or hint.get('nuance') in pr._EXPLICIT)
        and '\nfirst ::= ' in grammar):
        primary=first_rule(hint)
        if primary:grammar=re.sub(r'(?m)^first ::=[^\n]*',lambda m:primary,grammar)
    return grammar

def spoken_and_cue(value,user=""):
    if not value.startswith('{"回答":"'):return value
    # Use explicit boundaries even if the model runs out of generation tokens.
    # An incomplete cue is never supplied to the player or to the voice engine.
    spoken,sep,tail=value[len('{"回答":"'):].partition('","表演":"')
    spoken=spoken.split('"',1)[0].split('\n',1)[0].strip()
    # Quoted menu labels, literal dictation and questions about gestures are
    # ordinary speech. A leaked performance selection is never a spoken line.
    if not re.search('神态|表情|动作|语气|复述|原文|原样|照读|照着念|台词|旁白|逐字|翻译|朗读',user):
        spoken=re.sub(r'^(?:神态|意图|表情|动作)(?:选用|可选|选择|选取)[一-鿿·]{1,16}(?:[，,][^。！？【】]{0,20})?】\s*','',spoken)
        if re.fullmatch(r'(?:神态|意图|表情|动作)(?:选用|可选|选择|选取)[一-鿿·]{1,14}[。！]?',spoken):
            spoken=''
    # A bare stage caption can echo from the guidance. It never belongs
    # between two speech clauses, but keep quoted/narrated descriptions.
    spoken=re.sub(r'(?<=[。!！?？～~…])\s*(?:(?:轻蔑|惊恐|强忍|冷淡|疑惑|激动|担忧|不悦|严肃|傲娇|嘲讽|害羞|微恼|恼怒|开心|疑问|得意|高兴|诧异|期待|愤怒|俏皮|慌张|紧张)(?:神色|神情|表情|语调|语气))\s*[,，:：]\s*(?=[一-鿿])','',spoken)
    # A stray separator at the start would delay the voice's first anchor.
    spoken=re.sub(r'^[，,、]\s+(?=[一-鿿])','',spoken)
    # A model may preface its first spoken sentence with a chat quote arrow.
    # Keep literal operators and user-specified output formats intact.
    if not re.search(r'[<>＞＜=]|原样|原文|字符|标点|格式|公式|数学|照读|复述|翻译|代码|符号|编程|命令行|引用|前缀|逐字|输出|朗读|大于|小于|等于',user):
        spoken=re.sub(r'^(?:[>＞]{2,4}|[>＞<＜][ =＝:/：]*[轻中强][ >＞<＜=＝:/：]{1,5})\s*(?=[一-鿿])','',spoken)
    from semantic_labels import decode
    cue=decode(tail[:-2]) if sep and tail.endswith('"}') else ''
    return '台词：'+spoken+('\n表演：'+cue if cue else '')
