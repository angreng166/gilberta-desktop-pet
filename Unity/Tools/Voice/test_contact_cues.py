"""Regression checks for wrist contact, comfort strokes and deliberate touches."""
from types import SimpleNamespace
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import performance as p

class ContactCues(unittest.TestCase):
    def pick(self,user,line,ms=6000,raw=289):
        p.recent.clear()
        turn=SimpleNamespace(user_text=user,plans=[('安慰轻',raw,57,1,True)])
        return p.resolve(turn,0,'安慰轻',line,ms)

    def test_contact(self):
        for s in ('想牵我的手吗？','你愿意摸摸我的头吗？','可以给我一个抱抱吗？','能碰一下我的手吗？'):
            with self.subTest(s=s):
                self.assertEqual(p.active_scene(s)[0],289)
                result=self.pick(s,'好呀，我也很愿意。',3100,117)
                self.assertEqual((result['pick'],result['phase'],result['hold']),(289,1,False))
        self.assertEqual(self.pick('我今天有些想你。','我也想轻轻牵住你的手。',3700,6)['pick'],289)

    def test_no_touch(self):
        for s,line in [('先别碰我。','我想握住你的手。'),('别摸我的头。','好，我陪着你。'),
            ('我只想静静待一会儿。','我就在这里。'),('陪陪我','我陪着你。'),
            ('安慰我。','没关系。'),('这个词怎么翻译？','牵你的手。'),('摸摸我的头','我不能摸摸你的头。'),
            ('你能拉我进群吗','我在这里。'),('朋友想抱我','我听着呢。'),('说说握手协议','握手不是牵手。')]:
            with self.subTest(s=s):
                self.assertNotEqual(self.pick(s,line)['pick'],289)
        for s in ['别碰我','别摸我的头','只想你陪着我']:
            self.assertNotIn(self.pick(s,'我就在这儿。',6000,287)['pick'],(287,289))

    def test_loop_budget(self):
        for ms,passes in ((3000,1),(5290,1),(5400,2),(6900,2),(7200,3)):
            line='没选上一定很失落，你已经付出很多了。'
            plan=self.pick('比赛落选了，很失落，安慰我几句。',line,ms,287)
            p.budget_gestures(plan,SimpleNamespace(length=ms,text=line))
            self.assertEqual((plan['pick'],plan['loopLimit']),(287,passes))
        self.assertNotIn(self.pick('请安慰我','很难受吧。',1670,287)['pick'],(117,287,289))
        self.assertEqual(p.loop_limit(289,'安慰轻','抱抱你。',9200,True),1)
        self.assertEqual(p.loop_limit(117,'倾听轻','慢慢说。',10000,True),2)
if __name__=='__main__':unittest.main()
