"""Sections 3 to 5.4 of Li (2026) + extra tests, from a bar table. PnL three ways:
 paper = next-bar move x elapsed fraction, 0.16 bp/side | mid = true quotes' mid, no cost | real = cross the true bid/ask + commission."""
import sys,json,itertools; from strat import *
from scipy.stats import norm,skew,kurtosis
CAPS=[1,10,30,60,180]; GRID=list(itertools.product([3,5,10,20],[1.0,1.5,2.0],[1,3,5,10],[200,500],[0,1],[0,1],CAPS)); LOCK=(5,1.0,3,200,0,0,10)
WFG={'baseline':([3,5,10],[1,1.5,2],[1,3,5],[5,10,15]),'shifted':([4,6,8],[.75,1.25,1.75],[2,4,6],[7.5,12.5,20]),'widened':([2,5,15],[.5,1,2.5],[1,3,8],[2,10,30])}
def ec(cap): return int(round(cap*60))
class A:
    def __init__(s,b,mult,comm_px=0.0,comm_bp=0.0,start='2021-02-07',split='2024-01-01',end='2026-05-01',cal='B',floor1=True,intraday=False):
        s.b=b.reset_index(drop=True); s.b['mid']=(b.bp+b.ap).values/2; s.b['roll']=np.r_[False,b.ins.values[1:]!=b.ins.values[:-1]]; s.b['dt']=pd.to_datetime(s.b.ts,utc=True)
        s.mult=mult; s.intra=intraday; s.cpx=comm_px; s.cbp=comm_bp; s.W=dict(IS=(start,split),OOS=(split,end)); s.end=end; s.cal=cal; s.ann=252 if cal=='B' else 365
        s.B={k:s.b[k].values for k in s.b.columns if k!='dt'}; s.B['roll']=s.b.roll.values; s.n=size(s.b,mult); s.n=np.where(np.isfinite(s.n),s.n,1.0)
        if not floor1:
            r=(s.b.mid.diff()/s.b.mid.shift()); v=r.rolling(200,min_periods=50).std(); per=365.25*86400*NS*200/(s.b.ts-s.b.ts.shift(200)); s.n=np.nan_to_num((.15e6/(mult*s.b.mid*v*np.sqrt(per))).values)
        ny=s.b.dt.dt.tz_convert('America/New_York'); hm=ny.dt.hour*60+ny.dt.minute; wd=ny.dt.dayofweek
        # my reading (paper does not define them): event = 08:15-08:45, 09:55-10:05 and 13:55-14:35 New York on weekdays; weekend = Fri 17:00 to Mon 00:00 New York
        s.ev=~((wd<5)&(((hm>=495)&(hm<=525))|((hm>=595)&(hm<=605))|((hm>=835)&(hm<=875)))).values; s.we=~(((wd==4)&(hm>=1020))|(wd>=5)).values
        s.zc={}; s.day=(s.B['ts']//(86400*NS)); s.dates=pd.date_range(start,pd.Timestamp(s.b.dt.iloc[-1].date())); s.d0=pd.Timestamp(start).value//(86400*NS); s.wk=s.dates.dayofweek.values<5; s.sh=np.maximum(s.dates.dayofweek.values-4,0); s.sh=np.where(s.sh>0,3-s.sh,0) if cal=='B' else 0*s.sh
    def z(s,K,L):
        if (K,L) not in s.zc: s.zc[K,L]=signal(s.b,K,L)
        return s.zc[K,L]
    def tr(s,p,flip=None):
        K,ze,H,L,ev,we,cap=p; ok=np.ones(len(s.b),bool)
        if ev: ok&=s.ev
        if we: ok&=s.we
        ok&=np.isfinite(s.B['nb']); r=sim(s.z(K,L),s.B['ts'],s.B['roll'],ok,float(ze),int(H),int(cap*60*NS),3,s.intra); return dict(zip('exfdtr',(np.asarray(k) for k in r)))
    def px(s,t,cap):
        """true quotes: (entry bid, entry ask, exit bid, exit ask)"""
        B=s.B; e=t['e'];x=t['x']; bar=lambda a,st: np.where(np.isfinite(a[x]),a[x],st[x])
        xb=bar(B['nb'],B['bp']);xa=bar(B['na'],B['ap'])
        if cap:
            c=t['r']>=3; qb=B[f'b{ec(cap)}'][e]; qa=B[f'a{ec(cap)}'][e]; y=np.where(t['r']==4,x,np.maximum(x-1,0)); pb=B['bp'][y]; pa=B['ap'][y]; g=np.isfinite(qb)
            xb=np.where(c,np.where(g,qb,pb),xb); xa=np.where(c,np.where(g,qa,pa),xa)
        return B['nb'][e],B['na'][e],xb,xa
    def pnl(s,t,cap,mode,cost_bp=.16,d=None,unit=False):
        e=t['e'];x=t['x'];d=t['d'] if d is None else d; n=np.ones(len(e)) if unit else s.n[e]; m=s.B['mid']
        if mode=='paper': l=np.where(t['r']==3,m[x-1]+(m[x]-m[x-1])*t['f'],m[x]); g=d*(l-m[e])-2*cost_bp*1e-4*m[e]
        else:
            eb,ea,xb,xa=s.px(t,cap)
            if mode=='mid': g=d*((xb+xa)/2-(eb+ea)/2)
            else: g=np.where(d>0,xb-ea,eb-xa)-2*s.cpx-s.cbp*1e-4*((eb+ea)/2+(xb+xa)/2)
        return g*n*s.mult
    def daily(s,t,p,w=None):
        k=np.clip(t['t']//(86400*NS)-s.d0,0,len(s.dates)-1); k=k+s.sh[k]; g=np.bincount(np.clip(k,0,len(s.dates)-1),p,len(s.dates))/1e6; return g if w is None else g[s.mask(w)]
    def mask(s,w):
        a,z=w; m=(s.dates>=a)&(s.dates<z); return m&s.wk if s.cal=='B' else m
    def st(s,g): 
        c=np.cumsum(g); v=g.std(); return dict(SR=round(float(g.mean()/v*np.sqrt(s.ann)),2) if v>0 else 0,ret=round(float(g.sum()*100),1),vol=round(float(v*np.sqrt(s.ann)*100),1),dd=round(float((c-np.maximum(np.maximum.accumulate(c),0)).min()*100),1))
    def inw(s,t,w): a,z=[pd.Timestamp(k).value for k in w]; return (t['t']>=a)&(t['t']<z)
def spa(D,B=2000,q=.2,seed=0):
    n,k=D.shape; rng=np.random.default_rng(seed); mu=D.mean(0); 
    ix=np.empty((B,n),int); ix[:,0]=rng.integers(0,n,B); new=rng.random((B,n))<q; r=rng.integers(0,n,(B,n))
    for j in range(1,n): ix[:,j]=np.where(new[:,j],r[:,j],(ix[:,j-1]+1)%n)
    M=np.empty((B,k)); 
    for i in range(B): M[i]=np.bincount(ix[i],minlength=n)@D/n
    sd=M.std(0); good=sd>0; t=np.sqrt(1)*mu/np.where(good,sd,1); T=max(0,t[good].max()); c=np.where(t>=-np.sqrt(2*np.log(np.log(n))),mu,0)
    S=((M-c)[:,good]/sd[good]).max(1); return float(T),float((np.maximum(S,0)>=T).mean())
def dsr(g,srs):
    N=len(srs); v=np.std(srs,ddof=1); em=v*((1-.5772157)*norm.ppf(1-1/N)+.5772157*norm.ppf(1-1/(N*np.e))); sr=g.mean()/g.std(); T=len(g); zz=(sr-em)*np.sqrt(T-1)/np.sqrt(1-skew(g)*sr+(kurtosis(g,fisher=False)-1)/4*sr*sr); return float(em),float(norm.cdf(zz))
def wf(a,g,mode,step=3,train=18,first='2024-01-01',end=None):
    end=pd.Timestamp(end or a.end); P=[(K,ze,H,200,0,0,c) for K in g[0] for ze in g[1] for H in g[2] for c in g[3]]; D=[]
    for p in P: t=a.tr(p); D.append(a.daily(t,a.pnl(t,p[6],mode)))
    D=np.array(D); out=np.zeros(D.shape[1]); T=pd.Timestamp(first); picks=[]
    while T<end:
        m=a.mask((T-pd.DateOffset(months=train),T)); X=D[:,m]; sr=X.mean(1)/np.where(X.std(1)>0,X.std(1),1); i=int(sr.argmax()); u=a.mask((T,min(T+pd.DateOffset(months=step),end))); out[u]=D[i,u]; picks.append(P[i]); T+=pd.DateOffset(months=step)
    return a.st(out[a.mask((first,end))]),len(set(picks)),len(picks)
def boot(p,day,B=5000,seed=1):
    """resample whole days: 95% range of PF and mean, chance PF>1"""
    u,i=np.unique(day,return_inverse=True); g=np.bincount(i,np.where(p>0,p,0)); l=np.bincount(i,np.where(p<0,-p,0)); w=np.random.default_rng(seed).multinomial(len(u),np.ones(len(u))/len(u),B); r=(w@g)/np.maximum(w@l,1e-9); return [round(float(k),3) for k in (*np.quantile(r,[.025,.5,.975]),(r>1).mean())]
def run(a,name,wfstart='2024-01-01',decay=True,log=print):
    b=a.b; R={'name':name}; W=a.W; J=lambda k,v:(R.__setitem__(k,v),log(f'{name} | {k}: {json.dumps(v)}'))
    J('bars',{k:int(((b.dt>=pd.Timestamp(w[0],tz='UTC'))&(b.dt<pd.Timestamp(w[1],tz='UTC'))).sum()) for k,w in W.items()})
    for k,w in (('full',(W['IS'][0],W['OOS'][1])),*W.items()):
        q=pd.DataFrame(dict(y=b.mid.diff(),o=b.ofi,l=b.ofi.shift(),r=b.roll,dt=b.dt)); q=q[(q['dt']>=pd.Timestamp(w[0],tz='UTC'))&(q['dt']<pd.Timestamp(w[1],tz='UTC'))].dropna(); q=q[~q.r]; be,t,r=nw(q.y.values,q[['o','l']].values.astype(float)); sd=q.o.std()
        J('T1 '+k,dict(n=len(q),b0=round(be[1],6),t0=round(t[1],1),b1=round(be[2],6),t1=round(t[2],1),R2=round(r,3)))
    t=a.tr(LOCK); o=a.inw(t,W['OOS']); e=t['e'][o]; d=t['d'][o]; day=t['t'][o]//(86400*NS); m0=(b.nb+b.na).values[e]/2
    if decay:
        for s in (30,60,120,300,600,1800,3600,7200,14400,28800,43200,86400):
            q=(b[f'b{s}']+b[f'a{s}']).values[e]/2; ok=np.isfinite(q)&(b[f'w{s}'].values[e]<120)
            if ok.sum()<30: continue
            r=(d*(q/m0-1)*1e4)[ok]; u,i=np.unique(day[ok],return_inverse=True); w=np.random.default_rng(0).multinomial(len(u),np.ones(len(u))/len(u),2000); bs=(w@np.bincount(i,r))/(w@np.bincount(i)); J(f'T2 {s/60:g}m',[round(float(r.mean()),2),round(float(r.mean()/bs.std()),1),int(ok.sum())])
    D={m:[] for m in('paper','mid','real')}; N=[]
    for p in GRID:
        t=a.tr(p); N.append(a.inw(t,W['IS']).sum())
        for m in D: D[m].append(a.daily(t,a.pnl(t,p[6],m)))
    i0=GRID.index(LOCK); mi,mo=a.mask(W['IS']),a.mask(W['OOS']); sh=lambda X:X.mean(1)/np.where(X.std(1)>0,X.std(1),1)*np.sqrt(a.ann)
    for m in D:
        X=np.array(D[m]); si,so=sh(X[:,mi]),sh(X[:,mo]); k=int(si.argmax()); T,p=spa(X[:,mo].T); Ti,pi=spa(X[:,mi].T); em,ds=dsr(X[i0][mi],si/np.sqrt(a.ann))
        J(f'grid {m}',dict(best_IS=GRID[k],best_IS_SR=round(si[k],2),best_IS_then_OOS=round(so[k],2),locked_IS=round(si[i0],2),locked_OOS=round(so[i0],2),locked_rank_IS=int((si>si[i0]).sum()+1),pos_OOS_share=round(float((so>0).mean()),3),max_OOS=round(so.max(),2),SPA_IS=[round(Ti,2),pi],SPA_OOS=[round(T,2),p],DSR_null=round(em*np.sqrt(a.ann),2),DSR=round(ds,3),IS_OOS_corr=round(float(np.corrcoef(si,so)[0,1]),2)))
    for nm,p in (('locked',LOCK),('nocap',(5,1.0,3,200,0,0,0))):
        t=a.tr(p); o=a.inw(t,W['OOS'])
        J('T3 '+nm,dict(n=int(o.sum()),L=int((t['d'][o]>0).sum()),S=int((t['d'][o]<0).sum()),hold=round(float(((t['t']-a.B['ts'][t['e']])/6e10)[o].mean()),1),**{m:a.st(a.daily(t,a.pnl(t,p[6],m),W['OOS'])) for m in D}))
    t=a.tr(LOCK); o=a.inw(t,W['OOS'])
    for y in range(int(W['IS'][0][:4]),2027): J(f'year {y}',{m:a.st(a.daily(t,a.pnl(t,10,m),(f'{y}-01-01',f'{y+1}-01-01'))) for m in D})
    rng=np.random.default_rng(3); io=np.flatnonzero(o)
    for m in('paper','mid'):
        S=[]
        for _ in range(200): dd=t['d'].copy(); dd[io]=rng.permutation(dd[io]); S.append(a.st(a.daily(t,a.pnl(t,10,m,d=dd),W['OOS']))['SR'])
        J('T3 shuffled '+m,[round(float(k),2) for k in(np.mean(S),*np.quantile(S,[.05,.95]),max(S))])
    for m in('paper','mid','real'):
        J('WF '+m,{**{g:wf(a,WFG[g],m,first=wfstart) for g in WFG},'baseline monthly':wf(a,WFG['baseline'],m,step=1,first=wfstart)})
    J('T5 cost bp/side: paper pnl, mid pnl',{c:[a.st(a.daily(t,a.pnl(t,10,'paper',c),W['OOS']))['SR'],a.st(a.daily(t,a.pnl(t,10,'mid')-2*c*1e-4*a.B['mid'][t['e']]*a.n[t['e']]*a.mult,W['OOS']))['SR']] for c in(0,.08,.16,.31,.47,.78,1.56,3.12)})
    # 5.3 fills (commission included)
    B=a.B; E=t['e']; n=a.n[E]; d=t['d']; eb,ea,xb,xa=a.px(t,10); com=2*a.cpx+2*a.cbp*1e-4*eb; tick=np.where(d>0,ea-eb,ea-eb); ds=np.where(d>0,B['nas'][E],B['nbs'][E])
    lv=np.ceil(n/np.maximum(ds,1e-9)); walk=(lv-1)/2*tick if a.cal=='B' else 0*tick
    ag=(np.where(d>0,xb-ea,eb-xa)-2*walk-com)*n*a.mult
    ps=np.where(d>0,B['pl'][E],B['ps'][E]).astype(bool); pas=np.where(ps,(np.where(d>0,xb-eb,ea-xa)-com)*n*a.mult,0)
    cs=[]
    for k in range(5):
        q0=(eb,ea) if k==0 else (B[f'b{60*k}'][E],B[f'a{60*k}'][E]); q1=(xb,xa) if k==0 else (np.where(t['r']==3,B[f'b{600+60*k}'][E],xb),np.where(t['r']==3,B[f'a{600+60*k}'][E],xa)); cs.append(np.nan_to_num((np.where(d>0,q1[0]-q0[1],q0[0]-q1[1])-com)*n*a.mult/5))
    J('T6 fills OOS',{k:{**a.st(a.daily(t,v,W['OOS'])),'n':int(c)} for k,v,c in(('aggressive',ag,o.sum()),('passive entry, cross exit',pas,(ps&o).sum()),('staggered',sum(cs),o.sum()))})
    return R
def extra(a,name,post='2026-05-01',pub='2026-07-01',log=print,p=LOCK):
    t=a.tr(p); last=str((a.dates[-1]+pd.Timedelta(days=1)).date()); out={}
    for m in('paper','mid','real'):
        P=a.pnl(t,p[6],m); W=dict(IS=a.W['IS'],OOS=a.W['OOS'],after_sample=(post,last),after_pub=(pub,last),all=(a.W['IS'][0],last)); r={}
        for k,w in W.items():
            o=a.inw(t,w); q=P[o]
            if len(q)<30: continue
            s=np.sort(q)[:-5]; r[k]=dict(n=len(q),PF=round(pf(q),3),PF_no_top5=round(pf(s),3),net=round(float(q.sum())),net_no_top5=round(float(s.sum())),SR=a.st(a.daily(t,P,w))['SR'],boot_PF_lo_mid_hi_pgt1=boot(q,t['t'][o]//(86400*NS)))
        out[m]=r; log(f'{name} | extra {m}: {json.dumps(r)}')
    return out
def capacity(a,name,adv=(5e3,1e4,2e4),log=print):
    t=a.tr(LOCK); e=t['e']; r=a.b.mid.pct_change().where(~a.b.roll); day=a.b.dt.dt.floor('D'); sd=r.groupby(day.values).std()*np.sqrt(r.groupby(day.values).count()); sd=sd.rolling(20,min_periods=5).mean().shift().reindex(day.values).values[e]; out={}
    for c in(1,2,5,10,20,50):
        q=a.n[e]*c; row=[]
        for A_ in adv: g=a.pnl(t,10,'paper')*c-2*.1*np.nan_to_num(sd)*np.sqrt(q/A_)*a.B['mid'][e]*a.mult*q; row.append(a.st(a.daily(t,g/c,a.W['OOS']))['SR'])
        out[f'${c}M']=row
    log(f'{name} | T7 capacity (paper pnl) ADV {adv}: {json.dumps(out)}'); return out
