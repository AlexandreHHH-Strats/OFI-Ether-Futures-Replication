import sys; from core import *
@njit(cache=True)
def sim(z,ts,roll,ok,ze,H,cap,mode,intraday=False):
    """cap ns (0=off). mode 0: may re-enter on the exit bar; 1: earliest re-entry is the bar after the exit bar; 3: like 0, but a cap exit uses up its bar; 2: needs |z| to have dropped below ze (or flipped) first.
    returns entry bar, bar in which the trade ends, fraction of that bar held (1 = bar close), dir, exit time, reason(0 zero-cross,1 H,2 roll,3 cap)"""
    n=len(z); E=[];X=[];F=[];D=[];T=[];R=[]; t=0; armed=True; last=0
    while t<n-1:
        zt=z[t]
        if not np.isfinite(zt): t+=1; continue
        s=1 if zt>=ze else (-1 if zt<=-ze else 0)
        if s!=last: armed=True
        if s==0 or not ok[t] or (mode==2 and not armed) or (roll[t+1] and not (intraday and cap>0)):
            last=s if s==0 or mode==2 else last; t+=1; continue
        e=t; x=-1; f=1.0; r=1; tx=0
        for k in range(1,H+1):
            j=e+k
            if j>=n: x=n-1; r=1; tx=ts[n-1]; break
            if roll[j]:
                x=j-1; r=2; tx=ts[j-1]
                if intraday and cap>0 and ts[j]-ts[e]>=cap: r=4; tx=min(ts[e]+cap,ts[j])
                break
            if cap>0 and ts[j]-ts[e]>=cap:
                x=j; f=(cap-(ts[j-1]-ts[e]))/max(ts[j]-ts[j-1],1); r=3; tx=ts[e]+cap; break
            if z[j]*s<=0: x=j; r=0; tx=ts[j]; break
            if k==H: x=j; r=1; tx=ts[j]
        E.append(e);X.append(x);F.append(f);D.append(s);T.append(tx);R.append(r)
        last=s; armed=False
        t=x if mode in(0,2) or (mode==3 and r!=3) else x+1
        if t<=e: t=e+1
    return np.array(E),np.array(X),np.array(F),np.array(D),np.array(T),np.array(R)
def signal(b,K,L):
    o=b.ofi.rolling(K).sum(); m=o.rolling(L).mean().shift(); s=o.rolling(L).std().shift(); return ((o-m)/s).values
def size(b,mult,tgt=.15e6,L=200,bpy=None):
    r=(b.mid.diff()/b.mid.shift()).where(~b.roll); v=r.rolling(L,min_periods=50).std()
    yr=365.25*86400*NS; per=yr*L/(b.ts-b.ts.shift(L)) if bpy is None else bpy; return np.maximum(1,(tgt/(mult*b.mid*v*np.sqrt(per))).values)
def trades(b,z,ze=1,H=3,cap_min=10,mode=0,ok=None):
    ok=np.ones(len(b),bool) if ok is None else ok
    E,X,F,D,T,R=sim(z,b.ts.values,b.roll.values,ok,float(ze),H,int(cap_min*60*NS),mode)
    return pd.DataFrame(dict(e=E.astype(int),x=X.astype(int),f=F,d=D,tx=T.astype('i8'),r=R))
def paper_pnl(b,t,n,mult,cost_px):
    m=b.mid.values; x=t.x.values; last=np.where(t.r==3,m[x-1]+(m[x]-m[x-1])*t.f,m[x]); g=t.d*(last-m[t.e])*mult
    return (g-2*cost_px*mult)*n[t.e]
def real_px(d,ts,after=True):
    i=np.searchsorted(d['ts'],ts,'right' if after else 'left'); return np.minimum(i,len(d['ts'])-1)
def quote_pnl(d,b,t,n,mult,comm=0.0,cross=True):
    """entry at the first quote seen AFTER the bar's last trade, exit at the first quote seen at/after the exit time"""
    ie=np.minimum(b.i.values[t.e]+1,len(d['ts'])-1); ix=real_px(d,t.tx.values); ok=d['ins'][ie]==d['ins'][ix]
    if cross: pe=np.where(t.d>0,d['ap'][ie],d['bp'][ie]); px=np.where(t.d>0,d['bp'][ix],d['ap'][ix])
    else: pe=(d['bp'][ie]+d['ap'][ie])/2; px=(d['bp'][ix]+d['ap'][ix])/2
    return np.where(ok,(t.d*(px-pe)*mult-2*comm)*n[t.e],0.0)
def daily(b,t,p,a,z,cap=1e6,cal='B'):
    q=pd.Series(np.asarray(p),index=pd.to_datetime(t.tx.values)); q=q[(q.index>=a)&(q.index<z)]; g=q.groupby(q.index.normalize()).sum()/cap
    ix=pd.date_range(a,pd.Timestamp(z)-pd.Timedelta(days=1),freq='D'); g=g.reindex(ix).fillna(0)
    if cal=='B': g=g[(g.index.dayofweek<5)|(g!=0)]
    return g
def stats(g,ann=252):
    c=g.cumsum(); return dict(SR=g.mean()/g.std()*np.sqrt(ann) if g.std()>0 else 0,ret=g.sum(),vol=g.std()*np.sqrt(ann),dd=(c-c.cummax().clip(lower=0)).min())
def pf(p): p=np.asarray(p); l=-p[p<0].sum(); return p[p>0].sum()/l if l>0 else np.nan
