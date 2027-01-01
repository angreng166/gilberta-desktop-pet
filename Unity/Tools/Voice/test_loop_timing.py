import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
from types import SimpleNamespace as NS
from companion import Chat
from performance import loop_limit,budget_gestures

class Loops(unittest.TestCase):
    def test_continuation(self):
        c=Chat.__new__(Chat)
        c.history=[dict(role='user',content='为什么玻璃上有水珠？'),dict(role='assistant',content='水蒸气遇冷凝结成小水滴。')]
        self.assertEqual(c._context('换个更通俗的说法，举个生活里的例子。'),c.history)
        self.assertEqual(c._context('换个话题，举个钓鱼的例子。'),[])
        c.long=False
        self.assertEqual(c._clean('别忘带驱蚊水哦！动作表情'),'别忘带驱蚊水哦！')
        self.assertIn('动作表情',c._clean('动作表情都会影响观感。'))
    def test_short_and_sustained(self):
        for k,mood,s,minimum in [(3,'害羞','马尾',6050),(35,'拒绝','不行',5650),(114,'害羞','被你发现',4550),(136,'害羞','有点害羞',5050),(175,'害羞','耳朵',6350),(28,'平静','散步',7900),(602,'害羞','害羞',7400),(605,'解释','这么长',8210)]:
            for ms,n in [(minimum-1,1),(minimum,2)]:
                self.assertEqual(loop_limit(k,mood+'中',s,ms,True),n,(k,ms))
                self.assertEqual(loop_limit(k,mood+'中',s,ms,False),1)
        for k in (49,59,62,65,68,72,82,99,102,105,124,139,142,147,178,208,289):
            self.assertEqual(loop_limit(k,'解释强','首先，然后',10000,True),1)
    def test_post_once(self):
        for line,ms,n in [('正巧被你发现了。',4900,2),('正巧被你发现了。',2750,1),('对不起呀。',5500,1)]:
            plan=dict(beat='害羞轻',pick=114,phase=2,hold=True)
            budget_gestures(plan,NS(length=ms,text=line))
            self.assertEqual((plan['loopLimit'],plan['hold']),(n,n>1))
    def test_ear_contact(self):
        import performance as p
        for ms in (4180,4250):
            p.recent.clear()
            turn=NS(plans=[('害羞轻',175,59,1,False)],user_text='你的耳朵是不是被我夸得有点发热啦？')
            q=p.resolve(turn,0,'害羞轻','耳朵被你夸得有点热了。',ms)
            self.assertEqual(q['pick']==175,ms==4250)
        p.recent.clear()
    def test_stress(self):
        for k in (24,25,29,31,38,144,150,152,154,605):
            self.assertEqual(loop_limit(k,'解释中','就像这样',3750,True),1)
            count=loop_limit(k,'解释中','第一，然后，最后',10100,True)
            self.assertEqual(count,3 if k in (24,25,29,31) else 2)
if __name__=='__main__':unittest.main()
