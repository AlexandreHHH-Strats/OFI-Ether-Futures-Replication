import sys,gzip,time,numpy as np,pandas as pd,urllib.request as u,pyarrow.parquet as pq
UA={'User-Agent':'Mozilla/5.0'}; T='https://datasets.tardis.dev/v1/bybit/{}/{}/{}/01/ETHUSDT.csv.gz'
def H(x):
    try:
        with u.urlopen(u.Request(x,method='HEAD',headers=UA),timeout=20) as r: return round(int(r.headers['Content-Length'])/1e6)
    except Exception as e: return -getattr(e,'code',1)
def ofi(pb,qb,pa,qa):
    e=np.zeros(len(pb)); b0,b1,B0,B1=pb[:-1],pb[1:],qb[:-1],qb[1:]; a0,a1,A0,A1=pa[:-1],pa[1:],qa[:-1],qa[1:]
    e[1:]=np.where(b1>b0,B1,np.where(b1<b0,-B0,B1-B0))+np.where(a1<a0,-A1,np.where(a1>a0,A0,-(A1-A0))); return e
def run(y,m,H1):
    t0=time.time(); d=f'{y}-{m}-01'; t=pq.read_table(f'days/ETHUSDT/{d}.parquet',columns=['ts_event','price','side','bid_px','bid_sz','ask_px','ask_sz','first_after_update']).to_pandas()
    ts=t.ts_event.astype('int64').values; ts=ts if ts.max()<1e17 else ts//1000; lo=ts[0]//86400000000*86400000000; end=lo+H1*3600_000000; k=ts<end; t=t[k]; ts=ts[k]
    kind='book_ticker' if H(T.format('book_ticker',y,m))>0 else 'quotes'; P=[]
    r=u.urlopen(u.Request(T.format(kind,y,m),headers=UA),timeout=60)
    for c in pd.read_csv(gzip.GzipFile(fileobj=r),usecols=['timestamp','bid_price','bid_amount','ask_price','ask_amount'],chunksize=1_000_000):
        P.append(c); 
        if c.timestamp.iloc[-1]>end: break
    q=pd.concat(P).dropna(); q=q[(q.timestamp<end)&(q.timestamp>=lo)].sort_values('timestamp',kind='stable'); qt=q.timestamp.values; Q=[q[c].values for c in('bid_price','bid_amount','ask_price','ask_amount')]; del q,P
    i=np.searchsorted(qt,ts,'left')-1; ok=(i>=0)&t.bid_px.notna().values; i=np.maximum(i,0); R=[a[i][ok] for a in Q]; O=[t[c].values[ok] for c in('bid_px','bid_sz','ask_px','ask_sz')]; p=t.price.values[ok]; b=(t.side=='B').values[ok]; fr=t.first_after_update.values[ok]; tt=ts[ok]
    mt=lambda X,s=slice(None): np.mean(np.abs(p-np.where(b,X[2],X[0]))[s]<1e-6)
    print(f'\n== {d} first {H1}h source {kind} real quotes {len(qt):,} ({len(qt)/H1/3600:.0f}/s) median gap ms {np.median(np.diff(qt))/1000:.0f} trades {len(p):,}')
    print(f'  trade at its quote: real {mt(R):.3f} ours {mt(O):.3f} | first-only real {mt(R,fr):.3f} ours {mt(O,fr):.3f}')
    dm=np.abs((R[0]+R[2]-O[0]-O[2])/2)/p*1e4; print(f'  ours vs real: same bid&ask {np.mean((np.abs(R[0]-O[0])<1e-6)&(np.abs(R[2]-O[2])<1e-6)):.3f}, mid diff bps mean {dm.mean():.3f} p99 {np.percentile(dm,99):.2f}; spread mean real {np.mean(R[2]-R[0]):.4f} ours {np.mean(O[2]-O[0]):.4f}')
    er,eo=ofi(*R),ofi(*O); ef=ofi(*Q); side=np.where(b,1,-1)*t.index.map(lambda _:1).values[ok]
    mr,mo=(R[0]+R[2])/2,(O[0]+O[2])/2
    for s in(1,10,60,600):
        g=(tt-lo)//(s*1000000); n=int(H1*3600/s); S=lambda v,gg=g: np.bincount(gg.astype(int),v,minlength=n)[:n]
        a,c,f=S(er),S(eo),S(ef,(qt-lo)//(s*1000000)); idx=np.searchsorted(qt,lo+np.arange(n+1)*s*1000000,'left')-1; mid=np.where(idx>=0,(Q[0]+Q[2])[np.maximum(idx,0)]/2,np.nan); dx=np.diff(mid); z=np.isfinite(dx)&(S(np.ones(len(g)))>0); C=lambda x,y:np.corrcoef(x[z],y[z])[0,1]
        print(f'  OFI {s:3d}s n {z.sum():6d}: ours~real(TBBO) {C(c,a):.3f} ours~real(every quote) {C(c,f):.3f} | R2 with price change: ours {C(c,dx)**2:.3f} realTBBO {C(a,dx)**2:.3f} every quote {C(f,dx)**2:.3f}')
    print('  secs',round(time.time()-t0),flush=True)

for a in [x.split(',') for x in sys.argv[1:]]:
    try: run(a[0],a[1],int(a[2]))
    except Exception as e: print(a,'FAILED',type(e).__name__,e)
