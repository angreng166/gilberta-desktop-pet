"""Offline conversation regressions, including two identical model generations."""
import io
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock

from companion import Chat
from conversation import complete,requested
from dialogue_intent import conversational_intent,directed_jab,norm,prior_answers
from reply_variety import Variety,echoes,fixed_reply


def pair(q,a):
    return [dict(role='user',content=q),dict(role='assistant',content=a)]


class VarietyTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.chat=Chat(Path(tmp.name),None)
        self.chat.turn=SimpleNamespace(beats=())
        self.chat.request=Mock(side_effect=AssertionError('network request'))

    def reply(self,q,*raw):
        replies=iter(raw)
        def gen(*args):
            self.chat.beat='坏笑中'
            self.chat.plans=[('坏笑中',139,61,1,False)]
            self.chat.accents=['旧词']
            self.chat._accepted_cast=(tuple(self.chat.plans),'old')
            reply=next(replies)
            if isinstance(reply,Exception):raise reply
            return reply
        self.chat._answer=Mock(side_effect=gen)
        return ''.join(x for _,x in self.chat._spoken(q,'中文'))

    def test_middle_end_and_short(self):
        old=['我愿意听你说说最让你烦恼的事情慢慢来不用急']
        for x in ['今天就先这样吧。最让你烦恼的事情，慢慢来不用急。','你说说最让你烦恼的事情。',
                  '我愿意听你说说最让你烦恼的事情。','我想听你说说最让你烦恼的事情，慢慢来，不用急。']:
            self.assertTrue(echoes(x,old))
        self.assertTrue(echoes('好呀！',['好呀']))
        self.assertFalse(echoes('我愿意听你说说，现在有什么好消息？',old))

    def test_rephrasing_uses_prior_turns_beyond_adjacent(self):
        history=pair('你个大笨蛋','我有点生气了。')+pair('几点了','不知道。')*15
        self.assertEqual(prior_answers(history,'你这个笨蛋'),['我有点生气了。'])
        self.assertTrue(Variety('你这个笨蛋',history).problem('我有点生气了！'))
        for x in ('我真笨','你说我笨吗','他骂你蠢货','“你个大笨蛋”是什么意思','你最讨厌什么'):
            self.assertFalse(directed_jab(x),x)

    def test_wrong_speaker_and_failed_retry_drop_cast(self):
        self.chat.turn.model_picks=('old',)
        self.chat.turn.requested_faces=('old',)
        self.chat.turn.cue_hint='old'
        wrong='你怎么又说自己啦？明明这么努力了。'
        a=self.reply('你个大笨蛋',wrong,wrong)
        self.assertNotIn('自己',a)
        self.assertEqual(self.chat._answer.call_count,2)
        self.assertEqual(self.chat._accepted_cast,((),None))
        self.assertFalse(self.chat.turn.model_picks or self.chat.turn.requested_faces or self.chat.turn.cue_hint)
        self.assertFalse(self.chat.turn.plans or self.chat.turn.accents)
        self.assertIn(self.chat.turn.beats[0][:2],('恼怒','严肃','生气','难过'))
        b=self.reply('你这个笨蛋',a,a)
        self.assertNotEqual(norm(a),norm(b))
        self.assertEqual(self.chat.history[-1]['content'],b)

    def test_one_retry_commits_only_accepted_text(self):
        old='行呀，那你想怎么安排今天剩下的时间？'
        self.chat.history=pair('我就不',old)
        new='那我先不出主意了，听你的。'
        self.assertEqual(self.reply('我偏不',old,new),new)
        self.assertEqual(self.chat._answer.call_count,2)
        self.assertEqual(len(self.chat.history),4)
        self.assertTrue(self.chat.turn.model_picks)

    def test_short_refusal_chain(self):
        line='那好呀，咱们待在这儿休息一会儿吧。'
        rows=[]
        for text in ('我就不','我偏不','我才不要','就不嘛','不要','不干','我不想'):
            self.assertEqual(conversational_intent(text),'decline')
            out=self.reply(text,line,line)
            self.assertNotIn(norm(out),rows)
            rows.append(norm(out))

    def test_timeout_during_retry(self):
        old='这件事还是留给你自己决定吧。'
        self.chat.history=pair('我偏不',old)
        out=self.reply('我就不',old,TimeoutError())
        self.assertNotEqual(old,out)
        self.assertFalse(self.chat.turn.model_picks or self.chat.turn.accents)
        self.assertEqual(self.chat._answer.call_count,2)

    def test_approval_is_not_a_preference_entry(self):
        p='我特别喜欢你认真看着我说话的样子。'
        self.assertIsNone(self.chat.notes.handle(p))
        self.assertFalse(self.chat.notes.all())
        self.assertIn('记住',self.chat.notes.handle('我特别喜欢蓝色'))
        self.assertEqual(self.chat.notes.all()[0].content,'我特别喜欢蓝色')

    def test_specific_item(self):
        old='我最讨厌那些乱糟糟的邮件啦！它们总是堆在一起。'
        self.chat.history=pair('你平时最讨厌什么东西？',old)
        out=self.reply('我问的是具体的物品呀，举一个吧。',old,old)
        self.assertNotIn('邮件',out)
        self.assertRegex(out,'钢笔|胶带|橡皮')

    def test_encore_scoped_to_last_request(self):
        hist=pair('我不是要复习计划，就想让你鼓励一下我。','别担心，我相信你能行！')
        v=Variety('再来一句，别跟刚才一样。',hist)
        self.chat._role('再来一句，别跟刚才一样。')
        self.assertNotIn('原话',self.chat.guide)
        self.assertTrue(v.cheer)
        self.assertTrue(v.problem(hist[-1]['content']))
        hist+=pair('再来一句','加油呀，别紧张。')
        self.assertTrue(Variety('我就不',hist).problem('好好休息吧，我支持你！'))
        hist+=pair('我就不','好呀。')
        self.assertFalse(Variety('再来一句',hist).cheer)
        self.assertTrue(Variety('别再给我打气了',hist).problem('加油呀，我相信你！'))

    def test_literal_and_factual_replies(self):
        for text in ('把这句话翻译成法语','把刚才的话再说一遍','请复述上一句','你还记得我名字吗','法国的首都在哪里'):
            self.assertTrue(fixed_reply(text))
            line='上次的内容是巴黎。'
            self.chat.history=pair(text,line)
            self.assertEqual(self.reply(text,line),line)
        for _ in range(2):
            self.assertEqual(self.reply('请说一句“我知道啦。”'),'我知道啦。')
            self.assertFalse(self.chat._answer.called)

    def test_direct_greeting(self):
        self.chat.notes.greet=lambda:'我在呢，今天过得怎么样？'
        first=self.reply('你好')
        self.chat.history+=pair('我先忙啦','好呀。')
        self.assertNotEqual(self.reply('你好'),first)
        self.assertFalse(self.chat._answer.called)

    def test_daily_repeat_has_no_second_model_pass(self):
        q='今天过得怎么样？'
        old='今天心情很好，正等着和你聊天呢。'
        self.chat.history=pair(q,old)
        answer=self.reply(q,old)
        self.assertEqual(self.chat._answer.call_count,1)
        self.assertNotEqual(answer,old)
        self.assertNotIn('等着和你',answer)
        self.assertNotEqual(self.chat.beat,'坏笑中')

    def test_other_methods_count(self):
        q='你可以给我两个别的办法吗？'
        self.assertEqual(requested(q),2)
        line='第一，画一张图。第二，做成卡片。第三，和同学讨论。'
        payload={'choices':[{'message':{'content':line}}]}
        self.chat.request=Mock(return_value=io.StringIO(json.dumps(payload)))
        self.assertEqual(complete(self.chat,q,2),'第一，画一张图。第二，做成卡片。')


if __name__=='__main__':
    unittest.main()
