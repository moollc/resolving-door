#!/usr/bin/env python3
"""Finish a speaker's line in their own voice with F5 on the Mac GPU (local, free, nothing uploaded).
Run: uvx --offline --from f5-tts-mlx python f5_line.py REF24K.wav "exact words in REF" "words to add." SECONDS OUTDIR SEED [SEED ...] --approved-voice
REF: 5 to 8 s, 24 kHz mono, the speaker's real sentence cut right before the words to replace.
SECONDS: length of the new speech only. About 20 s of work per take. Omit --offline the first time."""
import sys,os,time,numpy as np,mlx.core as mx,soundfile as sf
if len(sys.argv)<7: sys.exit(__doc__)
_n=mx.random.normal
mx.random.normal=lambda shape=(),*a,**k:_n(tuple(int(q.item()) if hasattr(q,'item') else int(q) for q in shape),*a,**k)
if '--approved-voice' not in sys.argv:
    raise SystemExit('STOP: confirm speaker and producer approval for this exact line with --approved-voice')
sys.argv.remove('--approved-voice')
from f5_tts_mlx.cfm import F5TTS
from f5_tts_mlx.utils import convert_char_to_pinyin
ref,rt,new,d,out=sys.argv[1:6]; d=float(d); a,sr=sf.read(ref)
if sr!=24000 or a.ndim!=1: sys.exit('REF must be 24 kHz mono')
a=mx.array(a.astype('float32')); q=mx.sqrt(mx.mean(a*a)); a=a*0.1/q if q<.1 else a
m=F5TTS.from_pretrained('lucasnewman/f5-tts-mlx'); os.makedirs(out,exist_ok=True); t=time.time()
for s in map(int,sys.argv[6:]):
    w,_=m.sample(mx.expand_dims(a,0),text=convert_char_to_pinyin([rt.strip()+' '+new]),duration=int((a.shape[0]/24000+d)*24000/256),steps=8,method='rk4',cfg_strength=2.0,seed=s)
    w=np.array(w[a.shape[0]:])
    if len(w)<12000: print('FAIL seed',s,'came out empty'); continue
    f=os.path.join(out,f'take_{s}.wav'); sf.write(f,w,24000); print(f,round(len(w)/24000,2),'s,',round(time.time()-t),'s elapsed',flush=True)
