"""Offline voice clock regressions, no model, sound card or network required."""
from pathlib import Path
from types import SimpleNamespace
import json
import queue
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / 'pet-demo'))
sys.path.insert(0, str(here))
import audio_director as ad
import numpy as np


SR = 32000


def wave(onset=.02, sustain=.15, tail=.03):
    signal = np.sin(np.arange(round(SR*sustain)) * 2*np.pi * 680/SR)
    return np.pad(.24*signal, (round(SR*onset), round(SR*tail))).astype('float32')


class MouthTiming(unittest.TestCase):
    def test_mandarin_and_pause(self):
        clip = ad.Clip(np.tile(wave(), 5), SR, '', '你好吗乌鹅')
        self.assertEqual([clip.vowels[i*20+9] for i in range(5)], list('IAAUE'))
        self.assertEqual(clip.vowels[37:45], ['N']*8)
        self.assertEqual(len(clip.mouth), 2*len(clip.level))
        self.assertEqual(clip.mouth[19], 'I')

    def test_uneven_syllables(self):
        audio = np.concatenate([wave(sustain=t) for t in (.12,.26,.18)])
        clip = ad.Clip(audio, SR, '', '你我他')
        self.assertEqual([clip.vowels[i] for i in (8,32,57)], list('IOA'))
        self.assertEqual(clip.vowels[15], 'N')
        self.assertEqual(clip.vowels[46], 'N')

    def test_explicit_alignment_precedes_estimates(self):
        clip = ad.Clip(wave(), SR, '', '你', [(0., .2, 'O')])
        self.assertEqual(clip.vowels[8], 'O')


class Synth:
    def synth(self, text, emotion, lang):
        if text == 'failed':
            raise ValueError('bad waveform')
        if text == 'silent':
            return np.zeros(3200, 'float32'), SR, None
        return wave(), SR, None


class FakeDevice:
    """Independent clock, with callbacks 2 blocks ahead of DAC."""
    def __init__(self, samplerate, callback, **kwargs):
        self.active = False
        self.samplerate = samplerate
        self.callback = callback
        self.latency = .020
        self.start_at = None
        self.frames = 0

    def process(self):
        block = np.empty((320, 1), 'float32')
        while self.active:
            now = time.perf_counter()
            stamp = SimpleNamespace(currentTime=now, outputBufferDacTime=now+self.latency)
            try:
                self.callback(block, len(block), stamp, SimpleNamespace(output_underflow=False))
            except ad.sd.CallbackAbort:
                break
            self.frames += len(block)
            time.sleep(len(block) / self.samplerate)
        self.active = False

    def start(self):
        self.active = True
        self.worker = threading.Thread(target=self.process, daemon=True)
        self.worker.start()

    def abort(self):
        self.active = False

    def close(self):
        self.worker.join(1)


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.outbox = queue.Queue(maxsize=3)
        self.director = ad.DirectorAudio()
        self.turn = self.director.begin()

    def track(self, **kw):
        clip = ad.Clip(wave(**kw), SR, '开心', '不应写日志')
        clip.epoch = 10.
        self.director.prepare(self.turn, clip)
        return clip

    def state(self, t=None, enabled=True):
        state = {}
        self.director.snapshot(state, enabled, t)
        return state

    def test_context_follows_audio_segments(self):
        self.turn.beats=('安慰轻','倾听中')
        for expected in ('安慰轻','倾听中','倾听中'):
            self.track()
            self.assertEqual(self.state(10.07)['director']['beat'],expected)
        self.assertNotIn('beat',self.state(10.07,False)['director'])

    def test_context_isolated_after_interrupt(self):
        self.track()
        self.turn.beats=('开心强',)
        self.director.interrupt(self.outbox)
        self.assertNotIn('beat',self.state(10.08)['director'])
        self.turn=self.director.begin()
        self.track()
        self.assertNotIn('beat',self.state(10.08)['director'])

    def test_context_rejects_invalid_labels(self):
        import io
        from context_director import classify
        for answer in ('504','开心强,道歉中','解释大','跳舞中',''):
            def request(*args,**kwargs):
                return io.StringIO(json.dumps({'choices':[{'message':{'content':answer}}]}))
            self.assertEqual(classify(request,[],'测试',['测试']),())

    def test_first_voiced_frame(self):
        clip = self.track()
        self.assertEqual(clip.length, 150)
        self.assertEqual(clip.lead, .02)
        d = self.state(10.005)['director']
        self.assertFalse(d['speaking'])
        self.assertLess(d['elapsedMs'], 0)
        self.assertTrue(self.state(10.021)['director']['speaking'])

    def test_clock_not_poll_count(self):
        self.track()
        for now in [10.02, 10.05, 10.13, 10.19]:
            d = self.state(now)['director']
            self.assertAlmostEqual(d['elapsedMs'], (now-10.02)*1000, delta=1.01)
        self.assertFalse(d['speaking'])
        self.assertFalse(d['done'])
        self.director.finish(self.turn)
        self.assertTrue(self.state(now)['director']['done'])

    def test_quiet_edge_and_viseme(self):
        self.track()
        self.assertEqual(self.state(10.01)['level'], 0)
        self.assertGreater(self.state(10.10)['level'], .1)
        self.assertIn(self.state(10.10)['viseme'], list('AIUEO'))
        self.assertEqual(self.state(10.20)['viseme'], '')

    def test_cancel_mutes_immediately(self):
        self.track()
        self.director.interrupt(self.outbox)
        now = self.state(10.05)
        self.assertTrue(now['director']['interrupted'])
        self.assertTrue(now['director']['done'])
        self.assertFalse(now['director']['speaking'])
        self.assertEqual(now['level'], 0.)

    def test_only_latest_request(self):
        self.director.submit(self.outbox, '/say', '旧')
        first = self.outbox.get_nowait()
        self.director.submit(self.outbox, '/say', '新')
        self.director.submit(self.outbox, '/say', '最新')
        self.assertIsNone(self.director.begin(first[2]))
        _, text, generation = self.outbox.get()
        self.assertEqual(text, '最新')
        self.assertTrue(self.outbox.empty())
        self.assertGreater(self.director.begin(generation).number, self.turn.number)

    def test_toggle_off_preserves_legacy_queue(self):
        self.track()
        self.assertEqual(self.state(10.05, enabled=False)['director']['seq'], 0)
        for text in ('一','二'):
            self.director.submit(self.outbox, '/say', text)
        self.assertFalse(self.turn.cancel.is_set())
        self.assertEqual(self.outbox.qsize(), 2)

    def test_no_stale_reference_after_discard(self):
        self.track()
        self.director.finish(self.turn)
        self.director.begin()
        d = self.state(10.06)['director']
        self.assertEqual((d['seq'],d['text'],d['speaking']), (0, '', False))

    def test_callback_dac_and_buffer_continuity(self):
        clip = self.track()
        clip.epoch = None
        output = ad.Output(self.turn)
        output.ready.append(clip)
        out = np.empty((320,1), 'float32')
        with patch.object(ad.time, 'perf_counter', return_value=5.0):
            for i in range(4):
                output.fill(out, len(out), SimpleNamespace(currentTime=88.,outputBufferDacTime=88.14), SimpleNamespace(output_underflow=False))
                np.testing.assert_array_equal(out[:,0], clip.audio[i*320:(i+1)*320])
        self.assertAlmostEqual(clip.onset, 5.16, places=6)

    def test_missing_device_timestamps(self):
        clip = self.track()
        clip.epoch = None
        output = ad.Output(self.turn)
        output.latency = .08
        output.ready.append(clip)
        with patch.object(ad.time, 'perf_counter', return_value=5.0):
            output.fill(np.empty((320,1),'float32'),320,
                SimpleNamespace(currentTime=0.,outputBufferDacTime=0.),SimpleNamespace(output_underflow=False))
        self.assertAlmostEqual(clip.onset, 5.10, places=6)

    def test_two_clauses_share_device(self):
        announced = []
        with patch.object(ad.sd, 'OutputStream', side_effect=FakeDevice) as devices:
            speaker = self.director.speaker(Synth(), on_clause=lambda text,_:announced.append((text,time.perf_counter(),self.turn.clip)))
            speaker.say('第一句')
            speaker.say('第二句')
            speaker.close()
            speaker.join()
        self.assertEqual(devices.call_count, 1)
        self.assertEqual([x[0] for x in announced], ['第一句', '第二句'])
        self.assertLess(announced[0][2].seq,announced[1][2].seq)
        for _,at,clip in announced:
            self.assertLess(abs(at-clip.onset),.08)

    def test_failure_and_silence_have_no_pose(self):
        with patch.object(ad.sd, 'OutputStream', side_effect=FakeDevice) as device:
            speaker = self.director.speaker(Synth())
            speaker.say('failed')
            speaker.say('silent')
            speaker.close()
            speaker.join()
        self.assertIsNone(self.turn.clip)
        self.assertIsNotNone(self.turn.error)
        self.assertEqual(device.call_count,0)

    def test_interrupted_queue_retains_sentinel(self):
        with patch.object(ad.sd, 'OutputStream', side_effect=FakeDevice):
            speaker = self.director.speaker(Synth())
            for word in ['第一段', '后续段', '第三段']:
                speaker.say(word)
            speaker.close()
            time.sleep(.03)
            self.director.interrupt(self.outbox)
            waiter=threading.Thread(target=speaker.join,daemon=True)
            waiter.start()
            waiter.join(1.0)
            self.assertFalse(waiter.is_alive())
            self.assertTrue(self.turn.cancel.is_set())

    def test_viseme_error_keeps_audio(self):
        with patch.object(ad,'_vowels',side_effect=RuntimeError):
            clip=self.track()
        self.assertGreater(clip.length,0)
        self.assertTrue(self.state(10.07)['director']['speaking'])
        self.assertEqual(self.state(10.07)['viseme'],'')

    def test_device_can_fall_back_to_safe_buffer(self):
        def open_output(**kwargs):
            if kwargs['latency']=='low':
                raise OSError('no low-latency output on this device')
            return FakeDevice(**kwargs)
        with patch.object(ad.sd, 'OutputStream', side_effect=open_output) as devices:
            speaker = self.director.speaker(Synth())
            speaker.say('后备设备')
            speaker.close()
            speaker.join()
        self.assertEqual(devices.call_count,2)
        self.assertIsNotNone(speaker.first_audio_at)
        self.assertIsNone(self.turn.error)

    def test_caption_exception_does_not_cancel_speech(self):
        def bad_caption(*args):
            raise ValueError('caption layer failed')
        with patch.object(ad.sd, 'OutputStream', side_effect=FakeDevice):
            speaker = self.director.speaker(Synth(), on_clause=bad_caption, on_level=bad_caption)
            speaker.say('话音刚落')
            speaker.say('再接一句')
            speaker.close()
            speaker.join()
        self.assertEqual(self.director.seq,2)
        self.assertIsNotNone(speaker.first_audio_at)
        self.assertIsNone(self.turn.error)

    def test_continuation_tail_keeps_breath_and_clock(self):
        raw=wave(onset=.07,tail=.42)
        raw[-round(.34*SR)]=.00008
        clip=ad.Clip(raw,SR,'平静','测试')
        timing=clip.lead,clip.length
        ad._continuation_tail(clip)
        self.assertEqual(timing,(clip.lead,clip.length))
        np.testing.assert_array_equal(clip.audio,raw[:len(clip.audio)])
        self.assertLess(clip.duration,len(raw)/SR-.19)
        self.assertGreaterEqual(clip.duration,len(raw)/SR-.24)
        self.assertFalse(np.any(raw[len(clip.audio):]))
        self.assertEqual(len(clip.level),len(clip.vowels))
        self.assertEqual(len(clip.mouth),len(clip.level)*2)

    def test_reserve_only_a_predicted_shortfall(self):
        worker=SimpleNamespace(clauses=[('','第一句')],_submitted=5.)
        clip=SimpleNamespace(duration=1.55)
        reserve=ad.TimedSpeaker._head_start
        self.assertEqual(reserve(worker,clip,0,7.),0.)
        worker.clauses.append(('','第二句很长，需要多一点时间。'))
        self.assertEqual(reserve(worker,clip,0,5.1),0.)
        self.assertAlmostEqual(reserve(worker,clip,0,7.),8.15)
        self.assertEqual(reserve(worker,clip,1,7.),0.)
        clip.duration=6.
        self.assertEqual(reserve(worker,clip,0,7.),0.)

    def test_underrun_resume_preserves_sample_order_and_new_epoch(self):
        clip,other=self.track(),self.track()
        clip.epoch=other.epoch=None
        output=ad.Output(self.turn)
        output.ready.append(clip)
        stamp=SimpleNamespace(currentTime=10.,outputBufferDacTime=10.1)
        def render(count,at,under=False):
            out=np.empty((count,1),'float32')
            with patch.object(ad.time,'perf_counter',return_value=at):
                output.fill(out,count,stamp,SimpleNamespace(output_underflow=under))
            return out[:,0]
        a=render(1600,4.)
        b=render(len(clip.audio)-1600,4.12,True)
        np.testing.assert_array_equal(np.r_[a,b],clip.audio)
        self.assertEqual(clip.underflows,1)
        self.assertAlmostEqual(clip.epoch,4.17)
        output.ready.append(other)
        render(500,4.12+(len(clip.audio)-1600)/SR+.043)
        self.assertEqual(other.queue_gap_ms,43)

    def test_no_padding_between_ready_buffers(self):
        first,second=self.track(),self.track()
        first.epoch=second.epoch=None
        output=ad.Output(self.turn)
        output.ready.extend([first,second])
        actual=np.empty((len(first.audio)+len(second.audio),1),'float32')
        output.fill(actual,len(actual),SimpleNamespace(currentTime=1.,outputBufferDacTime=1.1),
                    SimpleNamespace(output_underflow=False))
        np.testing.assert_array_equal(actual[:,0],np.r_[first.audio,second.audio])
        self.assertEqual(second.queue_gap_ms,0)
        self.assertAlmostEqual(second.epoch-first.epoch,first.duration)

    def test_trace_contains_no_words(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory)/'trace.jsonl'
            self.director.trace_path = file
            clip = self.track()
            self.director.trace(self.turn,clip,clip.onset+.006)
            data = file.read_text('utf8')
            self.assertNotIn(clip.text, data)
            self.assertEqual(json.loads(data)['announceErrorMs'], 6.)

if __name__ == '__main__':
    unittest.main()
