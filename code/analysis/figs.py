from table import *; from analyze import *; import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'figure.facecolor':'#0b0b0b','axes.facecolor':'#0b0b0b','text.color':'#e8e0c8','axes.labelcolor':'#e8e0c8','xtick.color':'#a89f86','ytick.color':'#a89f86','axes.edgecolor':'#3a3526','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'legend.frameon':False})
G,W_,R_='#d4af37','#f2ead3','#c0563f'
a=A(pd.read_parquet('out/bars_CME_ETH_paperbars.parquet'),50,.1); b=a.b; t=a.tr(LOCK); o=a.inw(t,a.W['OOS']); e=t['e'][o]; d=t['d'][o]
# 1 equity three ways
f,x=plt.subplots(figsize=(10,5.2)); dt=a.dates[a.mask(a.W['OOS'])]
for m,c,l in (('paper',G,'Paper accounting (next bar x elapsed share)'),('mid',W_,'Real mid 10 min later, zero cost'),('real',R_,'Real bid/ask + commission')):
    g=a.daily(t,a.pnl(t,10,m),a.W['OOS']); x.plot(dt,g.cumsum()*100,color=c,lw=2); x.text(dt[-1]+pd.Timedelta(days=8),g.sum()*100,f"{l.split(' (')[0]}\nSharpe {a.st(g)['SR']:+.2f}",color=c,va='center',fontsize=10)
x.axhline(0,color='#3a3526',lw=1); x.set_ylabel('Cumulative return, % of $1M'); x.set_title('Same 4,550 CME Ether trades, priced three ways (Jan 2024 - Apr 2026)',loc='left',color=W_); x.set_xlim(dt[0],dt[-1]+pd.Timedelta(days=230)); f.tight_layout(); f.savefig('out/fig1_equity.png',dpi=130); plt.close(f)
# 2 decay vs paper
P={30:3.19,60:5.92,120:8.5,600:10.16,1800:12.83,3600:15.13,7200:16.89,14400:21.63,28800:6.22,43200:5.94,86400:-9.42}; q=cme('ETH',50); mid=(q['bp']+q['ap'])/2; T=b.ts.values[e]
def curve(t0):
    i=np.searchsorted(q['ts'],t0,'right')-1; r=[]
    for s in P: tt=t0+s*NS; j=np.searchsorted(q['ts'],tt,'right')-1; k=(tt-q['ts'][j]<120*NS)&(q['ins'][j]==q['ins'][i]); r.append((d*(mid[j]/mid[i]-1)*1e4)[k].mean())
    return r
f,x=plt.subplots(figsize=(10,5.2)); h=[s/60 for s in P]
for y,c,l,ls in ((list(P.values()),G,'Paper, Table 2','-'),(curve(T//(120*NS)*120*NS),W_,'Mine, clock rounded down to 2 min (about 1 min early)','--'),(curve(T),R_,'Mine, true bar close','-')): x.plot(h,y,ls,marker='o',ms=5,color=c,lw=2,label=l)
x.set_xscale('log'); x.set_xticks(h); x.set_xticklabels(['30s','1m','2m','10m','30m','1h','2h','4h','8h','12h','24h']); x.minorticks_off(); x.axhline(0,color='#3a3526',lw=1); x.set_ylabel('Mean signed return after entry, bp'); x.set_title("The paper's decay curve appears when entries start about a minute early",loc='left',color=W_); x.legend(loc='upper left'); f.tight_layout(); f.savefig('out/fig2_decay.png',dpi=130); plt.close(f)
# 3 mechanism
c=(t['r'][o]==3)&(t['x'][o]==e+1); dur=(b.ts.values[t['x'][o][c]]-b.ts.values[e[c]])/6e10; m=b.mid.values; pp=(d[c]*(m[t['x'][o][c]]/m[e[c]]-1)*1e4)*t['f'][o][c]; rr=d[c]*((b.b600+b.a600).values[e[c]]/(b.nb+b.na).values[e[c]]-1)*1e4
g=pd.DataFrame(dict(q=pd.qcut(dur,5,labels=False),dur=dur,p=pp,r=rr)).groupby('q').mean(); f,x=plt.subplots(figsize=(10,5.2)); k=np.arange(5); x.bar(k-.2,g.p,.38,color=G,label='Paper accounting'); x.bar(k+.2,g.r,.38,color=R_,label='Real mid 10 min later'); x.axhline(0,color='#a89f86',lw=1); x.set_xticks(k); x.set_xticklabels([f'{v:.0f} min' for v in g.dur]); x.set_xlabel('Average length of the next bar (only known afterwards)'); x.set_ylabel('Mean result per trade, bp'); x.set_title('Losing long bars are shrunk to almost nothing in the paper accounting',loc='left',color=W_); x.legend(); f.tight_layout(); f.savefig('out/fig3_mechanism.png',dpi=130); print(g.round(2)); print('means',pp.mean(),np.nanmean(rr))
