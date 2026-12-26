import numpy as np,pandas as pd
from numba import njit
NS=10**9
def load(s):
    z=np.load(f'data/{s}.npz'); return {k:z[k] for k in z.files}
@njit(cache=True)
def ofi_events(bp,ap,bs,as_,ins):
    n=len(bp); e=np.zeros(n)
    for i in range(1,n):
        if ins[i]!=ins[i-1]: continue
        if bp[i]>bp[i-1]: b=bs[i]
        elif bp[i]<bp[i-1]: b=-bs[i-1]
        else: b=bs[i]-bs[i-1]
        if ap[i]<ap[i-1]: a=-as_[i]
        elif ap[i]>ap[i-1]: a=as_[i-1]
        else: a=-(as_[i]-as_[i-1])
        e[i]=a+b
    return e
@njit(cache=True)
def bar_ends(dv,th):
    out=[];c=0.0
    for i in range(len(dv)):
        c+=dv[i]
        if c>=th: out.append(i); c=0.0
    return np.array(out)
def make_bars(d,mult,is_end='2024-01-01',per_day=10,th=None):
    dv=d['px']*d['sz']*mult; day=d['ts']//(86400*NS); T=pd.Timestamp(is_end).value
    if th is None:
        m=d['ts']<T; th=pd.Series(dv[m]).groupby(day[m]).sum().median()/per_day
    e=ofi_events(d['bp'],d['ap'],d['bs'],d['as_'],d['ins']); ix=bar_ends(dv,th); ce=np.cumsum(e)
    mid=(d['bp']+d['ap'])/2
    b=pd.DataFrame(dict(i=ix,ts=d['ts'][ix],ins=d['ins'][ix],mid=mid[ix],bp=d['bp'][ix],ap=d['ap'][ix]))
    b['ofi']=np.diff(np.r_[0,ce[ix]]); b['dmid']=b.mid.diff(); b['roll']=b.ins!=b.ins.shift(); b.loc[0,'roll']=False
    b['dt']=pd.to_datetime(b.ts,utc=True); return b,th
def nw(y,X,L=5):
    X=np.c_[np.ones(len(X)),X]; XtX=np.linalg.inv(X.T@X); be=XtX@X.T@y; u=y-X@be; Z=X*u[:,None]; S=Z.T@Z
    for l in range(1,L+1): G=Z[l:].T@Z[:-l]; S+=(1-l/(L+1))*(G+G.T)
    V=XtX@S@XtX; return be,be/np.sqrt(np.diag(V)),1-u.var()/y.var()
