"""Regression checks for the optional semantic index and the two speech clocks."""
import unittest
from types import SimpleNamespace as Obj
from unittest.mock import patch
import numpy as np
from spoken_arc import arc,contour,time_arc,stresses,semantic
from emotion_flow import _clauses
from phrase_direction import reading
from mandarin_expression import plan
from audio_director import Clip,_continuation_tail

class TestArc(unittest.TestCase):
    def test_polarity(self):
        for a,b,expected in (
            ('她终于回家了，','却发现屋里空无一人。',('期待','失落')),
            ('他笑着说没关系，','眼泪却掉了下来。',('克制','失落')),
            ('她终于明白，','自己又被骗了。',('惊疑','失落')),
            ('我原以为朋友忘了我的生日，','没想到朋友们准备了惊喜。',('担忧','欣喜')),
            ('刚才可把我吓坏了，','幸好是虚惊一场。',('担忧','释然'))):
            self.assertEqual(arc(a+b),(*expected,len(a)))
    def test_no_false_pivot(self):
        for t in ('他终于打开了门。','他笑了，眼泪已经止住了。','她太开心了，喜极而泣。','我很担心，你是不是被骗了？','她走上台，接下来讲第二点。'):
            self.assertFalse(arc(t))
        self.assertFalse(contour('她终于明白，自己又被骗了。','逐字念一遍'))
        self.assertNotEqual(reading('他终于打开了门。','story',1,2,''),'安慰轻')
    def test_meaning_reversals(self):
        cases=[('我以为今天要搞砸了，结果考试通过了！','担忧','欣喜'),
               ('刚才还很失望，现在收到了录取通知书。','失落','欣喜'),
               ('我以为忘带车票了，幸好还在包里。','担忧','释然'),
               ('她笑着说没事，其实她很失望。','克制','失落')]
        for text,h,t in cases:
            self.assertEqual(arc(text)[:2],(h,t))
        self.assertFalse(arc('她终于明白，原来自己没被骗。'))
        self.assertFalse(arc('要是我落选了，朋友们会安慰我吗？'))
        self.assertEqual(reading('她高兴得眼泪都流出来了。','story',1,2,''),'愉快轻')
    def test_listener(self):
        from dialogue_cast import response_shift
        history=[{'role':'user','content':'我有点担心比赛结果。'}]
        for text,target in (('结果我考过了！','报喜'),('我以为钥匙丢了，原来一直在口袋里。','释然'),
                            ('我本来挺期待的，结果还是落选了。','落空'),
                            ('我没拿到第一名。',''),('要是我赢了呢？',''),('我电脑又卡了。',''),
                            ('我同学拿了一等奖。',''),('你给我讲个故事吧','')):
            self.assertEqual(response_shift(text,history),target,text)
    def test_local_classifier_offline(self):
        from spoken_arc import narrative_beat
        speech=Obj(text='它好喜欢这份礼物。',length=2550)
        turn=Obj(narration='story')
        self.assertEqual(narrative_beat('平静轻','愉快中',[[0,2550,2,93]],speech,turn),'愉快轻')
        self.assertEqual(narrative_beat('平静轻','愉快中',[[0,600,2,93]],speech,turn),'平静轻')
        self.assertEqual(narrative_beat('安慰轻','愉快中',[[0,2550,2,93]],speech,turn),'安慰轻')
        with patch('emotion_flow._model',return_value=None):
            self.assertEqual(semantic('今天的第二节是语文课。'),'')
    def test_speaker(self):
        pp=['原来票在包里啊，','这下心里踏实多了。','刚才还在担心找不到呢，','真是虚惊一场。']
        self.assertEqual(arc(''.join(pp)),('宽心','释然',len(''.join(pp[:-1]))))
        self.assertEqual([p.kind for p in plan(pp,'平静','我找到车票了','愉快轻')],['释然','释然','平叙','释然'])
        self.assertNotEqual(arc('刚才我以为找不到了，现在终于找到了。')[:1],('宽心',))
        tones=plan(['她终于回家了，','却发现屋里空无一人。'],'开心','讲个故事','愉快轻')
        self.assertEqual([z.kind for z in tones],['欣喜','失落'])
        self.assertEqual(plan(['小猫再也不怕了。'],'温柔','讲个故事','安慰轻')[0].kind,'释然')
    def test_accent(self):
        c=Obj(lead=0,level=[0.01]*53+[.36]*6+[.05]*170,marks=[0,500,1150],
              syllable_ends=[250,610,1250],length=2200)
        p={'stressMs':635}
        stresses(c,p)
        self.assertTrue(581<=p['stressMs']<635)
        p={'stressMs':635,'anchorMs':635}
        stresses(c,p)
        self.assertEqual(p['stressMs'],635)
    def test_silent_fallback(self):
        line='她终于回家了，却发现屋里空无一人。'
        c=Obj(text=line,alignment='estimate',marks=list(range(0,3000,200)),length=3100,lead=0,level=[.3]*310)
        self.assertEqual(_clauses(c),[(0,3100,line)])
        c.level[109:120]=[0.]*11
        self.assertEqual([r[2] for r in _clauses(c)],['她终于回家了，','却发现屋里空无一人。'])
    def test_brief_question(self):
        line='哇真的吗？那一定要好好庆祝一下啊！'
        c=Obj(text=line,alignment='fa-zh',marks=[0,190,350,510,910,1030,1200,1300,1450,1590,1680,1850,1990,2150,2340],length=2580)
        p={'pick':0,'phase':1,'beat':'开心中'}
        time_arc(p,Obj(user_text='获奖了',cue_hint={'open':False}),c,False)
        self.assertEqual((p['changeMs'],p['changePick'],p['changeFace']),(910,0,61))
    def test_short_handoff(self):
        line='她终于明白，自己又被骗了。'
        c=Obj(text=line,alignment='fa-zh',marks=list(range(0,2420,220)),length=2420,lead=0,level=[.3]*242)
        p={'pick':0,'phase':1}
        time_arc(p,Obj(user_text='讲个故事'),c,True)
        self.assertEqual((p['changeMs'],p['changePick'],p['changeFace']),(1100,0,51))
        untouched={'pick':0,'phase':1}
        time_arc(untouched,Obj(user_text='只动嘴'),c,True)
        self.assertEqual(untouched,{'pick':0,'phase':1})
    def test_tail_clock(self):
        raw=np.r_[np.ones(16000,dtype='float32')*.14,np.zeros(8000,dtype='float32')]
        lengths=[]
        for punctuation in ('，','。','……'):
            c=Clip(raw,16000,'温柔','听我说'+punctuation)
            old=(c.length,c.lead)
            _continuation_tail(c)
            np.testing.assert_array_equal(c.audio[:16000],raw[:16000])
            self.assertEqual((c.length,c.lead),old)
            self.assertEqual(len(c.mouth),2*len(c.level))
            lengths.append(c.duration)
        self.assertLess(lengths[0],lengths[1])
        self.assertLess(lengths[1],lengths[2])
