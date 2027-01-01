"""Local dialogue classifier and constrained performance selector."""
import json,math,re
from pathlib import Path
from collections import Counter,deque

def features(user,line):
    out=Counter()
    for prefix,s in [('u',user),('a',line)]:
        s=re.sub(r'[^一-鿿]', '', s or '')[-140:]
        for n in (1,2,3):
            out.update(prefix+s[i:i+n] for i in range(len(s)-n+1))
    return out

class Actor:
    def __init__(self):
        self.data=json.loads(Path(__file__).with_name('acting.json').read_text(encoding='utf8'))
        self.recent=deque(maxlen=10)
    def scores(self,user,line):
        d=self.data
        counts=features(user,line)
        v=[(d['v'][k],1+math.log(x)) for k,x in counts.items() if k in d['v']]
        norm=math.sqrt(sum(t*t for i,t in v)) or 1
        return {c:sum(row[i]*x for i,x in v)/norm+b for c,row,b in zip(d['labels'],d['w'],d['bias'])}
    def plan(self,user,line,beat,ms,first):
        d=self.data
        logits=self.scores(user if first else '',line)
        raw=beat[:2]
        key=d['aliases'].get(raw,raw)
        best=max(logits,key=logits.get)
        score=logits[best]
        if key in ('平静','') and score>1.65 and best!='平静':
            key=best
            beat=best+'中'
        options=d['choices'].get(key,[])
        if not options:return beat,None,0
        def rank(tag):
            target=d['duration'][tag]
            return (min(0,ms-180-target)/520 - .28*options.index(tag)
                   -sum(1.8/(1+j*.4) for j,x in enumerate(reversed(self.recent)) if tag==x)
                   +sum(.65 for w in d['words'].get(tag,[]) if w in line)
                   +.35*sum(1 for w in d['words'].get(tag,[]) if w in user)
                   +.5*int(tag in d['choices'].get(best,[]) and score>1))
        tag=max(options,key=rank)
        if first:self.recent.append(tag)
        lead=0
        if first and key in ('思考','道歉','害羞','惊讶','感谢','困倦') and ms>=950:
            lead=500 if key in ('思考','道歉','害羞') else 330
        return beat,tag,lead

try: actor=Actor()
except (OSError,ValueError): actor=None
