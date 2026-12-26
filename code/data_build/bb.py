"""Bybit TBBO builder: L2 held in RAM only; returns trades + last book top strictly before each trade."""
import io,time,zipfile,gzip,orjson,numpy as np,pandas as pd,urllib.request as u
def get(x):
    err=None
    for k in range(5):
        try:
            with u.urlopen(u.Request(x,headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as r:
                n=int(r.headers['Content-Length']); b=r.read()
            if len(b)!=n: raise IOError(f'short {len(b)}/{n}')
            return b
        except Exception as e:
            if getattr(e,'code',0) in(403,404): raise
            err=e; time.sleep(3*(k+1))
    raise err
def urls(d,s):
    return [f'https://quote-saver.bycsi.com/orderbook/linear/{s}/{d}_{s}_{l}.data.zip' for l in(('ob500','ob200') if d<'2025-08-21' else ('ob200','ob500'))],f'https://public.bybit.com/trading/{s}/{s}{d}.csv.gz'
def tops(raw):
    z=zipfile.ZipFile(io.BytesIO(raw)); assert len(z.namelist())==1,z.namelist()
    B={};A={};bb=0.;ba=1e18;out=[];st=dict(msgs=0,snaps=0,u_gaps=0,seq_back=0,crossed=0,empty=0,no_cts=0);pu=None;ps=-1
    with z.open(z.namelist()[0]) as f:      # reading to the end also verifies the zip CRC
        for l in f:
            if len(l)<3: continue
            j=orjson.loads(l); D=j['data']; st['msgs']+=1
            if j['type']=='snapshot': B.clear();A.clear();st['snaps']+=1;bb=0.;ba=1e18
            elif pu is not None and D['u']!=pu+1: st['u_gaps']+=1
            pu=D['u']
            if D['seq']<ps: st['seq_back']+=1
            ps=D['seq']
            re_=False
            for p,q in D['b']:
                p=float(p);q=float(q)
                if q: 
                    B[p]=q
                    if p>bb: bb=p
                elif B.pop(p,None) is not None and p==bb: re_=True
            if re_: bb=max(B) if B else 0.
            re_=False
            for p,q in D['a']:
                p=float(p);q=float(q)
                if q:
                    A[p]=q
                    if p<ba: ba=p
                elif A.pop(p,None) is not None and p==ba: re_=True
            if re_: ba=min(A) if A else 1e18
            if not A or not B: st['empty']+=1; continue
            if bb>=ba: st['crossed']+=1
            c=j.get('cts')
            if c is None: st['no_cts']+=1
            out.append((j['ts'],c or j['ts'],bb,B[bb],ba,A[ba]))
    return np.array(out),st
def trades(raw):
    return pd.read_csv(io.BytesIO(raw),compression='gzip',dtype={'timestamp':str,'trdMatchID':str,'symbol':str})
