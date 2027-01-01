from pathlib import Path
import tempfile,sys,unittest
from types import SimpleNamespace
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from voice_stability import phrases,words,StableVoice,_score,_trim

class Voice(unittest.TestCase):
    def test_short_tail(self):
        self.assertEqual(phrases("这是给我的吗？谢谢。"),["这是给我的吗？","谢谢。"])
        self.assertEqual(phrases("我先走了！好。")[-1],"好。")

    def test_short_replies(self):
        for s in ("嗯，好呀。","我在","早。","诶？你是认真的吗？","今天晚饭以后，我们就出去走走，记得带伞。"):
            self.assertEqual(words(''.join(phrases(s))),words(s))

    def test_pinyin(self):
        self.assertGreater(_score("我在","我在"),.9)
        self.assertGreater(_score("一定亲手交给她","一定亲手交给他"),.9)
        self.assertLess(_score("天气很不错，记得带伞","天气很不错"),.6)

    def test_recover_one_fragment(self):
        s=32000
        def tone(n):return (.12*np.sin(np.arange(round(s*n))*.03)).astype('float32')
        engine=StableVoice(SimpleNamespace(synth=None))
        engine.stats={'retries':0,'uncertain':0}
        history=[]
        def render(parts,attempt):
            history.append((parts,attempt))
            return ([tone(1.),tone(.14)] if not attempt else [tone(.6)]),s
        engine._render=render
        engine._listen=lambda x,sr:'谢谢' if len(x)==19200 else ('这是给我的吗' if len(x)==s else '')
        out,rate=engine._make(['这是给我的吗？','谢谢。'])
        self.assertEqual(history[1],(['谢谢。'],1))
        self.assertEqual(len(history),2)
        self.assertGreater(len(out),s*1.7)
        self.assertLessEqual(abs(out).max(),.96)
        self.assertFalse(out[-2200:].any())

    def test_trim_does_not_discard_after_pause(self):
        sr=16000
        x=np.r_[np.ones(sr)*.1,np.zeros(sr*2),np.ones(sr)*.2]
        y=_trim(x,sr)
        self.assertLess(len(y),sr*2.4)
        self.assertEqual((y==.2).sum(),sr)

if __name__=='__main__': unittest.main()
