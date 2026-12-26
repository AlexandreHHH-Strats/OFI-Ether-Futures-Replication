"""Bybit TBBO: trades + last published top of book strictly before each trade. L2 is only ever held in memory.
python build.py [test]   resumable: finished days/months are skipped."""
import sys,os,io,time,json,pathlib,hashlib,shutil,ctypes,datetime as d,urllib.request as u
import numpy as np,pandas as pd,pyarrow as pa,pyarrow.parquet as pq
from concurrent.futures import ProcessPoolExecutor,wait,FIRST_COMPLETED
import bb,fastbb
H=pathlib.Path(__file__).parent; TEST='test' in sys.argv
OUT=H/('test_days' if TEST else 'days'); MON=H/('test_months' if TEST else 'months')
DRIVE=pathlib.Path('data/BYBIT_TBBO_100MS'); SX=[a for a in sys.argv[1:] if a.endswith('USDT')]; TAG='_'+'_'.join(SX) if SX else ''; LOG=H/(('test' if TEST else 'build')+TAG+'.log'); STATUS=H/f'status{TAG}.json'
START,END=d.date(2023,1,18),d.date(2026,12,24); WORKERS=int(os.environ.get('BW',4))
SC=pa.schema([('ts_event',pa.timestamp('us','UTC')),('price',pa.float64()),('size',pa.float64()),('side',pa.dictionary(pa.int32(),pa.string())),('bid_px',pa.float64()),('bid_sz',pa.float64()),('ask_px',pa.float64()),('ask_sz',pa.float64()),('quote_age_ms',pa.float32()),('first_after_update',pa.bool_()),('rpi',pa.bool_())])
def log(*a):
    s=time.strftime('%m-%d %H:%M:%S ')+' '.join(map(str,a)); print(s,flush=True); open(LOG,'a',encoding='utf-8').write(s+'\n')
def day(s,x):
    f=OUT/s/f'{x}.parquet'; t0=time.time()
    try:
        L,X=bb.urls(x,s); part='trades'
        r=bb.get(X); part='book'
        try: raw=bb.get(L[0])
        except Exception as e:
            if getattr(e,'code',0)!=404: raise
            raw=bb.get(L[1])
        part='build'
        q,st=fastbb.tops(raw,s); mb=len(raw)/1e6; del raw
        cols=pd.read_csv(io.BytesIO(r),compression='gzip',nrows=0).columns
        t=pd.read_csv(io.BytesIO(r),compression='gzip',usecols=['timestamp','side','size','price']+(['RPI'] if 'RPI' in cols else [])); del r
        ts=(t.timestamp*1e6).round().astype('int64').values; resort=not (np.diff(ts)>=0).all()
        if resort: o=np.argsort(ts,kind='stable'); t=t.iloc[o]; ts=ts[o]
        lo=int(pd.Timestamp(x,tz='UTC').value//1000); outside=int(((ts<lo)|(ts>=lo+86400_000000)).sum())
        if not t.side.isin(['Buy','Sell']).all(): raise ValueError('unknown side')
        qt=(q[:,1]*1000).astype('int64'); qs=not (np.diff(qt)>=0).all()
        if qs: o=np.argsort(qt,kind='stable'); q=q[o]; qt=qt[o]
        i=np.searchsorted(qt,ts,'left')-1; ok=i>=0; Q=q[np.maximum(i,0)]; b=(t.side=='Buy').values; p=t.price.values
        na=lambda a: np.where(ok,a,np.nan); first=ok&np.r_[True,np.diff(i)!=0]
        T=pa.table([pa.array(ts,pa.timestamp('us','UTC')),pa.array(p),pa.array(t['size'].values.astype('f8')),pa.DictionaryArray.from_arrays(pa.array(np.where(b,0,1).astype('i4')),pa.array(['B','A'])),pa.array(na(Q[:,2])),pa.array(na(Q[:,3])),pa.array(na(Q[:,4])),pa.array(na(Q[:,5])),pa.array(na((ts-qt[np.maximum(i,0)])/1000).astype('f4')),pa.array(first),pa.array((t.RPI.values!=0) if 'RPI' in t else np.zeros(len(t),bool))],schema=SC)
        f.parent.mkdir(parents=True,exist_ok=True); tmp=f.with_suffix('.tmp'); pq.write_table(T,tmp,compression='zstd',compression_level=6)
        if pq.read_metadata(tmp).num_rows!=len(t): raise IOError('row count after write')
        at=np.abs(p-np.where(b,Q[:,4],Q[:,2]))<1e-9; gap=np.diff(qt)/1e6 if len(qt)>1 else np.array([0.])
        z=dict(sym=s,day=x,trades=len(t),volume=round(float(t['size'].sum()),4),no_quote=int((~ok).sum()),match_all=round(float(at[ok].mean()),4),match_first=round(float(at[first].mean()),4),first_share=round(float(first.mean()),4),median_spread=round(float(np.median(q[:,4]-q[:,2])),6),book_gaps_over_1s=int((gap>1).sum()),max_book_gap_s=round(float(gap.max()),1),trades_quote_over_1s=int(((ts-qt[np.maximum(i,0)])[ok]>1e6).sum()),resorted_trades=resort,resorted_book=qs,outside_day=outside,has_cts=st['no_cts']==0,**{k:st[k] for k in('msgs','snaps','u_gaps','seq_back','crossed','empty')},l2_mb=round(mb,1),out_mb=round(tmp.stat().st_size/1e6,2),secs=round(time.time()-t0,1))
        f.with_suffix('.json').write_text(json.dumps(z)); os.replace(tmp,f); return 'ok',s,x,z
    except Exception as e:
        return ('blocked' if getattr(e,'code',0)==403 else 'missing' if getattr(e,'code',0)==404 else 'error'),s,x,f'{part}: {type(e).__name__} {str(e)[:150]}'
def days(): return [str(START+d.timedelta(i)) for i in range((END-START).days+1)]
def alive():
    try:
        with u.urlopen(u.Request('https://public.bybit.com/trading/ETHUSDT/ETHUSDT2024-06-14.csv.gz',method='HEAD',headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as r: return r.status==200
    except Exception: return False
def md5(p):
    h=hashlib.md5()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<22),b''): h.update(c)
    return h.hexdigest()
def month(s,m,want,skip):
    """join finished days into one file; copy to data/ and verify"""
    done=MON/s/f'BYBIT_{s}_tbbo_{m}.json'
    if done.exists(): return
    have=[x for x in want if (OUT/s/f'{x}.json').exists() and (OUT/s/f'{x}.parquet').exists()]
    if len(have)+len([x for x in want if x in skip])<len(want) or not have: return
    f=done.with_suffix('.parquet'); f.parent.mkdir(parents=True,exist_ok=True); n=0
    with pq.ParquetWriter(f,SC,compression='zstd',compression_level=6) as w:
        for x in have: t=pq.read_table(OUT/s/f'{x}.parquet',schema=SC); w.write_table(t,row_group_size=1<<20); n+=len(t)
    exp=sum(json.loads((OUT/s/f'{x}.json').read_text())['trades'] for x in have)
    if pq.read_metadata(f).num_rows!=n or n!=exp: raise IOError('month rows')
    if not TEST:
        if shutil.disk_usage(H).free<8e9: raise IOError('disk nearly full')
        g=DRIVE/s/f.name; g.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(f,g)
        if md5(f)!=md5(g): raise IOError('copy differs')
    done.write_text(json.dumps(dict(rows=n,days=len(have),missing=[x for x in want if x in skip],md5=md5(f)))); log('MONTH',s,m,f'{n:,} rows',round(f.stat().st_size/1e6),'MB','uploaded' if not TEST else 'local test')
def low():
    k=ctypes.windll.kernel32; k.SetPriorityClass(ctypes.c_void_p(-1),0x4000)
def main():
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)   # no idle sleep while this runs
    low()
    SY=SX or ['ETHUSDT','BTCUSDT']; J=[(s,x) for s in SY for x in days()]
    if TEST: J=[('ETHUSDT','2023-01-18'),('BTCUSDT','2023-03-10'),('BTCUSDT','2024-06-14'),('ETHUSDT','2025-08-20'),('ETHUSDT','2025-08-21'),('ETHUSDT','2026-12-15')]
    if TEST and SX: J=[(s,x) for s in SX for x in('2023-01-18','2024-04-15','2025-08-21','2026-06-15')]
    G={}
    for s,x in J: G.setdefault((s,x[:7]),[]).append(x)
    skip={s:set() for s in('ETHUSDT','BTCUSDT','SOLUSDT','XRPUSDT')}; todo=[a for a in J if not (OUT/a[0]/f'{a[1]}.json').exists() or not (OUT/a[0]/f'{a[1]}.parquet').exists()]; tries={}; t0=time.time(); n0=len(todo); ok=0
    log('START',len(J),'day-files,',n0,'to do'); 
    for (s,m),w in G.items(): month(s,m,w,skip[s])
    with ProcessPoolExecutor(WORKERS,initializer=low) as ex:
        run=set()
        while todo or run:
            while todo and len(run)<WORKERS: run.add(ex.submit(day,*todo.pop(0)))
            fin,run=wait(run,return_when=FIRST_COMPLETED); paused=False
            for f in fin:
                k,s,x,z=f.result(); a=(s,x)
                if k=='ok': ok+=1; 
                else:
                    tries[a]=tries.get(a,0)+1; log(k.upper(),s,x,z,'try',tries[a])
                    if k=='blocked' and not paused:
                        paused=True; w=0
                        while not alive():
                            w+=1; log('Bybit refuses requests, waiting 20 min',w); time.sleep(1200)
                            if w>=36: log('STOP: still blocked after 12 h'); return
                    if tries[a]<4: todo.append(a) if k!='blocked' else todo.insert(0,a)
                    else: skip[s].add(x); log('GAVE UP',s,x)
                month(s,x[:7],G[s,x[:7]],skip[s])
            el=time.time()-t0; STATUS.write_text(json.dumps(dict(done=ok,todo=len(todo)+len(run),total=len(J),hours=round(el/3600,2),eta_hours=round(el/max(ok,1)*(len(todo)+len(run))/3600,1),given_up={k:sorted(v) for k,v in skip.items()},at=time.strftime('%Y-%m-%d %H:%M:%S'))))
    log('FINISHED',ok,'days in',round((time.time()-t0)/3600,2),'h; gave up',{k:sorted(v) for k,v in skip.items()})
if __name__=='__main__': main()
