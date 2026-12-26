"""CME Ether: every distinct setting I tested, at real costs. The paper's 1,920, plus 480 that trade AGAINST the flow and 144 with fixed 2/4/8 h holds (added after seeing the data).
Ranked on 2021-2023, then checked on Jan 2024 - Apr 2026. usage: python code/analysis/all_settings.py"""
from analyze import *; from numba import njit
@njit
def fixed(z,ts,ok,g,ze,hold):
    E=[];D=[];free=-1
    for i in range(len(z)):
        if ts[i]<free or not ok[i] or not g[i] or not np.isfinite(z[i]) or abs(z[i])<ze: continue
        E.append(i);D.append(1 if z[i]>0 else -1);free=ts[i]+hold
    return np.array(E),np.array(D)
if __name__=='__main__':
    a=A(pd.read_parquet('out/bars_CME_ETH_paperbars.parquet'),50,5/50); B=a.B; R=[]
    def add(kind,p,dr,t,P):
        r=dict(group=kind,bars=p[0],z=p[1],max_bars=p[2],lookback=p[3],event_filter=p[4],weekend_filter=p[5],cap_min=p[6],direction='with flow' if dr>0 else 'against flow')
        for w in('IS','OOS'):
            g=a.daily(t,P,a.W[w]); r['sharpe_'+w]=a.st(g)['SR'] if np.std(np.asarray(g))>0 else 0.0; r['trades_'+w]=int(a.inw(t,a.W[w]).sum())
        R.append(r)
    for p in GRID:
        t=a.tr(p); add('paper grid',p,1,t,a.pnl(t,p[6],'real'))
        if p[4]==0 and p[5]==0: add('against flow',p,-1,t,a.pnl(t,p[6],'real',d=-t['d']))
    for K,ze,L,h in itertools.product([3,5,10,20],[1.0,1.5,2.0],[200,500],[2,4,8]):
        s=h*3600; g=np.isfinite(B[f'b{s}'])&(B[f'w{s}']<1800); e,d=fixed(a.z(K,L),B['ts'],np.isfinite(B['nb']),g,ze,s*NS)
        for dr in(1,-1):
            eb,ea,xb,xa=B['nb'][e],B['na'][e],B[f'b{s}'][e],B[f'a{s}'][e]; D=d*dr
            add('fixed hold',(K,ze,'',L,0,0,h*60),dr,dict(e=e,d=D,t=B['ts'][e]+s*NS),(np.where(D>0,xb-ea,eb-xa)-2*a.cpx)*a.n[e]*a.mult)
    r=pd.DataFrame(R); r.to_csv('out/all_settings_CME_ETH.csv',index=False,float_format='%.3f')
    print(len(r),'rows',len(r.drop_duplicates(list(r.columns[1:9]))),'distinct')
    for n,x in list(r.groupby('group',sort=False))+[('ALL',r)]:
        b=x.loc[x.sharpe_IS.idxmax()]; print(n,len(x),'| positive OOS',int((x.sharpe_OOS>0).sum()),'| both periods',int(((x.sharpe_OOS>0)&(x.sharpe_IS>0)).sum()),'| best OOS %.2f'%x.sharpe_OOS.max(),'| IS winner',dict(b[['bars','z','max_bars','lookback','event_filter','weekend_filter','cap_min','direction']]),'IS %.2f OOS %.2f trades %d'%(b.sharpe_IS,b.sharpe_OOS,b.trades_OOS))
    q=r[(r.bars==5)&(r.z==1)&(r.max_bars==3)&(r.lookback==200)&(r.event_filter==0)&(r.weekend_filter==0)&(r.cap_min==10)&(r.direction=='with flow')]; print(q.to_string())
    print(r.sort_values('sharpe_OOS').tail(8).to_string())
