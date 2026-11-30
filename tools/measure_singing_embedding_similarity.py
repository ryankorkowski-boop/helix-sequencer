"""Research only: anonymous equivalence of blind vocal estimates; no speaker enrollment."""
from pathlib import Path
import argparse,hashlib, json,itertools
import numpy as np
from scipy.signal import resample_poly
import torch
import yaml
from singer_identity.model import IdentityEncoder
P=argparse.ArgumentParser()
P.add_argument('weights',type=Path)
P.add_argument('corpus',type=Path,nargs='+')
P.add_argument('--write',type=Path,required=True)
A=P.parse_args()
if len({p.name for p in A.corpus}) != len(A.corpus):
    P.error("estimate directory basenames must be distinct")
assert hashlib.sha256(A.weights.read_bytes()).hexdigest()=='b9f72bb45396412b75b9a0ff811f9ce48c577e524f85f8f0c8fd7a4c57c495fc'
h=A.weights.parent/'hyperparams.yaml'
assert hashlib.sha256(h.read_bytes()).hexdigest()=='4865fbffbe23d403d2f8439f522862cfe1bb9b1d30dd53de1713c5fb37ff8287'
cfg=yaml.safe_load(h.read_text())
cfg['encoder']['pretrained']=False # weight init is bypassed; every tensor is loaded strictly below
torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
m=IdentityEncoder(**cfg)
pt=torch.load(A.weights,map_location='cpu',weights_only=True)
m.load_state_dict(pt,strict=True)
m.eval()
def embedding_bank(z):
    b=resample_poly(z,147,80,axis=-1).astype('float32')
    out=[]
    starts=[0,.35,.7,1.05,1.4] # clock follows the original speech baseline
    for sec in starts:
        x=b[:,round(sec*44100):round((sec+1.6)*44100)]
        bins=np.mean(x.reshape(2,32,2205)**2,axis=2)
        valid=(bins>=1e-4).sum(axis=1)>=4
        e=np.zeros((2,1000),np.float32)
        if valid.any():
            with torch.inference_mode():
                # Publisher frontend and backbone. Individual batches avoid scaling one track by the other.
                e[valid]=np.stack([torch.nn.functional.normalize(m(torch.from_numpy(row[None,:])),dim=1)[0].numpy() for row in x[valid]])
        out.append((e,valid))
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
