"""4-hour hold after the paper's signal: mean signed move + a real, non-overlapping trade at true quotes."""
from run_local import *
W=dict(IS=('2021-01-01','2024-01-01'),OOS=('2024-01-01','2026-05-01'),after=('2026-05-01','2027-01-01'),pub=('2026-07-01','2027-01-01'),all=('2021-01-01','2027-01-01'))
def ci(x,day):
    u,i=np.unique(day,return_inverse=True); w=np.random.default_rng(0).multinomial(len(u),np.ones(len(u))/len(u),3000); b=(w@np.bincount(i,x))/np.maximum(w@np.bincount(i),1); return np.quantile(b,[.025,.975]).round(1)
for nm in ['CME_ETH_paperbars','CME_BTC','CME_GC','CME_ES','CME_NQ','BYBIT_ETHUSDT','BYBIT_BTCUSDT']:
    m,cp,cb,k=C[nm]; a=A(pd.read_parquet(f'out/bars_{nm}.parquet'),m,cp,cb,**k); B=a.B; t=a.tr(LOCK); e=t['e']; d=t['d']; ts=B['ts'][e]
    for s in (7200,14400,28800):
        qb,qa=B[f'b{s}'][e],B[f'a{s}'][e]; ok=np.isfinite(qb)&(B[f'w{s}'][e]<120); eb,ea=B['nb'][e],B['na'][e]; m0=(eb+ea)/2
        mid=d*((qb+qa)/2/m0-1)*1e4; real=(np.where(d>0,qb-ea,eb-qa)-2*cp)/m0*1e4-2*cb
        keep=np.zeros(len(e),bool); last=-1
        for i in np.flatnonzero(ok):
            if ts[i]>=last: keep[i]=True; last=ts[i]+s*NS
        for w,(x,y) in W.items():
            if s!=14400 and w not in('IS','OOS'): continue
            o=(ts>=pd.Timestamp(x).value)&(ts<pd.Timestamp(y).value); g=o&ok; h=o&keep
            if h.sum()<30: continue
            day=ts//(86400*NS); r=real[h]; bt=boot(r,day[h])
            print(f"{nm} {s//3600}h {w}: all signals mean {mid[g].mean():.1f}bp CI {ci(mid[g],day[g])} n{g.sum()} | non-overlap n{h.sum()} mid {mid[h].mean():.1f}bp PF {pf(mid[h]):.2f} | real {r.mean():.1f}bp PF {pf(r):.2f} no5 {pf(np.sort(r)[:-5]):.2f} boot {bt[0]:.2f}-{bt[2]:.2f} p{bt[3]:.2f}",flush=True)
