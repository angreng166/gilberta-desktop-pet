"""Local 8-way utterance head over the already resident BGE encoder.
Time units follow the DAC, not the gesture player. No conversation is persisted.
Training corpus and license are in emotion_zh.NOTICE.txt.
"""
import functools,re
from pathlib import Path
import numpy as np

# neutral, care, joy, anger, sadness, inquiry, surprise, disgust
@functools.lru_cache(maxsize=1)
def _model():
    from recall_local import encoder
    enc=encoder()
    if enc is None:return None
    with np.load(Path(__file__).with_name('emotion_zh.npz'),allow_pickle=False) as data:
        w,b=data['w'],data['b']
    if w.shape!=(8,512) or b.shape!=(8,):return None
    return enc,w,b

def _predict(model,line):
    enc,w,b=model
    logits=w@enc.vector(line)+b
    scores=np.exp(logits-logits.max())
    scores/=scores.sum()
    return int(scores.argmax()),float(scores.max())

def _clauses(clip):
    text=clip.text
    marks=getattr(clip,'marks',())
    precise=getattr(clip,'alignment','')=='fa-zh'
    if (not len(marks)
            or len(re.sub(r'[\W_]','',text))!=len(marks) or marks[0]<0
            or marks[-1]>=clip.length or any(a>=b for a,b in zip(marks,marks[1:]))):
        return [(0,clip.length,text)]
    pieces=[];start=pos=0
    for m in re.finditer(r'[，,。！？；!?;…]+',text):
        n=len(re.sub(r'[\W_]','',text[:m.end()]))
        if n>=len(marks):break
        end=int(marks[n])
        if not precise:
            # Only allow an estimated clause boundary when a real pause
            # confirms it, otherwise keep the original whole-line reading.
            levels=getattr(clip,'level',())
            if not len(levels) or end-start<1150 or clip.length-end<1250:continue
            base=round(getattr(clip,'lead',0)*100)
            audio_pos=base+round(end/10)
            quiet=[j for j in range(max(base+8,audio_pos-17),min(audio_pos+9,len(levels)-4))
                   if max(levels[j-7:j+1])<.04 and max(levels[j+1:j+5])>.065]
            if not quiet:continue
            end=int((min(quiet,key=lambda x:abs(x-audio_pos))-base+1)*10)
        if end-start<760 or clip.length-end<820:continue
        line=text[pos:m.end()].strip()
        if not line or line.count('“')>line.count('”'):continue
        pieces.append((start,end,line))
        pos=m.end();start=end
        if len(pieces)==6:break
    pieces.append((start,clip.length,text[pos:].strip()))
    return pieces

def classify(user,clip,beat):
    """Model estimates the spoken affect. A user's affect is context only."""
    # Quoted lines and language drills belong to the existing reading plan.
    literal_request=re.search(r'复述|照读|跟读|逐字|原样念|念一遍|只动嘴|跟我读|翻译(?:成|一下)|读出来',user)
    if literal_request:return beat,[]
    model=_model()
    if not model or clip.length<520:return beat,[]
    uk,up=_predict(model,user[:128])
    distress=(uk in (1,4) and up>.48) or re.search(r'害怕|压力|担心|伤心|难过|紧张|失败|落选|没选上|难受|安慰|不开心',user)
    cautious=bool(re.search('安慰|倾听|道歉|伤心|难过|难受',beat))
    tech=beat[:2] in ('解释','强调','介绍','严肃')
    social=bool(re.search(r'再见|再会|拜拜|晚安|明天见|回头见|先走啦|下次见|好久不见|早上好|早安|一路顺风',clip.text))
    generic=beat[:2] in ('平静','愉快','认同','开心','自信')
    cues=[]
    for start,end,line in _clauses(clip):
        k,p=_predict(model,line)
        # Disambiguate sympathy from repeating someone else's sadness;
        # quoted speech and irony shouldn't make her act out an insult.
        if re.search(r'“|”|「|」|例如|比如|这个词|的意思|翻译|怎么说|有个例子|才怪',line):continue
        if re.search(r'(?:没(?:有)?|不|才没|一点也不)(?:在|觉得|那么|怎么)?(?:生气|害怕|难过|伤心|紧张|担心|讨厌|嫉妒)',line):
            if not re.search(r'不是不|并非不',line):cues.append([start,end,0,72])
            continue
        if social and k in (1,4) and not re.search('别怕|难过|伤心|舍不得|不放心',line):
            k,p=0,.68
        care=bool(re.search(r'别怕|不用怕|慢慢来|别担心|没关系|陪你|我懂|我知道你|我在呢|抱抱|不着急|我能理解',line))
        support=bool(re.search(r'给你鼓掌|为你鼓掌|能行|你可以的|我相信你|为你加油|给你打气|你最棒|试试看|下一次|一起试',line))
        negative=bool(re.search(r'并不|不(?:太|怎么)?(?:开心|快乐|高兴|喜欢)|假装|没能|没有|不想笑|别笑|笑不出|高兴不起来|开心不起来',line))
        if (care or distress and re.search(r'你.{0,5}(失落|辛苦|不容易|紧张|委屈|伤心|难过)',line)) and not support:
            k,p=1,max(p,.75)
        elif support and not negative and (distress or cautious or k==2):
            k,p=2,min(.76,max(.6,p))
        elif negative and k==2:k,p=0,.8
        elif k in (3,7) and not (beat[:2] in ('生气','恼怒','拒绝') and p>.8):continue
        elif k==4 and (care or distress and '你' in line and '我很' not in line):k=1
        elif k==5 and not re.search('吗|呢|[?？]|为什么|怎么|哪|难道',line):continue
        elif k==6 and (p<.76 or not re.search('居然|竟然|真没|不会吧|天哪|[！!]|意外|哇|真的',line)):continue
        if k==2 and (cautious or distress) and not support and not re.search('恭喜|太棒|拿到|真的开心|我真|庆祝|做到了',line):p*=.48
        if tech and k!=0:p*=.58
        if p<.43:continue
        # One sustained affect per clause. Audio stress is scored separately.
        cues.append([start,end,k,int(round(min(1.,p)*100))])
    # Change a generic plan only for a confident, consistent reading.
    # Actions still pass through resolve(), including all exclusion checks.
    if cues and cues[0][0]==0 and generic and not social and not re.search('怎么写|原话|引用',user):
        _,end,k,p=cues[0]
        if k==1 and distress and p>=68:beat='安慰轻'
        if k==2 and p>=87 and not distress and beat[:2]=='平静':beat='愉快中'
        if k==6 and p>=89 and beat[:2]=='平静':beat='惊讶中'
        if k==5 and p>=84 and beat[:2]=='平静':beat='好奇轻'
        if k==4 and p>=82 and beat[:2]=='平静' and (not distress or re.search('我.{0,6}(?:难过|沮丧|伤心|失落)',clip.text[:16]) and '你' not in clip.text[:10]):beat='难过轻'
    return beat,cues
