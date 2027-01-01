import sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parent))
from companion import Chat

class PersonaRegression(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.chat=Chat(Path(self.folder.name),None)
        self.chat.turn=SimpleNamespace(beats=())
    def reply(self,q,raw,beat='好奇强'):
        def fake(*args):
            self.chat.beat=beat
            return raw
        self.chat._answer=fake
        return ''.join(line for _,line in self.chat.reply_stream(q))
    def test_keep_cues_out_of_speech(self):
        self.chat.long=False
        for raw,spoken in [('能陪你说话就好啦/转个圈表示轻松。','能陪你说话就好啦。'),
                           ('对不起啊／挠耳表示不好意思。','对不起啊。'),
                           ('没关系/先愣一下才软下声音。明天再试！','没关系。明天再试！'),
                           ('一半就是1/2。','一半就是1/2。')]:
            self.assertEqual(self.chat._clean(raw),spoken)


    def test_keep_second_sentence(self):
        sentence='傍晚我喜欢找一片安静的云，看一看远处变暗的天空。风小的时候，我还能沿着河岸慢慢绕一圈再回去。'
        self.assertGreater(len(sentence),44)
        self.assertEqual(self.chat._clean(sentence),sentence)
        for stage in ['情绪+动作轻轻摆手。','动作表情轻轻眨眼。','第二行情绪和动作快乐。']:
            self.assertEqual(self.chat._clean('我想听听。'+stage),'我想听听。')
    def test_sway_rotation(self):
        import performance as p
        self.assertNotEqual((p.active_scene('你觉得把它放在哪儿好？') or [0])[0],616)
        self.assertEqual(p.nuance('那晴天呢？','阳光暖暖的特别舒服。','无奈强'),'愉快轻')
        old=p.recent[:]
        self.addCleanup(lambda:p.recent.__setitem__(slice(None),old))
        for tone in ('平静轻','开心轻','愉快轻'):
            p.recent.clear()
            keys=[]
            for question,line in [
                ('你最喜欢什么颜色？','我最喜欢橘红色，傍晚云边的那一种。'),
                ('你觉得下雨天适合干嘛？','我建议去窗边画画。还可以听一听雨声。'),
                ('你喜欢白天还是晚上？','我更喜欢白天，能看清云朵的形状。'),
                ('那周末呢？','我会在周末去山顶吹吹风。'),
                ('你觉得晚上会下雨吗？','可能是小雨吧。我还不确定。'),
                ('你觉得花放哪儿好？','可以放在窗边，这样就能看见。')]:
                turn=SimpleNamespace(user_text=question,beats=[tone],plans=[(tone,139,38,1,False)])
                key=p.resolve(turn,0,tone,line,4300)['pick']
                self.assertNotIn(key,[0,139,616]+keys[-1:])
                keys.append(key)
            self.assertGreaterEqual(len(set(keys)),4)

    def test_identity(self):
        out=self.reply('介绍一下自己','我是电子邮件助手。')
        self.assertIn('洁尔佩塔',out)
        self.assertNotIn('邮件助手',out)
        self.assertEqual(self.chat.turn.beats[0],'介绍中')
    def test_emotions(self):
        self.reply('我好笨，考试没通过。','我陪着你。','坏笑强')
        self.assertEqual(self.chat.turn.beats[0],'安慰轻')
        self.reply('我考了第一名！','你拿了第一？')
        self.assertEqual(self.chat.turn.beats[0],'庆祝中')
        self.reply('困死了，陪我休息。','歇会儿吧。')
        self.assertEqual(self.chat.turn.beats[0],'困倦轻')
    def test_script(self):
        self.assertEqual(self.chat._clean('（挥手）這 個 比 賽。'),'这个比赛。')
        self.assertEqual(self.reply('请开心地对我说一句“太好了！”','不应播放'),'太好了！')
    def test_insult(self):
        self.reply('你怎么这么笨啊','我不喜欢这个称呼。')
        self.assertEqual(self.chat.mind.data['emotion'],'生气')
        self.reply('对不起，我错了。','和好吧。')
        self.assertEqual(self.chat.mind.data['emotion'],'温柔')

if __name__=='__main__':unittest.main()
