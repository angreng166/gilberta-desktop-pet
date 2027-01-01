"""Offline playback checks for speech emphasis, direction and intent."""
import unittest
from types import SimpleNamespace as Obj
import performance as p
from speech_scenes import touch_intent, pending_result
from reaction_director import category, apply

class DirectorTiming(unittest.TestCase):
    def setUp(self):
        old=p.recent.copy()
        p.recent.clear()
        self.addCleanup(p.recent.__setitem__,slice(None),old)
    def test_voices(self):
        for tone,mood in [('高兴','开心'),('喜悦','开心'),('讲解','解释'),('疑惑','好奇'),('放松','平静')]:
            self.assertEqual(p.director_beat(tone+'强'),mood+'强')
        self.assertEqual(category('哎','意外','小心脚下'),'担忧')
        self.assertEqual(category('欸嘿','俏皮','','喜悦强'),'欣喜')
    def test_handoff(self):
        turn=Obj(enabled=True,user_text='好久不见',beats=['问候中'])
        clip=Obj(text='嗨，欢迎回来。嗯？怎么了？',length=4890,reactions=[
            ('嗨，','问候',0,100,440,0,0),('欢迎回来。','',630,740,2280,0,0),
            ('嗯？','疑惑',2600,2680,2780,0,0),('怎么了？','',2980,3310,4890,0,0)])
        r=apply(turn,clip,0,None,'问候中',[])
        self.assertEqual((r['anchorMs'],r['changeMs'],r['changeAnchorMs']),(100,2600,2680))
        self.assertEqual(r['changePick'],223)
        self.assertNotIn('pickupMs',r)
    def test_short_sound_and_quiet(self):
        turn=Obj(enabled=True,user_text='你在想什么',beats=['好奇中'])
        clip=Obj(text='嗯？',length=320,reactions=[('嗯？','疑惑',0,60,320,0,0)])
        out=apply(turn,clip,0,None,'好奇中',[])
        self.assertEqual((out['pick'],out['pickupMs']),(223,60))
        self.assertEqual(apply(turn,clip,0,{'quiet':True},'好奇中',[]),{'quiet':True})
    def test_spoken_word_window(self):
        c=Obj(alignment='fa-zh',marks=[0,200,400,600,800,1000],level=[0.0]*135,length=1300,lead=.05)
        c.level[47]=1.0
        c.level[70:78]=[.72]*8
        point=p._word_beat(c,'今天特别开心',2,2,1000)
        self.assertTrue(650<=point<750)
        self.assertEqual(p._word_beat(c,'今天特别开心',2,1,1000),0)
        c.alignment='estimate'
        self.assertIsNone(p._word_beat(c,'今天特别开心',2,1,1000))
    def test_retract(self):
        self.assertFalse(touch_intent('握住我的手好吗？等等，我改主意了。'))
        self.assertFalse(touch_intent('给我一个抱抱。','现在不太方便。'))
        self.assertFalse(touch_intent('她握住我的手，告诉我没关系。'))
        self.assertTrue(touch_intent('不要抱我，牵一下我的手就好。'))
        self.assertTrue(pending_result('要是这次我们赢了就好了，目前还没出结果。'))
    def test_agreement(self):
        t=Obj(user_text='周末一起去看书，说好了？',plans=[])
        self.assertEqual(p.resolve(t,0,'认同中','嗯，说好了。',970)['pick'],148)
        t.user_text='别做动作，只动嘴。'
        self.assertEqual(p.resolve(t,0,'认同中','嗯，说好了。',970)['pick'],0)
    def test_intent(self):
        for s,k in [('你上台紧不紧张？',68),('你的刘海这样别起来真好看。',3),
                    ('谢谢你一路陪着我',608),('你怎么害羞得不敢看我',136)]:
            self.assertEqual(p.active_scene(s)[0],k)
if __name__=='__main__':unittest.main()
