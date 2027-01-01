"""Local, audio-free regression checks for scene retrieval, pose safety and spoken emphasis."""
import sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace as Obj
sys.path.insert(0,str(Path(__file__).resolve().parent))
from companion import Chat
from speech_scenes import profiles, prior_mood, neighbour
import performance as p

class Tests(unittest.TestCase):
    def setUp(self):p.recent.clear()
    def test_catalogue(self):
        self.assertEqual(set(profiles),p.SPEECH_IDS)
        self.assertEqual(len(set(p._actions.values())),54)
        for k,(tr,reply,hint) in profiles.items():
            self.assertGreaterEqual(len(tr),4)
            self.assertGreaterEqual(len(reply),3)
            self.assertFalse(k in p.IDLE_ONLY)
    def test_speaker(self):
        for u,k in [('我今天好紧张，心里发慌。',287),('你上台会紧张吗？',68),('你也给我壮壮胆。',208),
                    ('这回不是我获奖，我自己没选上。',287),('能不能帮我骗老师？',35),
                    ('我给你留了一份惊喜，暂时保密。',59),('我不想听建议，先听我说完。',117)]:
            with self.subTest(user=u):self.assertEqual((p.active_scene(u) or (0,))[0],k)
    def test_negative(self):
        for u,disallowed in [('我不喜欢拍照，别让我看镜头。',{99,222}),('我上台会不会紧张？',{68}),
                             ('你多大了？',{605}),('我不想再听笑话。',{5,62,616}),('我不会再给你添麻烦了。',{35}),
                             ('如果拿到录取通知我一定很开心。',{13,222}),('我没赢，别庆祝。',{13,99,222}),
                             ('解释一下“我喜欢你”的含义。',{136,602}),('别鼓励我，先听我说完。',{208})]:
            with self.subTest(user=u):self.assertNotIn((p.active_scene(u) or (0,))[0],disallowed)
    def test_sense(self):
        self.assertEqual(p.nuance('有点泄气，给我点力量。','我相信你一定能做到！','平静中'),'认同强')
        turn=Obj(user_text='这个沙袋有什么用？',plans=[('解释轻',72,38,1,False)])
        self.assertNotEqual(p.resolve(turn,0,'解释轻','可以拿来装东西。',5100)['pick'],72)
        self.assertNotIn('{3,16}',p.ordered_grammar(p.grammar,3))
    def test_prior(self):
        self.assertEqual(prior_mood('我心里有点空落落的','我一直陪着你。','平静'),'安慰轻')
        self.assertIsNone(prior_mood('我没赢','太好了，恭喜你。','平静'))
    def test_prosody(self):
        c=Obj(alignment='fa-zh',lead=.12,text='我觉得这件事情可以慢慢来',length=6100,marks=list(range(0,6000,500)),level=[0.]*622)
        c.level[112:162]=[.67]*50
        c.level[462:512]=[.72]*50
        q={'pick':139}
        p.speech_pulse(q,c)
        self.assertEqual((q['stressMs'],q['stressNextMs']),(1135,4635))
        for marks in [[],c.marks[::-1],[1]]:
            c.marks=marks;plan={'pick':139}
            p.speech_pulse(plan,c)
            self.assertNotIn('stressMs',plan)
    def test_text(self):
        with tempfile.TemporaryDirectory() as path:
            chat=Chat(Path(path),None)
            self.assertEqual(chat._clean('我也很高兴！语气轻快明亮，带着微笑微微点头回应。'),'我也很高兴！')
            self.assertEqual(chat._clean('谢谢亲爱的夸奖！力度：柔和而自然。'),'谢谢你夸我！')
            self.assertEqual(chat._clean('慢慢来。表演标签 [安慰] [共情] 加油！'),'慢慢来。')
            self.assertEqual(chat._clean('别怕，紧张很正常，把这份心跳变成。加油，你一定能行！'),'别怕，紧张很正常。加油，你一定能行！')
            self.assertEqual(chat._clean('语气为什么这么重要？'),'语气为什么这么重要？')
    def test_followup(self):
        with tempfile.TemporaryDirectory() as folder:
            chat=Chat(Path(folder),None)
            chat.history=[dict(role='user',content='要寄一张明信片'),dict(role='assistant',content='记得写地址。')]
            self.assertEqual(len(chat._context('那你觉得，最需要注意哪一点呢？')),2)
            self.assertFalse(chat._context('换个话题，最需要注意哪一点呢？'))
            self.assertEqual(chat._order('按顺序讲讲要做的三件事'),'三')
    def test_rest(self):
        self.assertEqual(p.resolve(Obj(user_text='别做动作，只动嘴。',plans=p.parse('平静中006')),0,'平静中','好，我知道了。',4150)['pick'],0)
        self.assertGreater(p.resolve(Obj(user_text='我们聊点普通的事。',plans=[]),0,'平静中','可以呀，慢慢聊。',3550)['pick'],0)
    def test_fit(self):
        for k,t,_,*rest in p.SCENES:
            for length in (980,1900,2700,4350,5550,8400):
                turn=Obj(user_text=profiles[k][0][0],plans=[(t+'中',k,p.groups[t][1][0],1,False)])
                plan=p.resolve(turn,0,t+'中','我想先听你慢慢说完这些事情。',length)
                self.assertIn(plan['pick'],p.SPEECH_IDS|{0})
                self.assertEqual(bool(plan['leadMs']),plan['phase']==0)
                if plan['phase']==1:self.assertGreaterEqual(length,p.contact_min.get(plan['pick'],0))

if __name__=='__main__':unittest.main()
