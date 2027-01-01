"""CPU-only readback for local Mandarin synthesis. Nothing leaves the device."""
from pathlib import Path
import math, re
import numpy as np

class Readback:
    def __init__(self):
        import onnxruntime as ort
        root=Path(__file__).resolve().parent/'local'/'voice-check'
        settings=ort.SessionOptions()
        settings.intra_op_num_threads=2
        settings.inter_op_num_threads=1
        settings.add_session_config_entry('session.intra_op.allow_spinning','0')
        self.engine=ort.InferenceSession(str(root/'model.int8.onnx'),settings,providers=['CPUExecutionProvider'])
        info=self.engine.get_modelmeta().custom_metadata_map
        self.tokens={int(s.rsplit(' ',1)[1]):s.rsplit(' ',1)[0] for s in (root/'tokens.txt').read_text(encoding='utf8').splitlines() if s}
        self.mean=np.fromstring(info['neg_mean'],sep=',',dtype=np.float32)
        self.scale=np.fromstring(info['inv_stddev'],sep=',',dtype=np.float32)
        self.lang=int(info['lang_zh'])
        self.itn=int(info['without_itn'])

    def decode(self,audio,rate):
        import torch
        from torchaudio.compliance.kaldi import fbank
        from scipy.signal import resample_poly
        if len(audio)<rate*.12:return ''
        g=math.gcd(rate,16000)
        x=resample_poly(audio,16000//g,rate//g).astype('float32',copy=False)
        z=fbank(torch.from_numpy(x*32768).view(1,-1),num_mel_bins=80,dither=0,sample_frequency=16000,
                window_type='hamming',frame_length=25,frame_shift=10,energy_floor=0).numpy()
        ids=np.arange(0,len(z),6)[:,None]+np.arange(-3,4)
        data=z[ids.clip(0,len(z)-1)].reshape(1,-1,560)
        data=(data+self.mean)*self.scale
        args=dict(x=data,x_length=np.array([data.shape[1]],'int32'),language=np.array([self.lang],'int32'),text_norm=np.array([self.itn],'int32'))
        pred=self.engine.run(None,args)[0][0,4:].argmax(axis=-1)
        tokens=pred[np.r_[True,pred[1:]!=pred[:-1]]]
        text=''.join(self.tokens.get(int(i),'') for i in tokens if i)
        return re.sub('<[^>]*>|▁','',text)
