"""Regression cases for phrase-level motion, without a model or microphone."""
import os
import tempfile
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

import companion
import conversation
import phrase_motion as pm
import word_alignment


class WordPlacement(unittest.TestCase):
    def setUp(self):
        switch=patch.dict(os.environ,{'GILBERTA_PHRASE_MOTION':'1'})
        switch.start()
        self.addCleanup(switch.stop)
        self.prompt='用一句话描述沿途的景色，从清晨一直说到深夜。'
        self.answer=('咱们一起出发吧，清晨阳光洒满路边的青草地，'
                     '傍晚晚霞染红山脚的小村庄，最后月光温柔地笼罩着远方的白塔。')
        self.original=dict(pick=608,phase=2,beat='愉快轻',expression=61,
                           voiceFace=62,hold=False,loopLimit=1,leadMs=0)

    def clip(self,text=None,step=270):
        text=text or self.answer
        n=len(pm.CHARS.findall(text))
        return NS(text=text,marks=list(range(0,n*step,step)),length=n*step,
                  alignment='fa-zh',reactions=False)

    def plan(self,c=None,user=None,first=None,**kwargs):
        return pm.arrange(first or self.original,NS(user_text=user or self.prompt,**kwargs),
                          c or self.clip(),0,[])[0]

    def test_passive_opening_with_long_scene(self):
        c=self.clip()
        r=self.plan(c)
        self.assertEqual(r['phase'],1)
        self.assertEqual(r['pick'],148)
        self.assertEqual(self.original['phase'],2)
        self.assertEqual(self.original['pick'],608)
        words=[r['changeAnchorMs'],r['finalAnchorMs'],r['extraGestures'][0]['anchorMs']]
        for t in words:self.assertIn(t,c.marks)
        self.assertEqual(words[-1],self.stamp(c,'月光'))
        begins=[r['changeMs'],r['finalMs'],r['extraGestures'][0]['ms']]
        for t,u in zip(begins,words):self.assertLessEqual(t,u)
        self.assertTrue(all(b-a>=3200 for a,b in zip(begins,begins[1:])))
        self.assertGreaterEqual(c.length-begins[-1],2500)

    def stamp(self,c,word):
        return c.marks[len(pm.CHARS.findall(c.text.split(word)[0]))]

    def test_held_contact_never_replaces_a_protected_pose(self):
        for k in (59,117,136,178,287):
            first=dict(self.original,pick=k)
            self.assertEqual(self.plan(first=first),first)

    def test_explicit_request_has_priority(self):
        for prefix in ['请背手，','你先站着，','照着读，','手放在背后，','摇头，','不要点头，']:
            self.assertEqual(self.plan(user=prefix+self.prompt),self.original,prefix)
        self.assertEqual(self.plan(user='不要做任何动作，'+self.prompt)['pick'],0)

    def test_unreliable_marks_keep_original(self):
        for mode in ('estimate','none','repeated','off_end','bad_length'):
            c=self.clip()
            if mode=='repeated':c.marks[2]=c.marks[1]
            elif mode=='off_end':c.marks[-1]=c.length
            elif mode=='bad_length':c.marks.pop()
            else:c.alignment=mode
            self.assertEqual(self.plan(c),self.original)

    def test_respect_short_reply_narration_and_mood(self):
        self.assertEqual(self.plan(self.clip(step=120)),self.original)
        self.assertEqual(self.plan(narration='story'),self.original)
        self.assertEqual(self.plan(self.clip(self.answer.replace('咱们一起出发吧','不行，这回不去了'))),self.original)
        self.assertEqual(self.plan(first=dict(self.original,anchorMs=1100))['pick'],608)
        self.assertEqual(self.plan(first=dict(self.original,reaction=True))['pick'],608)

    def test_follow_only_for_contiguous_segments(self):
        first=dict(self.original,pick=29,phase=1)
        c=self.clip('好呀。')
        self.assertTrue(self.plan(c,first=first,plans=[1,2])['speechContinues'])
        self.assertFalse(self.plan(c,first=first,plans=[1]).get('speechContinues'))
        self.assertFalse(self.plan(c,plans=[1,2]).get('speechContinues'))

    def test_single_semantic_sentence_and_limits(self):
        t=NS()
        self.assertTrue(conversation.continuous_sentence(self.answer,'中文',t))
        for ans in (self.answer.replace('，','。',1),self.answer*2,'好呀，我来。',self.answer.replace('，',''),
                    '“'+self.answer+'”',self.answer.replace('，','；',1)):
            self.assertFalse(conversation.continuous_sentence(ans,'中文',t))
        self.assertFalse(conversation.continuous_sentence(self.answer,'英文',t))
        self.assertFalse(conversation.continuous_sentence(self.answer,'中文',NS(narration='a')))

    def test_silence_switch_does_not_touch_proposals(self):
        with patch.dict(os.environ,{'GILBERTA_PHRASE_MOTION':'0'}):
            self.assertIs(self.plan(),self.original)

    def test_long_audio_budget_is_bounded(self):
        with patch.object(word_alignment,'align',return_value=None) as fake:
            fa=word_alignment.MandarinTimeline()
            fa.align([0.]*1000,1000,'你好呀','中文')
            self.assertEqual(fake.call_args.kwargs['budget'],.24)
            fa.align([0.]*14800,1000,self.answer,'中文')
            self.assertGreater(fake.call_args.kwargs['budget'],.43)
            self.assertLessEqual(fake.call_args.kwargs['budget'],.82)

    def test_question_can_be_playful_or_worried(self):
        with tempfile.TemporaryDirectory() as folder:
            mind=companion.Mind(folder)
            mind.observe('画在明信片上会不会很有意思？')
            self.assertNotEqual(mind.data['emotion'],'担心')
            mind.observe('我有点紧张，会不会翻船？')
            self.assertEqual(mind.data['emotion'],'担心')



    def test_look_at_a_scene_not_opinion(self):
        line=('你看那片湖面，微风轻轻拂过岸边的树梢，'
              '最后夕阳落在湖心那条小船的甲板上。')
        c=self.clip(line)
        answer=self.plan(c)
        self.assertEqual(answer['phase'],1)
        self.assertEqual(answer['pick'],144)
        self.assertEqual(answer['anchorMs'],self.stamp(c,'片湖面'))
        self.assertTrue(answer['changePick'])
        for intro in ('你看这样行吗？','你看那是不是我说的？','我觉得这样挺好，','你看不懂吗？'):
            self.assertEqual(self.plan(self.clip(intro+line[7:])),self.original)
        self.assertEqual(self.plan(c,user='背手说说那里的风景。'),self.original)
        self.assertEqual(self.plan(c,user='你看那边风景怎么样？请不要做任何动作。')['pick'],0)

    def test_early_word_preserves_reach_and_does_not_move_speech(self):
        first=dict(self.original,phase=1,beat='安慰轻',pick=287,changePick=208,
                   changeMs=4040,changeAnchorMs=4270,changeHold=False,changeBeat='认同中')
        c=self.clip('忘词没有关系，你明天一定能从容应对。',step=425)
        c.length=7410
        marks=list(c.marks)
        chosen=self.plan(c,first=first)
        self.assertEqual(chosen['changeAnchorMs'],4270)
        self.assertGreaterEqual(chosen['changeMs'],3620)
        self.assertLessEqual(chosen['changeMs'],3910)
        self.assertEqual(c.marks,marks)
        self.assertEqual(first['changeMs'],4040)


    def test_spontaneous_congrats_can_move_during_speech(self):
        t='恭喜你完成比赛，现在想不想出去散个步呀？其实刚才路过花园时看到樱花开了。'
        c=self.clip(t,258);old=list(c.marks)
        p=self.plan(c,'终于比完赛了，现在干什么呢？')
        self.assertEqual((p['phase'],p['pick']),(1,148))
        self.assertEqual(p['changeBeat'],'好奇轻')
        self.assertIn(p['finalPick'],[29,31,144])
        self.assertEqual(p['finalAnchorMs'],old[len(pm.CHARS.findall(t.split('路过')[0]))])
        self.assertEqual(c.marks,old)
        self.assertEqual(self.original['phase'],2)

    def test_reserved_after_pose_is_not_recast(self):
        c=self.clip('祝贺你通过考试，现在想不想去喝杯茶呢？其实我路过花园时看到樱花开了。')
        for k in [12,59,117,287,289,627]:
            orig=dict(self.original,pick=k)
            self.assertEqual(self.plan(c,'终于通过考试了。',orig),orig)
        for user in ('恭喜我以后请背手','要用点头来回应','我想让你叉腰','请用手背在身后那一招'):
            self.assertEqual(self.plan(c,user),self.original)

    def test_daily_followup_points_to_verb_and_keeps_clock(self):
        c=self.clip('等放假的时候我们再约个日子吧。下次带上你的相机和新的画册一起去。',228)
        original=dict(self.original,pick=6,phase=1,anchorMs=1170)
        r=self.plan(c,'放假以后去哪呢？',original)
        self.assertEqual(r['anchorMs'],1170)
        self.assertIn(r['changePick'],(29,31,144))
        self.assertEqual(r['changeAnchorMs'],c.marks[len(pm.CHARS.findall(c.text.split('带上')[0]))])
        self.assertLessEqual(r['changeMs'],r['changeAnchorMs'])
        self.assertNotIn('finalPick',r)
        self.assertEqual(original['anchorMs'],1170)

    def test_daily_rejects_uncertain_marks(self):
        for mode in ('estimate','none','fa-zh','cue+speech'):
            c=self.clip('恭喜你完成比赛，现在想不想出去散个步呀？其实刚才路过花园时看到樱花开了。')
            c.alignment=mode
            if mode=='fa-zh':c.marks[3]=c.marks[2]
            if mode=='cue+speech':c.marks.pop()
            self.assertEqual(self.plan(c,'今天比赛终于结束啦。'),self.original)

    def test_daily_does_not_fill_an_unrelated_pause(self):
        for text in ('恭喜你完成比赛，现在想不想出去散个步呀？那先让我把手头的事情放一下。',
                     '恭喜你完成比赛，现在想不想出去散个步呀？刚才没有看到樱花开放的样子。',
                     '恭喜你完成比赛，现在想不想出去散个步呀？“路过樱花树时请停一停”。'):
            self.assertEqual(self.plan(self.clip(text),'今天比赛终于结束啦。'),self.original)

    def test_daily_does_not_steal_reaction_or_portrait(self):
        c=self.clip('祝贺你通过考试，现在想不想去喝杯茶呢？其实我路过花园时看到樱花开了。')
        for flags in (dict(reaction=True),dict(leadMs=220),dict(portraitCues=[dict(ms=2250,face=54)]),
                      dict(quiet=True),dict(changeMs=2720,changeFace=12),dict(anchorMs=2210)):
            orig=dict(self.original,**flags)
            self.assertEqual(self.plan(c,'好开心。',orig),orig)
        self.assertEqual(self.plan(c,'好开心。',narration='故事'),self.original)

    def test_real_goodbye_keeps_the_wrist_on_the_goodbye(self):
        c=self.clip('能一起度过周末我真的好高兴呢！回去的时候慢慢走，明天见啦～',210)
        r=self.plan(c,'今天真开心，我先回家啦。')
        self.assertEqual((r['pick'],r['changePick']),(148,41))
        self.assertEqual(r['changeAnchorMs'],c.marks[len(pm.CHARS.findall(c.text.split('明天见')[0]))])
        self.assertLessEqual(r['changeMs'],c.length-2700)
        for user in ('明天见是什么意思？','晚安怎么说','我今天还不回家呢','我们继续聊下去吧'):
            self.assertEqual(self.plan(c,user),self.original)
        c=self.clip('这件事我还没有告诉你，明天见面的时候让我当面跟你说吧。')
        self.assertEqual(self.plan(c,'我先回家了。'),self.original)

    def test_enjoy_then_offer_preserves_the_real_turn(self):
        c=self.clip('这幅画真漂亮呀！颜料一点点化开就像云朵。快把这幅画收好留作纪念吧。',208)
        r=self.plan(c,'这是我周末画的画，够不够好看？')
        self.assertEqual(r['pick'],6)
        self.assertIn(r['changePick'],(29,31,144))
        self.assertEqual(r['changeAnchorMs'],c.marks[len(pm.CHARS.findall(c.text.split('收好')[0]))])
        self.assertNotIn('finalPick',r)
        c=self.clip('这幅画真漂亮呀！颜料一点点化开就像云朵。下次不要把这幅画带上啦。',208)
        self.assertEqual(self.plan(c,'我周末画了幅画'),self.original)

    def test_spoken_question_prepares_for_the_word_not_the_filler(self):
        text='恭喜熬过考试，现在想不想去操场走走透透气？其实刚才路过树荫时还发现几片叶子落下来呢。'
        c=self.clip(text)
        c.length=8940
        c.marks=[0,280,500,680,900,1320,1660,2340,2520,2640,2800,2920,3100,3280,3380,3500,
                 3680,3900,4380,4440,4800,5400,5580,5720,5860,6000,6240,6520,6970,7120,7240,
                 7380,7540,7700,7920,8200,8420,8540,8780]
        r=self.plan(c,'终于考完了！')
        self.assertEqual([r['pick'],r['changePick'],r['finalPick']],[148,144,31])
        self.assertEqual((r['changeAnchorMs'],r['finalAnchorMs']),(2520,5720))
        self.assertTrue(350<=2520-r['changeMs']<=475)
        self.assertGreaterEqual(r['finalMs']-r['changeMs'],pm.RESERVE[144])
        self.assertEqual(r['changeBeat'],'好奇轻')
        self.assertEqual(r['finalBeat'],'愉快轻')

    def test_reports_and_requests(self):
        from dialogue_intent import explicit_request
        self.assertFalse(explicit_request('我做的桌宠终于能讲完一个故事啦！你猜我最开心的是什么？'))
        self.assertTrue(explicit_request('请给我讲一个故事'))
        self.assertTrue(explicit_request('她已经讲完了一个故事，你再给我讲个故事吧'))

    def test_quiet_mention_does_not_stop_explanation(self):
        self.assertFalse(pm._quiet_request('什么时候该笑，什么时候该安静下来，我该怎么解释？'))
        self.assertTrue(pm._quiet_request('什么时候该安静？你先安静一下'))
        self.assertTrue(pm._quiet_request('安静陪我坐一会'))

    def test_onset_is_once_and_bounded(self):
        from reaction_director import _onset_lead
        q=dict(phase=1,reaction=True,anchorMs=100,pick=59,leadMs=20)
        self.assertEqual(_onset_lead(q,0),190)
        self.assertEqual(_onset_lead(q,1),20)
        for d in [dict(changeMs=590),dict(phase=2),dict(pick=124),dict(anchorMs=850),dict(reaction=False)]:
            self.assertEqual(_onset_lead(dict(q,**d),0),20)

    def test_celebration_respects_deliberate_pause(self):
        c=self.clip('真的吗？这可是太棒的大好消息了！',180)
        q=dict(self.original,pick=222,beat='庆祝强')
        r=self.plan(c,'我的展示通过了！',q)
        self.assertEqual((r['phase'],r['anchorMs']),(1,1080))
        self.assertEqual(self.plan(c,'等说完之后再庆祝',q)['phase'],2)

if __name__=='__main__':
    unittest.main()

