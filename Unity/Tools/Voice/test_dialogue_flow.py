import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
from types import SimpleNamespace
from companion import Chat
from performance import nuance, context_hint, loop_limit, budget_gestures, add_change, definition

class Dialogue(unittest.TestCase):
    def test_recalled_plans(self):
        c=Chat.__new__(Chat)
        query='那我打算哪一天去寄？'
        def answer(*notes):
            c.history=[dict(role='user',content=q) for q in notes]
            return c._plan_date(query)
        self.assertIn('明天',answer('我把明天写成今天了，我是说我明天才去寄。'))
        self.assertIn('后天',answer('我明天去寄信。','我决定后天再去寄。'))
        self.assertFalse(answer('我明天去寄信。','我不寄了。'))
        self.assertFalse(answer('我明天或者后天去寄。'))
        self.assertFalse(answer('我朋友明天去寄东西。'))
        self.assertFalse(answer('我后天上班。'))
        self.assertTrue(Chat._continues_topic('给我举一个日常生活的例子吧。'))

    def test_extra_clause(self):
        import performance as p
        before=p.recent[:]
        try:
            p.recent[:]=[136]
            q=SimpleNamespace(user_text='被夸之后害羞啦？我想听你多说几句。',beats=['害羞轻','害羞轻'],plans=[('害羞轻',136,59,1,False)])
            r=p.resolve(q,1,'害羞轻','不过，听到你这么说还是挺开心的。',5360)
            self.assertIn(r['pick'],[602,139,6])
            self.assertEqual(r['phase'],1)
            self.assertEqual(p._continuation('害羞',136,1900,''),0)
            q.user_text='不要做动作，只动嘴。'
            self.assertEqual(p.resolve(q,1,'害羞轻','那就悄悄讲给你听。',5000)['pick'],0)
        finally:
            p.recent[:]=before

    def test_context(self):
        self.assertEqual(nuance('你刚才鼓励我的样子好可爱，你被夸时会害羞吗？','被你这么一说我都脸红了。','认同中'),'害羞轻')
        self.assertEqual(nuance('你能鼓励我吗？','我相信你。','安慰轻'),'认同强')
        self.assertEqual(nuance('我没拿到第一名，有点失落。','辛苦了。','庆祝强'),'安慰轻')
        self.assertEqual(nuance('我不是生气，只是想安静坐一会儿。','陪着你。','生气强'),'倾听轻')
        q='我说的是“难过”这个词是什么意思，不是我难过。'
        self.assertEqual(definition(q),'难过')
        self.assertEqual(nuance(q,'心里不舒服。','难过轻'),'解释轻')
        self.assertNotIn('庆祝',context_hint('我没能拿到第一名。')[1])
    def test_text(self):
        c=Chat.__new__(Chat)
        c.long=False
        c.history=[dict(role='assistant',content='第一准备。第二检查。第三寄出。')]
        self.assertEqual(c._recall_step('刚才第二步是什么？只说第二步。'),'第二检查。')
        self.assertEqual(c._bound('别超过十五个字。'),15)
        self.assertEqual(c._clean('我在。068 胸前握拳 29 开心'),'我在。')
        self.assertEqual(c._clean('请到306室。'),'请到306室。')
        self.assertEqual(c._clean('去看退潮吧。情绪轻松·晃了晃发梢；动作停顿·望向远处。'),'去看退潮吧。')
        self.assertEqual(c._clean('很喜欢。动作_微笑_转身离开。'),'很喜欢。')
        self.assertEqual(c._clean('好呀，那先休息，明儿见！动作情绪轻轻挥手告别~ 俏皮期待明天聊点新鲜的～'),'好呀，那先休息，明儿见！')
        for line in ('往前看。动作很慢，你看清了吗？','我在呢。情绪要怎么表达？','你听过这句话吗？安东尼·德圣埃克苏佩里说过。'):
            self.assertEqual(c._clean(line),line)
        self.assertTrue(c._continues_topic('除了这种以外，还有别的办法吗？'))
        c.history=[dict(role='user',content='怎么收纳钥匙？'),dict(role='assistant',content='放在碟子里。'),dict(role='user',content='除了碟子还有办法吗？'),dict(role='assistant',content='挂在门后。')]
        self.assertEqual(len(c._context('这个办法有什么要注意的？')),4)
        self.assertEqual(c._context('换个话题，你喜欢哪种茶？'),[])
    def test_outcomes(self):
        from performance import outcome,parse,groups,ordered_grammar,grammar
        self.assertEqual(outcome('我以为落选了，刚刚却收到通知，我入选了！'),'喜讯')
        self.assertEqual(outcome('先别庆祝，我是说朋友入选了，我自己没过。'),'失落')
        self.assertEqual(nuance('为什么选它？','因为喝了暖和。','害羞中'),'平静轻')
        self.assertEqual(nuance('晚安，明天见。','好好休息。','安慰中'),'告别轻')
        self.assertEqual(parse('害羞轻食指对点')[0][1],136)
        self.assertEqual(parse('害羞轻比耶')[0][1],0)
        self.assertIn('；第三，',ordered_grammar(grammar,3))
        c=Chat.__new__(Chat);c.long=False;c.history=[];c.directed=True
        self.assertEqual(c._clean('为你高兴！099 庆祝、208 鼓励'),'为你高兴！')
    def test_correction(self):
        from performance import reassure_first,outcome
        q='我不是落选了，我刚刚确认自己通过了！'
        self.assertEqual(outcome(q),'喜讯')
        self.assertEqual(nuance(q,'哇！你居然真的通过啦？太不可思议了！','安慰轻'),'惊讶中')
        self.assertEqual(outcome('我刚刚确认自己没通过。'),'失落')
        self.assertTrue(reassure_first('你能先安慰一下我，然后给我一点鼓励吗？'))
        self.assertEqual(nuance('你能先安慰一下我，然后给我一点鼓励吗？','别害怕。','俏皮中'),'安慰轻')
    def test_wishes(self):
        c=Chat.__new__(Chat);c.long=False;c.history=[];c.directed=True
        self.assertEqual(c._direct('请鼓励我。','我相信你可以的，深呼吸，你的！'),'我相信你可以的，深呼吸！')
        for line in ('祝你旅途平安！','那我帮你记下来啦：“愿你生活顺'):
            result=c._direct('写一句祝福，别超过十五个字。',line)
            self.assertTrue(result.endswith('。') and len(result)<=15)
            self.assertNotIn('旅途',result)
        self.assertEqual(c._direct('写一句旅行祝福。','祝你旅途平安！'),'祝你旅途平安！')
    def test_acoustic_focus(self):
        from performance import anchor_time
        clip=SimpleNamespace(text='其实这个办法真的特别管用',length=3720,lead=0,
                 marks=list(range(0,3600,300)),level=[.06]*372,alignment='fa-zh')
        clip.level[150:180]=[.9]*30
        turn=SimpleNamespace(plans=[],accents=[])
        self.assertEqual(anchor_time(turn,clip,0,24),1500)
        clip.alignment='estimate'
        self.assertEqual(anchor_time(turn,clip,0,24),0)
    def test_loop(self):
        self.assertEqual(loop_limit(136,'害羞轻','不好意思',3300,True),1)
        self.assertEqual(loop_limit(136,'害羞中','不好意思',5700,True),2)
        self.assertEqual(loop_limit(24,'解释中','首先选好材料，然后加水，最后等一会儿',9000,True),3)
        self.assertEqual(loop_limit(117,'倾听轻','我在',8000,True),1)
    def test_pivot(self):
        import re
        for phrase,tone,k in [('我真没想到你一个人坚持到了最后，太棒了，真为你感到高兴呀！','惊讶中',59),
             ('首先找个透气的花盆并把土准备好，然后把它放到明亮的窗边。','解释中',24)]:
            clip=SimpleNamespace(text=phrase,length=7200,marks=[i*240 for i in range(len(re.sub(r'[\W_]','',phrase)))])
            plan=dict(pick=k,phase=1,beat=tone,anchorMs=3300,hold=True)
            add_change(plan,clip)
            budget_gestures(plan,clip)
            self.assertNotIn(plan['changePick'],[0,k])
            self.assertGreaterEqual(plan['changeMs'],2450)
            self.assertLessEqual(plan['loopLimit'],2)
if __name__=='__main__':unittest.main()
