"""MBP-1 RTH files -> TBBO (trade rows, book just before the trade) -> per-second table. Resumable by half-year."""
import sys,os,time,struct; from core import ofi_events
import zstandard,numpy as np
s=sys.argv[1]; files=sys.argv[2:]; R={'GC':'Gold/Gold_MBP1/GC','ES':'ES/ES_MBP1/ES','NQ':'NQ/MBP-1 Data NQ/NQ'}[s]; M={'GC':100,'ES':50,'NQ':20}[s]
T=np.dtype([('ts','<i8'),('a','S1'),('s','S1'),('pad','V6'),('px','<f8'),('sz','<f8'),('bp','<f8'),('ap','<f8'),('bs','<f8'),('as_','<f8')]); z=zstandard.ZstdDecompressor()
for h in files:
    o=f'data/sec/{s}_{h}.npz'
    if os.path.exists(o): continue
    f=open(f'data/mbp1/{R}_mbp1_rth_{h}.zst.bin','rb'); P=[]; t0=time.time(); nd=0; nt=0
    while True:
        b=f.read(2)
        if len(b)<2: break
        day=f.read(struct.unpack('<H',b)[0]).decode(); L=struct.unpack('<Q',f.read(8))[0]; raw=z.decompress(f.read(L),max_output_size=2**32) ; n=struct.unpack('<I',raw[:4])[0]; x=np.frombuffer(raw,T,n,4)
        x=x[(x['a']==b'T')&(x['ap']>x['bp'])]; nd+=1; nt+=len(x)
        if len(x)==0: continue
        x=x[np.argsort(x['ts'],kind='stable')]; q=[x[k].astype('f8') for k in('bp','ap','bs','as_')]; e=ofi_events(*q,np.zeros(len(x),'i8')); sec=x['ts']//10**9
        u,i=np.unique(sec,return_index=True); en=np.r_[i[1:],len(sec)]-1; px=x['px'].astype('f8'); dv=px*x['sz']*M
        P.append((u,np.add.reduceat(e,i),np.add.reduceat(dv,i),np.c_[q[0][en],q[1][en],q[2][en],q[3][en]],np.minimum.reduceat(px,i),np.maximum.reduceat(px,i),np.full(len(u),int(day.replace('-','')))))
        if nd%20==0: print(s,h,day,nd,'days',nt,'trades','%.0fs %.0f MB/s'%(time.time()-t0,f.tell()/1e6/(time.time()-t0)),flush=True)
    c=lambda k:np.concatenate([p[k] for p in P]); np.savez_compressed(o+'.tmp.npz',sec=c(0),ofi=c(1),dv=c(2),q=c(3),lo=c(4),hi=c(5),day=c(6)); os.replace(o+'.tmp.npz',o); print(s,h,'SAVED',nd,'days',nt,'trades %.0fs'%(time.time()-t0),flush=True)
print(s,'DONE',flush=True)
