import io, json, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock
from companion import Chat
from conversation import complete,image_followup
from reply_variety import Variety
from chat_view import ChatWindow

class ChatTests(unittest.TestCase):
 def setUp(self):
    folder=tempfile.TemporaryDirectory()
    self.addCleanup(folder.cleanup)
    self.c=Chat(Path(folder.name),None)
    self.c.vision=True
    self.c.directed=False
    self.c.request=Mock(side_effect=AssertionError('unexpected request'))
    self.img={'kind':'图片','jpeg':'test'}
 def send(self,caption):
    obj=Mock(typing_quote='',draft=self.img,finding=False,chat=self.c)
    obj.busy.return_value=False
    obj.field.get.return_value=caption
    obj.live.latest.return_value=self.img
    ChatWindow.send(obj)
    line=obj.panel.submit.call_args[0][0]
    self.assertEqual(line.shared,self.img)
    self.assertEqual(line,'【图片】'+caption)
    return str(line)
 def picture(self,caption='',answer='蓝色的天空看着很舒服。'):
    text=self.send(caption)
    raw=json.dumps({'choices':[{'message':{'content':answer}}]})
    self.c.request=Mock(side_effect=lambda *a,**k:io.StringIO(raw))
    self.c.turn=NS(enabled=False,user_text=text,shared=self.img)
    out=''.join(s for _,s in self.c.reply_stream(text))
    self.assertEqual(self.c.journal.rows[-1][0],text)
    self.assertNotIn('test',self.c.journal.path.read_text('utf8'))
    return out,self.c.request.call_args[0][1]['messages']
 def test_plain_image(self):
    a,msg=self.picture(answer='好漂亮！（注：仅基于可见内容描述。）')
    self.assertEqual(a,'好漂亮！')
    self.assertNotIn('这张图里有什么',str(msg))
    self.assertTrue(image_followup(self.c,'背景是什么颜色？'))
 def test_caption(self):
    a,msg=self.picture('好看吗？')
    self.assertIn('好看吗？',msg[-1]['content'][1]['text'])
 def test_visual_instruction(self):
    self.c._remember('我发张图片，帮我翻译里面的字。','好呀。')
    a,msg=self.picture()
    self.assertIn('翻译',msg[0]['content'])
 def test_bare_no_invented_followup(self):
    a,_=self.picture(answer='这件红衣服真好看！你是刚打完游戏吗？')
    self.assertEqual(a,'这件红衣服真好看！')
 def test_simple_color(self):
    a,_=self.picture('最明显的是什么颜色？','红色。旁边似乎有武器。')
    self.assertEqual(a,'红色。')
 def test_color_reversed(self):
    a,_=self.picture('图里最显眼的颜色是什么？','图里最显眼的颜色是红色。再来一段描述。')
    self.assertEqual(a,'图里最显眼的颜色是红色。')
 def test_new_photo(self):
    self.c._remember('【图片】这是谁','上图是小猫。')
    a,msg=self.picture()
    self.assertNotIn('小猫',str(msg))
 def chat(self,q,bad='随便说点什么。'):
    self.c.turn=NS(user_text=q,enabled=False,beats=(),shared=None)
    self.c._answer=Mock(return_value=bad)
    return ''.join(x for _,x in self.c.reply_stream(q))
 def test_correction(self):
    self.c._remember('你好','你刚才说你喜欢我呀。')
    self.assertNotIn('明明',self.chat('我可没说','你明明说了。'))
 def test_again(self):
    self.c._remember('再鼓励一下我','你已经走了这么远了！')
    self.assertNotIn('零食',self.chat('再来','不如聊聊零食。'))
 def test_punctuation(self):
    self.c._remember('你好','你好！')
    a=self.chat('？？/');b=self.chat('？？？')
    self.assertNotEqual(a,b)
    self.assertNotIn('问候',a+b)
 def test_negative(self):
    self.assertNotIn('开心',self.chat('我真的不喜欢你了','就算你不喜欢我也好开心哦！'))
 def test_jab(self):
    bad='我虽然有时候反应慢半拍，但我把重要的事都记住了。'
    self.c._remember('你个大笨蛋',bad)
    self.assertNotEqual(self.chat('你这个笨蛋',bad),bad)
 def test_action(self):
    self.c._remember('不想学了','要看书。')
    self.assertIn('动作',self.chat('你怎么没做动作','先把书翻开吧。'))
