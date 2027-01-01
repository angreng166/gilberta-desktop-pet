"""Offline verification on local cue files. No model loading or user service."""
from dataclasses import dataclass
from types import SimpleNamespace as NS
from pathlib import Path
import sys, unittest

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import vocal_cues as vc
import reaction_director as rd

@dataclass
class Profile:
    kind:str='平叙'
    pause:float=.1
    strength:float=1.
    performed:float=0.

class Context(unittest.TestCase):
    CASES=[
        ('哎呀，','差一点就摔倒了。','担忧'),
        ('哎，','小心脚下。','担忧'),
        ('嗯，','我不同意。','认真'),
        ('嗯，','我想想，应该从哪里开始。','思索'),
        ('嗯，','我没听懂。','疑惑'),
        ('嗯？','我没听懂。','疑惑'),
        ('嗯，','我陪着你。','安慰'),
        ('嗯，','我有点困了。','困倦'),
        ('啊，','别害怕，我陪着你。','安慰'),
        ('啊，','我们赢啦！','欣喜'),
        ('哇，','这次没成功。','失落'),
        ('哼，','我真的生气了！','微恼'),
        ('呵呵，','一点都不好笑。','冷淡'),
        ('咚咚，','楼上的脚步声。','听声'),
        ('咚咚，','你靠得太近，我的心跳好快。','害羞'),
        ('喂，','快停下。','急切'),
        ('嘿，','你快停下。','急切'),
        ('欸嘿，','我们赢了！','欣喜'),
        ('欸嘿，','别夸我啦，我都脸红了。','害羞'),
        ('欸嘿，','还没成功。','失落'),
        ('哦，','我懂了。','赞同'),
    ]

    def recorded(self,t,body,beat='平静轻'):
        engine=NS(_prosody=[Profile(),Profile()],stats={})
        held=vc.prepare(engine,[t,body],'今天聊什么呢',beat,'')
        self.assertIn(0,held)
        return engine._prosody[0].kind,engine.stats['voice_takes'][0],held[0]

    def test_voice_agrees_with_gesture(self):
        for t,body,want in self.CASES:
            with self.subTest(t=t,body=body):
                mood,take,samples=self.recorded(t,body)
                self.assertEqual(mood,want)
                self.assertEqual(rd.category(t,vc.CUES[vc.key(t)][0],body),want)
                self.assertEqual(rd.category(t,mood,body),want)
                self.assertTrue(len(samples)>2700)
                if t=='啊，' and want=='安慰':self.assertNotEqual(take,'rx_ah_gasp')
                if t=='嗯，' and want=='疑惑':self.assertIn(take,('rx_up','rx_en_ask','en_up'))
                if t=='欸嘿，' and want=='欣喜':self.assertIn(take,('rx_eh2','rx_eh1','rx_eh4'))

    def test_standalone_pivots(self):
        for t,body in [('嗯，','如果我不同意，怎么办？'),('嗯，','好的。不过我没听懂。'),
                       ('啊，','不小心打翻了。'),('嘿，','小心翼翼地走。'),('咚咚，','有人敲门。')]:
            with self.subTest(t=t,body=body):
                self.assertFalse(vc.reaction_intent(t,body))
        self.assertEqual(rd.category('嗯，','亲昵','我同意。'),'赞同')
        self.assertEqual(rd.category('嘿，','问候','早安呀。'),'呼叫')

    def test_performed_anchor(self):
        from test_reaction_timing import clip_from
        import performance as pf
        import numpy as np
        recent=pf.recent.copy()
        self.addCleanup(pf.recent.__setitem__,slice(None),recent)
        turn=NS(enabled=True,user_text='今天聊什么呢',beats=['平静轻'])
        for t,body,want in self.CASES:
            with self.subTest(t=t,body=body):
                mood,take,samples=self.recorded(t,body)
                clip=clip_from([(t,mood,samples),(body,'',np.full(96000,.08,dtype='float32'))])
                plan=rd.apply(turn,clip,0,None,'平静轻',[])
                self.assertTrue(plan and plan.get('reaction'),plan)
                self.assertEqual(plan['faceCues'][0][0],clip.reactions[0][3])
                self.assertEqual(plan['expression'],rd._TABLE[want][1])
                if plan['phase']==1:self.assertEqual(plan['anchorMs'],clip.reactions[0][3])
                if want in ('认真','思索','疑惑'):self.assertNotEqual(plan['pick'],148)
                if want=='急切':self.assertNotIn(plan['pick'],(40,41))
                if want=='欣喜':self.assertIn(plan['pick'],(13,222,99))

if __name__=='__main__':unittest.main()
