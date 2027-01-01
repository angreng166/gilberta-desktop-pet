import unittest,sys
from types import SimpleNamespace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import performance as p

class Timing(unittest.TestCase):
    def setUp(self):
        p.recent.clear()
        p._last_faces.clear()

    def test_context(self):
        for user,reply,expected in [
            ('你好可爱','别这么夸我啦。','害羞'),
            ('我输了','你已经很努力了，别自责。','安慰'),
            ('有个惊喜','快告诉我，是什么？','好奇'),
            ('谢谢你','交给我吧。','自信'),
            ('没听懂','抱歉，刚才是我没说清楚。','道歉'),
            ('会不会太难','让我想想。','思考'),
            ('我完成了','太棒了！','庆祝')]:
            self.assertEqual(p.nuance(user,reply,'平静中')[:2],expected)

    def test_mismatched_nomination(self):
        for msg,answer,tone in [
            ('嗯，谢谢你陪我。','能陪你聊，我也觉得挺开心的。','愉快'),
            ('刚才你说错话了，认真道个歉。','哎呀，是我不对，不该那样说。','道歉'),
            ('考了第一名！','你居然拿了第一，太厉害了！','庆祝'),
            ('对不起，我错了。','你不用说对不起，我不怪你。','安慰'),
            ('我想休息','你困了就睡吧，我陪着你。','安慰')]:
            beat=p.nuance(msg,answer,'好奇轻')
            self.assertEqual(beat[:2],tone)
            t=SimpleNamespace(plans=[('好奇轻',613,47,2,True)])
            plan=p.resolve(t,0,beat,answer,3800)
            self.assertIn(plan['pick'],p.groups[tone][0])
            self.assertIn(plan['expression'],p.groups[tone][1])
            self.assertEqual(plan['phase'],1)
        self.assertNotEqual(p.nuance('没考好','没拿到第一名。','平静中')[:2],'庆祝')
        self.assertNotEqual(p.nuance('不好意思','不是我不对。','平静中')[:2],'道歉')

    def test_clause_same_mood(self):
        head='因为风小能稳稳地悬停在空中呀'
        tail='这样就能把云层缝隙里的光都瞧个遍啦'
        c=SimpleNamespace(text=head+'。'+tail+'。',length=6300,marks=[200*i for i in range(len(head+tail))])
        plan=dict(beat='解释轻',pick=29,phase=1,expression=38)
        p.add_change(plan,c)
        self.assertEqual(plan['changeMs'],200*len(head))
        self.assertEqual(plan['changeText'],tail+'。')
        self.assertNotIn(plan['changePick'],(0,29,31))
        self.assertEqual(plan['changeFace'],38)

    def test_three_aligned_clauses(self):
        a='先在信封上写清楚收件人的姓名和详细地址'
        b='然后把准备好的信纸轻轻折好放进信封里'
        z='最后记得贴足邮票再把它投进邮筒'
        c=SimpleNamespace(text='，'.join([a,b,z])+'。',length=11000,marks=[210*i for i in range(len(a+b+z))])
        plan=dict(beat='解释中',pick=29,phase=1,expression=38,hold=True)
        p.add_change(plan,c)
        self.assertEqual([plan[x] for x in ('pick','changePick','finalPick')],[29,144,38])
        self.assertEqual((plan['changeMs'],plan['finalMs']),(210*len(a),210*len(a+b)))
        self.assertEqual(plan['finalText'],z+'。')
        self.assertTrue(plan['changeText'].endswith(plan['finalText']))

    def test_avoid_unreliable_splits(self):
        head='我觉得细雨绵绵的午后最让人放松啦'
        tail='这时候屋檐滴水的声音就像温柔的摇篮曲呢'
        original=dict(beat='愉快轻',pick=608,phase=2,hold=False)
        marks=[180*i for i in range(len(head+tail))]
        p.recent.append(608)
        for times,user in [([],''),(marks[:-1],''),([500,30]+marks[2:],''),(marks,'不用做手势，安静陪我坐着')]:
            c=SimpleNamespace(text=head+'。'+tail+'。',length=7000,marks=times)
            plan=original.copy()
            p.add_change(plan,c,user)
            self.assertEqual(plan,original)
            self.assertEqual(list(p.recent),[608])

    def test_compact_reaction_only_changes_face(self):
        head='真的没想到你居然坚持到了最后'
        tail='太棒了我真为你高兴'
        c=SimpleNamespace(text=head+'！'+tail+'！',length=4600,marks=[200*i for i in range(len(head+tail))])
        plan=dict(beat='惊讶中',pick=59,phase=1,anchorMs=2200)
        p.add_change(plan,c)
        self.assertEqual(plan['changeBeat'],'庆祝强')
        self.assertEqual(plan['changePick'],0)
        self.assertEqual(plan['anchorMs'],0)

    def test_pivot(self):
        c=SimpleNamespace(text="这封信我已经读完了，不过我有点害羞呢。",length=8100,marks=[])
        import re
        c.marks=[i*460 for i in range(len(re.sub(r'[\W_]','',c.text)))]
        plan=dict(beat='解释中',pick=24,phase=1)
        p.add_change(plan,c)
        self.assertEqual(plan['changeBeat'],'害羞轻')
        self.assertTrue(plan['changePick'] in (136,602,608))
        for duration,phase in [(4100,1),(9900,0),(9800,2)]:
            c.length=duration
            plan=dict(beat='解释中',pick=24,phase=phase)
            p.add_change(plan,c)
            self.assertNotIn('changeMs',plan)
    def test_compact_turns(self):
        import re
        for text,source,target,step,body in [
            ('我还有一点担心。别怕，我陪着你。','担心中','安慰轻',440,True),
            ('我还有点难过。谢谢你陪我。','难过轻','感谢轻',340,False),
            ('真的让我很意外！太厉害了！','惊讶中','庆祝强',410,False),
            ('你这么说让我很生气。不过我还是愿意听你解释。','生气中','倾听轻',360,True)]:
            marks=list(range(0,len(re.sub(r'[\W_]','',text))*step,step))
            c=SimpleNamespace(text=text,length=marks[-1]+step,marks=marks)
            plan=dict(beat=source,pick=p.groups[source[:2]][0][0],phase=1)
            p.add_change(plan,c)
            self.assertEqual(plan['changeBeat'],target)
            self.assertEqual(bool(plan['changePick']),body)
        c.text='你已经很努力了，没关系。'
        c.marks=[]
        p.add_change(plan:={'phase':1,'beat':'安慰轻','pick':117},c)
        self.assertNotIn('changeMs',plan)

    def test_single_take_first_comfort_then_support(self):
        line='没能如愿你一定很失落，给自己一点时间。加油，你可以慢慢再试一次。'
        import re
        marks=[i*228 for i in range(len(re.sub(r'[\W_]','',line)))]
        clip=SimpleNamespace(text=line,length=marks[-1]+228,marks=marks)
        plan=dict(beat='安慰轻',pick=117,phase=1)
        p.add_change(plan,clip,'不要碰我，先安慰我再鼓励我。')
        self.assertEqual(plan['changeBeat'],'认同中')
        self.assertNotIn(plan['pick'],(287,289))
        self.assertNotEqual(plan.get('expression'),plan['changeFace'])
        self.assertIn(plan['changePick'],(208,148))
        self.assertLess(plan['changeMs'],clip.length-2100)
    def test_opening_before_resolution(self):
        import re
        for phrase,initial,final in [
            ('我真的没想到你拿了第一！太厉害了！','惊讶中','庆祝强'),
            ('我还有点难过。谢谢你陪我。','难过轻','感谢轻'),
            ('我还真有点担心。别怕，我陪你。','担心中','安慰轻')]:
            marks=[i*320 for i in range(len(re.sub(r'[\W_]','',phrase)))]
            c=SimpleNamespace(text=phrase,length=marks[-1]+320,marks=marks)
            self.assertEqual(p.opening_beat(final,c),initial)
            c.marks=[]
            self.assertEqual(p.opening_beat(final,c),final)

    def test_continued_empathy(self):
        t=SimpleNamespace(beats=('安慰轻','平静中'),plans=[('安慰轻',117,57,1,False),('平静中',144,38,1,True)])
        q=p.resolve(t,1,'平静中','这局确实挺让人难受的。',3200)
        self.assertEqual((q['beat'],q['pick'],q['expression']),('安慰轻',0,60))
        q=p.resolve(t,1,'解释中','下一步，我们把纸折起来。',3700)
        self.assertIn(q['pick'],p.groups['解释'][0])

    def test_diversity(self):
        for mood,first,s in [('思考',178,'让我想想。'),('庆祝',186,'你成功了！'),('好奇',612,'快告诉我呀。'),('自信',49,'包在我身上。'),('安慰',117,'我会陪着你的。'),('害羞',136,'这可真让我有点害羞。')]:
            p.recent.clear()
            turn=SimpleNamespace(plans=[(mood+'中',first,p.groups[mood][1][0],1,True)])
            picks=[p.resolve(turn,0,mood+'中',s,4500)['pick'] for _ in range(7)]
            self.assertTrue(set(picks)<=set(p.groups[mood][0]),picks)
            self.assertGreaterEqual(len(set(picks)),3,picks)
            self.assertFalse(any(a==b for a,b in zip(picks,picks[1:])),picks)
            print(mood,picks)
if __name__=='__main__':unittest.main()
