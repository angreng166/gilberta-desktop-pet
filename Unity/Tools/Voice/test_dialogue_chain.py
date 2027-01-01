"""Conversation boundaries and timing decisions that need cross-module coverage."""
import io
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
import everyday_direction as ed
import performance as pf
from conversation import complete
from speech_contract import dialogue
from reply_variety import echoes

class ConversationChainTests(unittest.TestCase):
    def test_identity_and_negation(self):
        for u in ('你的回答真棒','你怎么老这么可爱','你是我最讨厌的人','我从来没有喜欢你',
                  '你不是笨蛋','我没说你是笨蛋','他骂你是笨蛋','你真是个笨蛋，逗你的'):
            self.assertEqual(ed.vocal_beats(u,['谢谢你啦。'],['愉快轻'],None),('愉快轻',),u)
        self.assertEqual(ed.reading('你这个蠢货')[0][0],'恼怒')
        self.assertEqual(ed.reading('你是我最喜欢的人')[0][0],'害羞')
        self.assertEqual(ed.reading('你的回答跑题了')[0][0],'道歉')
        self.assertEqual(ed.vocal_beats('再来一句，别跟刚才一样。',['你比想象中更有潜力哦！'],['无奈轻'],None),('认同强',))

    def test_choreography_stays_off_the_voice_channel(self):
        caption='第一套动作选伸展，配合表情放松变体。'
        self.assertEqual(dialogue('歇会儿吧。'+caption+'别急。'),'歇会儿吧。别急。')
        for text in ['他说：“'+caption+'”','这套动作选伸展，配合表情放松变体可以吗？','我喜欢这个动作和表情。']:
            self.assertEqual(dialogue(text),text)

    def test_a_reason_is_new_content(self):
        self.assertFalse(echoes('我最喜欢天空蓝，因为像晴天。',['我最喜欢天空蓝']))
        self.assertFalse(echoes('今天吃了热汤面，汤里还加了小葱。',['今天吃了热汤面']))
        self.assertTrue(echoes('我最喜欢天空蓝呀。',['我最喜欢天空蓝']))
        self.assertTrue(echoes('今天吃了热汤面，汤里还加了小葱。',['今天吃了热汤面','今天吃了热汤面汤里还加了小葱']))

    def test_recovery_is_not_a_pending_outcome(self):
        user='是我太紧张了，其实模拟的时候做对了大半！'
        line='原来你已经做得这么棒了呀，真为你开心。'
        self.assertTrue(ed.recovered(user,line))
        for q in ('好紧张，要是终于通过了该多好。','有点担心，其实只做对了两道。','我本来挺慌的，结果做对了，不过还是担心。','朋友考试前很紧张，不过通过了。'):
            self.assertFalse(ed.recovered(q,line),q)
        plan=ed.adjust(dict(phase=1,beat='安慰轻',pick=287),SimpleNamespace(user_text=user),
                       SimpleNamespace(text=line,length=5100),0,[])
        self.assertEqual((plan['pick'],plan['beat']),(148,'开心中'))

    def test_no_imaginary_senses(self):
        from reply_variety import Variety
        for text in ('现在能感觉到你的呼吸慢慢变轻了哦。','今天屏幕很安静。'):
            self.assertTrue(Variety('和我聊点轻松的吧。',[]).problem(text))
        self.assertFalse(Variety('我想随便聊聊。',[]).problem('聊着聊着我也觉得轻松了。'))
        self.assertFalse(ed._fit(147,'今天过得怎么样？','悄悄把心情调成了暖色。','平静中',5800,.93,1,False,0))

    def test_figures_of_speech(self):
        self.assertNotEqual(ed.decide('今天过得怎么样？','刚才悄悄把心情调成了暖色调。','平静轻',147,4600,[]),147)
        self.assertEqual(ed.decide('能替我保密吗？','我悄悄把这个秘密告诉你。','俏皮轻',147,4600,[]),147)
        self.assertFalse(ed.follow('晚安，明天见。','记得好好睡一觉','warn','强调轻',(38,31),41,3750))
        self.assertTrue(ed.follow('晚安，明天见。','记得按时交作业','warn','强调轻',(38,31),41,3750))

    def test_repeat_in_small_talk(self):
        from reply_variety import Variety
        q='今天过得怎么样？'
        history=[dict(role='user',content=q),dict(role='assistant',content='和你聊天让我很开心，能感觉到你的善意。')]
        v=Variety(q,history)
        self.assertTrue(v.problem('和你聊天让我很放松，能感觉到你的关心。'))
        self.assertFalse(v.problem('今天想给你讲个小故事。'))
        self.assertTrue(Variety('陪我聊点轻松的吧。',[]).problem('我现在正轻轻晃着身子陪你呢。'))
        self.assertFalse(Variety('你在做什么动作？',[]).problem('我现在正轻轻晃着身子陪你呢。'))
        self.assertNotEqual(ed.decide(q,'我今天过得挺不错。','平静中',6,4600,[6,150]),6)
        self.assertFalse(Variety('今天考试考得怎么样？',[]).daily)
        self.assertFalse(Variety('今天你的呼吸怎么样？',[]).daily)

    def test_no_made_up_system_work(self):
        from reply_variety import Variety
        for query in ('今天过得怎么样？','最近心情怎么样？'):
            v=Variety(query,[])
            for q in ('刚把后台风扇调低一点。','我刚处理完一堆数据。','刚整理完文件。','数据流都变得很温柔。'):
                self.assertTrue(v.problem(q))
            self.assertFalse(v.problem('今天有些期待，想听你说说最近的趣事。'))

    def test_reused_daily_sentence_frame(self):
        from reply_variety import Variety
        q='最近心情怎么样？'
        v=Variety(q,[dict(role='user',content=q),dict(role='assistant',content='今天心情像刚泡好的花茶一样香呢。正想着要不要给你讲讲云朵的趣事呀。')])
        self.assertTrue(v.problem('最近像刚晒过的被子一样暖烘烘的呀。正想着要不要给云朵起个新名字呢。'))
        self.assertTrue(v.problem('今天阳光暖洋洋的。'))
        self.assertFalse(v.problem('心里暖暖的，像晒过太阳的毛毯。'))

    def test_topics_in_repeat_small_talk(self):
        from reply_variety import Variety
        h=[dict(role='user',content='今天过得怎么样？'),dict(role='assistant',content='正等着和你聊天呢，要是能帮你解决个小问题该多好呀。')]
        for q in ('今天过得怎么样？','最近心情怎么样？'):
            v=Variety(q,h)
            for t in ('我正盼着能帮你分忧呢。','心情很不错，想快点陪你把小任务搞定。','在等管理员回来呢。'):
                self.assertTrue(v.problem(t))
            self.assertFalse(v.problem('今天想给自己挑一枚邮票。'))
        self.assertFalse(Variety('能帮我做两道题吗？',h).problem('我现在就可以帮你，先把题目发来。'))

    def test_paraphrased_interest_is_still_the_same(self):
        from reply_variety import Variety
        q='最近心情怎么样？'
        v=Variety(q,[dict(role='user',content=q),dict(role='assistant',content='最近想集齐一套春天主题的邮票呢。要是能有个新设计就更好了。')])
        self.assertTrue(v.problem('最近最期待的是收集到春天主题的新邮票呢。希望下次能亲手贴出一封完整的情书呀。'))
        self.assertFalse(v.problem('心情不错呀，今天忽然有点想听音乐了。'))
        self.assertFalse(Variety('你喜欢哪一套邮票，为什么？',[]).problem('最喜欢春天主题的邮票，因为小花画得很可爱。'))

    def test_neighboring_check_ins_share_their_history(self):
        from reply_variety import Variety
        past=[dict(role='user',content='今天过得怎么样？'),dict(role='assistant',content='今天觉得心里暖暖的，因为能和你聊天呀。刚才还悄悄许愿呢，希望你每天都开开心心的。')]
        v=Variety('最近心情怎么样？',past)
        self.assertEqual(v.prior,[past[1]['content']])
        self.assertTrue(v.problem('今天心里软乎乎的，因为能和你聊天呀。刚悄悄许愿希望你每天都开开心心的呢。'))
        self.assertTrue(v.problem('其实刚整理完桌面就想到你啦。'))
        self.assertFalse(v.problem('今天有点期待收到远方的明信片。'))
        self.assertFalse(Variety('请复述刚才的回答。',past).problem(past[1]['content']))

    def test_encoder_is_optional_and_scoped(self):
        from reply_variety import semantic_echo
        import numpy as np
        from unittest.mock import patch
        with patch('recall_local.encoder') as shared:
            msg='最近最想在窗边把自己的信件都读完。'
            prev=['今天希望能在窗台边读完所有收到的信。']
            shared.cache_info.return_value=SimpleNamespace(currsize=0)
            self.assertFalse(semantic_echo(msg,prev,{}))
            shared.assert_not_called()
            shared.cache_info.return_value=SimpleNamespace(currsize=1)
            shared.return_value.vector.return_value=np.array([1.,0.])
            self.assertTrue(semantic_echo(msg,prev,{}))
            shared.return_value.vector.side_effect=[np.array([0.,1.]),np.array([1.,0.])]
            self.assertFalse(semantic_echo(msg,prev,{}))

    def test_shared_day_topics_in_fallback(self):
        from reply_variety import Variety
        history=[dict(role='user',content='今天过得怎么样？'),dict(role='assistant',content='今天心里挺安静的，想给自己挑一枚好看的邮票。')]
        v=Variety('最近心情怎么样？',history)
        self.assertTrue(v.problem('今天心情很轻盈，正想着给下一封信挑张新邮票呢。'))
        self.assertNotIn('邮票',v.choose()[1])
        self.assertFalse(Variety('你准备挑什么样的邮票？',history).problem('想找张画着蒲公英的邮票。'))

    def test_list_retry(self):
        old='第一，先把关键词做成卡片。第二，跟同学互相提问。'
        new='第一，画一张知识地图。第二，限时做一套试卷。'
        def response(text):
            return io.StringIO(json.dumps({'choices':[{'message':{'content':text}}]}))
        ctx=[dict(role='user',content='怎么复习期末考试'),dict(role='assistant',content=old)]
        chat=SimpleNamespace(cancel=None,_context=lambda s:ctx,_unsafe=lambda s:False,
                             request=Mock(side_effect=[response(old),response(new)]))
        self.assertEqual(complete(chat,'再给我两个不同的方法。',2),new)
        self.assertEqual(chat.request.call_count,2)

    def test_frames_with_a_fixed_expression_still_count(self):
        original=ed._faces[:],pf.recent[:]
        self.addCleanup(lambda:ed._faces.__setitem__(slice(None),original[0]))
        self.addCleanup(lambda:pf.recent.__setitem__(slice(None),original[1]))
        ed._faces.clear()
        turn=SimpleNamespace(user_text='请照读')
        clip=SimpleNamespace(text='哎。好。',length=4320,reactions=[1])
        plan=dict(pick=223,voiceFace=1,expression=0,changeMs=1890,changePick=148,changeFace=60)
        first=plan.copy()
        ed.finish(plan,turn,clip,0,[152])
        self.assertEqual(plan,first)
        self.assertEqual(ed._faces,[0,60])
        self.assertEqual(pf.recent,[152,223,148])

    def test_demonstration_vs_agenda(self):
        self.assertEqual(ed.decide('教我一步步把这张纸折成船。','第一步对折，第二步把两个角往中间折，再把多出来的纸边向上翻过去。',
                                   '解释中',627,7600,[]),152)
        self.assertEqual(ed.decide('帮我把日程理一理。','明天的安排是上午去邮局寄信，下午去书店取书。','解释中',627,7600,[]),627)

    def test_interjection_with_different_bodies(self):
        from reaction_director import category
        from portrait_range import choose
        for cue,body,beat,want in [('哇','被你发现啦。','害羞轻','害羞'),('哎呀','谁还没点紧张啦？深呼吸。','安慰轻','安慰'),
                                   ('哎呀','我很伤心啊。','难过轻','失落'),('哎呀','我有点生气。','恼怒轻','微恼'),
                                   ('哇','真的吗？','惊讶中','意外')]:
            self.assertEqual(category(cue,'意外',body,beat),want)
        self.assertNotIn(choose('逗你的，我过关了。','逗你的？恭喜你过关啦！',99,'庆祝强','开心',15),(14,15))
