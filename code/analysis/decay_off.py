from strat import *
d=load('ETH'); m=d['ts']<pd.Timestamp('2026-05-01').value; d={k:v[m] for k,v in d.items()}
b,th=make_bars(d,50,th=27.9e6); z=signal(b,5,200); t=trades(b,z,mode=3); t=t[(b.dt.values[t.e]>=np.datetime64('2024-01-01'))]; mid=(d['bp']+d['ap'])/2
i1=b.i.values[t.e]; i0=b.i.values[t.e-1]
paper={30:3.19,60:5.92,120:8.5,600:10.16,1800:12.83,3600:15.13,7200:16.89,14400:21.63,28800:6.22,43200:5.94,86400:-9.42}
rows={}
for nm,idx in (('bar close (correct)',i1),('bar OPEN (1 bar early)',i0),('5 min early',np.searchsorted(d['ts'],d['ts'][i1]-300*NS)),('1 min early',np.searchsorted(d['ts'],d['ts'][i1]-60*NS)),('20 trades early',i1-20),('5 trades early',i1-5)):
    r=[]
    for s in paper:
        tt=d['ts'][idx]+s*NS; j=np.searchsorted(d['ts'],tt,'right')-1; ok=(tt-d['ts'][j]<120*NS)&(d['ins'][j]==d['ins'][idx]); r.append((t.d.values*(mid[j]/mid[idx]-1)*1e4)[ok].mean())
    rows[nm]=r
rows['PAPER']=list(paper.values()); print(pd.DataFrame(rows,index=[f'{s/60:g}m' for s in paper]).T.round(2).to_string())
W=(('2021-02-07','2024-01-01'),('2024-01-01','2026-05-01'))
# same strategy but signal known one bar early (look-ahead)
t=trades(b,np.r_[z[1:],np.nan],mode=3); n=size(b,50); s=[stats(daily(b,t,paper_pnl(b,t,n,50,.05),*w)) for w in W]; print('signal used one bar early: IS %.2f OOS %.2f'%(s[0]['SR'],s[1]['SR']))
