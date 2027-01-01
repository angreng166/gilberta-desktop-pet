"""Offline tests for recorded vocal cues. Never open an audio output device."""
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

import numpy as np

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / 'pet-demo'))
sys.path.insert(0, str(here))
try:
    import sounddevice
except ImportError:
    # Some local synthesis runtimes contain no PortAudio bindings.
    sounddevice = types.ModuleType('sounddevice')
    sounddevice.OutputStream = None
    sounddevice.CallbackAbort = RuntimeError
with patch.dict(sys.modules, {'sounddevice':sounddevice}):
    import audio_director as ad
import performance as pf
import reaction_director as rd
import vocal_cues as vc


class Timed(np.ndarray):
    pass


def clip_from(parts):
    chunks = []
    timeline = []
    n = 0
    for text, mood, samples in parts:
        chunks.append(samples)
        timeline.append((text, mood, n, n + len(samples)))
        chunks.append(np.zeros(3930, dtype='float32'))
        n += len(samples) + 3930
    audio = np.concatenate(chunks).view(Timed)
    audio.cue_timeline = timeline
    return ad.Clip(audio, 32000, '', ''.join(p[0] for p in parts))


def timed(*items):
    length = items[-1][3]
    return types.SimpleNamespace(
        text=''.join(t for t, *_ in items), length=length,
        reactions=[(t, mood, a, a+100, b, 0, 0) for t, mood, a, b in items])


class Timing(unittest.TestCase):
    def setUp(self):
        self.turn = types.SimpleNamespace(enabled=True, user_text='今天聊什么呢', beats=['平静轻'])
        recent = pf.recent.copy()
        self.addCleanup(pf.recent.__setitem__, slice(None), recent)

    def stage(self, clip, plan=None):
        return rd.apply(self.turn, clip, 0, plan, '平静轻', [])

    def test_every_recorded_variant(self):
        for word, (mood, variants, _) in vc.CUES.items():
            for take in variants:
                with self.subTest(word=word, take=take):
                    samples = vc._join(take)
                    clip = clip_from([(word, mood, samples)])
                    plan = self.stage(clip)
                    self.assertTrue(plan['reaction'])
                    self.assertIn(plan['pick'], pf.SPEECH_IDS)
                    self.assertEqual(plan['voiceFace'], plan['expression'] + 1)
                    self.assertEqual(clip.alignment, 'cue+speech')
                    self.assertEqual(len(clip.marks), len(word))
                    self.assertEqual(len(clip.vowels), len(clip.level))
                    self.assertEqual(len(clip.reactions), 1)
                    _, _, a, peak, b, *_ = clip.reactions[0]
                    self.assertTrue(0 <= a <= peak < b <= clip.length)
                    self.assertEqual(plan['faceCues'][0][0], peak)
                    self.assertEqual(plan['anchorMs'], peak if plan['phase']==1 else 0)
                    np.testing.assert_array_equal(clip.audio[:len(samples)], samples)

    def test_sound_context(self):
        for text, body, expected in [
            ('滴滴答答', '', '听声'), ('滴嗒滴嗒', '', '听声'),
            ('叮咚', '门铃响了', '听声'), ('叮咚', '礼物到了', '揭晓'),
            ('咔嚓', '相机准备好啦', '拍照'), ('咔嚓', '树枝断了', '听声'),
            ('哇', '吓了我一跳', '惊恐'), ('哇', '别怕', '安慰'),
            ('嗯？', '', '疑惑'), ('嗯。', '', '赞同'), ('哼', '才没有呢', '傲娇'),
            ('嘿咻', '没有成功', '认真'), ('嘿咻', '搞定啦', '得意'),
        ]:
            with self.subTest(text=text, body=body):
                self.assertEqual(rd.category(text, vc.CUES[vc.key(text)][0], body), expected)

    def test_first_stress_not_louder_repeat(self):
        pulse = np.repeat([0., .04, .16, .1, 0., .28, 0.], 320*5)
        clip = clip_from([('哈哈', '欢笑', pulse)])
        self.assertTrue(50 <= clip.reactions[0][3] < 150)

    def test_isolated_click_is_not_the_gesture_anchor(self):
        rms = np.r_[.8,np.zeros(12),np.full(9,.15),np.zeros(8)]
        self.assertTrue(13 <= rd._stroke(rms,.01) < 22)

    def test_original_pickups_with_and_without_a_following_phrase(self):
        for word, mood, tone, action in [('欸嘿，','俏皮','高兴强',13),('嗯？','亲昵','平静轻',223)]:
            for tail, phase in [(0,2),(1020,1)]:
                with self.subTest(word=word, tail=tail):
                    clip = timed((word,mood,0,220))
                    if tail:
                        clip = timed((word,mood,0,220), ('真的吗？','',320,tail))
                    p = rd.apply(self.turn,clip,0,None,tone,[])
                    self.assertEqual((p['pick'],p['phase']),(action,phase))
                    self.assertEqual(p['anchorMs'],100 if phase==1 else 0)
                    self.assertEqual(p['leadMs']%10,0)
                    self.assertEqual(p['faceCues'][0][0],100)
        self.assertEqual(rd.category('欸嘿，','俏皮','别夸我啦。','开心强'),'害羞')

    def test_mid_phrase_pivot_owns_only_the_remaining_room(self):
        c = timed(('嗯嗯，','亲昵',0,350), ('我已经知道了，','',490,2500),
                  ('哈哈，','欢笑',2660,3150), ('唉，','失落',3430,3800),
                  ('其实是我弄错了。','',3910,5900))
        p = self.stage(c)
        self.assertEqual(p['changePick'],0)
        self.assertEqual(p['emotionTrack'][-1][2],4)
        self.assertEqual(p['pick'],148)

    def test_bad_or_trimmed_timeline(self):
        a = np.ones(3200).view(Timed)
        c = types.SimpleNamespace(audio=a[:2560],step=320,rate=32000,length=80,lead=0)
        a.cue_timeline = [('嗯','赞同',0,3200)]
        self.assertEqual(rd.measure(c,a,np.ones(8),.01)[0][4],80)
        a.cue_timeline = [('哦','意外',0,1880),('呀','意外',1820,3180)]
        self.assertEqual(rd.measure(c,a,np.ones(8),.01),[])

    def test_speech_marks_include_local_silence_once(self):
        clip = types.SimpleNamespace(text='哈好呀', rate=32000, step=320, lead=.02, marks=[],
                 reactions=[('哈','愉快',0,50,150,0,17), ('好呀','',280,360,610,22,63)])
        received = []
        def mandarin(text, rms, threshold, step, marks, bounds):
            received.append(bounds)
            marks.extend([0] if text=='哈' else [0,150])
            return ['E'] * len(rms)
        rd.local_mouth(clip, np.ones(63), .01, mandarin,
                       [(0,150),(280,430),(430,610)])
        self.assertIsNone(received[0])
        self.assertEqual(received[1][:,0].tolist(), [80,230])
        self.assertEqual(clip.marks,[0,280,430])

    def test_no_repeated_gesture_before_reversal(self):
        clip = timed(('哈哈，','欢笑',0,620), ('哈哈，','欢笑',1250,1810),
                     ('不过，','',1930,2520), ('唉，','失落',2680,3150),
                     ('还是来晚了。','',3310,5600))
        p = self.stage(clip)
        self.assertEqual(p['changeMs'],2680)
        self.assertEqual(p['changeFace'],51)
        self.assertFalse(p['hold'])
        self.assertTrue(clip.text.endswith(p['changeText']))

    def test_short_setup_does_not_laugh_early(self):
        clip = timed(('我刚才还在担心，','',0,1870), ('哈哈！','欢笑',2040,2500))
        old = dict(beat='开心强',pick=616,phase=1,expression=34,leadMs=100,hold=True,
                   changePick=13,changeMs=1120,stressMs=1420,faceCues=[[1950,83,84]])
        p = self.stage(clip,old)
        self.assertEqual((p['expression'],p['pick'],p['leadMs']),(83,0,0))
        self.assertNotIn('changeMs',p)
        self.assertNotIn('stressMs',p)
        self.assertEqual(p['faceCues'],[[2140,89,83]])
        self.assertEqual(p['emotionTrack'],[[2040,2500,2,89]])

    def test_consecutive_brief_reactions(self):
        clip = timed(('噗嗤，','俏皮',0,310),('噗嗤，','俏皮',410,730),
                     ('咦？','疑惑',900,1240))
        p = self.stage(clip)
        self.assertEqual(p['pick'],0)
        self.assertEqual(p['emotionTrack'],[[0,730,2,72],[900,1240,5,66]])
        self.assertEqual([q[0] for q in p['faceCues']],[100,1000])

    def test_setup_and_late_laugh(self):
        clip = timed(('我本来还没看懂，','',0,1340), ('哈哈，','欢笑',1500,2050),
                     ('这个也太好玩了。','',2200,3500))
        p = self.stage(clip)
        self.assertEqual(p['anchorMs'],1600)
        self.assertEqual(p['pick'],616)
        self.assertEqual((p['changePick'],p['changeMs'],p['changeFace']),(0,1500,34))

    def test_serious_words_after_repeated_laughter(self):
        p = self.stage(timed(('哈哈，','欢笑',0,580),('哈哈，','欢笑',720,1240),
                             ('这次我们说正事。','',1440,3900)))
        self.assertEqual((p['changeMs'],p['changeFace']),(1440,58))

    def test_no_override_for_literal_or_quiet(self):
        clip = timed(('哈哈。','欢笑',0,580))
        quiet = dict(quiet=True)
        self.assertIs(self.stage(clip,quiet),quiet)
        self.turn.user_text='只读原话'
        self.assertIsNone(self.stage(clip))


if __name__ == '__main__':
    unittest.main()
