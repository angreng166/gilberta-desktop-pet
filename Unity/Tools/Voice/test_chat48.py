"""Regression tests on an empty private session."""
import unittest,tempfile,json,io
from pathlib import Path
from unittest.mock import Mock
from PIL import Image
from companion import Chat
from conversation import _corner,_previous_view,complete,image_followup
from chat_panel import encode
from reply_variety import Variety
class Context48(unittest.TestCase):
 def setUp(self):
    tmp=tempfile.TemporaryDirectory()
    self.addCleanup(tmp.cleanup)
    self.c=Chat(Path(tmp.name),None)
    self.c.vision=True
    self.img=encode(Image.new('RGB',(450,310),'green'))
 def pair(self,q,a,shared=None):
    self.c._remember(q,a)
    self.c.journal.append(q,a,self.c.history,shared)
 def test_back_to_text(self):
    self.pair('我明天考试','好呀。')
    self.pair('改成周六了','改好了。')
    self.pair('【图片】','绿色的杯子。',self.img)
    self.pair('左上角写了什么','植物。',image_followup(self.c,'左上角写了什么'))
    t=str(self.c._context('我刚才说哪天考试？'))
    self.assertIn('周六',t)
    self.assertNotIn('杯子',t)
    self.assertNotIn('植物',t)
    self.assertIn('杯子',str(self.c._context('之前图片里有什么？')))
 def test_follow_region(self):
    self.pair('【图片】','一片草地。',self.img)
    for z in ['左上','右上','左下','右下']:
        q=z+'角写的什么？'
        img=image_followup(self.c,q)
        self.assertEqual(img['jpeg'],self.img['jpeg'])
        self.assertNotEqual(_corner(img,q),img['jpeg'])
    self.assertIsNone(_corner(img,'左上角和右下角写了什么？'))
    self.assertIsNone(_corner(img,'右上角是什么颜色？'))
    self.assertIsNone(image_followup(self.c,'不用看图了，换个话题'))
    self.pair('晚安','明天见。')
    self.assertIsNone(image_followup(self.c,'左上角呢？'))
 def test_no_repeat_across_pictures(self):
    self.pair('【图片】','这里有棵树。',self.img)
    self.assertEqual(_previous_view(self.c,self.img),'这里有棵树。')
    self.assertFalse(_previous_view(self.c,encode(Image.new('RGB',(450,310),'blue'))))
    self.c.journal.clear(self.c)
    self.assertFalse(_previous_view(self.c,self.img))
 def test_follow_pixels(self):
    self.pair('【图片】','一片草地。',self.img)
    q='左上角写的是什么？'
    follow=image_followup(self.c,q)
    self.c.request=Mock(return_value=io.StringIO(json.dumps({'choices':[{'message':{'content':'看不清楚。'}}]})))
    complete(self.c,q,attachment=follow)
    msg=self.c.request.call_args[0][1]['messages']
    self.assertEqual(len(msg),2)
    self.assertTrue(msg[-1]['content'][0]['image_url']['url'].startswith('data:image/jpeg;base64,'))
    self.assertNotIn('草地',str(msg))
    self.assertNotIn(self.img['jpeg'],self.c.journal.path.read_text('utf8'))
 def test_scoped_encore(self):
    self.pair('给我一句鼓励','别慌，沉住气。')
    v=Variety('再来',self.c.history)
    self.assertTrue(v.brief_encore and v.cheer)
    self.assertTrue(v.problem('今天好好准备。明天继续加油吧！'))
    self.pair('明天穿什么？','白色毛衣吧。')
    self.assertFalse(Variety('再来',self.c.history).cheer)
 def test_smalltalk_on_topic(self):
    self.pair('今天过得怎么样？','今天挺放松的。')
    for i in range(10):
        v=Variety('你今天过得怎么样呀？',self.c.history)
        self.assertTrue(v.problem('我现在有点好奇，你写信会先想开头吗？'))
        chosen=v.choose()[1]
        self.assertNotIn('？',chosen)
        self.pair('你今天过得怎么样呀？',chosen)

 def test_old_correction_order(self):
    self.pair('先聊点别的吧','好。')
    self.c.recall.earlier=Mock(return_value=[dict(role=r,content=t) for r,t in [('user','周一去'),('assistant','周一'),('user','改为周五'),('assistant','明白')]])
    recalled=self.c._context('之前说的是周几？')
    self.assertEqual([m['content'] for m in recalled[:4:2]],['周一去','改为周五'])
 def test_picture_thread(self):
    self.pair('【图片】','蓝色礼盒。',self.img)
    for q in ['上面系的是什么？','中间摆了什么','它的配色怎么样？','她穿的是什么？']:
        self.assertEqual(image_followup(self.c,q)['jpeg'],self.img['jpeg'])
    for q in ['我刚才说的见面改到什么时候了？','那我和谁去？','我喜欢你','换个话题，上面那个不用管了。']:
        self.assertIsNone(image_followup(self.c,q))

 def test_latest_plan(self):
    from companion import revised_plan
    self.pair('这周六上午九点我要和小林去图书馆复习离散数学，只有半小时。','好。')
    self.pair('计划改了，换成周日下午三点，还是原来那个人和地方。','知道了。')
    self.pair('【图片】','蓝色的礼盒。',self.img)
    for q in ('我和谁、在哪儿、几点见？','我刚才说的见面改到什么时候了？','那我和谁去，复习什么？'):
        plan=revised_plan(self.c.history,q)
        for item in ['周日下午三点','小林','图书馆','离散数学']:self.assertIn(item,plan)
        self.assertNotIn('周六',plan)
    for q in ['原来是几点见面？','你跟谁去？','明天几点出发去考场？']:
        self.assertFalse(revised_plan(self.c.history,q))
    self.pair('取消了，不去了。','好。')
    self.assertFalse(revised_plan(self.c.history,'我和谁、在哪儿、几点见？'))
 def test_bare_friend(self):
    from conversation import _bare_remark
    self.assertEqual(_bare_remark('这头像里的双马尾和猫耳好可爱，感觉你朋友心情不错呢～'),'这头像里的双马尾和猫耳好可爱。')
    self.assertEqual(_bare_remark('礼盒上有个银色蝴蝶结。'),'礼盒上有个银色蝴蝶结。')
 def test_daily_invention(self):
    v=Variety('今天过得怎么样？',self.c.history)
    self.assertTrue(v.problem('今天挺好的，刚帮朋友整理好笔记。'))

 def test_wrong_relative_day(self):
    from companion import schedule_answer
    q='我和谁、在哪儿、几点见？'
    k='周日下午三点我要和小林去图书馆复习离散数学，只有半小时。 最新更正：计划改了，换成周日下午三点，还是原来那个人和地方。'
    self.assertEqual(schedule_answer(k,q,'你今天下午三点要和小林在图书馆见面复习离散数学哦~不过记得只看半小时就好啦！'),'你周日下午三点要和小林在图书馆见面复习离散数学哦。')
    self.assertEqual(schedule_answer(k,q,'你和小林下午三点在图书馆见。'),'你和小林周日下午三点在图书馆见。')
    self.assertEqual(schedule_answer(k,'那我和谁去？','和小林一起去。'),'和小林一起去。')
    self.assertEqual(schedule_answer('',q,'今天上午。'),'今天上午。')
 def test_separate_events(self):
    from companion import revised_plan
    self.pair('周一我有面试。','我记住了')
    self.pair('比赛改到周四下午。','好呀')
    self.assertFalse(revised_plan(self.c.history,'面试改到什么时候了？'))
    self.pair('下周二我参加比赛。','好')
    self.pair('可能改到星期五或周日。','还没有确定。')
    self.assertFalse(revised_plan(self.c.history,'我哪天比赛？'))

 def test_no_fake_calendar(self):
    from companion import schedule_answer
    actual=schedule_answer('周日我和小林去复习。','我和谁去？','你和你的小林朋友一起去图书馆，准备复习离散数学哦。我这就把日程安排更新好啦！')
    self.assertEqual(actual,'你和小林一起去图书馆，准备复习离散数学哦。')

 def test_no_contradictory_afterthought(self):
    from companion import schedule_answer
    k='周日下午三点我和小林在图书馆见面。'
    q='我和谁、在哪儿、几点见？'
    a='你是在周日下午三点和小林在图书馆见面。'
    self.assertEqual(schedule_answer(k,q,a+'我懂啦，既然计划没变就按这个来咯～'),a)
    split='你和小林约在周日下午三点。记得在图书馆门口见。'
    self.assertEqual(schedule_answer(k,q,split),split)
 def test_companion_changed(self):
    from companion import revised_plan
    self.pair('周二我和小林在图书馆复习。','好呀')
    self.pair('改到后天，改跟小张去。','知道了')
    self.assertFalse(revised_plan(self.c.history,'我和谁去？'))

 def test_no_status_spoken(self):
    from companion import schedule_answer
    line='你周日下午三点和小林去图书馆复习离散数学。'
    self.assertEqual(schedule_answer(line,'那我和谁去，复习什么？',line+'当前问题回答完毕。'),line)
    self.assertEqual(schedule_answer(line,'那我和谁去？',line+'复习前可以先看题。'),line+'复习前可以先看题。')

 def test_single_time_replay(self):
    from companion import revised_plan,schedule_answer
    self.pair('周六上午我要参加演讲比赛，有点紧张。','放轻松。')
    self.pair('先给我一句鼓励吧。','你可以的！')
    self.pair('再来一句。','上台就是胜利。')
    self.pair('我记错了，比赛改到周日上午了。','好呀。')
    q='我刚才说比赛改到哪天了？'
    k=revised_plan(self.c.history,q)
    self.assertIn('周日上午',k)
    self.assertEqual(schedule_answer(k,q,'你刚才说比赛改到了周日上午了。你好呀！'),'你刚才说比赛改到周日上午了。')
    more='你刚才说比赛改到周日上午了。地点是在学校。'
    self.assertEqual(schedule_answer(k,'我说比赛改到哪天了，在哪里？',more),more)

 def test_fields_left_unchanged(self):
    from companion import acknowledge_change
    q='计划改了，换成周日下午三点，还是原来那个人和地方。'
    self.assertEqual(acknowledge_change(q,'周日下午三点复习离散数学吗？时间地点都变啦。'),'好，那就改到周日下午三点，人和地点都照旧。')
    ok='还是原来的地方，周日下午三点见吧。'
    self.assertEqual(acknowledge_change(q,ok),ok)
    self.assertEqual(acknowledge_change('要不换成周日下午三点，地点照旧？','你想换个地方吗？'),'你想换个地方吗？')
    self.assertEqual(acknowledge_change('改到星期二，地点不变。','现在改到星期三。'),'好，那就改到星期二，地点照旧。')

 def test_same_photo_fresh_detail(self):
    from conversation import _photo_history,_picture_echo
    self.pair('【图片】','这个蓝色的礼物盒看着就让人心情变好，那个银色的蝴蝶结系得真漂亮，感觉里面装的一定是份惊喜。',self.img)
    self.pair('上面系的是什么？','一根银色的丝带。',self.img)
    past=_photo_history(self.c,self.img)
    self.assertEqual(1,len(past))
    self.assertTrue(_picture_echo('这蓝色的盒子看着就让人心情变好，那个银色的蝴蝶结系得真漂亮，感觉里面装的一定是份惊喜。',past))
    self.assertFalse(_picture_echo('银色配蓝色很清爽，像冬天的晴空。',past))
 def test_date_clean_after_switch(self):
    from companion import schedule_answer
    p='周日下午三点我和小林去图书馆复习离散数学。'
    self.assertEqual(schedule_answer(p,'我刚才说的见面改到什么时候了？','你刚才是说把周日下午三点去图书馆复习离散数学的约定改了呀，不过你看最后更正的又是那个时间、那个人和那个地方～就像之前一样对吧！'),'你刚才说改到周日下午三点了。')
    self.assertEqual(schedule_answer(p,'和谁去？','既然计划没变，那周日下午三点和小林去。'),'周日下午三点和小林去。')

 def test_no_rewrite_subject(self):
    from companion import schedule_answer
    k='周日下午三点我要和小林去图书馆复习离散数学，只有半小时。'
    self.assertEqual(schedule_answer(k,'那我和谁去，复习什么？','那咱们就把离散数学换成闲聊吧？'),'你要和小林去图书馆复习离散数学。')
 def test_second_image_retry(self):
    old='蓝色的礼盒配着银色蝴蝶结，让人很想拆开。'
    self.pair('【图片】',old,self.img)
    self.c.request=Mock(side_effect=[io.StringIO(json.dumps({'choices':[{'message':{'content':old}}]})) for _ in range(2)])
    result=complete(self.c,'【图片】',attachment=self.img)
    self.assertNotEqual(result,old)
    self.assertEqual(self.c.request.call_count,2)

 def test_image_not_sender(self):
    from conversation import _bare_remark
    self.assertEqual(_bare_remark('这头像里的双马尾发饰挺显眼的，感觉你选头像时挺花心思的嘛～'),'这头像里的双马尾发饰挺显眼的。')
    self.assertEqual(_bare_remark('你看，光从左边照过来了。'),'你看，光从左边照过来了。')

 def test_no_misc_duration(self):
    from companion import schedule_answer
    self.assertEqual(schedule_answer('周日下午三点我和小林见面。','我刚才说的见面改到什么时候了？','周日下午三点嘛，不过只和你说半小时哦。'),'周日下午三点嘛。')
