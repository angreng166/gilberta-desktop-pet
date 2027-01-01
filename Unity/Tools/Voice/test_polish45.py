import unittest
from types import SimpleNamespace as NS
import numpy as np
import time
import voice_stability as vs
class Boundaries(unittest.TestCase):
    def test_clock(self):
        self.assertEqual(vs.phrases('早上08:05出门。'),['早上八点零五分出门。'])
        self.assertEqual(vs.phrases('下午2：00见。'),['下午两点整见。'])
        self.assertEqual(vs.phrases('明天8:30见。'),['明天八点三十分见。'])
    def test_clause(self):
        for n in range(19,57):
            a=('你记得我们一起收集的小树叶和旅行时捡到的花瓣吗'*3)[:n]
            parts=vs.phrases(a+'。')
            self.assertEqual(vs.words(''.join(parts)),a)
            self.assertTrue(min(len(vs.words(p)) for p in parts)>=5,parts)
    def test_overflow(self):
        x=np.array([0,30600,-32768,31000,0,-32768,-31123,-32768,-30666,0],np.int16)
        y,n=vs._repair_wrap(x)
        self.assertEqual((y[2],n),(30800,1))
        np.testing.assert_array_equal(y[3:],x[3:])
        self.assertEqual(vs._repair_wrap(x.astype('float32'))[1],0)
    def test_reserve(self):
        voice=vs.StableVoice(NS(synth=None))
        self.assertFalse(voice._tight_buffer())
        voice.context=lambda:NS(audio_buffer_until=time.perf_counter()+.45)
        self.assertTrue(voice._tight_buffer())
        voice.context=lambda:NS(audio_buffer_until=time.perf_counter()+2.4)
        self.assertFalse(voice._tight_buffer())
    def test_both_sides_of_every_cue(self):
        import mandarin_expression as me, reaction_director as rd
        x=np.zeros(4000,np.float32)
        ordinary=me.Phrase('平叙',1.,.5,False,.125,False)
        for kind in rd._TABLE:
            with self.subTest(kind=kind):
                cue=me.Phrase(kind,1.,.5,False,.111,False,performed=.97)
                p=me.shape([x,x,x],32000,[ordinary,cue,ordinary])
                self.assertAlmostEqual(p.pauses[1],.111)
                self.assertIs(p.audio[1],x)
    def test_retake_preserves_tail(self):
        # A failed homophone take must not consume the normal recovery path.
        voice=vs.StableVoice(NS(synth=None))
        voice._literal=False
        voice.stats=dict(retries=0,uncertain=0)
        voice.checker=True
        seen=[]
        def synth(parts,i):
            seen.append(i)
            return [np.full(32000,.05 if i==0 else .08,np.float32)],32000
        voice._render=synth
        voice._listen=lambda x,sr:'我们明天就到' if float(x.max())>.065 else '我们明天就的'
        voice._make(['我们明天就到。'])
        self.assertEqual(seen,[0,0,1])
        self.assertEqual(voice.stats['ending_recovered'],0)
