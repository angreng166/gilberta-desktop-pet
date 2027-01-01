"""Local regression tests without recording, speaking, downloading, or opening a viewer."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace

import numpy as np

class PortableVoice(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name) / '语音 安装'
        self.folder.mkdir()
        import gilberta_agent
        self.agent = gilberta_agent

    def test_unicode_configured_root(self):
        with patch.dict(os.environ, {'TEST_GILBERTA_PATH': '"' + str(self.folder) + '"'}):
            selected = self.agent._configured_path('TEST_GILBERTA_PATH', Path.cwd())
        self.assertEqual(Path(selected), self.folder.resolve())

    def test_broken_recognizer_restores_imports(self):
        previous = list(sys.path)
        sentry = object()
        with patch.dict(sys.modules, {'utils': sentry}), patch.object(self.agent,'SENSEVOICE_DIR',str(self.folder)):
            with self.assertRaises(FileNotFoundError):
                self.agent.ASR().load()
            self.assertEqual(sys.path, previous)
            self.assertIs(sys.modules.get('utils'), sentry)

    def test_memory_only_retry_with_one_reference(self):
        ga = self.agent
        backend = Mock()
        # A very short first take requires a retry. No "默认" reference is configured.
        backend.run.side_effect = [iter([(32000,np.ones(100))]),iter([(32000,np.ones(45000))])]
        obj = ga.LocalTTS.__new__(ga.LocalTTS)
        obj.tts, obj.n, obj.save_audio = backend, 0, False
        obj.refs = {'中文': {'高兴': ('example.wav','早上好')}}
        obj.out_dir = str(self.folder)
        with patch.object(ga,'DAILY_CN', {'refs':obj.refs['中文']}):
            samples, rate, filename = obj.synth('今天我们一起出去玩吧。','高兴','中文')
        self.assertEqual((len(samples),rate,filename),(45000,32000,''))
        self.assertEqual(list(self.folder.iterdir()), [])
        self.assertEqual(backend.run.call_count,2)

    def test_missing_voice_reference_is_actionable(self):
        obj = self.agent.LocalTTS.__new__(self.agent.LocalTTS)
        obj.tts, obj.refs = object(), {'中文': {}}
        with self.assertRaisesRegex(ValueError,'GILBERTA_VOICE_PROFILE'):
            obj.synth('你好')


class FirstAudio(unittest.TestCase):
    def test_reference_bank_preserves_alternating_speakers(self):
        from voice_stability import _ReferenceBank
        tts=SimpleNamespace(prompt_cache={},is_v2pro=True,configs=SimpleNamespace(device='cpu'))
        bank=_ReferenceBank()
        with tempfile.TemporaryDirectory() as d:
            def request(f):
                path=Path(d)/f
                path.write_bytes(b'first')
                return dict(ref_audio_path=str(path),prompt_text=f,prompt_lang='zh')
            one,two=request('one'),request('two')
            def add(req,n):
                key=bank.select(tts,req)
                tts.prompt_cache.update(ref_audio_path=req['ref_audio_path'],prompt_semantic=n,
                                        bert_features=n,refer_spec=[n],aux_ref_audio_paths=[])
                bank.remember(tts,key)
            add(one,10)
            tts.prompt_cache['refer_spec'][0]=11
            add(two,20)
            bank.select(tts,one)
            self.assertEqual(tts.prompt_cache['refer_spec'],[10])
            # A replaced recording with the same path must not reuse features.
            Path(one['ref_audio_path']).write_bytes(b'new content')
            bank.select(tts,one)
            self.assertIsNone(tts.prompt_cache['ref_audio_path'])
            bank.select(tts,two)
            self.assertEqual(tts.prompt_cache['refer_spec'],[20])
            tts.vits_model=object()
            bank.select(tts,two)
            self.assertFalse(bank.items)

    def test_readback_follows_the_samples(self):
        from voice_stability import StableVoice
        voice=StableVoice(SimpleNamespace(synth=None))
        voice.checker=Mock()
        voice.checker.decode.side_effect=['你好','好呀','再见','哈喽']
        x=np.zeros(100,dtype='float32')
        voice._reads={}
        self.assertEqual(voice._listen(x,32000),'你好')
        self.assertEqual(voice._listen(x.copy(),32000),'你好')
        x[4]=.02
        self.assertEqual(voice._listen(x,32000),'好呀')
        self.assertEqual(voice._listen(x,16000),'再见')
        voice._reads={}
        self.assertEqual(voice._listen(x,16000),'哈喽')

    def test_mixer_restored_and_inner_silence_is_not_a_boundary(self):
        from voice_stability import _render_batch,_known_boundaries
        sr=16000
        a=np.r_[np.full(2000,.07),np.zeros(1700),np.full(1900,.06),np.zeros(1600)]
        b=np.r_[np.full(3000,.05),np.zeros(1600)]
        class Synth:
            def audio_postprocess(self,*args):return sr,np.r_[a,b]
            def recovery_order(self,parts,order):return parts[0][::-1]
            def run(self,request):
                yield self.audio_postprocess([[b,a]],sr,[[1,0]],1,True)
        engine=Synth()
        rate,x,lengths=_render_batch(engine,{},2)
        self.assertEqual(lengths,[len(a),len(b)])
        self.assertNotIn('audio_postprocess',vars(engine))
        slices=_known_boundaries(x,rate,lengths,2)
        self.assertEqual(len(slices),2)
        self.assertAlmostEqual(slices[0][-1],.06)
        self.assertAlmostEqual(slices[1][0],.05)
        x[-1]=.2
        self.assertIsNone(_known_boundaries(x,rate,lengths,2))
        engine.run=Mock(side_effect=RuntimeError('failure'))
        with self.assertRaises(RuntimeError):_render_batch(engine,{},2)
        self.assertNotIn('audio_postprocess',vars(engine))


    def test_discarded_reading_is_not_styled_or_retried_twice(self):
        from voice_stability import StableVoice
        voice=StableVoice(SimpleNamespace(synth=None))
        voice.reference='语气_安慰'
        voice.stats=dict(uncertain=0,retries=0)
        voice._quality=Mock(return_value=0.)
        voice._listen=Mock(return_value='错')
        block=np.ones(3200,'float32')
        voice._render=Mock(side_effect=[([block,block],32000),([block],32000),([block],32000)])
        with self.assertRaisesRegex(ValueError,'Low confidence'):
            voice._make(['这一段没读准。','后半句。'])
        self.assertEqual(voice.stats['retries'],2)
        self.assertEqual(voice._render.call_count,3)

    def test_repair_cache_does_not_reuse_another_seed(self):
        from voice_stability import StableVoice
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'r.wav'
            path.write_bytes(b'fixture')
            tts=SimpleNamespace(configs=SimpleNamespace(max_sec=15),is_v2pro=True,prompt_cache={})
            ref=(str(path),'测试。')
            host=SimpleNamespace(tts=tts,refs={'中文':{'默认':ref,'温柔':ref}},synth=None,load=Mock())
            voice=StableVoice(host)
            voice._takes={}
            pcm=np.r_[np.full(4800,.05),np.zeros(3200)]
            with patch('voice_stability._render_batch',return_value=(32000,pcm,[])) as run:
                voice._render(['听听看。'],1)[0][0][:]=0.
                self.assertGreater(voice._render(['听听看。'],1)[0][0].max(),.01)
                voice._render(['听听看。'],2)
                self.assertEqual(run.call_count,2)
                self.assertEqual(tts.configs.max_sec,15)
