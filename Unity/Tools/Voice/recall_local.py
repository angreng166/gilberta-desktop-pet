"""Local retrieval over the active notebook and a bounded, volatile conversation."""
import functools,re,sqlite3,threading
from pathlib import Path
from contextlib import closing

ROOT=Path(__file__).resolve().parent/'local/bge-ms'
PRIVATE=re.compile(r'密码|密钥|验证码|银行卡|身份证|(?<!绕)口令|api.?key|token\s*[:：=]|https?://|\d{11,}|不(?:要|用)记|别记'
                   r'|(?<!\d)1[3-9]\d[ -]\d{4}[ -]\d{4}(?!\d)|[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}'
                   r'|(?:不要|不用|别|不准|不许)(?:保存|存储|记录下|记下来|记住|留档|写进记忆)',re.I)
TOPIC_RESET=re.compile('换个话题|另一个问题|换个问题|说点别的|不聊这个|先不聊|不说这个')
RECALL=re.compile('记得|刚才|上次|前面|先前|刚刚|之前|最早|原来|最初|上一句|上几句|前几句|最开始|我说过|前几天|那件事')
STOP=set('喜欢 现在 我的 你的 最近 一个 一下 这个 什么 怎么 之前 那个 还记 记得 可以 告诉 我们 今天 知道 刚才 是不 是的 还是 想要 你还 一点 我想 我最'.split())
CATEGORIES={
 '饮品':'饮料|饮品|喝点|喝什|喝的|奶茶|乌龙|咖啡|果汁|红茶|绿茶|豆浆|白水|汽水|柠檬水|可可|可乐|牛奶|气泡水|拿铁|花茶|薄荷茶',
 '宠物':'猫咪|猫猫|小猫|小狗|狗狗|宠物|毛孩子|养的猫|养的狗',
 '颜色':'颜色|色调|色彩|配色|蓝色|红色|紫色|绿色|粉色|黑色|白色|黄色|橙色',
 '饮食':'口味|吃点|吃什|吃的|食物|忌口|辣椒|香菜|面条|火锅|饺子|披萨|米饭|甜品|早饭|午饭|晚饭',
 '出游':'出行|旅游|旅行|远足|出游|度假|目的地|去哪|旅游|游玩|露营|野餐',
}
def cats(s):
    return {k for k,p in CATEGORIES.items() if re.search(p,s)}

def words(t):
    pieces=re.findall(r'[a-zA-Z0-9]+|[一-鿿]+',t.lower())
    terms=set(cats(t))
    for s in pieces:
        if s[0].isascii():terms.add(s)
        else:terms.update(s[i:i+2] for i in range(len(s)-1))
    return terms-STOP

class Encoder:
    def __init__(self):
        import onnxruntime as rt
        from tokenizers import Tokenizer
        import numpy
        self.np=numpy
        opts=rt.SessionOptions()
        opts.intra_op_num_threads=2
        opts.inter_op_num_threads=1
        opts.add_session_config_entry('session.intra_op.allow_spinning','0')
        self.model=rt.InferenceSession(str(ROOT/'model.onnx'),opts,providers=['CPUExecutionProvider'])
        self.tok=Tokenizer.from_file(str(ROOT/'tokenizer.json'))
        self.tok.enable_truncation(max_length=160)
    def vector(self,text):
        np=self.np
        ids=np.array([self.tok.encode(text).ids],dtype='int64')
        x=self.model.run(None,{'input_ids':ids,'attention_mask':np.ones_like(ids),
              'token_type_ids':np.zeros_like(ids)})[0][0,0].copy()
        return x/max(1e-9,np.linalg.norm(x))

_lock=threading.Lock()
@functools.lru_cache(maxsize=1)
def encoder():
    try:return Encoder()
    except Exception:
        return None

def warm():
    with _lock:encoder()

class Recall:
    def __init__(self):
        self.session=[]
        self.vectors={}
    def clear(self):
        self.session.clear()
        self.vectors.clear()
    def add(self,user,answer):
        if not user or not answer or PRIVATE.search(user+answer):return
        if re.search('忘记|忘掉|删除记忆|记住|我喜欢|我不喜欢|我现在喜欢|称呼我|叫我',user):return
        self.session=(self.session+[(user[:140],answer[:110])])[-48:]
    def search(self,q,items,limit=3,old=False):
        if not items or PRIVATE.search(q):return []
        keys=words(q)
        hits={}
        if keys:
            with closing(sqlite3.connect(':memory:')) as db:
                db.execute("CREATE VIRTUAL TABLE idx USING fts5(terms)")
                db.executemany("INSERT INTO idx(rowid,terms) VALUES(?,?)",
                               ((i+1,' '.join(sorted(words(s)))) for i,s in enumerate(items)))
                hits={i-1:-score for i,score in db.execute(
                    'SELECT rowid,bm25(idx) FROM idx WHERE idx MATCH ? ORDER BY rank',
                    (' OR '.join('"'+w+'"' for w in sorted(keys)),))}
        best=max(hits.values(),default=1)
        enc=encoder()
        if len(self.vectors)>160:self.vectors.clear()
        score=[]
        if enc is not None:
            try:qv=enc.vector(q)
            except Exception:enc=None
        for i,t in enumerate(items):
            if PRIVATE.search(t):continue
            shared=keys & words(t)
            category=cats(q)&cats(t)
            exact=any(w in q and w in t for w in shared)
            sim=0
            if enc is not None:
                try:
                    if t not in self.vectors:self.vectors[t]=enc.vector(t)
                    sim=float(self.vectors[t]@qv)
                except Exception:pass
            if not category and not exact and sim<(.74 if old else .68):continue
            if not category and cats(q) and not (exact and not cats(t)):continue
            if not category and cats(q) and not (shared-{'喜欢','什么','我喜','我想','小猫','我的'}):continue
            rank=sim+.22*hits.get(i,0)/best+.16*bool(category)+.04*min(len(shared),4)
            if old:rank+=.045*(i+1)/len(items)
            score.append((rank,i))
        return [i for _,i in sorted(score,reverse=True)[:limit]]
    def facts(self,q,entries):
        facts=[x.content for x in entries if 'name' not in x.tags][:96]
        idx=self.search(q,facts)
        if cats(q) and any(cats(q)&cats(facts[i]) for i in idx):
            idx=[i for i in idx if cats(q)&cats(facts[i])]
        return [facts[i] for i in idx]
    def earlier(self,text,exclude=()):
        if not self.session or TOPIC_RESET.search(text) or not RECALL.search(text):return []
        q=RECALL.sub('',text)
        if len(q.strip('。，？！你我说过的 '))<3:return []
        # Omit pairs already supplied verbatim at the end of the prompt.
        hidden={(u[:140],a[:110]) for u,a in exclude}
        pool=[p for p in self.session if p not in hidden]
        idx=self.search(q,[p[0] for p in pool],3,old=True)
        return [dict(role=role,content=value) for i in sorted(idx)
                for role,value in zip(('user','assistant'),pool[i])]
