"""Section 2 equation: contemporaneous vs predictive power, OFI vs plain signed volume (delta)."""
from table import *
for s,mult,th in (('ETH',50,27.9e6),('BTC',5,None)):
    d=cme(s,mult); b,th=build(d,'2021-01-01',th=th); ix=np.searchsorted(d['ts'],b.ts.values,'right')-1; cd=np.cumsum(d['side']*d['sz']); b['delta']=np.diff(np.r_[0,cd[ix]]); mid=(b.bp+b.ap)/2; same=b.ins==b.ins.shift()
    b['ret']=(mid/mid.shift()-1).where(same)*1e4; m0=(b.nb+b.na)/2; b['f10']=((b.b600+b.a600)/2/m0-1)*1e4; nx=mid.shift(-1); b['fbar']=((nx/m0-1)*1e4).where(b.ins==b.ins.shift(-1)); dt=pd.to_datetime(b.ts)
    for w,a,z in (('IS','2021','2024'),('OOS','2024','2026-05')):
        q=b[(dt>=a)&(dt<z)].dropna(subset=['ret','f10','fbar']); sd=lambda x:(x/x.std()).values
        r=[]
        for tgt in('ret','f10','fbar'):
            o=nw(q[tgt].values,sd(q.ofi)[:,None]); e=nw(q[tgt].values,sd(q.delta)[:,None]); both=nw(q[tgt].values,np.c_[sd(q.ofi),sd(q.delta)])
            r.append(f"{tgt}: OFI R2 {o[2]:.4f} (bp/sd {o[0][1]:+.2f}, t {o[1][1]:+.1f}) delta R2 {e[2]:.4f} ({e[0][1]:+.2f}, t {e[1][1]:+.1f}) both R2 {both[2]:.4f} t {both[1][1]:+.1f}/{both[1][2]:+.1f}")
        print(s,w,len(q),'corr(OFI,delta) %.2f half-spread %.2f bp'%(np.corrcoef(q.ofi,q.delta)[0,1],((q.na-q.nb)/(q.na+q.nb)*1e4).mean())); print('   '+'\n   '.join(r))
