"""Bybit TBBO parquet (built by code/data_build) -> per-second table: OFI sum, $ volume, last bid/ask + sizes. Resumable by month."""
import sys,glob,os,time; 
from core import ofi_events
import pyarrow.parquet as pq,numpy as np
s=sys.argv[1]; C=['ts_event','price','size','bid_px','bid_sz','ask_px','ask_sz']; prev=None
for p in sorted(glob.glob(f'data/BYBIT_TBBO_100MS/{s}/*.parquet')):
    o=f'data/sec/{s}_{p[-15:-8]}.npz'
    if os.path.exists(o): z=np.load(o); prev=z['prev']; continue
    t0=time.time(); f=pq.ParquetFile(p); parts=[]
    for g in range(f.num_row_groups):
        x=f.read_row_group(g,columns=C); a={c:x[c].to_numpy() for c in C}; ts=a['ts_event'].astype('datetime64[us]').astype('i8'); sec=ts//10**6
        dv=a['price']*a['size']; ok=np.isfinite(a['bid_px'])&np.isfinite(a['ask_px'])&(a['ask_px']>a['bid_px'])
        q=np.c_[a['bid_px'],a['ask_px'],a['bid_sz'],a['ask_sz']][ok]; e=np.zeros(len(sec))
        if len(q):
            q2=np.r_[prev[None],q] if prev is not None else np.r_[q[:1],q]; e[ok]=ofi_events(q2[:,0].copy(),q2[:,1].copy(),q2[:,2].copy(),q2[:,3].copy(),np.zeros(len(q2),'i8'))[1:]; prev=q[-1]
        u,i=np.unique(sec,return_index=True); en=np.r_[i[1:],len(sec)]-1; Q=np.full((len(sec),4),np.nan); Q[ok]=q
        lv=np.maximum.accumulate(np.where(ok,np.arange(len(sec)),-1))[en]; L=np.where((lv>=0)[:,None],Q[np.maximum(lv,0)],np.nan)
        parts.append((u,np.add.reduceat(e,i),np.add.reduceat(dv,i),L))
    np.savez_compressed(o+'.tmp.npz',sec=np.concatenate([k[0] for k in parts]),ofi=np.concatenate([k[1] for k in parts]),dv=np.concatenate([k[2] for k in parts]),q=np.concatenate([k[3] for k in parts]),prev=prev)
    os.replace(o+'.tmp.npz',o); print(s,p[-15:-8],f.metadata.num_rows,'%.0fs'%(time.time()-t0),flush=True)
print(s,'DONE',flush=True)
