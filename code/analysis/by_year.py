from run_local import *
nm=sys.argv[1]; m,cp,cb,k=C[nm]; a=A(pd.read_parquet(f'out/bars_{nm}.parquet'),m,cp,cb,**k); t=a.tr(LOCK); last=str((a.dates[-1]+pd.Timedelta(days=1)).date())
for md in('mid','real'):
    P=a.pnl(t,10,md); o=[]
    for x,y in [(f'{j}-01-01',f'{j+1}-01-01') for j in range(2021,2027)]+[('2021-01-01','2023-01-01'),('2021-01-01','2027-01-01')]:
        q=P[a.inw(t,(x,y))]; o.append(f"{pf(q):.2f} (n{len(q)}, SR {a.st(a.daily(t,P,(max(x,a.W['IS'][0]),min(y,last))))['SR']})" if len(q)>=30 else '-')
    q=P[a.inw(t,('2021-01-01','2027-01-01'))]; print(nm,md,'|',' | '.join(o),'| all no top5',round(pf(np.sort(q)[:-5]),3))
