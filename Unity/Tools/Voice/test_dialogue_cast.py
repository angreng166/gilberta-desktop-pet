"""Chinese dialogue cue regressions; no Qwen server, voice model or Unity needed."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import performance as pf
import dialogue_cast as dc
from conversation import requested
from speech_contract import FACE_ID, FACE_NAMES, dialogue


class DialogueCastTests(unittest.TestCase):
    def setUp(self):
        self.saved=pf.recent[:]
        pf.recent.clear()

    def tearDown(self):
        pf.recent[:]=self.saved

    def choices(self,user,score=None):
        body=dict(grammar=pf.plan_context(user)[1],messages=[dict(content=user)])
        with patch.object(dc,'relevance',return_value=(score or {},{})):
            hint=dc.guide(body,user,[],[])
        return hint,body['grammar']

    def test_catalog(self):
        self.assertEqual(pf.SPEECH_IDS,set(dc.MOTIONS))
        self.assertFalse(set(dc.MOTIONS) & pf.IDLE_ONLY)
        self.assertEqual(set(FACE_ID.values()),set(dc.FACES))
        self.assertEqual(set(dc.FACES),{f for m in pf.groups for f in pf.portraits(m)})
        for m,(ids,_) in pf.groups.items():
            for f in pf.portraits(m):
                for k in ids:
                    self.assertEqual(pf.parse(m+'中'+pf._actions[k]+'·'+FACE_NAMES[f])[0][1:3],(k,f))

    def test_guess_and_contact_veto(self):
        for user,k in [('不想让你猜了',223),('不用再猜',223),('那接下来呢',289),
                       ('我不想收到广告',72),('说说接下来的工作',72)]:
            hint,grammar=self.choices(user,{k:.75})
            self.assertNotIn('"'+pf._actions[k]+'"',grammar,user)
        self.assertIsNone(self.choices('不要做动作，只动嘴')[0])

    def test_pending_is_not_celebration(self):
        for user in ('假设我通过了考试','我考上了吗？','我不是被录取了','如果我真的考上了就好了'):
            hint,grammar=self.choices(user,{222:.77})
            for k in (13,99,222):
                self.assertNotIn('"'+pf._actions[k]+'"',grammar,user)
            self.assertFalse(pf.outcome(user))
            self.assertNotIn(pf.nuance(user,'那就可以准备下一步了。','平静轻')[:2],('庆祝','激动'))
        self.assertEqual(pf.outcome('我终于通过了！'),'喜讯')

    def test_face_gates(self):
        for user,i in [('你别生气',7),('我不觉得好笑',35),('你不要闭眼',75)]:
            self.assertFalse(dc.allowed_face(i,user))
            self.assertNotIn('"'+FACE_NAMES[i]+'"',self.choices(user)[1])

    def test_speech_only(self):
        self.assertEqual(dialogue('米白卡纸显干净。双手平摊讲解·静思。淡蓝更温柔。'),'米白卡纸显干净。淡蓝更温柔。')
        self.assertEqual(dialogue('轻声凑近你耳边分享秘密·坏笑一。只有我们知道呀。'),'只有我们知道呀。')
        self.assertEqual(dialogue('明早见！向前挥手·微笑。'),'明早见！')
        self.assertEqual(dialogue('安东尼·高迪是谁？'),'安东尼·高迪是谁？')

    def test_listening(self):
        self.assertEqual(requested('我不是来要建议的，真的有点紧张。'),0)
        self.assertEqual(requested('我想听听你的建议'),3)
        self.assertEqual(requested('我原来不想听建议，不过现在给我三条建议'),3)

    def test_deferred_and_closing_wave(self):
        turn=SimpleNamespace(user_text='我回来了',beats=('问候中','问候中'),plans=[('问候中',40,61,1,False)],cue_hint={'primary':40})
        self.assertEqual(pf.resolve(turn,0,'问候中','欢迎回来！',540)['pick'],0)
        self.assertEqual(pf.resolve(turn,1,'问候中','慢慢坐下休息一会吧。',3500)['pick'],40)
        self.assertFalse(turn.deferred_wave)
        turn=SimpleNamespace(user_text='谢谢你陪我，明早见。',beats=('愉快轻','愉快轻'),plans=[('感谢轻',12,61,1,False),('愉快轻',616,61,1,False)],cue_hint={'primary':41})
        self.assertEqual(pf.resolve(turn,1,'愉快轻','明早见啦，祝你今晚睡个好觉～',2020)['pick'],41)

if __name__=='__main__':
    unittest.main()
