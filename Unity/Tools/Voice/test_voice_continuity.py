"""Offline tests for post-synthesis joins. No model launch or playback."""
import unittest
from types import SimpleNamespace
import numpy as np
from voice_stability import _trim, _shorten_quiet, _smooth_pickup, StableVoice
from mandarin_expression import register


class VoiceContinuity(unittest.TestCase):
    sr = 32000

    def wave(self, seconds, peak, hz=320):
        t = np.arange(round(self.sr * seconds)) / self.sr
        return (peak * np.sin(2*np.pi*hz*t)).astype('float32')

    def test_quiet_edges_and_middle(self):
        # The stressed vowel raises the old trim threshold above the
        # lower-level fricative, medial particle and soft ending.
        soft = self.wave(.09, .0032, 3500)
        loud = self.wave(.31, .48)
        pause = np.zeros(self.sr//4, dtype='float32')
        x = np.concatenate((soft, loud, pause, soft, pause, loud, soft))
        np.testing.assert_array_equal(_shorten_quiet(_trim(x,self.sr),self.sr),x)
        y = _trim(np.concatenate((loud,pause,pause,loud)), self.sr)
        self.assertLess(len(y), 2*len(loud)+len(pause))

    def test_praat_voiced_bridge(self):
        x = self.wave(1.3,.22)
        voiced=[]
        measured=register(x,self.sr,voiced=voiced)
        self.assertAlmostEqual(measured, register(x,self.sr), places=4)
        times=voiced[0]
        clean,level,db=_smooth_pickup(x,self.sr,times,None)
        self.assertIs(clean,x)
        self.assertEqual(db,0.)
        for diff,expected in ((1.6,0.),(8.,-1.28),(-6.,.75)):
            out,tail,gain=_smooth_pickup(x,self.sr,times,level-diff)
            self.assertAlmostEqual(gain,expected)
            self.assertEqual(len(out),len(x))
            self.assertEqual(tail,level)
            self.assertEqual(out.dtype,x.dtype)
            np.testing.assert_array_equal(np.signbit(out),np.signbit(x))
            np.testing.assert_array_equal(out[self.sr//2+2000:],x[self.sr//2+2000:])
            self.assertLess(abs(register(out,self.sr)-measured),.02)

    def test_guard_short_weak_and_hot(self):
        times=np.arange(.04,1.25,.01)
        x=self.wave(1.3,.15)
        for data,centres,prior in ((x,times[:9],-35.), (x,times[50:],-33.),
                                   (x*.01,times,-23.)):
            self.assertIs(_smooth_pickup(data,self.sr,centres,prior)[0],data)
        x[300]=.952
        y,_,db=_smooth_pickup(x,self.sr,times,-12.)
        self.assertLessEqual(np.max(abs(y)),.954)
        self.assertEqual(db,0.)

    def test_new_turn_resets_level(self):
        voice=StableVoice(SimpleNamespace(synth=None))
        voice.context=lambda:SimpleNamespace(number=13)
        voice._tail_level=-22.
        voice._prepare(['我在这里。'],'默认')
        self.assertIsNone(voice._tail_level)
        voice._tail_level=-20.
        voice._prepare(['慢慢说。'],'默认')
        self.assertEqual(voice._tail_level,-20.)


if __name__=='__main__':unittest.main()
