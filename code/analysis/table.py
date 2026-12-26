"""Bar table: everything the analysis needs, one row per dollar bar. Works from ticks (CME) or per-second tables (Bybit)."""
import sys,glob; from core import *
OFF=[30,60,120,180,240,300,450,600,660,720,750,780,840,900,1200,1800,3600,7200,10800,14400,28800,43200,86400]
def cme(s,mult):
    d=load(s); d['dv']=d['px']*d['sz']*mult; d['e']=ofi_events(d['bp'],d['ap'],d['bs'],d['as_'],d['ins']); return d
def bybit(s):
    P=[np.load(f) for f in sorted(glob.glob(f'data/sec/{s}_????-??.npz'))]; q=np.concatenate([p['q'] for p in P]); sec=np.concatenate([p['sec'] for p in P]); ok=np.isfinite(q[:,0])
    dv=np.concatenate([p['dv'] for p in P])[ok]; e=np.concatenate([p['ofi'] for p in P])[ok]; q=q[ok]
    return dict(ts=(sec[ok]+1)*NS,ins=np.zeros(ok.sum(),'i8'),bp=q[:,0].copy(),ap=q[:,1].copy(),bs=q[:,2].copy(),as_=q[:,3].copy(),dv=dv,e=e)
def mbp(s):
    P=[np.load(f) for f in sorted(glob.glob(f'data/sec/{s}_20??_H?.npz'))]; c=lambda k:np.concatenate([p[k] for p in P]); q=c('q'); lo,hi=c('lo'),c('hi')
    return dict(ts=(c('sec')+1)*NS,ins=c('day').astype('i8'),bp=q[:,0].copy(),ap=q[:,1].copy(),bs=q[:,2].copy(),as_=q[:,3].copy(),dv=c('dv'),e=c('ofi'),lo=lo,hi=hi)
@njit(cache=True)
def passive(i,ts,bp,ap,lo,hi,win):
    L=np.zeros(len(i),np.bool_);S=np.zeros(len(i),np.bool_); n=len(ts)
    for k in range(len(i)):
        a=i[k]+1
        if a>=n: continue
        b0=bp[a];a0=ap[a]; j=a+1
        while j<n and ts[j]<=ts[a]+win:
            if lo[j]<=b0: L[k]=True
            if hi[j]>=a0: S[k]=True
            j+=1
    return L,S
def build(d,is_start,is_end='2024-01-01',per_day=10,th=None):
    ts=d['ts']; day=ts//(86400*NS)
    if th is None:
        m=(ts<pd.Timestamp(is_end).value)&(ts>=pd.Timestamp(is_start).value); th=pd.Series(d['dv'][m]).groupby(day[m]).sum().median()/per_day
    ix=bar_ends(d['dv'],th); ix=ix[ix<len(ts)-1]; ce=np.cumsum(d['e']); nx=ix+1
    b=dict(ts=ts[ix],ins=d['ins'][ix],bp=d['bp'][ix],ap=d['ap'][ix],bs=d['bs'][ix],as_=d['as_'][ix],ofi=np.diff(np.r_[0,ce[ix]]),nts=ts[nx],nb=d['bp'][nx],na=d['ap'][nx],nbs=d['bs'][nx],nas=d['as_'][nx])
    bad=d['ins'][nx]!=b['ins']; b['nb'][bad]=np.nan; b['na'][bad]=np.nan
    lo=d.get('px',d.get('lo',d['ap'])); hi=d.get('px',d.get('hi',d['bp']))   # CME: a print at my price; per-second data: opposite quote reaches my price
    b['pl'],b['ps']=passive(ix,ts,d['bp'],d['ap'],lo,hi,60*NS)
    for o in OFF:
        j=np.searchsorted(ts,b['ts']+o*NS,'left'); g=j<len(ts); j=np.minimum(j,len(ts)-1); g&=d['ins'][j]==b['ins']
        b[f'b{o}']=np.where(g,d['bp'][j],np.nan); b[f'a{o}']=np.where(g,d['ap'][j],np.nan); b[f'w{o}']=(ts[j]-b['ts'])/NS-o
    return pd.DataFrame(b),th
if __name__=='__main__':
    for a in sys.argv[1:]:
        if a in('ETH','BTC'):
            for nm,th in ((a,None),)+(((a+'_paperbars',27.9e6),) if a=='ETH' else ()):
                b,t=build(cme(a,{'ETH':50,'BTC':5}[a]),'2021-01-01',th=th); b.to_parquet(f'out/bars_CME_{nm}.parquet'); print('CME',nm,'threshold $%.1fM'%(t/1e6),len(b))
        elif a in('ES','NQ','GC'): b,t=build(mbp(a),'2021-01-01'); b.to_parquet(f'out/bars_CME_{a}.parquet'); print('CME',a,'threshold $%.1fM'%(t/1e6),len(b))
        else: b,t=build(bybit(a),'2023-01-18'); b.to_parquet(f'out/bars_BYBIT_{a}.parquet'); print('BYBIT',a,'threshold $%.1fM'%(t/1e6),len(b))
