import sys, unittest
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parents[2]/'pet-demo')]
import numpy as np
import word_alignment as wa
from audio_director import Clip
from unittest.mock import patch

class Clock(unittest.TestCase):
    def setUp(self):
        self.x=.2*np.ones(32000,dtype='float32')
        self.txt='先说谢谢'
        self.times=np.array([[0,110],[110,250],[250,530],[530,1000]])
    def test_alignment_survives_queue(self):
        with patch.object(wa,'align',return_value=self.times):
            markers=wa.MandarinTimeline().align(self.x,32000,self.txt,'中文')
        clip=Clip(self.x,32000,'默认',self.txt,markers)
        self.assertEqual(clip.marks,[0,110,250,530])
        self.assertEqual(clip.alignment,'fa-zh')
        np.testing.assert_array_equal(clip.audio,self.x)
    def test_reject_backwards(self):
        clip=Clip(self.x,32000,'默认',self.txt,{'character_times':self.times[::-1]})
        self.assertEqual(clip.alignment,'estimate')
        self.assertTrue(np.all(np.diff(clip.marks)>0))
    def test_mixed_input(self):
        self.assertIsNone(wa.align(self.x,32000,'hello，管理员'))
        self.assertIsNone(wa.align(self.x,32000,self.txt,0))
    def test_preserve_existing_visemes(self):
        clip=Clip(self.x,32000,'默认',self.txt,[(0,1,'O')])
        self.assertEqual(clip.vowels[24],'O')
if __name__=='__main__':unittest.main()
