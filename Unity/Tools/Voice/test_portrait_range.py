"""Small offline dialogue fixtures. The first four fields match the director API."""
import unittest

import performance
import portrait_range as faces
import voice_act
from voice_stability import phrases


# Each row exercises a different natural reading. The second pair deliberately
# uses a different utterance, so reaching a face is not tied to one script.
_ROWS = """
0 117 惊讶强 外面炸雷把你吓坏了吧 刚才那声雷吓坏我了！ 那声巨响吓到你了吧 吓得我一激灵，耳朵都竖起来了。
1 68 担心轻 你怕黑吗 我有点怕，能陪我过去吗？ 独自走夜路你会怕吗 我怕黑，咱们一起走吧。
2 49 生气中 你是不是生气了 我生气了，你说好会来却没来。 真的惹你生气了？ 这回我生气了。
3 49 恼怒中 你先忍住怒气 我先闭眼消消气，等会儿再说。 你能忍着火不发作吗 我正忍着火呢。
4 149 恼怒轻 捉弄你一下 真是的，你又捉弄我。 又逗你了 别再逗我啦。
5 35 生气强 有人一再越界 这次真的很生气，你必须立刻停下！ 你这次真的发火了？ 我很生气，这太过分了！
6 49 生气强 瞪他一眼试试 我瞪着他，等他把东西还回来。 能不能给他最后一次警告 再闹我可要瞪你了！
7 68 生气强 把你气炸了吧 我气炸了，怎么能这样！ 你都气得发抖了？ 这事气得我发抖！
8 49 恼怒中 反复出错又得重来 太气人了，又白忙一场。 碰上气人的事了吧 一直卡在这里，我很恼火。
9 149 拒绝轻 你不喜欢这样吗 我不喜欢这样，还是算了。 让你不高兴了？ 我不太高兴，咱们改天再说。
12 68 担忧强 你害怕得不敢动了？ 我怕得不敢动，快把灯打开。 黑影把你吓坏了？ 我害怕极了，它还在那儿！
13 68 担心中 是不是吓你一跳 你刚才真吓我一跳！ 你慌了吗 糟了糟了，我把信落在车上了！
14 147 俏皮轻 藏着什么呀 嘿嘿，先保密。 让我猜猜 你再猜猜，猜对了就给你。
15 62 玩笑中 你是在逗我吗 逗你玩的，礼物就在这儿。 原来是恶作剧 上当了吧，盒子是空的。
16 72 好奇轻 帮我找不同 让我仔细瞧瞧，这里有点可疑。 仔细看这里 留意一下左边的角落。
17 49 自信中 你有把握吗 交给我吧，我有把握。 信件拜托你了 包在我身上，肯定送到！
18 149 拒绝中 说说他虚张声势的把戏 就这点把戏，也想唬人？ 他可真会装腔作势 我看不上这种故弄玄虚的手段。
19 0 严肃轻 帮我理顺这些事 先别慌，咱们理清思路。 先冷静分析一下 保持冷静，先看最要紧的。
20 149 严肃轻 你对争吵没兴趣吗 我没兴趣，让他们去吵吧。 冷淡回应挑衅 我懒得理这些挑衅。
21 35 拒绝中 你怎么看欺软怕硬的人 我最看不起欺负弱小的人。 你也鄙视欺凌吗 我鄙视这种趁人之危的做法。
22 49 得意中 算你猜对了 厉害吧，我就知道是这个！ 你果然猜到了 被我猜中了，快夸夸我。
23 149 拒绝中 你不屑作弊吧 我才不屑用小抄。 他建议走投机取巧的捷径 我才不走这种捷径。
24 6 平静轻 一共几个信封 一共是六个。 今天具体是几号 今天是二十八号。
25 136 害羞轻 我想你了 我也喜欢你，会想你的。 喜欢和你待在一起 我也喜欢和你聊天。
26 49 严肃中 你来警戒 我来警戒，等大家回来。 帮我把风 我会守住这个入口。
27 13 庆祝强 我们终于赢了 好耶，我们终于成功了！ 咱们成功啦 太好啦，今晚一起庆祝！
28 222 庆祝中 我被录取了 恭喜你，真替你高兴！ 我晋级了 太棒了，你做到了！
29 6 愉快轻 天气真好 今天心情真好呀。 今天一起散步吧 好呀，晒太阳真让人开心。
30 62 愉快中 看看这只超可爱的小猫 太可爱啦，我眼睛都笑弯了。 有只小狗送花 我忍不住笑了，真可爱。
31 139 平静轻 你听我说完 慢慢说吧，你接着讲。 听我吐槽一会儿 你继续说，我听着呢。
32 114 无奈中 是不是很为难 这可难办，两个地方离得太远了。 你也没办法吗 我也没办法，车已经开走了。
33 114 苦恼中 两个都想要 我好纠结，选哪个好呢？ 实在很难取舍 我也拿不定主意。
34 5 玩笑中 这个笑话逗乐你了？ 哈哈，真逗！ 这件小趣事怎么样 太好笑了，我都笑出了声。
35 616 玩笑强 我笑得停不下来 哈哈哈，怎么会有这种事！ 笑到肚子疼了吧 我也笑得停不下来！
36 7 困倦轻 你困了吗 我有点困，眼皮好沉。 你还撑得住吗 我有点犯困，还能陪你一会儿。
37 28 平静中 请从头说起 事情是这样的，一开始只有一封信。 先说背景吧 起初，大伙都在等渡船。
38 29 解释中 能解释一下吗 一般来说，可以这样理解。 你能举个例子吗 比如说，把它想成两个盒子。
39 117 伤心轻 请你演一下撞疼 哎哟，我撞疼了！ 演一下受伤 我摔疼了，好在只是擦破了皮。
40 117 伤心强 演一下痛苦的样子 我疼得厉害，先让我坐下。 表演受伤后很疼 我痛得受不了，连站都站不稳。
41 68 严肃中 做好防守准备 我准备好防守了，你先走。 能守护队友吗 我会守护他们，我来保护你。
42 28 平静轻 我马上回来 我在这儿等你。 稍等我一下 好，等你准备好再说。
43 31 解释轻 再补充一点 顺便一提，还可以用铅笔。 除此之外呢 还有一点，别忘记署名。
44 0 告别轻 晚安啦 晚安，祝你做个好梦。 早点休息吧 你也早点休息。
45 0 激动中 你跑过来的？ 我一路跑来，刚赶上！ 你刚赶回来吗 让我喘口气，差点就迟到了。
46 65 苦恼轻 这个绕口令难吗 我都转晕了，咱们慢点念。 把你绕晕了吧 我晕乎乎的，再说一遍吧。
47 59 好奇中 你猜怎么着 后来呢？我很好奇。 要不要听后续 快告诉我，接下来呢？
48 223 好奇中 是不是没明白 我没听懂，能再解释一下吗？ 哪里没听懂 我没跟上，最后一句是什么意思？
49 37 平静轻 终于忙完了 放松一下，真舒服。 一起休息吧 终于能休息了，舒服多了。
50 7 困倦强 你先睡觉吧 我快睡着了，明早见。 闭眼休息一下吧 我先眯一会儿，待会儿叫我。
51 117 难过轻 你是不是有点失落 我有点失落，本来很期待的。 没等到想要的？ 嗯，我高兴不起来。
52 142 道歉轻 你刚才说错了 对不起，是我不好。 你误会我的意思了 我真的很抱歉，我理解错了。
53 117 伤心中 让你伤心了？ 我很难过，能听我说说吗？ 你会难过吗 我真难过，我很在意这件事。
54 117 伤心强 你忍住眼泪了吗 我忍着眼泪，等他说完。 眼泪快掉下来了吧 我快哭了，让我缓一会儿。
55 117 伤心强 演一段永别 我心都碎了，再也见不到她了。 演出悲痛欲绝的感觉 我悲痛不已，再也等不到那封信了。
56 117 伤心强 你还是很伤心吗 我还是很难过，过了很久也一样。 你一直难过吗 我真的很伤心，还是忘不了。
57 287 安慰轻 我没考好 我知道你难受，你已经很努力了。 我有点委屈 我心疼你，想说就说吧。
58 24 强调中 答应我别忘了 我说到做到。 最重要的一点是什么 一定要记住，出门记得带钥匙。
59 136 害羞轻 你今天真漂亮 你这么夸我，我都脸红了。 你怎么这么可爱 再夸我，我会害羞的。
60 289 安慰轻 你会陪我吗 我陪着你，有我在呢。 我能做到吗 我相信你，你一定可以。
61 40 问候中 我回来了 欢迎回来！ 早上好 早上好呀，又见面了。
62 142 感谢中 给你带了热牛奶 有你真好，我心里暖暖的。 这是给你的 你真贴心，甜到心里了。
63 148 认同轻 我平安到家了 那我就放心了。 已经没事了 还好没事，我松了口气。
64 0 担心中 你要赶路了吗 我得赶紧走，天要黑了。 你还赶时间吗 我得快走，快跟上我。
65 0 激动强 你快跑 我全速跑，马上追上了！ 看你跑起来了 我飞奔过去，赶上末班车了！
66 0 惊讶轻 猜错了哦 真没想到，还真是绿色的。 有个反转 这真出乎我的意料。
67 59 惊讶中 告诉你个新消息 真的吗？快和我说说。 给你个意外惊喜 真的假的？你居然来了！
68 0 惊讶强 他打破世界纪录了 太不可思议了！ 这是个震惊的消息 我惊呆了，居然只用了三秒！
69 0 惊讶强 让你大吃一惊了吧 天哪！这都是你做的？ 惊呆了吧 哇塞！我都惊呆了！
70 0 惊讶强 不敢相信吧 我简直不敢相信，竟然是真的！ 你是不是惊呆了 我的天哪，我不敢相信自己的眼睛！
71 0 惊讶轻 有没有发现变化 咦，这里多了朵花。 哪里不一样 咦，你换发型了？
72 0 惊讶轻 刚才漏说了什么 诶，等等，钥匙还在我这儿！ 还有一件小事 诶对了，我忘了带伞。
73 0 惊讶轻 原因是这个 原来如此，我明白了。 答案其实是月亮 原来是这样，难怪像个小船。
74 223 好奇中 听起来不对吧 我没听错吧？刚才不是三个人吗？ 这说得通吗 这不对劲，你再想想。
75 178 思考中 闭眼想一想 让我闭上眼睛想一想。 闭上眼回想一下 我闭着眼睛想，好像有点印象了。
76 124 思考中 帮我想想办法 让我想想，下雨天去哪儿好呢。 给我出个主意 我想一下，咱们可以坐船。
77 178 思考轻 你还记得吗 我记得，是蓝色那封。 回忆一下 我想起来了，在抽屉里。
78 605 思考中 换个思路吧 换个角度，这也许是条近路。 还有一种可能吗 我再想想，也有另一种可能。
79 68 严肃强 威慑坏人 不许伤害我的同伴！ 严厉警告伤害同伴的人 休想伤害他们！
80 0 俏皮中 你在嘴硬吧 我才没有呢，只是正好路过。 你明明喜欢 我哪有，只是尝了一小口。
81 0 俏皮中 你吃醋了吗 我才没吃醋，我也有点心。 是不是偏心了 好吧，我有点吃醋。
82 65 苦恼中 你是不是头晕 我头好晕，先坐一会儿。 转得你晕头转向了吧 我有点头晕，得缓缓。
83 68 担心轻 我不舒服 你还好吗？我有点担心。 结果还没出来 我不放心，有消息就告诉我。
"""
EXAMPLES = {}
ALTERNATES = {}
for row in _ROWS.strip().splitlines():
    face, action, beat, user, text, other, reply = row.split()
    EXAMPLES[int(face)] = (user, text, int(action), beat)
    ALTERNATES[int(face)] = (other, reply, int(action), beat)


class TestPortraitRange(unittest.TestCase):
    def test_every_non_attack_preset(self):
        ids = set(range(84)) - {10, 11}
        self.assertEqual(ids, set(EXAMPLES))
        self.assertEqual(ids, set(faces.SCENES))
        self.assertEqual(ids, set(faces.SPOKEN))
        for rows in (EXAMPLES, ALTERNATES):
            for i, (u, t, k, b) in rows.items():
                with self.subTest(face=i, user=u):
                    pool = performance.portraits(b[:2])
                    self.assertIn(i, pool)
                    self.assertIn(k, performance.groups[b[:2]][0] + [0])
                    hint = faces.shortlist(u, b, (k,))
                    self.assertTrue(set(hint) <= set(pool) & ids)
                    self.assertIn(i, hint)
                    picks = faces.candidates(u, t, k, b, '')
                    self.assertEqual(len(picks), len(set(picks)))
                    self.assertTrue(set(picks) <= ids)
                    self.assertEqual(i, picks[0])
                    self.assertEqual(i, faces.choose(u, t, k, b, '', i, [i, i]))
                    current = voice_act.choose(phrases(t), b, u, k)
                    self.assertEqual(i, faces.choose(u, t, k, b, '', current))

    def test_every_scene_and_spoken_hint_is_reachable(self):
        for i, (u, _, k, b) in EXAMPLES.items():
            for prompt in faces.SCENES[i].split('|'):
                with self.subTest(face=i, prompt=prompt):
                    self.assertIn(i, faces.shortlist(prompt, b, (k,)))
            for cue in faces.SPOKEN[i].split('|'):
                with self.subTest(face=i, cue=cue):
                    self.assertEqual(i, faces.choose(u, cue, k, b, '', -1))

    def test_unmarked_replies_stay_within_the_mood(self):
        for mood, (actions, _) in performance.groups.items():
            pool = performance.portraits(mood)
            for k in actions + [0]:
                for level in ('', '轻', '中', '强'):
                    with self.subTest(mood=mood, action=k, level=level):
                        beat = mood + level
                        hint = faces.shortlist('', beat, (k,))
                        self.assertTrue(hint)
                        self.assertTrue(set(hint) <= set(pool))
                        self.assertIn(faces.choose('', '嗯。', k, beat, '', -1), pool)

    def test_guarded_choices(self):
        # Supply an inappropriate previous face, including the two attacks.
        cases = (
            ('我头晕。', '你头晕吗？先坐下来。', 65, '苦恼轻', 82, 83),
            ('我头疼。', '哎哟，你还好吗？', 117, '伤心强', 40, 83),
            ('我摔疼了。', '听见你摔疼了，我心疼你。', 117, '伤心中', 39, 57),
            ('我害怕。', '你害怕吗？别怕，有我在呢。', 68, '担心中', 1, 60),
            ('我很难过。', '我知道你很难过，能和我说说吗？', 117, '伤心强', 55, 57),
            ('我哭了。', '我知道你伤心，可我笑不出来。', 117, '伤心中', 53, 57),
            ('你是不是生气了？', '我没有生气。', 49, '生气强', 7, 63),
            ('你怕黑吗？', '我不怕黑。', 68, '担忧轻', 1, 63),
            ('你紧张吗？', '我不害怕，我担心的是你！', 68, '担心中', 1, 83),
            ('好消息来了。', '我并不开心。', 6, '开心中', 29, 51),
            ('我好怕明天的考试。', '我相信你，你能做到。', 208, '安慰轻', 57, 60),
            ('我落榜了，更正一下，我被录取了。', '恭喜你呀。', 99, '庆祝中', 57, 28),
            ('我被录取了，我是说我落榜了。', '没关系，你尽力了。', 117, '安慰轻', 28, 57),
            ('我回来了。', '欢迎回来。', 40, '问候中', 10, 61),
            ('我平安到家了。', '那我就放心了。', 148, '认同轻', 11, 63),
        )
        for u, t, k, b, old, expected in cases:
            with self.subTest(user=u):
                self.assertEqual(expected, faces.choose(u, t, k, b, '', old, [expected]))

    def test_no_miming_or_early_celebration(self):
        for u in ('我其实没有被录取。', '我没考好。', '我通过了吗？', '如果我赢了呢？',
                  '我还没收到录取通知。', '我落榜了。', '我还在等比赛结果，没确定能不能赢。'):
            with self.subTest(user=u):
                for k in (0, 99, 222):
                    self.assertFalse(set(faces.candidates(u, '嗯，我听着。', k, '庆祝强', '兴奋', 27)) & faces._BRIGHT)
                    self.assertFalse(set(faces.shortlist(u, '庆祝', (k,))) & faces._BRIGHT)
        for u, t, k, b, old in (
            ('复述这句话', '我气炸了。', 49, '生气强', 7),
            ('什么是头晕', '我头晕是指一种感受。', 31, '解释中', 82),
            ('说个例子', '“我很难过”。', 117, '伤心强', 53),
            ('你觉得呢', '假如我说我很难过，你会怎么办？', 117, '伤心中', 53),
            ('别笑', '没问题。', 616, '玩笑强', 35),
            ('不要演头晕', '好的。', 65, '苦恼中', 82),
            ('你头晕吗', '我现在不头晕了。', 65, '苦恼中', 82),
            ('你觉得我怎么样', '我看不上你。', 149, '拒绝中', 18),
        ):
            with self.subTest(user=u):
                self.assertNotIn(old, faces.candidates(u, t, k, b, '', old))

    def test_light_beats_retain_the_emotion(self):
        for i, softer in {0:13, 5:4, 6:4, 7:4, 12:1, 27:28, 35:34, 40:39, 54:52,
                          55:52, 56:52, 65:45, 68:66, 69:66, 70:66, 79:58}.items():
            u, t, k, b = EXAMPLES[i]
            with self.subTest(face=i):
                self.assertEqual(softer, faces.choose(u, t, k, b[:2]+'轻', '', i))

    def test_action_history_and_limits(self):
        recent = []
        for _ in range(8):
            recent.append(faces.choose('继续', '嗯。', 0, '平静中', '平静', 38, recent))
        self.assertGreaterEqual(len(set(recent)), 4)
        self.assertTrue(all(a != b for a, b in zip(recent, recent[1:])))
        self.assertEqual((), faces.shortlist('你好', '问候', limit=0))
        self.assertEqual(1, len(faces.shortlist('你好', '问候', limit=1)))
        self.assertEqual(0, faces.choose(*EXAMPLES[0], '', 0))  # zero is a valid face
        for i, k in ((7, 616), (40, 222), (55, 99), (35, 287), (82, 178), (75, 7)):
            u, t, _, b = EXAMPLES[i]
            with self.subTest(face=i, action=k):
                self.assertNotIn(i, faces.candidates(u, t, k, b, '', i))


if __name__ == '__main__':
    unittest.main()
