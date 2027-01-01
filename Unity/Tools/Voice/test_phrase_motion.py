"""Offline regressions for phrase scheduling. No model, audio device or history required."""
import unittest
import os
from types import SimpleNamespace
from unittest.mock import patch
import phrase_motion as pm

class PhraseSchedule(unittest.TestCase):
    def setUp(self):
        self.plan=dict(beat='解释轻',phase=1,pick=29,hold=False,loopLimit=1,anchorMs=0)
        self.turn=SimpleNamespace(user_text='请有条理地讲给我听。')
        text='先把信封在桌上放好。然后仔细对照名字地址。比如把山那边的村子写清楚。最后记得封口贴好邮票。你还有什么想问我的吗？'
        self.clip=SimpleNamespace(text=text,marks=[i*365 for i in range(len(pm.CHARS.findall(text)))],alignment='fa-zh',length=18300)
        settings=patch.dict(os.environ,{'GILBERTA_PHRASE_MOTION':'1'})
        settings.start()
        self.addCleanup(settings.stop)
    def choose(self):
        return pm.arrange(self.plan,self.turn,self.clip,0,[])[0]
    def test_speech_clock(self):
        original=self.plan.copy()
        updated=self.choose()
        self.assertEqual(self.plan,original)
        self.assertIn('extraGestures',updated)
        at=[updated['changeMs'],updated['finalMs']]+[v['ms'] for v in updated['extraGestures']]
        self.assertTrue(all(y-x>=3200 for x,y in zip(at,at[1:])))
        self.assertTrue(all(t<self.clip.length for t in at))
        self.assertIs(pm.arrange(updated,self.turn,self.clip,0,[])[0],updated)
    def test_preserved_prefix(self):
        self.plan.update(changePick=144,changeMs=3300,finalPick=25,finalMs=6650,finalFace=38)
        new=self.choose()
        self.assertTrue(new.get('extraGestures'))
        self.assertEqual({k:new[k] for k in self.plan},self.plan)
        self.assertGreaterEqual(new['extraGestures'][0]['ms'],self.plan['finalMs']+pm.RESERVE[25])
    def test_off_switch(self):
        with patch.dict(os.environ,{'GILBERTA_PHRASE_MOTION':'0'}):
            self.assertIs(self.choose(),self.plan)
    def test_invalid_timing(self):
        self.clip.marks[1]=0
        self.assertIs(self.choose(),self.plan)
    def test_duration(self):
        self.clip.length=2660
        self.assertIs(self.choose(),self.plan)
    def test_no_feasible_candidates(self):
        with patch('performance.compatible',return_value=False):
            self.assertIs(self.choose(),self.plan)
    def test_still(self):
        self.turn.user_text='不要做任何动作，听我说。'
        self.plan.update(changePick=144,finalPick=25,extraGestures=[dict(ms=9500,pick=31)])
        result=self.choose()
        self.assertEqual(result['pick'],0)
        self.assertNotIn('extraGestures',result)
        self.assertNotIn('changePick',result)
    def test_quoted_words(self):
        self.turn.user_text='请原样复述下面的话。'
        self.assertIs(self.choose(),self.plan)
    def test_intent(self):
        from dialogue_intent import explicit_request
        self.assertIsNone(explicit_request('我给同学讲了一个自己写的小故事，大家都笑啦！老师还让我明天上台再讲一次。'))
        self.assertEqual(explicit_request('我给同学讲了一个故事，你也来讲个故事吧。'),'story')
        self.assertEqual(explicit_request('给我讲个笑话吧。'),'joke')
    def test_spoken_only(self):
        from speech_contract import dialogue
        self.assertEqual(dialogue('你好。选表演·愉快、微笑表情浅笑→日常待机。明天见。'),'你好。明天见。')
        self.assertEqual(dialogue('我看过《表演·静思》。'),'我看过《表演·静思》。')

