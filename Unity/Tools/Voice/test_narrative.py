"""Boundaries for narration, explicit requests and in-memory images."""
from types import SimpleNamespace
import unittest
import tempfile
from pathlib import Path
from companion import Chat
from conversation import image_followup
from dialogue_intent import creative_request, mention_count, new_events, continuation_conflict
from phrase_direction import arrange, local_plan, group_lines
from speech_contract import FACE_ID
from performance import SPEECH_IDS,active_scene
from audio_director import Turn

def history(*pairs):
    return [dict(role=r,content=s) for pair in pairs for r,s in zip(('user','assistant'),pair)]

class TestStories(unittest.TestCase):
    def test_speaker(self):
        for s in ('请讲个短笑话','麻烦讲一则笑话','讲个段子'):
            self.assertEqual(creative_request(s),('joke','new'))
            self.assertNotEqual((active_scene(s) or [0])[0],616)
        self.assertIsNone(creative_request('我给你讲个笑话'))
        self.assertIsNone(creative_request('别给我讲故事'))
    def test_follow(self):
        h=history(('讲个睡前故事','小猫找到了家。'))
        self.assertEqual(creative_request('接着讲，她后来去了哪里？',h),('story','continue'))
        self.assertEqual(creative_request('再来一个',h),('story','new'))
        self.assertEqual(creative_request('把刚才的故事再讲一遍',h),('story','repeat'))
        self.assertIsNone(creative_request('继续讲解题目',h))
    def test_remove_prefix(self):
        self.assertEqual(new_events('小猫醒了。它打开了门。。妈妈站在外面。','小猫醒了。它打开了门。'),'妈妈站在外面。')
        self.assertTrue(continuation_conflict('它推开了房门。','它没推开那扇门。'))
    def test_counts(self):
        h=history(('我喜欢你','我喜欢你'),('我喜欢你！','我喜欢你'),('我说过几次我喜欢你？','两次'))
        self.assertIn('两次',mention_count(h,'我说过几次我喜欢你？'))
        self.assertIsNone(mention_count(h,'你说过几次我喜欢你'))
    def test_reused_photo(self):
        with tempfile.TemporaryDirectory() as tmp:
            chat=Chat(Path(tmp),None)
            q,a='【图片】这是谁','有一个戴眼镜的人。'
            chat._remember(q,a)
            chat.journal.append(q,a,chat.history,dict(kind='图片',jpeg='local-test-payload'))
            self.assertTrue(image_followup(chat,'他戴着什么眼镜？')['follow'])
            self.assertIsNone(image_followup(chat,'我喜欢你'))
            self.assertIsNone(image_followup(chat,'我的背景知识'))
            self.assertNotIn('local-test-payload',chat.journal.path.read_text(encoding='utf8'))
            chat.journal.clear(chat)
            self.assertIsNone(image_followup(chat,'图上有什么'))
    def test_continuous_screen_not_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            chat=Chat(Path(tmp),None)
            chat._remember('看屏幕','画面')
            chat.journal.append('看屏幕','画面',chat.history,dict(kind='屏幕',jpeg='temporary'))
            self.assertIsNone(image_followup(chat,'图上有什么'))
    def test_narrative(self):
        s='很久以前，小熊想去看海。忽然一阵风吹走了帽子。它特别担心，着急地跑回家。小狐狸笑了起来，悄悄把帽子递给了它。它终于安心地睡着了。'
        t=Turn(1,True);t.user_text='睡前故事';t.narration='story';t.bedtime=True
        parts=arrange(t,[('平静',s)])
        self.assertEqual(''.join(x for _,x in parts),s)
        self.assertEqual(len(t.plans),5)
        self.assertEqual(t.beats,('平静轻','惊讶轻','担忧轻','愉快轻','困倦轻'))
        for i,(emo,line) in enumerate(parts):
            p=local_plan(t,i,SimpleNamespace(text=line,length=4050),[],t.beats[i])
            self.assertIn(p['pick'],SPEECH_IDS)
            self.assertIn(p['expression'],FACE_ID.values())
        t.user_text='不要做动作'
        self.assertIsNone(local_plan(t,0,SimpleNamespace(text=s,length=6200),[],t.beats[0]))
    def test_uneven_breath(self):
        s='快看！“那是什么呀？”她问道。'+'小松鼠找到了花生，'*9+'最后它终于回家了。'
        lines=group_lines(s,'story')
        self.assertEqual(''.join(lines),s)
        self.assertLessEqual(max(map(len,lines)),46)
    def test_extend_only_missing(self):
        t=Turn(1,True);t.user_text='说三点';t.beats=('解释中',)
        first=('解释中',24,38,1,True);t.plans=[first]
        parts=arrange(t,[('平静','首先整理桌面。'),('平静','第二，检查明天的课本。'),('平静','第三，早点休息。')])
        self.assertEqual(t.plans[0],first)
        self.assertEqual(len(t.plans),len(parts))
        self.assertEqual(len(t.beats),len(parts))
