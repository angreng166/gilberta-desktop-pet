"""Standalone transport and retry checks. No microphone, model or service."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import ast, sys, threading, time, unittest
import numpy as np
here=Path(__file__).resolve().parent
import audio_director as ad
from test_audio_director import FakeDevice,Synth

class Flow(unittest.TestCase):
    def test_gap_after_failed_and_silent_input(self):
        director=ad.DirectorAudio()
        turn=director.begin()
        turn.beats=('甲','乙','丙','丁')
        actual=[];staged=[]
        def announcement(text,emotion):
            take={}
            director.snapshot(take,True)
            actual.append((turn.clip.seq,turn.part,take['director']['beat'],
                           turn.audio_buffer_until>=time.perf_counter()))
        def prepare(turn,clip,index):
            staged.append(index)
        with patch.object(ad.sd,'OutputStream',side_effect=FakeDevice),patch.object(ad,'stage_clip',side_effect=prepare):
            speaker=director.speaker(Synth(),on_clause=announcement)
            for text in ('第一','failed','silent','第四'):speaker.say(text)
            speaker.close()
            speaker.join()
        self.assertEqual(staged,[0,3])
        self.assertEqual(actual,[(1,0,'甲',True),(2,3,'丁',True)])
        self.assertAlmostEqual(turn.audio_buffer_until,turn.clip.epoch+turn.clip.duration)
    def test_bounded_first_and_no_second_hold(self):
        worker=SimpleNamespace(_submitted=3.,clauses=[('', '甲乙丙丁'),('', '丁戊己庚')])
        clip=SimpleNamespace(duration=4.5)
        reserve=ad.TimedSpeaker._head_start
        self.assertEqual(reserve(worker,clip,0,6.),0.)
        self.assertTrue(.4 <= reserve(worker,clip,0,8.5)-8.5 <= .5)
        self.assertEqual(reserve(worker,clip,1,8.5),0.)
        clip.duration=5.7
        self.assertEqual(reserve(worker,clip,0,8.5),0.)

    def test_retry_continues_same_beat(self):
        # Extract this function only. Importing service.py would start the app.
        tree=ast.parse((here/'service.py').read_text(encoding='utf8'))
        wrapper=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='reliable_synth')
        for mode in ('error','silent','cancel','replaced'):
            director=SimpleNamespace(active=object())
            obj=SimpleNamespace(_index=1,_last_kind='安慰',reference='温柔',_register=61,
                                cancelled=lambda:mode=='cancel',lock=threading.Lock())
            calls=[]
            def render(text,emotion,lang):
                calls.append((obj._index,obj.reference,obj._last_kind,obj._register))
                obj._index+=1;obj._last_kind='兴奋';obj.reference='欣喜';obj._register=67
                if len(calls)==1:
                    if mode=='replaced':director.active=object()
                    if mode!='silent':raise ValueError('invalid clip')
                    return np.zeros(100),100,None
                return np.ones(100),100,None
            obj.synth=render
            env={'director':director,'stable':obj}
            exec(compile(ast.Module(body=[wrapper],type_ignores=[]),'service.py','exec'),env)
            if mode in ('cancel','replaced'):
                with self.assertRaises((ValueError,InterruptedError)):env['reliable_synth']('试读')
                self.assertEqual(len(calls),1)
            else:
                env['reliable_synth']('试读')
                self.assertEqual(calls,[(1,'温柔','安慰',61)]*2)
                self.assertEqual(obj._index,2)

if __name__=='__main__':unittest.main()
