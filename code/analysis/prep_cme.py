"""CME TBBO -> one compact npz per coin (expiry-day fix applied)."""
import sys,glob,pandas as pd,numpy as np
s=sys.argv[1]; C=['ts_recv','instrument_id','side','price','size','bid_px_00','ask_px_00','bid_sz_00','ask_sz_00']
y=pd.concat([pd.read_parquet(f'data/{s}_CME_tbbo_{k}.parquet',columns=C) for k in range(2021,2027)])
x=pd.read_parquet(f'data/{s}_CME_tbbo_expiry_days_next_contract.parquet',columns=C)
dx=x.ts_recv.dt.floor('D').unique(); n0=len(y)
y=y[~y.ts_recv.dt.floor('D').isin(dx)]; print(s,'rows',n0,'dropped expiry',n0-len(y),'added',len(x),'days',len(dx))
d=pd.concat([y,x]).sort_values('ts_recv',kind='stable')
bad=(d.ask_px_00<=d.bid_px_00)|d.bid_px_00.isna()|d.ask_px_00.isna(); print('dropped crossed/empty',bad.sum()); 
vol_all=(d.price*d['size'])
d=d[~bad]
np.savez(f'data/{s}.npz',ts=d.ts_recv.astype('int64').values,ins=d.instrument_id.values,side=np.where(d.side=='B',1,np.where(d.side=='A',-1,0)).astype('i1'),
 px=d.price.values,sz=d['size'].values.astype('f8'),bp=d.bid_px_00.values,ap=d.ask_px_00.values,bs=d.bid_sz_00.values.astype('f8'),as_=d.ask_sz_00.values.astype('f8'))
print('saved',len(d),d.ts_recv.iloc[0],d.ts_recv.iloc[-1])
