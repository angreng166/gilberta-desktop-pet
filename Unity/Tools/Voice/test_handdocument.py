"""Audio-free checks for the full hand-document sequence on the speech clock."""
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Obj

sys.path.insert(0,str(Path(__file__).resolve().parent))
import performance as p

USER='帮我整理一下明天的待办清单吧。'
LINE='明天出门的时候，清单上的信件放在一起，顺路就能把它们送到邮局。'


class HandDocument(unittest.TestCase):
    def setUp(self):
        p.recent.clear()

    def plan(self,ms,user=USER,line=LINE,beat='平静中',key=6,reactions=()):
        turn=Obj(user_text=user,beats=[beat],plans=[(beat,key,38,1,True)])
        return p.resolve(turn,0,beat,line,ms,reactions=reactions)

    def test_semantics(self):
        for user,line,beat in [
            (USER,LINE,'平静中'),
            ('你今天怎么过的？','今天早上我沿着河边散步，回家前还顺路去花店看了看。','平静轻'),
            ('解释一下露水是怎么来的。','因为夜里空气变凉，水汽会凝结在叶片上，所以清晨能看到露水。','解释中'),
            ('帮我讲讲这份说明书。','这份说明书里最关键的是顺序，先固定好底座，再把支架放进去。','强调中')]:
            with self.subTest(user=user):
                p.recent.clear()
                plan=self.plan(8200,user,line,beat)
                self.assertEqual((plan['pick'],plan['phase'],plan['leadMs']),(627,1,0))
                self.assertIn(plan['expression'],p.groups[beat[:2]][1])
                self.assertNotEqual(self.plan(8200,user,line,beat)['pick'],627)

    def test_restrictions(self):
        for kw in [dict(ms=5799),dict(ms=8300,user='只动嘴，不要做手势。'),
                   dict(ms=8300,user='别拿文件，和我聊聊就好。'),
                   dict(ms=8300,user='先听我说完，安静陪我。'),
                   dict(ms=8300,user='能不能握住我的手？'),
                   dict(ms=8300,beat='安慰轻'),dict(ms=8300,beat='开心强'),
                   dict(ms=8300,reactions=[(0,740,'开心')]),
                   dict(ms=8300,line='好呀。'),
                   dict(ms=8300,line='明天就按计划出发，不过别担心，我会一直陪着你。')]:
            with self.subTest(case=kw):
                p.recent.clear()
                self.assertNotEqual(self.plan(key=627,**kw)['pick'],627)

    def test_complete_loops(self):
        for ms,n in [(5800,0),(8799,0),(8800,1),(12299,1),(12300,2),
                     (15799,2),(15800,3),(27500,3)]:
            with self.subTest(ms=ms):
                p.recent.clear()
                plan=self.plan(ms)
                clip=Obj(length=ms,text=LINE,marks=[])
                p.add_change(plan,clip,USER)
                p.budget_gestures(plan,clip)
                self.assertEqual((plan['pick'],plan['hold'],plan['loopLimit']),(627,n>0,max(1,n)))
                self.assertNotIn('changePick',plan)
                self.assertNotIn('finalPick',plan)

    def test_explaining_instead_of_asking(self):
        question='能不能讲讲你是怎么整理材料的？'
        for beat in ('好奇中','愉快轻'):
            p.recent.clear()
            result=self.plan(9730,question,'先把这几张按日期分组，比如今天要用的放在一起，这样比较好找。',beat)
            self.assertEqual(('解释',627,True),(result['beat'][:2],result['pick'],result['hold']))
        for line in ['先把东西按顺序放好，是这样吗？','别急，先把清单写好，接着我们一起看。','你猜我今天吃了什么。']:
            self.assertEqual(p._explanation_reply('好奇中',question,line,9100),'好奇中')

    def test_word_clock(self):
        chars=re.sub(r'[\W_]','',LINE)
        marks=[215*i for i in range(len(chars))]
        clip=Obj(length=11200,lead=.12,alignment='fa-zh',text=LINE,
                 marks=marks,level=[0.]*12+[.45]*1120)
        turn=Obj(accents=['清单'])
        at=chars.index('清单')
        for delta in (0,110):
            marks[at]=215*at+delta
            self.assertEqual(p.anchor_time(turn,clip,0,627),marks[at])
        plan=self.plan(clip.length)
        p.budget_gestures(plan,clip)
        self.assertIn('stressMs',plan)
        self.assertIn('faceCues',plan)
        marks[at]=-1
        self.assertEqual(p.anchor_time(turn,clip,0,627),0)
        clip.marks=[]
        self.assertEqual(p.anchor_time(turn,clip,0,627),0)


if __name__=='__main__':
    unittest.main()
