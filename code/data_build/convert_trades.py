"""2021-01-01..2023-01-17: Bybit trades -> ESTIMATED quote (no order book was published then).
buy at p -> ask=p, bid=p-1 tick; sell at p -> bid=p, ask=p+1 tick. Sizes are unknown (null).
python convert_trades.py [test]   resumable; run only after build.py has finished."""
import sys,io,time,json,os,shutil,pathlib,datetime as d
import numpy as np,pandas as pd,pyarrow as pa,pyarrow.parquet as pq
from concurrent.futures import ProcessPoolExecutor,as_completed
import bb; from build import md5,alive,low
H=pathlib.Path(__file__).parent; TEST='test' in sys.argv; OUT=H/('est_test' if TEST else 'est_days'); MON=H/'est_months'; DRIVE=pathlib.Path('data/BYBIT_TBBO_ESTIMATED_2021_2022'); LOG=H/'convert.log'
SYMS=[a for a in sys.argv[1:] if a.endswith('USDT')] or ['ETHUSDT','BTCUSDT']
SPEC={'ETHUSDT':(100,5,'2021-01-01'),'BTCUSDT':(100,50,'2021-01-01'),'SOLUSDT':(1000,5,'2021-06-29'),'XRPUSDT':(10000,1,'2021-05-13')}   # price scale, usual step in that scale, first day
SC=pa.schema([('ts_event',pa.timestamp('us','UTC')),('price',pa.float64()),('size',pa.float64()),('side',pa.dictionary(pa.int32(),pa.string())),('bid_px_est',pa.float64()),('ask_px_est',pa.float64()),('last_sell_px',pa.float64()),('last_buy_px',pa.float64()),('time_is_whole_second',pa.bool_())])
def log(*a):
    s=time.strftime('%m-%d %H:%M:%S ')+' '.join(map(str,a)); print(s,flush=True); open(LOG,'a',encoding='utf-8').write(s+'\n')
def prev(p,m):
    a=np.maximum.accumulate(np.where(m,np.arange(len(p)),-1)); a=np.r_[-1,a[:-1]]; return np.where(a>=0,p[np.maximum(a,0)],np.nan)
def day(s,x):
    t0=time.time(); f=OUT/s/f'{x}.parquet'
    try:
        r=bb.get(f'https://public.bybit.com/trading/{s}/{s}{x}.csv.gz'); t=pd.read_csv(io.BytesIO(r),compression='gzip',usecols=['timestamp','side','size','price']); n=len(t); newest=bool(t.timestamp.iloc[0]>t.timestamp.iloc[-1])
        if newest: t=t.iloc[::-1]
        ts=(t.timestamp.values*1e6).round().astype('int64'); back=int((np.diff(ts)<0).sum())
        if back: o=np.argsort(ts,kind='stable'); t=t.iloc[o]; ts=ts[o]
        if not t.side.isin(['Buy','Sell']).all(): raise ValueError('unknown side')
        lo=int(pd.Timestamp(x,tz='UTC').value//1000)
        if ((ts<lo)|(ts>=lo+86400_000000)).any(): raise ValueError('trades outside the day')
        p=t.price.values.astype('f8'); b=(t.side=='Buy').values; F,co,_=SPEC[s]; c=np.round(p*F).astype('int64'); tk=int(np.gcd.reduce(np.diff(np.unique(c))))
        if tk not in(50,10,5,1) or np.abs(c/F-p).max()>1e-6: raise ValueError(f'unexpected tick {tk}')
        K=np.full(n,tk,'int64'); chg=None
        if tk>co: raise ValueError(f'tick {tk} coarser than expected')
        if tk<co:                                  # step size got finer: find when, keep the old step before it
            j=int(np.argmax(c%co!=0))
            if ts[j]-lo>300_000000: K[:j]=co; chg=str(pd.Timestamp(ts[j],unit='us'))
        whole=bool((ts%1_000_000==0).all()); bid=np.where(b,c-K,c)/F; ask=np.where(b,c,c+K)/F
        T=pa.table([pa.array(ts,pa.timestamp('us','UTC')),pa.array(p),pa.array(t['size'].values.astype('f8')),pa.DictionaryArray.from_arrays(pa.array(np.where(b,0,1).astype('i4')),pa.array(['B','A'])),pa.array(bid),pa.array(ask),pa.array(prev(p,~b)),pa.array(prev(p,b)),pa.array(np.full(n,whole))],schema=SC)
        f.parent.mkdir(parents=True,exist_ok=True); tmp=f.with_suffix('.tmp'); pq.write_table(T,tmp,compression='zstd',compression_level=6)
        if pq.read_metadata(tmp).num_rows!=n: raise IOError('row count')
        z=dict(sym=s,day=x,trades=n,volume=round(float(t['size'].sum()),4),tick=tk/F,tick_changed_at=chg,newest_first=newest,backward_steps=back,whole_seconds=whole,out_mb=round(tmp.stat().st_size/1e6,2),secs=round(time.time()-t0,1)); f.with_suffix('.json').write_text(json.dumps(z)); os.replace(tmp,f); return 'ok',s,x,z
    except Exception as e: return ('blocked' if getattr(e,'code',0)==403 else 'error'),s,x,f'{type(e).__name__} {str(e)[:150]}'
def month(s,m,X):
    j=MON/s/f'BYBIT_{s}_estimated_quotes_{m}.json'
    if j.exists() or not all((OUT/s/f'{x}.json').exists() for x in X): return
    f=j.with_suffix('.parquet'); f.parent.mkdir(parents=True,exist_ok=True); n=0
    with pq.ParquetWriter(f,SC,compression='zstd',compression_level=6) as w:
        for x in X: t=pq.read_table(OUT/s/f'{x}.parquet',schema=SC); w.write_table(t); n+=len(t)
    if n!=sum(json.loads((OUT/s/f'{x}.json').read_text())['trades'] for x in X): raise IOError('month rows')
    if shutil.disk_usage(H).free<8e9: raise IOError('disk nearly full')
    g=DRIVE/s/f.name; g.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(f,g)
    if md5(f)!=md5(g): raise IOError('copy differs')
    j.write_text(json.dumps(dict(rows=n,days=len(X)))); log('MONTH',s,m,f'{n:,}')
def main():
    low()
    if not TEST and not any('FINISHED' in l for l in open(H/'build.log')): return log('build.py has not finished; not starting')
    X=[str(d.date(2021,1,1)+d.timedelta(i)) for i in range((d.date(2023,1,17)-d.date(2021,1,1)).days+1)]; J=[(s,x) for s in SYMS for x in X if x>=SPEC[s][2]]
    if TEST: J=[('ETHUSDT','2021-01-01'),('BTCUSDT','2021-05-19'),('BTCUSDT','2022-06-01'),('ETHUSDT','2023-01-17')]+[(s,x) for s in('SOLUSDT','XRPUSDT') for x in('2021-06-29','2021-12-15','2022-11-09','2023-01-17')]
    bad=[]
    for k in range(4):
        todo=[a for a in J if not (OUT/a[0]/f'{a[1]}.json').exists()]; bad=[]
        if not todo: break
        log('PASS',k+1,len(todo),'to do')
        with ProcessPoolExecutor(3,initializer=low) as ex:
            for i in range(0,len(todo),30):
                for f in as_completed([ex.submit(day,*a) for a in todo[i:i+30]]):
                    r=f.result()
                    if r[0]!='ok': bad.append(r); log(*r)
                    elif TEST: log(r[3])
                w=0
                while any(r[0]=='blocked' for r in bad[-30:]) and not alive() and w<36: w+=1; log('blocked, waiting 20 min'); time.sleep(1200)
    if not TEST:
        for s in SYMS:
            for m in sorted({x[:7] for x in X if x>=SPEC[s][2]}): month(s,m,[x for x in X if x[:7]==m and x>=SPEC[s][2]])
    log('CONVERT DONE; failed:',[(r[1],r[2]) for r in bad])
if __name__=='__main__': main()
