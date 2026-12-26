"""Compiled L2 replay. Same output as bb.tops (ts, cts-or-ts, bid, bidsz, ask, asksz per message)."""
import io,zipfile,numpy as np,numba as nb
P10=10.0**np.arange(23)
@nb.njit(cache=True,nogil=True)
def feed(buf,n,B,A,S,out,k,scale_dec,P10):
    # S: 0 bb idx,1 ba idx,2 prev u,3 prev seq,4 msgs,5 snaps,6 u_gaps,7 seq_back,8 crossed,9 empty,10 no_cts,11 error
    N=len(B); i=0; pt=P10[scale_dec]
    while i<n:
        if buf[i]==10 or buf[i]==13: i+=1; continue
        typ=0; ts=0; cts=0; u=-1; seq=-1; seenb=False; seena=False; reb=False; rea=False
        while i<n and buf[i]!=10:
            if buf[i]!=34: i+=1; continue
            i+=1; a=i
            while buf[i]!=34: i+=1
            L=i-a; i+=1
            if buf[i]!=58: continue            # a string value, not a key
            i+=1; c0=buf[a]; c1=buf[a+1]
            if L==4 and c0==116 and c1==121:    # type
                while buf[i]!=34: i+=1
                i+=1
                if buf[i]==115:                # snapshot
                    typ=1; B[:]=0.; A[:]=0.; S[0]=-1; S[1]=N
                    S[5]+=1
                elif buf[i]==100: typ=2
                else: S[11]=1; return k
                while buf[i]!=34: i+=1
                i+=1
            elif (L==2 and c0==116 and c1==115) or (L==3 and c0==99 and c1==116) or (L==1 and c0==117) or (L==3 and c0==115 and c1==101):
                while buf[i]==32: i+=1
                v=0
                while 48<=buf[i]<=57: v=v*10+(buf[i]-48); i+=1
                if L==2: ts=v
                elif L==1: u=v
                elif c0==99: cts=v
                else: seq=v
            elif L==1 and (c0==98 or c0==97):   # b / a levels
                if typ==0: S[11]=2; return k
                bid=c0==98
                if bid: seenb=True
                else: seena=True
                while buf[i]!=91: i+=1
                i+=1
                while True:
                    while buf[i]!=91 and buf[i]!=93: i+=1
                    if buf[i]==93: i+=1; break
                    i+=1
                    while buf[i]!=34: i+=1
                    i+=1; m=0; d=-1
                    while buf[i]!=34:
                        if buf[i]==46: d=0
                        elif 48<=buf[i]<=57:
                            m=m*10+(buf[i]-48)
                            if d>=0: d+=1
                        else: S[11]=3; return k
                        i+=1
                    if d<0: d=0
                    while d<scale_dec: m*=10; d+=1
                    while d>scale_dec:
                        if m%10: S[11]=4; return k   # finer than expected tick
                        m//=10; d-=1
                    p=m
                    if p<=0 or p>=N: S[11]=5; return k
                    i+=1
                    while buf[i]!=34: i+=1
                    i+=1; m=0; d=-1
                    while buf[i]!=34:
                        if buf[i]==46: d=0
                        elif 48<=buf[i]<=57:
                            m=m*10+(buf[i]-48)
                            if d>=0: d+=1
                        else: S[11]=6; return k
                        i+=1
                    i+=1
                    q=m/P10[d] if d>0 else float(m)
                    while buf[i]!=93: i+=1
                    i+=1
                    if bid:
                        if q>0:
                            B[p]=q
                            if p>S[0]: S[0]=p
                        elif B[p]>0:
                            B[p]=0.
                            if p==S[0]: reb=True
                    else:
                        if q>0:
                            A[p]=q
                            if p<S[1]: S[1]=p
                        elif A[p]>0:
                            A[p]=0.
                            if p==S[1]: rea=True
        i+=1
        if typ==0 or ts==0 or u<0 or seq<0 or not seenb or not seena: S[11]=7; return k
        if reb:
            x=S[0]
            while x>0 and B[x]==0: x-=1
            S[0]=x if x>0 else -1
        if rea:
            x=S[1]
            while x<N and A[x]==0: x+=1
            S[1]=x
        S[4]+=1
        if typ==2 and S[2]>=0 and u!=S[2]+1: S[6]+=1
        S[2]=u
        if seq<S[3]: S[7]+=1
        S[3]=seq
        if S[0]<0 or S[1]>=N: S[9]+=1; continue
        if S[0]>=S[1]: S[8]+=1
        if cts==0: S[10]+=1; cts=ts
        if k>=len(out): S[11]=8; return k
        out[k,0]=ts; out[k,1]=cts; out[k,2]=S[0]/pt; out[k,3]=B[S[0]]; out[k,4]=S[1]/pt; out[k,5]=A[S[1]]; k+=1
    return k
def tops(raw,sym,CH=1<<25):
    dec,top={'BTCUSDT':(2,1_000_000),'ETHUSDT':(2,100_000),'SOLUSDT':(3,2_000),'XRPUSDT':(5,50)}[sym]; N=top*10**dec
    B=np.zeros(N);A=np.zeros(N);S=np.zeros(12,'int64');S[0]=-1;S[1]=N;S[2]=-1;S[3]=-1; out=np.empty((1_300_000,6)); k=0; rest=b''
    z=zipfile.ZipFile(io.BytesIO(raw)); assert len(z.namelist())==1
    with z.open(z.namelist()[0]) as f:
        while True:
            c=f.read(CH)
            if not c: break
            c=rest+c; j=c.rfind(b'\n')+1; rest=c[j:]
            if j: k=feed(np.frombuffer(c,'u1',j),j,B,A,S,out,k,dec,P10)
            if S[11]: raise ValueError(f'parse error {S[11]}')
    if rest.strip():
        c=rest+b'\n'; k=feed(np.frombuffer(c,'u1'),len(c),B,A,S,out,k,dec,P10)
        if S[11]: raise ValueError(f'parse error {S[11]}')
    return out[:k].copy(),dict(zip(('msgs','snaps','u_gaps','seq_back','crossed','empty','no_cts'),S[4:11].tolist()))
