"""Offline chat regressions. Synthetic transcripts only, no local model required."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from companion import Chat, revised_plan, schedule_answer
from conversation import Messages, complete, image_followup


class OpenChatTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name)
        self.chat = Chat(self.path, None)
        self.chat.directed = False
        self.chat.vision = True
        self.chat.request = Mock(side_effect=AssertionError('Unexpected network access'))

    def pair(self, q, a, picture=None):
        self.chat._remember(q, a)
        self.chat.journal.append(q, a, self.chat.history, picture)

    def test_rescheduled_other_person(self):
        for change in ('小林的比赛改到周日下午。', '他们比赛改到周日上午。', '妹妹的比赛改成了周五。'):
            with self.subTest(change=change):
                rows = [dict(role='user',content=q) for q in ['我周二参加比赛。', change]]
                self.assertFalse(revised_plan(rows, '我比赛改到哪天？'))

    def test_rescheduled_companion_and_place(self):
        for change in ('改到周日下午三点，和小张去。', '改到周日下午三点，地点换到教室。', '改到周日下午三点，在咖啡馆见。'):
            with self.subTest(change=change):
                rows = [dict(role='user',content=q) for q in ['我周二和小林在图书馆见面。', change]]
                self.assertFalse(revised_plan(rows, '我和谁、在哪儿、几点见？'))

    def test_date_clock_and_multiple_fields(self):
        rows = [dict(role='user',content=q) for q in ['周二我要和小何见面。', '换成下周末下午3:30，地方照旧。']]
        fact = revised_plan(rows,'我和谁、几点见面？')
        self.assertIn('下周末下午3:30',fact)
        reply = '改到周日上午了。地点在图书馆。'
        self.assertEqual(schedule_answer('我周日上午去图书馆。','见面改到什么时候，地点是什么？',reply),reply)

    def test_keep_other_facts_during_updates(self):
        for q in ['我的小猫叫布丁。','我的小狗叫汤圆。','我的生日是五月三日。','以后叫我阿芸。','我的小猫改叫团子。']:
            list(self.chat.reply_stream(q))
        restored = Chat(self.path,None)
        for facts in (self.chat.history, restored.history):
            for value in ('汤圆','五月三日','阿芸','团子'):
                self.assertIn(value, str(facts))
            self.assertNotIn('布丁',str(facts))

        # Names and explicit likes are deliberately excluded from vector recall.
        self.assertEqual(restored.notes.name(),'阿芸')
        self.assertIn('汤圆',str(restored.recall.session))
        self.assertNotIn('布丁',str(restored.recall.session))

    def test_keep_simultaneous_likes(self):
        for q in ['我喜欢咖啡。','我喜欢红茶。','我喜欢跑步。']:
            list(self.chat.reply_stream(q))
        self.assertIn('咖啡',str(self.chat.history))
        self.assertIn('红茶',str(self.chat.history))

    def test_active_mapping_truncation_and_privacy(self):
        rows=[['问题'+str(i),'回答'+str(i)] for i in range(310)]
        rows[20]=[False,'错误问题']
        rows[21]=['密码是foo','知道了']
        self.chat.journal.path.write_text(json.dumps(dict(rows=rows,active=[5,21,22,50,50,309])),encoding='utf8')
        chat=Chat(self.path,None)
        self.assertEqual([m['content'] for m in chat.history[::2]],['问题22','问题50','问题309'])
        self.assertNotIn('foo',str(chat.journal.rows))

    def test_private_turns(self):
        # Synthetic examples for the spaced phone, email and token filters.
        for q in ('记住，我的手机号是138 0000 0000','记住，我的邮箱是demo@example.org','这个请不要保存，我的小猫叫灰灰', '记住，access_token：exampletoken'):
            with self.subTest(q=q):
                self.chat.notes.handle(q)
                self.pair(q,'好的')
                self.assertFalse(self.chat.notes.all() or self.chat.history or self.chat.journal.rows)

    def test_journal_failed_clear(self):
        self.pair('旧话题','原文')
        with patch('conversation.os.replace',side_effect=PermissionError('busy')):
            self.chat.journal.clear(self.chat)
        self.assertIn('失败',self.chat.journal.warning)
        self.assertEqual(self.chat.journal.rows,[('旧话题','原文')])
        self.assertIn('原文',str(self.chat.history))
        self.assertFalse(list(self.path.glob('chat-history*.tmp')))

    def test_image_followup_scope(self):
        self.pair('【图片】','这是一张画。',dict(kind='图片',jpeg='photo'))
        self.assertIsNotNone(image_followup(self.chat,'她的衣服是什么颜色？'))
        for q in ('我明天出门穿什么衣服？','我的眼镜丢了怎么办？','不用看图，明天穿什么颜色？','我最近头发掉得厉害。','不看照片的话你觉得我喜欢什么颜色？'):
            with self.subTest(q=q):
                self.assertIsNone(image_followup(self.chat,q))

    def test_new_image_does_not_inherit_old_question(self):
        self.pair('【图片】','蓝色。',dict(kind='图片',jpeg='blue'))
        self.pair('帮我看看图里有几个字？','五个。',dict(kind='追问图片',jpeg='blue'))
        self.chat.request=Mock(return_value=io.StringIO(json.dumps({'choices':[{'message':{'content':'这朵花真漂亮。'}}]})))
        complete(self.chat,'【图片】',attachment=dict(kind='图片',jpeg='flower'))
        self.assertNotIn('有几个字',str(self.chat.request.call_args.args[1]['messages']))

    def test_fallback_uses_last_occurrence(self):
        from reply_variety import _LINES, Variety
        previous = _LINES['greeting'][1]
        transcript=[]
        for line in (*previous,previous[0]):
            transcript.extend([dict(role='user',content='嗯嗯，接着来'),dict(role='assistant',content=line)])
        self.assertEqual(Variety('你好',transcript).choose('greeting')[1],previous[1])

    def test_explicitly_keep_companion(self):
        rows = [dict(role='user',content=q) for q in ['我周二和小林在图书馆见面。', '时间改到周五，地点不变。']]
        self.assertIn('小林',revised_plan(rows,'我和谁、几点见面？'))


class Prefill(unittest.TestCase):
    def test_answer_only_prefills_the_structural_prefix(self):
        from companion import _prefill_answer
        from semantic_menu import envelope
        g=envelope('root ::= "台词：" [一-鿿]+ "\\n表演：" plan\nplan ::= "示范"')
        data=dict(grammar=g,messages=[{'role':'user','content':'想聊聊'}])
        self.assertTrue(_prefill_answer(data))
        self.assertEqual(data['messages'][-1],dict(role='assistant',content='{"回答":"'))
        self.assertEqual(data['grammar'].splitlines()[1:],g.splitlines()[1:])
        self.assertIn(r'"\",\"表演\":\""',data['grammar'])
        self.assertFalse(_prefill_answer(data))
        # A real spoken literal must not be silently removed.
        data=dict(grammar=g.replace('回答\\":\\"','回答\\":\\"早安'),messages=[{'role':'user'}])
        self.assertFalse(_prefill_answer(data))

    def test_warm_template_support_and_privacy(self):
        class Reply:
            def __init__(self,content):self.content=content
            def __enter__(self):
                return io.StringIO(json.dumps({'choices':[{'message':{'content':self.content}}]}))
            def __exit__(self,*args):pass
        chat=Chat.__new__(Chat)
        chat.directed=True
        chat.proc=object()
        chat.history=[{'role':'user','content':'only-for-personal-chat'}]
        chat.request=Mock(side_effect=[Reply('好'),Reply('{"回答":"好"}')])
        chat._warm()
        self.assertFalse(chat._can_prefill)
        chat._warm()
        self.assertTrue(chat._can_prefill)
        self.assertNotIn('only-for-personal-chat',str(chat.request.call_args_list))

    def test_protect_spoken_content(self):
        from semantic_menu import spoken_and_cue
        def clean(x,q='鼓励我'):
            return spoken_and_cue('{"回答":"'+x+'","表演":""}',q)
        self.assertEqual(clean('神态选用温柔浅笑，轻声细语地对你说】别怕呀。'),'台词：别怕呀。')
        self.assertEqual(clean('神态选用温柔浅笑'),'台词：')
        self.assertEqual(clean('神态选用温柔浅笑','请复述原文'),'台词：神态选用温柔浅笑')
        self.assertEqual(clean('这个表情很适合你。'),'台词：这个表情很适合你。')

    def test_keep_compound_schedule_questions(self):
        from companion import _time_only
        self.assertTrue(_time_only('我说比赛改到哪天了？'))
        for q in ['见面改到什么时候，地点是什么？','改到周几，跟谁去？','比赛改到几点，还有多久？','改到周几了，顺便讲讲怎么准备']:
            self.assertFalse(_time_only(q))

if __name__ == '__main__':
    unittest.main()
