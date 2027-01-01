import sys,unittest
from pathlib import Path
from types import SimpleNamespace as NS
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
import mandarin_expression as me,voice_act as va
from voice_stability import phrases,words,_soft_release,_shorten_quiet

class VoiceAct(unittest.TestCase):
    def test_presets(self):
        self.assertEqual(set(va.KIND),set(range(84))-{10,11})
        self.assertEqual(sum(map(len,va.FAMILIES.values())),82)
        self.assertTrue(set(va.KIND.values())<=set(me._SHAPE))

    def test_contrast(self):
        for t,b,kind in [('我有点生气。','生气轻','微恼'),('我生气了。','生气中','生气'),
                ('我很生气！','生气强','严怒'),('我好害怕。','担心强','惊恐'),
                ('我有点害怕。','担心轻','害怕'),('我不在乎。','拒绝轻','冷淡'),
                ('我很冷静。','严肃轻','冷静'),('早上好呀。','问候中','问候'),
                ('我说到做到。','严肃中','坚定'),('我没有生气。','生气强','释然')]:
            self.assertEqual(me.plan(phrases(t),'默认','',b)[0].kind,kind,t)

    def test_other_speaker(self):
        self.assertEqual(va.choose(phrases('别害怕，我陪着你。'),'担心强',''),57)
        self.assertEqual(va.choose(phrases('我知道你很难过。'),'安慰轻',''),57)
        self.assertIsNone(va.choose(phrases('我真的生气了。'),'生气强','请原样念这句'))
        self.assertIsNone(va.choose(phrases('“生气”这个词是什么意思？'),'生气强',''))

    def test_word_clock(self):
        def pivot(ms):
            t='我没有生气呀，只是有点担心你。'
            c=NS(text=t,alignment='fa-zh',length=2600,marks=[i*ms/6 for i in range(len(words(t)))])
            plan={'phase':1}
            va.attach(plan,'你生气了？',c,'生气中')
            return plan
        p=pivot(1200)
        self.assertEqual((p['voiceFace'],p['changeVoiceFace'],p['changeMs'],p['changePick']),(64,84,1200,0))
        self.assertNotIn('changeMs',pivot(710))

    def test_dont_reset_body(self):
        plan={'phase':1,'pick':24,'changePick':287,'changeMs':3500,'changeText':'我担心你。'}
        va.attach(plan,'吓到了吗？',NS(text='吓死我了，我担心你。'),'担心强')
        self.assertEqual((plan['voiceFace'],plan['changeVoiceFace'],plan['changePick'],plan['changeMs']),(1,84,287,3500))

    def test_pause_and_consonant(self):
        sr=32000
        x=(.1*np.sin(np.arange(sr)*.07)).astype('float32')
        np.testing.assert_array_equal(x,_shorten_quiet(x,sr))
        y=_shorten_quiet(np.r_[x,np.zeros(sr//2),x],sr)
        self.assertTrue(sr*2.18<len(y)<sr*2.25)
        np.testing.assert_array_equal(y[-sr:],x)
        np.testing.assert_array_equal(y[:sr],x)

    def test_sustain_only_inside_vowels(self):
        sr=32000
        x=np.sin(np.arange(sr)*2*np.pi*340/sr).astype(np.float32)*.12
        for k in me._VOWEL:
            p=me.Phrase(k,1.,.50,False,.1,True)
            y=me._vowel_ease(x,sr,p)
            self.assertTrue(len(x)<=len(y)<=len(x)*1.095)
            np.testing.assert_array_equal(x[:800],y[:800])
            np.testing.assert_array_equal(x[-1100:],y[-1100:])
            silent=np.zeros_like(x)
            self.assertIs(me._vowel_ease(silent,sr,p),silent)

    def test_release(self):
        sr=32000
        x=np.sin(np.arange(sr)*.07)*np.linspace(.21,.019,sr)
        y=_soft_release(x.copy(),sr)
        self.assertTrue(len(x)<=len(y)<=len(x)+round(.038*sr))
        np.testing.assert_array_equal(x[:int(sr*.90)],y[:int(sr*.90)])
        self.assertLess(abs(y[-1]),1.e-5)
        x[-sr//5:]=0
        np.testing.assert_array_equal(x,_soft_release(x.copy(),sr))

if __name__=='__main__':unittest.main()
