"""Contracts for the semantic layer, independent of player timing."""
import re
import unittest
from unittest.mock import patch

import performance as p
import semantic_match as sem
import semantic_stance as stance
from semantic_cards import MOTIONS, FACES
from semantic_labels import INTENT, NUANCE, decode, encode
from semantic_menu import envelope, spoken_and_cue
from speech_contract import FACE_NAMES, FACE_ID, dialogue


class SemanticDirection(unittest.TestCase):
    def test_no_missing_or_extra_assets(self):
        for group, library, tags, notes in ((p.SPEECH_IDS, MOTIONS, INTENT, stance.PURPOSE),
                                              (set(FACE_ID.values()), FACES, NUANCE, stance.TONE)):
            for pool in (library, tags, notes):
                self.assertSetEqual(set(group), set(pool))
            for item, reading in library.items():
                self.assertTrue(reading.meaning and reading.counter and notes[item])
                self.assertEqual(len(set(reading.examples)), 3)
                self.assertTrue(all(mood in p.groups for mood in reading.moods))
        self.assertFalse(p.IDLE_ONLY.intersection(INTENT))
        self.assertFalse({10, 11}.intersection(NUANCE))

    def test_round_trip_including_mood_collisions(self):
        used_m=set()
        used_f=set()
        for mood, (moves, _) in p.groups.items():
            for key in moves+[0]:
                for f in p.portraits(mood):
                    orig=f'{mood}中{p._actions[key]}·{FACE_NAMES[f]}'
                    plan=f'{mood}中{INTENT.get(key,"静听")}·{NUANCE[f]}'
                    self.assertEqual(decode(plan), orig)
                    self.assertEqual(p.parse(decode(plan)), [(mood+'中',key,f,1,False)])
                    rule=f'plan ::= "{mood}" [轻中强] ("{p._actions[key]}") "·" ("{FACE_NAMES[f]}")'
                    alias=f'plan ::= "{mood}" [轻中强] ("{INTENT.get(key,"静听")}") "·" ("{NUANCE[f]}")'
                    self.assertEqual(encode(rule), alias)
                    used_m.add(key)
                    used_f.add(f)
        self.assertSetEqual(used_m, set(INTENT)|{0})
        self.assertSetEqual(used_f, set(NUANCE))

    def test_speech_isolation_and_partial_tokens(self):
        line='玛丽·安说：“我选 B。”'
        a='问候轻招呼挥别·温柔浅笑'
        b='好奇中好奇猜测·好奇追问'
        head='{"回答":"'+line
        tail='","表演":"'+a+'/'+b+'"}'
        value=spoken_and_cue(head+tail)
        self.assertEqual(value.splitlines()[0], '台词：'+line)
        self.assertEqual([x[1:3] for x in p.parse(value.split('表演：')[-1])], [(41,60),(223,47)])
        for index in range(len(tail)):
            self.assertEqual(spoken_and_cue(head+tail[:index]), '台词：'+line)
        self.assertEqual(spoken_and_cue('台词：你好。'), '台词：你好。')
        self.assertEqual(dialogue(line), line)
        self.assertEqual(dialogue('我看过《表演·静思》。'), '我看过《表演·静思》。')

    def test_joint_names_and_strong_expressions(self):
        from semantic_labels import first_rule
        import portrait_range as pr
        self.assertFalse(set(INTENT.values()) & set(NUANCE.values()))
        self.assertNotIn('静听', NUANCE.values())
        for mood, (moves, _) in p.groups.items():
            for key in moves+[0]:
                for face in p.portraits(mood):
                    hint=dict(options={mood:([key],[face])},primary=key,nuance=face)
                    rule=first_rule(hint)
                    if not pr._compatible(face,key):
                        self.assertEqual(rule,'')
                        continue
                    self.assertIn('"'+NUANCE[face]+'"',rule)
                    self.assertIn('"'+INTENT.get(key,'静听')+'"',rule)
                    self.assertIn('"'+mood+'" '+('[中强]' if face in pr._INTENSE else '[轻中强]'),rule)
                    fields=[INTENT.get(key,'静听'),NUANCE[face]]
                    for names in [fields,fields[::-1]]:
                        self.assertEqual(p.parse(decode('·'.join(names+[mood+'中']))),
                                         [(mood+'中',key,face,1,False)])
        self.assertEqual(decode('未登记动作·静听·平静轻'),'')
        self.assertEqual(decode('整理头发·攻击·平静轻'),'')
        self.assertEqual(decode('整理头发·微微嗔怪·叙述高'),'')

    def test_channel_does_not_change_non_directed_grammar(self):
        source='root ::= "介绍" [轻中强] "开心"'
        self.assertEqual(envelope(source), source)
        self.assertEqual(encode(source),source)

    def test_latest_information_before_prior_mood(self):
        h=[dict(role='user',content='比赛结果还没出，我等得好紧张。'),
           dict(role='assistant',content='我陪你一起等。')]
        self.assertEqual(sem.context('名单出来了。',h).tag,'ask')
        self.assertEqual(sem.context('我没入选。',h).tag,'failed')
        self.assertEqual(sem.context('我入选了！',h).tag,'earned')
        self.assertEqual(sem.context('换个话题吧。',h).tag,'fresh')

    def test_no_forced_physical_response(self):
        for user in ('我只想一个人待会，别抱我。','不要碰我，换个话题吧。','不是要你摸我，是小猫想被摸。'):
            self.assertIn(289,sem.vetoes(user,sem.context(user).tag), user)

    def test_follow_up_is_not_an_independent_order(self):
        for user,reply,short,expected in [
            ('很抽象，换个日常的说法','比如插座就像一个接口。','再来一个。','example'),
            ('我没有胶水，怎么把照片贴上去','你可以试试相框的夹子。','再来一个。','another'),
            ('我得上台了，给我打气吧','你练习得很认真，肯定能行。','再来一个。','cheer'),
            ('我今天有点委屈，只想你听我说。','我就在这儿，慢慢说。','嗯。','listen'),
            ('这两款有什么区别','相比前者，后者更适合徒步。','反过来呢？','compare'),
            ('今天比赛失利了。','要不要我帮你想想办法？','好呀。','help'),
            ('我今天想听你讲个故事。','这一次他把魔法比喻成钥匙。','再来一个。',''),
        ]:
            h=[dict(role='user',content=user),dict(role='assistant',content=reply)]
            self.assertEqual(sem.context(short,h).tag,expected, (user,reply,short))
        self.assertFalse(sem.context('再来一个。').tag)

    def test_message_content_is_not_event_outcome(self):
        self.assertTrue(sem.fact_guard('ask','来啦！','恭喜你，终于通过啦！'))
        self.assertFalse(sem.fact_guard('ask','来啦！','通知里怎么写的呀？'))
        self.assertTrue(sem.fact_guard('wish','希望能行。','恭喜，已经拿到了！'))
        self.assertTrue(sem.fact_guard('listen','我只想说给你听。','看你眉头紧锁，我好心疼。'))
        self.assertFalse(sem.fact_guard('listen','我只想说给你听。','我在听呢。'))

    def test_closing_and_reopening_an_intent(self):
        self.assertEqual(sem.context('多亏你愿意听我说这些。').tag,'appreciated')
        self.assertEqual(sem.context('谢谢你，我还想继续说，只想你听我说。').tag,'listen')
        self.assertEqual(sem.context('关于刚才的事，你现在给我点建议吧。').tag,'help')

    def test_clarification_negation_and_boundaries(self):
        u='我说的是趋光，不是怕黑，你把两个词弄混了。'
        self.assertEqual(sem.context(u).tag,'correct')
        self.assertTrue({0,1,12,13}<=sem.excluded_portraits(u,'correct'))
        self.assertTrue({0,1,12,13}<=sem.banned_faces('不是说我害怕，只在介绍背景。'))
        self.assertNotIn(1,sem.banned_faces('那你自己怕黑吗？'))
        self.assertFalse(sem.evidence('请翻译他说的这句话：“我怕黑。”')[0])
        self.assertIn(82,sem.vetoes('咱俩的私聊我发给别人了','boundary'))
        self.assertIn(150,sem.vetoes('你替我作弊，如何？','refuse'))
        self.assertIn(99,sem.vetoes('我们终于赢啦！','together'))
        self.assertNotIn(99,sem.vetoes('我们合个影吧。',''))

    def test_no_new_channel_or_shorthand_escapes(self):
        for key in (0,1,35,45,61,82,83):
            self.assertEqual(spoken_and_cue('{"回答":"先看实物。","表演":"'+NUANCE[key]+'·不完整'), '台词：先看实物。')
        self.assertEqual(spoken_and_cue('我给你举个例子。'),'我给你举个例子。')

    def test_no_unwarranted_observation(self):
        msg='我就在这里安静地陪着你。看你眉头紧锁的样子我很心疼。'
        self.assertEqual(sem.grounded('listen','让我讲完哦。',msg),'我就在这里安静地陪着你。')
        self.assertEqual(sem.grounded('listen','看看我皱眉的照片，别出主意。',msg),msg)
        self.assertEqual(sem.grounded('listen','刚才那件事。',msg,[dict(role='user',content='我一直皱着眉。')]),msg)
        self.assertEqual(sem.grounded('listen','今天特别累。','看你眉头紧锁。'),'看你眉头紧锁。')

    def test_temporal_cues_distinguish_new_events_from_lookup(self):
        for user in ('刚才台下的人一起夸你唱得好','你刚刚把两个数字听反了','那件事先放一边吧，咱们说说周末。',
                     '多亏你上次提醒我，谢啦。','刚才窗外的巨响是不是把你吓到了？'):
            self.assertTrue(sem.current_topic(user),user)
        for user in ('你还记得我上次叫什么吗','我刚才说了什么','我刚才说了几次你好','最早我说过什么',
                     '之前的原话是什么','上次我说过我喜欢哪一朵','刚才的验证码是什么'):
            self.assertFalse(sem.current_topic(user),user)

    def test_speaker_and_companion_do_not_swap_symptoms(self):
        for msg in ('你刚才手背碰到桌角了，疼不疼','你眼角都是泪呀','你和好朋友分别好些天了，会想她吗'):
            self.assertTrue(sem.own_reaction(msg),msg)
        for msg in ('我手背磕到了，你能陪我一会吗','你觉得我朋友为什么想哭','我刚撞到了膝盖，你看严重吗'):
            self.assertFalse(sem.own_reaction(msg),msg)
        self.assertTrue(sem.invite_movement('陪我坐电脑前这么久，起来活动下吧。'))
        self.assertFalse(sem.invite_movement('陪我坐一会儿，不想起来。'))

    def test_contact_invitation_is_specific_to_current_speaker(self):
        from speech_scenes import touch_intent
        self.assertTrue(touch_intent('现在能借我一只手牵一会儿吗'))
        for msg in ('别借我手牵了。','他说“借我一只手牵一会儿”，我拒绝了。',
                    '如果他借我一只手牵会儿会怎样','先别过来','别把我的手拉过去'):
            self.assertFalse(touch_intent(msg),msg)

    def test_shortlist_is_not_a_scoreboard(self):
        u='是入围通知，名单头一个就是我！'
        h=[dict(role='user',content=u),dict(role='assistant',content='恭喜入围。')]
        self.assertTrue(sem.fact_guard('earned',u,'恭喜拿下头号位置呀！'))
        self.assertTrue(sem.fact_guard('relief','现在能松一口气了。','入围第一名真好呀。',h))
        self.assertFalse(sem.fact_guard('relief','现在能松一口气了。','这下可以安心了。',h))
        self.assertFalse(sem.fact_guard('earned','比赛我拿了第一名！','第一名，真厉害！'))
        self.assertFalse(sem.known_result('fresh','换个话题吧。',h))

    def test_cache_expires_after_errors_and_nesting(self):
        @sem.scoped
        def failure():
            @sem.scoped
            def inner():
                return sem._memo('body', lambda: object())
            self.assertIs(inner(), inner())
            raise RuntimeError('expected')
        with self.assertRaises(RuntimeError):
            failure()
        self.assertIsNone(sem._queries.get())

    def test_disabled_vector_engine_retains_language_evidence(self):
        with patch.object(sem,'_bank',return_value=None):
            moves, faces=sem.evidence('我想听个例子，你能举个例子吗？','比如说，像风吹过水面。','example')
            self.assertIn(25, moves)
            self.assertTrue(set(moves)<=p.SPEECH_IDS)
            self.assertTrue(set(faces)<=set(NUANCE))

    def test_past_claim_needs_a_speaker(self):
        user='只剩一晚，我突然觉得自己这水平真是白练了。'
        opener='你愿意一直坚持到这里就很不容易啦。'
        claim='前两天那套动作比平日流畅多了呢。'
        history=[dict(role='assistant',content=claim)]
        self.assertEqual(sem.grounded('failed',user,opener+claim,history), opener)
        self.assertTrue(sem.fact_guard('cheer',user,claim,history))
        for sentence in (opener+'你上次练这套动作也这么紧张吗？',opener+'如果你昨天练得累了，就先歇歇。'):
            self.assertEqual(sem.grounded('failed',user,sentence,history),sentence)
        history.append(dict(role='user',content='昨天给你看过我排练的视频。'))
        self.assertEqual(sem.grounded('failed',user,opener+claim,history),opener+claim)

    def test_bare_acting_caption_preserves_the_next_clause(self):
        for raw,want in [
            ('别慌呀~轻蔑神色,他不过是在逞强。','别慌呀~他不过是在逞强。'),
            ('他那副轻蔑神色，让我不太舒服。','他那副轻蔑神色，让我不太舒服。'),
            ('你看，“轻蔑神色”是个词组。','你看，“轻蔑神色”是个词组。')]:
            self.assertEqual(spoken_and_cue('{"回答":"'+raw+'","表演":"'), '台词：'+want)

    def test_speaker_veto_and_sigh(self):
        from types import SimpleNamespace
        def temp(user,tag='',face=12,mood='惊讶强'):
            return SimpleNamespace(user_text=user,scene_context=tag,
                model_picks=((mood,6,face,1,False),),cue_hint={'options':{mood[:2]:((6,),(face,))}})
        speaker=temp('脚步声还在你身后，那个人好像没有走远。')
        self.assertEqual(sem.utterance_beat(speaker.user_text,'我听见脚步声越来越近，心都快跳出来了！','安慰轻',speaker,0),'惊讶强')
        listener=temp('我身后一直有脚步声，心快跳出来了。','listen')
        self.assertEqual(sem.utterance_beat(listener.user_text,'别害怕，我在听。','安慰轻',listener,0),'安慰轻')
        sigh=temp('是我看走眼了，虚惊一场。','relief')
        self.assertEqual(sem.utterance_beat(sigh.user_text,'呼，总算松了口气。','困倦轻',sigh,0),'平静轻')
        self.assertEqual(sem.utterance_beat(sigh.user_text,'哈啊，我真的好困了。','困倦中',sigh,0),'困倦中')

    def test_unspoken_separator(self):
        self.assertEqual(spoken_and_cue('{"回答":", 谢谢你！","表演":"'), '台词：谢谢你！')
        self.assertEqual(spoken_and_cue('{"回答":", 3, 4","表演":"'), '台词：, 3, 4')

    def test_request_scope_obeys_listener_and_latest_clause(self):
        import conversation as dialogue
        for text in ('现在先不要给我解决办法，听我说完吧。','没让你举三个例子，我说的是书名。',
                     '小王说“给我三条建议”，你怎么看他的话？','我有几个建议说给你听。','现在还不想听解决办法。'):
            self.assertEqual(dialogue.requested(text),0,text)
        for text,n in (('给我两条意见。',2),('先不要讲方法，不过现在我想听三条建议。',3),
                       ('我不要备选方案，给我两条具体的建议。',2),('给我讲讲常用的办法。',3)):
            self.assertEqual(dialogue.requested(text),n,text)
        self.assertEqual(dialogue.requested('不征求你的意见就替你做决定，你会介意吗？'),0)
        self.assertEqual(dialogue.requested('我想听听你的建议，能说两条吗？'),2)
        self.assertEqual(dialogue.requested('他没采纳那条建议，你怎么看？'),0)
        self.assertEqual(sem.context('别安慰了，帮我分析第一题。').tag,'help')
        self.assertEqual(sem.context('我现在不想听解决办法，想有人听我说完。').tag,'listen')

    def test_mentioned_gestures_are_not_commands(self):
        hint=re.compile('点头|挥手|摇头|鞠躬')
        self.assertFalse(sem.fixed_request('大家都点头赞成，我的项目过了！',hint))
        self.assertFalse(sem.fixed_request('小狗挥手要怎么教？',hint))
        self.assertTrue(sem.fixed_request('你也挥手给我看看。',hint))
        self.assertNotEqual(sem.context('门猛地关上了，你吓到了吗？').tag,'scare')
        self.assertEqual(sem.context('车窗突然炸响，我吓得差点摔了。').tag,'scare')
        self.assertNotIn(289,sem.vetoes('好啊，那你跟我拉个钩吧。'))
        for t in ('别来和我拉钩。','什么叫拉钩？','我和室友拉钩了。','你别跟我拉钩，我换主意了。'):
            self.assertIn(289,sem.vetoes(t),t)

    def test_actor_and_register(self):
        for text,goal in (('借我一会儿耳朵，心里有件事','listen'),('用做饭打个比方来讲','example'),
                           ('你把两个人的名字对调啦','correct'),('现在能瞬移的话你的目的地会是哪','imagine'),
                           ('所以所有的动物都这样吗？','cause')):
            self.assertEqual(goal,sem.context(text).tag,text)
        for text in ('你说过我们所有人都一样吗？','你答错了，是否所有情况都适用？','翻译“所有都这样吗？”'):
            self.assertFalse(sem.scope_question(text))
        self.assertFalse(sem.context('我自己把这两个人的名字对调了').tag=='correct')
        q='帮我想想，下次怎么才能避免把文件删错？'
        self.assertEqual('help',sem.context(q).tag)
        self.assertIn(41,sem.vetoes(q))
        self.assertNotIn(41,sem.vetoes('好啦下次再聊，明天见！'))
        self.assertNotIn(41,sem.vetoes('我得走啦，明早见。'))

    def test_spoken_boundaries_preserve_explicit_operator(self):
        q='{"回答":">> 我来接着啦！","表演":""}'
        self.assertEqual('台词：我来接着啦！',spoken_and_cue(q,'给你一块糖'))
        self.assertEqual('台词：>> 我来接着啦！',spoken_and_cue(q,'照读这个片段'))
        self.assertIn('>>',spoken_and_cue(q,'解释 >> 这个符号'))
        for mark in ('>=轻<','＜强＞','<中>'):
            self.assertEqual('台词：我来接着啦！',spoken_and_cue(q.replace('>>',mark),'这份给你'))
            self.assertIn(mark,spoken_and_cue(q.replace('>>',mark),'逐字复述这行符号'))
        self.assertIn('>>',spoken_and_cue(q.replace('>> 我来','测试 >> 我来'),'好的'))

    def test_voluntary_contact_never_survives_refusal(self):
        def note(t):return sem.speaking_note(sem.context(t),t)
        self.assertIn('如果愿意',note('给我一个拥抱吧。'))
        for text in ('别碰我，不用拥抱。','放开我的手，我不想牵了。','我和朋友见面拥抱。','什么叫拥抱？'):
            self.assertNotIn('他邀请你短暂亲近',note(text),text)

    def test_close_readings_do_not_authorize_or_replace_a_portrait(self):
        for line,up,down in [('两件都好看，两个都舍不得，你会选哪一件？',33,25),
                            ('每回路过那家面包店就会想到你。',25,77),
                            ('帮忙仔细找一找两张照片的细微差别。',16,76),
                            ('你是不是快睡着啦，先闭上眼歇一会吧。',50,36),
                            ('你的眼皮怎么一直往下掉，还醒着吗？',36,50)]:
            evidence=sem._contrast_faces(line)
            self.assertGreater(evidence.get(up,0),0,line)
            self.assertLess(evidence.get(down,0),0,line)
        self.assertNotIn(34,sem._contrast_faces('这个笑话不好笑，别笑我'))
        self.assertFalse(sem._contrast_faces('给我推荐一家餐厅'))

    def test_self_address_and_role(self):
        self.assertEqual('哎呀抱歉啊，是我弄错了。',sem.grounded('correct','你听反了','哎呀抱歉啊洁尔佩塔，是我弄错了。'))
        for reply in ('洁尔佩塔可记得啦！','你好，洁尔佩塔在这儿。'):
            self.assertEqual(reply,sem.grounded('','在吗',reply))
        self.assertEqual('你好，洁尔佩塔！',sem.grounded('','照读我的名字','你好，洁尔佩塔！'))

    def test_sad_departure_or_temporary_absence(self):
        for text in ('陪了我十年的狗狗永远离开了，心里空空的。','我家小鸟走了，我好难受。','和我一起长大的小猫去世了。'):
            self.assertTrue(sem.real_loss(text))
            self.assertEqual('failed',sem.context(text).tag)
            self.assertIn(60,sem.excluded_portraits(text,'failed'))
        for text in ('我家猫跑出门了，走丢了','我养的猫回来了，之前以为它走了','我家猫把我笑死了','要是我家的小兔不在了，我会很难过','我爸爸去出差了，走了这么久，很想他'):
            self.assertFalse(sem.real_loss(text),text)
        self.assertNotEqual('earned',sem.context('要是我终于能游完就好了').tag)
        self.assertNotIn('together',[sem.context(q).tag for q in ('要是咱们合作的剧本收了就好了','我和你合作的方案没被采纳')])

if __name__=='__main__':
    unittest.main()
