import tempfile,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from companion import Chat
from performance import outcome,active_scene
from speech_scenes import touch_intent
from recall_local import encoder

class RecallTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        self.c=Chat(self.path,None)
        self.n=self.c.notes
    def recall(self,q):
        self.c._role(q)
        return ' '.join(self.c.retrieved)
    def test_categories(self):
        for t in ['我喜欢薄荷茶','记住，我喜欢蓝色','我不喜欢香菜','我喜欢跑步']:
            self.n.handle(t)
        self.assertEqual(self.recall('我喜欢什么颜色？'),'我喜欢蓝色')
        self.assertEqual(self.recall('想喝点凉的，帮我选一个吧'),'我喜欢薄荷茶')
        self.assertEqual(self.recall('晚饭不该加什么？'),'我不喜欢香菜')
        self.assertEqual(self.recall('你记得我的旅行计划吗？'),'')
    def test_correction_and_deletion(self):
        for t in ['我喜欢红茶','我不喜欢红茶了，现在喜欢咖啡','我的小猫叫布丁','我的小猫改叫团子']:
            list(self.c.reply_stream(t))
        self.c=Chat(self.path,None)
        self.assertIn('咖啡',self.recall('你觉得我想喝什么？'))
        self.assertNotIn('红茶',self.recall('想喝什么？'))
        self.assertIn('团子',self.recall('我养的毛孩子叫什么？'))
        self.assertNotIn('布丁',self.recall('我家的小猫叫什么？'))
        list(self.c.reply_stream('忘掉团子'))
        self.assertNotIn('团子',self.recall('你记得我养的毛孩子吗？'))
        self.assertFalse(self.c.history)
    def test_conversation(self):
        self.c.recall.add('上周的露营地点定在云湖','我也期待露营。')
        self.c.history=[dict(role='user',content='来一首歌'),dict(role='assistant',content='好呀。')]
        self.assertIn('云湖',str(self.c._context('之前露营决定去哪儿？')))
        self.assertFalse(self.c._context('换个话题，怎么养猫？'))
    def test_do_not_save(self):
        for t in ['我喜欢蓝色吗？','我不喜欢橙子吗？','假如我喜欢唱歌','我喜欢吃什么？','我喜欢游泳，别记住','记住，我的验证码是123456']:
            self.n.handle(t)
        self.assertFalse(self.n.all())
    def test_cues(self):
        self.assertEqual(outcome('落选的是同学，我自己进决赛啦！'),'喜讯')
        self.assertEqual(outcome('进决赛的是同学，我自己没进决赛。'),'失落')
        self.assertEqual(active_scene('那能再举个生活里的例子吗？')[0],25)
        self.assertTrue(touch_intent('我想牵一下你的手，可以吗？'))
        for q in ('我不想牵你的手','朋友想牵你的手','小说里我想牵你的手','不要牵我的手'):
            self.assertFalse(touch_intent(q))
    def test_spoken(self):
        self.assertEqual(self.c._clean('我在呢。动作线一。情绪线二。'),'我在呢。')
        self.assertEqual(self.c._clean('好呀，我在这儿陪着你呢。情绪与动作，轻轻握住你的手。转折时加第二组。'),'好呀，我在这儿陪着你呢。')
        self.assertEqual(self.c._clean('我在呢。心情代码是安心的暖光。'),'我在呢。')
        self.assertEqual(self.c._clean('没关系啦，尝试过就已经很棒了，抱抱你～情绪｜轻抚头发叹气'),'没关系啦，尝试过就已经很棒了，抱抱你～')
    def test_pronoun(self):
        for t in ['我的小猫叫布丁。','它现在改名叫团子了。']:
            list(self.c.reply_stream(t))
        self.assertIn('团子',self.recall('我家毛孩子叫什么？'))
        self.assertNotIn('布丁',self.recall('我家毛孩子叫什么？'))
    def test_explicit_names(self):
        for t in ['我的小猫叫布丁。','它现在改名叫团子了。','我的生日是五月三日。']:
            list(self.c.reply_stream(t))
        self.assertIn('团子',self.n.handle('记得我养的毛孩子叫什么吗？'))
        self.assertIn('五月三日',self.n.handle('我的生日是哪天？'))
        self.assertEqual(active_scene('换个话题，你平时喜欢做什么？')[0],82)
        self.assertNotEqual((active_scene('我家小猫叫什么？') or [-1])[0],82)
    def test_unobserved_activity(self):
        self.assertNotIn('屏幕',self.c._direct('你平时喜欢做什么？','我常在屏幕上看你分享的照片发呆呢。'))
    def test_greetings_are_turns(self):
        from types import SimpleNamespace
        def say(q):
            self.c.turn=SimpleNamespace(beats=(),user_text=q,plans=[])
            return list(self.c.reply_stream(q))[0][1]
        for _ in range(3):say('你好')
        self.assertEqual([u for u,a in self.c.recall.session],['你好']*3)
        self.assertEqual(len(self.c._context('然后呢')),6)
        self.assertIn('三次',self.c._recent_answer('我刚才说了什么？'))
        self.assertIn('三次',say('我刚才跟你说了几次“你好”？'))
        self.assertIn('三次',say('你好我说了几遍'))
        self.assertNotIn(self.c.turn.plans[0][1],(40,41,139))
        say('嗨！')
        self.assertIn('四次',say('我给你打了几次招呼？'))
        self.assertIn('三次',say('我之前说过几次你好？'))
        self.assertIsNone(self.c._recent_answer('你跟我说了几遍你好'))
        self.assertIsNone(self.c._recent_answer('你能说三次你好嘛'))
        self.assertFalse(self.c._salutes('你好像很困'))
        say('忘记我的名字')
        self.assertFalse(self.c.history or self.c.recall.session)
    def test_more_than_one_turn_bounded(self):
        self.c._remember('验证码是123456','好')
        self.assertFalse(self.c.history or self.c.recall.session)
        for i in range(52):self.c._remember('消息'+str(i),'好呀')
        self.assertEqual(len(self.c.history),96)
        self.assertEqual(len(self.c.recall.session),48)
        self.assertEqual([m['content'] for m in self.c._context('继续呢')[::2]],['消息'+str(i) for i in range(36,52)])
        self.assertFalse(self.c._context('换个话题，讲讲明信片吧'))
        for i in range(7):self.c._remember('长'*170,'长'*180)
        prompt=self.c._context('刚才说的呢？')
        self.assertLessEqual(sum(len(m['content'][:145]) for m in prompt),700)
        self.assertEqual(len(prompt)%2,0)
    def test_motion_context(self):
        import performance as p
        from types import SimpleNamespace
        recent,faces=p.recent[:],p._last_faces.copy()
        def cue(q,t,mood,k,ms):
            turn=SimpleNamespace(user_text=q,plans=[(mood,k,p.groups[mood[:2]][1][0],1,False)])
            return p.resolve(turn,0,mood,t,ms)['pick']
        try:
            p.recent.clear()
            cases=[('带个防水垫吧。',2270),('记得带上驱蚊水哦。',2570),('帐篷别忘了带呀。',2980)]
            picks=[cue('还有呢？',t,'开心轻',616,n) for t,n in cases]
            self.assertEqual(len(set(picks)),3,picks)
            self.assertTrue(set(picks)<={29,31,144,150})
            self.assertEqual(cue('站久了换个站姿吧','这样舒服多了。','平静轻',139,2700),139)
            self.assertNotEqual(cue('换个话题','聊聊今天吧。','平静轻',139,2700),139)
            for n in (1350,1800,2400,3200,4600,5200,2100):
                self.assertNotEqual(cue('聊聊天','我在听呢。','平静轻',139,n),139)
            for text in ('你好','打声招呼','打招呼','先走啦，明天见','跟我道个别吧'):
                p.recent.clear()
                self.assertEqual(p.active_scene(text)[0],41,text)
            for text in ('他说再见','你好像不太开心','我刚才说了几次你好','我想再见你一面','再见用英语怎么说'):
                self.assertNotIn((p.active_scene(text) or (0,))[0],(40,41))
        finally:
            p.recent[:]=recent
            p._last_faces.clear();p._last_faces.update(faces)
    def test_encoder(self):
        self.assertIsNotNone(encoder())
        self.assertEqual(encoder().vector('试试').shape,(512,))

if __name__=='__main__':unittest.main()
