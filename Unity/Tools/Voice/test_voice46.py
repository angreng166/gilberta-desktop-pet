import unittest
import numpy as np
import voice_stability as vs
import mandarin_expression as me
import test_cue_context as cc

class Voice46(unittest.TestCase):
    def test_echo(self):
        self.assertLess(vs._score('我会一直陪在你的身边','我会一直陪在陪在你的身边'),.48)
    def test_literal(self):
        for text in ('快来快来我给你看','哈哈哈我明白了','我想一想再说吧'):
            self.assertEqual(vs._score(text,text),1.)
    def test_cold(self):
        mood,take,x=cc.Context().recorded('呵呵，','这一点都不好笑。')
        self.assertEqual((mood,take),('冷淡','he_dry46'))
        self.assertLess(np.max(abs(x)),.9)
        self.assertNotEqual(cc.Context().recorded('呵呵，','你真可爱。')[1],take)
    def test_vowel(self):
        x=np.zeros(32000);x[16800:17920]=.17;x[23000:27000]=.8
        c=me._vowel_center(x,32000,np.arange(.1,.91,.01),.5)
        self.assertTrue(.50<c<=.542)
    def test_quiet(self):
        self.assertEqual(me._vowel_center(np.zeros(32000),32000,np.arange(.1,.91,.01),.5),.5)
    def test_consonant(self):
        sr=32000;t=np.arange(sr)/sr
        x=.12*np.sin(t*1560);x[13000:13100]+=.25*np.sin(t[13000:13100]*40000)
        y=vs._finish([x],sr,['先走。'])
        self.assertTrue(np.isfinite(y).all() and max(abs(y))<1.)

    def test_particle(self):
        self.assertTrue(vs._same_pickup('还是被你发现啦。','还是被你发现了'))
        self.assertFalse(vs._same_pickup('还是被你发现啦。','还是被你发现'))
        self.assertFalse(vs._same_pickup('还是被你发现啦。','还是被他发现了'))
