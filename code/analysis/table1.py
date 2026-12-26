import sys; from core import *
for s,mult in (('ETH',50),('BTC',5)):
    d=load(s); m=d['ts']<pd.Timestamp('2026-05-01').value; d={k:v[m] for k,v in d.items()}
    b,th=make_bars(d,mult); print(s,'threshold $%.2fM'%(th/1e6),'bars',len(b),'OOS mean dur min',b[b.dt>='2024'].ts.diff().mean()/6e10)
    for nm,rollok in (('roll bars dropped',0),('roll bars kept',1)):
        for w,a,z in (('full','2021','2026-05'),('IS','2021','2024'),('OOS','2024','2026-05')):
            q=b.assign(l=b.ofi.shift()); q=q[(q.dt>=a)&(q.dt<z)].dropna()
            if not rollok: q=q[~q.roll]
            be,t,r=nw(q.dmid.values,q[['ofi','l']].values); print(f'  {nm:18s}{w:5s}n={len(q):6d} b0={be[1]:+.3f} t={t[1]:.1f} b1={be[2]:+.3f} t={t[2]:.1f} R2={r:.3f}')
