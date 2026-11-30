"""Research only: anonymous equivalence of blind vocal estimates; no speaker enrollment."""
from pathlib import Path
import argparse,hashlib, json,itertools
import numpy as np
from scipy.signal import resample_poly
import torch
import librosa
P=argparse.ArgumentParser()
P.add_argument('weights',type=Path)
P.add_argument('corpus',type=Path,nargs='+')
P.add_argument('--write',type=Path,required=True)
A=P.parse_args()
if len({p.name for p in A.corpus}) != len(A.corpus):
    P.error("estimate directory basenames must be distinct")
assert hashlib.sha256(A.weights.read_bytes()).hexdigest()=='39373b86598fa3da9fcddee6142382efe09777e8d37dc9c0561f41f0070f134e'
class Encoder(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.lstm=torch.nn.LSTM(40,256,3,batch_first=True)
        self.linear=torch.nn.Linear(256,256)
    def forward(self,x):
        _,(h,_)=self.lstm(x)
        return torch.nn.functional.normalize(torch.relu(self.linear(h[-1])),dim=1)
torch.set_num_threads(2); torch.set_num_interop_threads(1)
torch.use_deterministic_algorithms(True)
m=Encoder()
pt=torch.load(A.weights,map_location='cpu',weights_only=True)['model_state']
extra=set(pt)-set(m.state_dict())
assert extra <= {'similarity_weight','similarity_bias'},extra
m.load_state_dict({k:v for k,v in pt.items() if k in m.state_dict()},strict=True)
m.eval()
def embedding_bank(z):
    b=resample_poly(z,2,3,axis=-1).astype('float32')
    out=[]
    starts=[0,.35,.7,1.05,1.4] # 1.6 s fixed-length partials on the locked 3s clock
    for sec in starts:
        x=b[:,round(sec*16000):round((sec+1.6)*16000)]
        data=[]
        valid=[]
        for y in x:
            bins=np.mean(y.reshape(32,800)**2,axis=1)
            valid.append(int((bins>=1e-4).sum())>=4)
            p=float(np.mean(y*y))
            # Publisher's -30 dBFS increase-only normalization, but keep sample clock; no speech VAD.
            y=y*max(1,np.sqrt(1e-3/max(1e-12,p))) if valid[-1] else np.zeros_like(y)
            mel=librosa.feature.melspectrogram(y=y,sr=16000,n_fft=400,hop_length=160,n_mels=40)[:,:160].T
            data.append(mel)
        with torch.inference_mode(): out.append((m(torch.from_numpy(np.asarray(data,dtype=np.float32))).numpy(), valid))
    return np.asarray([x[0] for x in out]),np.asarray([x[1] for x in out]),starts
for cor in A.corpus:
  result={}
  files=sorted(cor.glob('*.npz'))
  if not files:
    P.error(f'no NPZ estimates in {cor}')
  for f in files:
    bag=np.load(f,allow_pickle=False); z=bag['est']
    assert z.shape==(2,72000) and np.isfinite(z).all()
    E,V,starts=embedding_bank(z)
    pair=np.array([float(np.dot(a,b)) for a,b in E])
    eligible=V.all(1)
    q=np.mean(E[eligible],axis=0) if eligible.any() else None
    cen=float(np.clip(np.dot(*q)/(np.linalg.norm(q[0])*np.linalg.norm(q[1])), -1, 1)) if q is not None else None
    activity=np.mean(z.reshape(2,60,1200)**2,axis=2)>=1e-4
    stab=[]
    for k in range(2):
      idx=np.where(V[:,k])[0]
      stab.append([float(np.dot(E[i,k],E[j,k])) for i,j in zip(idx,idx[1:])])
    result[f.stem]={'input_estimate_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),
                  'centroid_cos':cen,'paired_cos':[float(x) if k else None for x,k in zip(pair,eligible)],
                  'starts_seconds':starts,'both_active_bins':np.flatnonzero(activity.all(0)).tolist(),
                  'within_lane_adjacent_cos':stab,'valid_windows':V.tolist()}
  A.write.mkdir(exist_ok=True,parents=True)
  (A.write/(cor.name+'.json')).write_text(json.dumps(result,indent=2)+'\n')
