import unittest
from unittest.mock import patch
from types import SimpleNamespace as NS
import numpy as np
from voice_stability import StableVoice,phrases,_finish
import mandarin_expression as me

class MandarinExpression(unittest.TestCase):
    def setUp(self):
        self.engine=StableVoice(NS(synth=None))
        self.turn=NS(user_text='',number=1,part=-1,beats=['安慰轻','认同中'])
        self.engine.context=lambda:self.turn
        model=patch.object(me,'_tones',side_effect=lambda texts:[(0,.2)]*len(texts))
        model.start()
        self.addCleanup(model.stop)

    def kinds(self,text,user='',beat='平静中'):
        return [p.kind for p in me.plan(phrases(text),'默认',user,beat)]

    def test_empathy_then_support(self):
        self.assertEqual(self.kinds('别怕，我会一直陪着你的。慢慢来，你一定能行。','我有点紧张','安慰轻'),['安慰','鼓励'])
        self.assertEqual(self.kinds('我有一点失落，不过没关系，下次我们再一起去吧。','我没来','难过轻'),['失落','释然','鼓励'])

    def test_polarity(self):
        self.assertEqual(self.kinds('我没有生气呀，只是有点担心你。','你生气了？','生气中'),['释然','担忧'])
        self.assertNotIn('欣喜',self.kinds('我一点也不开心。','你开心吗？','开心中'))
        self.assertNotIn('欣喜',self.kinds('我好开心呀。','请原样念这句话','庆祝强'))

    def test_context_change(self):
        q='今天有点累，晚安。'
        t='你辛苦了一天，快安心休息吧。枕头软软的会托住你的疲惫呢。'
        self.assertEqual(me.scene_beat(q,t,'好奇强'),'告别轻')
        self.assertEqual(self.kinds(t,q,'好奇强'),['晚安']*3)
        self.assertEqual(me.scene_beat('晚安用英文怎么说','晚安的意思是祝你睡个好觉。','好奇强'),'好奇强')
        self.assertEqual(me.scene_beat(q,'你想听什么晚安故事？','好奇轻'),'好奇轻')
        self.assertEqual(self.kinds('别怕呀，你其实比想象中更厉害呢。','我紧张','安慰轻'),['安慰'])

    def test_context(self):
        example='好呀，我们一起去看看吧。'
        self.assertEqual(self.kinds(example,'我考上了'),['欣喜'])
        self.assertEqual(self.kinds(example,'我很紧张'),['安慰'])
        self.assertEqual(self.kinds(example,'晚安'),['晚安'])
        self.assertEqual(self.kinds('你喜欢这里吗？'),['好奇'])

    def test_hold_reference_across_playback(self):
        # synthesis can be ahead of the playback cursor
        a=self.engine
        a._prepare(['好的呀。'],'默认')
        self.assertEqual(a.stats['tone'],['安慰'])
        a._prepare(['你一定能行！'],'开心')
        self.assertEqual(a.stats['tone'],['鼓励'])
        self.assertFalse(a._bright)
        a._register=2.
        self.turn.number+=1;self.turn.beats=['庆祝强']
        a._prepare(['太棒啦！'],'兴奋')
        self.assertIsNone(a._register)
        self.assertTrue(a._bright)
        a._prepare(['再来一次吧。'],'默认')
        self.assertTrue(a._bright)
        self.turn.number+=1;self.turn.beats=['惊讶中']
        a._prepare(['真没想到，','恭喜你。'],'默认')
        self.assertFalse(a._bright)

    def test_optional_synthesis_fallback(self):
        a=self.engine
        sr=32000
        samples=(np.sin(np.arange(sr)*.07)*.1).astype('float32')
        a._render=lambda parts,attempt:([samples.copy()],sr)
        a._prepare(['别怕呀。'],'默认')
        with patch.object(me,'shape',side_effect=ValueError('no pulses')):
            out,rate=a._make(['别怕呀。'])
        np.testing.assert_array_equal(out,_finish([samples],sr,['别怕呀。']))
        self.assertEqual(rate,sr)
        self.assertIn('prosody_fallback',a.stats)

    def test_local_repair(self):
        sr=32000
        original=[np.sin(np.arange(sr)*.07)*.11,np.sin(np.arange(sr)*.08)*.1]
        styled=me.Performance([x*.5 for x in original],[np.ones(2),np.ones(2)],[.1,.1],0.)
        parts=['太棒了！','我就知道。']
        output=_finish(styled.audio,sr,parts,styled)
        e=self.engine
        heard=iter(['嗨我就知道','太棒了我就知道'])
        e._listen=lambda *_:next(heard)
        fixed=e._verify_style(output,original,parts,sr,styled,[1,1])
        self.assertEqual(e.stats.get('clarity_recovered'),[0])
        self.assertFalse(np.array_equal(output[:sr],fixed[:sr]))
        np.testing.assert_array_equal(output[sr:],fixed[sr:])
        e._listen=lambda *_:'太棒了我就知道'
        self.assertIs(output,e._verify_style(output,original,parts,sr,styled,[1,1]))

    def test_silent_and_short(self):
        zero=np.zeros(16000,dtype='float32')
        q=me.plan(['晚安。','再见。'],'温柔')
        p=me.shape([zero,zero[:1200]],32000,q)
        self.assertFalse(np.any(p.audio[0]))
        self.assertEqual(len(p.audio[1]),1200)
        self.assertTrue(all(.068<=g<=.24 for g in p.pauses))

    def test_bounded_pitch_and_duration(self):
        sr=32000
        sig=np.sin(np.arange(sr)*2*np.pi*350/sr)*.15
        import parselmouth
        for key in me._SHAPE:
            q=me.Phrase(key,1.12,.4,key=='好奇',.18,True)
            styled=me.shape([sig],sr,[q])
            x=styled.audio[0]
            self.assertTrue(.944<len(x)/sr<1.14)
            f=parselmouth.Sound(x,sr).to_pitch(.01,145,650).selected_array['frequency']
            self.assertLess(np.percentile(np.abs(12*np.log2(f[f>0]/350)),97),2.12,key)
            self.assertLessEqual(float(np.max(styled.levels[0])),1.29)
            audio=_finish([x],sr,['好呀。'],styled)
            self.assertLessEqual(np.abs(audio).max(),.96)
            self.assertFalse(np.any(audio[-2000:]))

if __name__=='__main__':unittest.main()