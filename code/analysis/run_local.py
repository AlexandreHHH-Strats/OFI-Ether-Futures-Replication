from analyze import *
C={**{f'CME_{k}':(m,f/m,0,dict(start='2021-01-04',intraday=True)) for k,m,f in (('ES',50,2.25),('NQ',20,2.25),('GC',100,2.5))},'CME_ETH_paperbars':(50,5/50,0,{}),'CME_ETH':(50,5/50,0,{}),'CME_BTC':(5,7/5,0,dict(start='2021-01-04')),
   'BYBIT_ETHUSDT':(1,0,5.5,dict(start='2023-01-18',split='2024-01-01',cal='D',floor1=False)),'BYBIT_BTCUSDT':(1,0,5.5,dict(start='2023-01-18',split='2024-01-01',cal='D',floor1=False))}
if __name__=='__main__':
    nm=sys.argv[1]; m,cp,cb,k=C[nm]; a=A(pd.read_parquet(f'out/bars_{nm}.parquet'),m,cp,cb,**k); f=open(f'out/res_{nm}.txt','w')
    def log(s): f.write(s+'\n'); f.flush()
    R=run(a,nm,log=log,wfstart='2024-01-01' if nm[:3]=='CME' else '2024-08-01'); extra(a,nm,log=log)
    if nm[:3]=='CME': capacity(a,nm,log=log)
