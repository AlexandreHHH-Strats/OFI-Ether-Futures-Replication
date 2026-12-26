from strat import *
d=load('ETH'); m=d['ts']<pd.Timestamp('2026-05-01').value; d={k:v[m] for k,v in d.items()}
b,th=make_bars(d,50,th=27.9e6); z=signal(b,5,200); t=trades(b,z,mode=3); t=t[(b.dt.values[t.e]>=np.datetime64('2024-01-01'))]; mid=(d['bp']+d['ap'])/2
T=d['ts'][b.i.values[t.e]]; paper={30:3.19,60:5.92,120:8.5,600:10.16,1800:12.83,3600:15.13,7200:16.89,14400:21.63,28800:6.22,43200:5.94,86400:-9.42}
rows={};N={}
def last(tt): return np.searchsorted(d['ts'],tt,'right')-1
for nm,t0 in (('true close',T),('floor 1 min',T//(60*NS)*60*NS),('floor 5 s',T//(5*NS)*5*NS),('30 s early',T-30*NS),('45 s early',T-45*NS),('60 s early',T-60*NS),('floor 2 min',T//(120*NS)*120*NS),('floor 5 min',T//(300*NS)*300*NS)):
    i=last(t0); r=[]
    for s in paper:
        tt=t0+s*NS; j=last(tt); ok=(tt-d['ts'][j]<120*NS)&(d['ins'][j]==d['ins'][i]); r.append((t.d.values*(mid[j]/mid[i]-1)*1e4)[ok].mean())
    rows[nm]=r+[np.sqrt(np.mean((np.array(r)-list(paper.values()))[:8]**2))]
rows['PAPER']=list(paper.values())+[0]; print(pd.DataFrame(rows,index=[f'{s/60:g}m' for s in paper]+['RMSE<=4h']).T.round(2).to_string())
print('seconds from minute start to bar close: mean %.1f'%((T%(60*NS))/NS).mean())
