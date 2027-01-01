"""Offline service checks. No personal chat, desktop capture, voice model or network required."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import brain_profiles as bp
import chat_panel as panel
import look_request as look
import service


class StartupTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder=Path(folder.name)

    def test_legacy_opt_in_and_local_isolation(self):
        launcher=self.folder/'dummy.py'
        launcher.write_text("raise RuntimeError()\nos.environ.setdefault('LLM_API_KEY','sample')",'utf8')
        env={}
        service._configure_keys(env,launcher,False)
        self.assertNotIn('LLM_API_KEY',env)
        env['GILBERTA_ENABLE_CLOUD']='1'
        env['GILBERTA_ALLOW_LEGACY_KEY']='1'
        service._configure_keys(env,launcher,False)
        self.assertEqual(env['LLM_API_KEY'],'sample')
        env['LLM_API_KEY']='configured'
        service._configure_keys(env,launcher,False)
        self.assertEqual(env['LLM_API_KEY'],'configured')
        env['OPENAI_API_KEY']='sample'
        service._configure_keys(env,launcher,True)
        self.assertNotIn('LLM_API_KEY',env)
        self.assertNotIn('OPENAI_API_KEY',env)

    def test_unrelated_cloud_environment(self):
        env={'LLM_API_KEY':'sample','OPENAI_API_KEY':'sample'}
        service._configure_keys(env,self.folder/'missing.py',False)
        self.assertFalse(env)
        env={'GILBERTA_ENABLE_CLOUD':'1','LLM_API_KEY':'configured'}
        service._configure_keys(env,self.folder/'missing.py',False)
        self.assertEqual(env['LLM_API_KEY'],'configured')

    def test_custom_voice_profile(self):
        file=self.folder/'settings.json'
        self.assertIsNone(service._read_voice_profile(file))
        for name in ('a.ckpt','b.pth','c.wav'):(self.folder/name).touch()
        data={'weights':{'t2s_weights_path':'a.ckpt','vits_weights_path':'b.pth'},
              'refs':{'默认':['c.wav','你好。']}}
        file.write_text(json.dumps(data),'utf-8-sig')
        result=service._read_voice_profile(file)
        self.assertEqual(Path(result['refs']['默认'][0]),self.folder/'c.wav')
        self.assertEqual(Path(result['weights']['t2s_weights_path']),self.folder/'a.ckpt')
        (self.folder/'b.pth').unlink()
        self.assertIsNone(service._read_voice_profile(file))
        for bad in ['{}','[]','{','{"weights":2,"refs":[]}']:
            file.write_text(bad,'utf8')
            self.assertIsNone(service._read_voice_profile(file))

    def test_model_config_recovery(self):
        cfg=self.folder/'brain.json'
        with patch.object(bp,'CONFIG',cfg):
            for invalid in ('','{}','null','[]','"4B"'):
                cfg.write_text(invalid,'utf8')
                self.assertEqual(bp.read_config(),{})
            self.assertEqual(bp.resolve({'profiles':[]},'4B')['model'],bp.NAMES['4B'])
            bp.persist(bp.choose({},'9B'))
            self.assertEqual(bp.read_config()['model'],bp.NAMES['9B'])
            self.assertEqual(len(list(self.folder.iterdir())),1)

    def test_only_nine_b_available(self):
        (self.folder/bp.NAMES['9B']).touch()
        chat=Mock()
        with patch.object(bp,'ROOT',self.folder),patch.object(bp,'read_config',return_value={}), \
             patch.object(bp,'load') as load,patch.object(bp.threading,'Thread'):
            bp.start(chat)
            self.assertEqual(load.call_args.args[-1],'9B')

    def test_model_dies_before_ready(self):
        (self.folder/bp.NAMES['4B']).touch()
        c=SimpleNamespace(secret='test',url='http://127.0.0.1:19000',
                          request=lambda *a,**k:io.StringIO('{"data":[1]}'))
        process=Mock()
        process.poll.side_effect=[None,1,1]
        with patch.object(bp,'ROOT',self.folder),patch.object(bp,'_bind_child'), \
             patch.object(bp.subprocess,'Popen',return_value=process) as launch, \
             patch.object(bp.subprocess,'CREATE_NO_WINDOW',0,create=True), \
             patch.dict(os.environ,{'LLM_API_KEY':'dummy','GILBERTA_SESSION':'fixture'}):
            with self.assertRaises(RuntimeError):bp.launch(c,{},'4B')
            env=launch.call_args.kwargs['env']
            self.assertNotIn('GILBERTA_SESSION',env)
            self.assertNotIn('LLM_API_KEY',env)
            self.assertEqual(env['LLAMA_API_KEY'],'test')

    @unittest.skipUnless(sys.platform=='win32','Windows child lifetime')
    def test_job_releases_own_child(self):
        with subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(20)'],
                              creationflags=subprocess.CREATE_NO_WINDOW) as proc:
            try:
                job=bp._bind_child(proc)
                if job is None:self.skipTest('Windows Job unavailable')
                job.Close()
                proc.wait(4)
                self.assertIsNotNone(proc.returncode)
            finally:
                if proc.poll() is None:proc.kill()


class RequestTests(unittest.TestCase):
    def test_only_single_local_session(self):
        m=Message()
        m['Host']='127.0.0.1:18771'
        m['X-Pet']='unit'
        self.assertTrue(service._authorized(m,18771,'unit'))
        self.assertFalse(service._authorized(m,18771,'other'))
        m['Origin']=''
        self.assertFalse(service._authorized(m,18771,'unit'))
        del m['Origin']
        m['Host']='other'
        self.assertFalse(service._authorized(m,18771,'unit'))

    def test_pcm_reject_partial_and_bad_length(self):
        m=Message()
        payload=b'\0'*1600
        for value in ['16','0','640002','1601','hello','-1','+'*300,'1'*999,'١٦٠٠']:
            m['Content-Length']=value
            with self.assertRaises(ValueError):service._read_pcm(m,io.BytesIO(payload))
            del m['Content-Length']
        m['Content-Length']='1600'
        self.assertEqual(service._read_pcm(m,io.BytesIO(payload)),payload)
        with self.assertRaises(ValueError):service._read_pcm(m,io.BytesIO(payload[:-2]))
        m['Transfer-Encoding']='chunked'
        with self.assertRaises(ValueError):service._read_pcm(m,io.BytesIO(payload))
        del m['Transfer-Encoding']
        m['Content-Length']='1600'
        with self.assertRaises(ValueError):service._read_pcm(m,io.BytesIO(payload))

    def test_refusal_and_topic_change_drop_scope(self):
        for text in ('不要看我的微信了','我们换个话题吧','别再看了','好的，先聊别的'):
            with self.subTest(text=text),patch.object(look,'_read',return_value={'share':{}}) as read:
                ask=look.LookRequests()
                ask.resolve('看屏幕左上角')
                ask.resolve(text)
                self.assertTrue(ask.resolve('再看看那里')['error'])
                read.assert_called_once()

    def test_ambiguous_scope_cannot_widen(self):
        ask=look.LookRequests()
        with patch.object(look,'_read') as capture,patch.object(panel,'windows') as windows:
            for q in ('看一下屏幕的顶栏','看看屏幕的上沿','看看屏幕左边1025%',
                      '猜我屏幕上有什么','我桌面上放什么好','看屏幕截图','你猜我开着哪些程序'):
                ask.resolve(q)
            capture.assert_not_called()
            windows.assert_not_called()

    def test_valid_rect_and_process_requests(self):
        self.assertEqual(look._bounds(look._request('看屏幕右边30%',None).region,800,400),(560,0,800,400))
        self.assertEqual(look._request('后台有哪些软件在运行？',None).kind,'运行程序')
        self.assertEqual(look._request('看屏幕(10,20)到(100,200)',None).region,('px',10,20,100,200))

    def test_interrupt_while_capture_waiting(self):
        ask=look.LookRequests()
        def cancel(scope,before,after):
            ask.clear()
            return dict(share=dict(jpeg='dummy'))
        with patch.object(look,'_read',side_effect=cancel):
            self.assertIsNone(ask.resolve('看屏幕')['share'])
            self.assertIsNone(ask._last)


class ProfileSpeed(unittest.TestCase):
    def test_limit_acceleration_and_fall_back(self):
        options=dict(gpu_layers=12,device='Vulkan0',adaptive_layers=True)
        with patch.object(bp,'_free_mib',return_value=4000):
            self.assertFalse(bp._boost(options,'9B'))
        with patch.object(bp,'_free_mib',return_value=6500):
            self.assertTrue(bp._boost(options,'9B'))
            self.assertFalse(bp._boost(options,'4B'))
            self.assertFalse(bp._boost(dict(options,adaptive_layers=False),'9B'))
            with patch.object(bp,'launch',side_effect=[OSError(),None]) as start:
                bp.load(Mock(),{'profiles':{'9B':options}},'9B')
                self.assertEqual([(c.kwargs['cpu'],c.kwargs['boost']) for c in start.call_args_list],
                                 [(False,True),(False,False)])

if __name__=='__main__':unittest.main()
