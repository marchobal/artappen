"""Ritar grod- och kräldjuren som pixelfigurer (32 × 32), i samma stil som pixelfåglarna.

Kropparna är kurvor som görs om till pixlar, teckningen läggs på längs kroppen och detaljerna pixel för pixel.
Skriver grod-och-kraldjursmarkorer/egna/32px och 96px. Kör sedan tools/fagelmarkorer.py, som väljer dem före mappens andra bilder.

Kör:  python3 tools/rita_groddjur.py   (cirka 2 s, kräver Pillow)
"""
import math
from multiprocessing import Pool
from pathlib import Path

from PIL import Image
N=32; KANT='#22283a'
def rgb(h): h=h.lstrip('#'); return tuple(int(h[i:i+2],16) for i in (0,2,4))+(255,)
def spline(P,closed=False,n=14):
    m=len(P); ut=[]
    for i in range(m if closed else m-1):
        g=(lambda j:P[j%m]) if closed else (lambda j:P[max(0,min(m-1,j))])
        a,b,c,d=g(i-1),g(i),g(i+1),g(i+2)
        for k in range(n):
            t=k/n; ut.append(tuple(.5*(2*b[q]+(c[q]-a[q])*t+(2*a[q]-5*b[q]+4*c[q]-d[q])*t*t+(3*b[q]-a[q]-3*c[q]+d[q])*t**3) for q in range(len(b))))
    if not closed: ut.append(tuple(P[-1]))
    return ut
def inne(x,y,L):
    r=False; j=len(L)-1
    for i in range(len(L)):
        (a,b),(c,d)=L[i][:2],L[j][:2]
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a: r=not r
        j=i
    return r
SS=[(i+.5)/4 for i in range(4)]
def tack(f,gr=.5,r=(0,0,N,N)): return {(x,y) for x in range(max(0,int(r[0])-1),min(N,int(r[2])+2)) for y in range(max(0,int(r[1])-1),min(N,int(r[3])+2)) if sum(f(x+a,y+b) for a in SS for b in SS)>=16*gr}
def blob(P,raka=False): L=P if raka else spline(P,True); return tack(lambda x,y:inne(x,y,L),.5,(min(p[0] for p in L),min(p[1] for p in L),max(p[0] for p in L),max(p[1] for p in L)))
def ell(cx,cy,rx,ry,v=0):
    c,s=math.cos(math.radians(v)),math.sin(math.radians(v))
    return tack(lambda x,y:(((x-cx)*c+(y-cy)*s)/rx)**2+((-(x-cx)*s+(y-cy)*c)/ry)**2<=1,.5,(cx-max(rx,ry),cy-max(rx,ry),cx+max(rx,ry),cy+max(rx,ry)))
def drag(P,gr=.45):
    """P = [(x, y, halv bredd)]. Ger {pixel: (längs 0–1, tvärs −1–1)}; negativt tvärs = vänster om riktningen."""
    L=spline(P,n=7); D=[0]; r=max(p[2] for p in P); R=(min(p[0] for p in L)-r,min(p[1] for p in L)-r,max(p[0] for p in L)+r,max(p[1] for p in L)+r)
    for a,b in zip(L,L[1:]): D.append(D[-1]+math.hypot(b[0]-a[0],b[1]-a[1]))
    def nara(x,y):
        b=None
        for i in range(len(L)-1):
            (ax,ay,ar),(bx,by,br)=L[i],L[i+1]; dx,dy=bx-ax,by-ay; q=dx*dx+dy*dy or 1e-9
            t=max(0,min(1,((x-ax)*dx+(y-ay)*dy)/q)); px,py=x-ax-t*dx,y-ay-t*dy; d=math.hypot(px,py); r=max(.05,ar+(br-ar)*t)
            if b is None or d/r<b[0]: b=(d/r,(D[i]+t*(D[i+1]-D[i])),(d/r)*(1 if dx*py-dy*px>0 else -1))
        return b
    ut={}
    for p in tack(lambda x,y:nara(x,y)[0]<=1,gr,R): _,s,v=nara(p[0]+.5,p[1]+.5); ut[p]=(s/D[-1],max(-1,min(1,v)))
    ut_l=D[-1]; return ut,ut_l
class Bild:
    def __init__(s): s.p={}; s.kant=set()
    def mala(s,m,f,sep=None,bara=None):
        """f = färg eller funktion(x,y[,s,v]). sep = färg på skiljelinje mot det som ligger under."""
        m2={q for q in m if bara is None or q in bara}
        if sep:
            for (x,y) in m2:
                for d in ((1,0),(-1,0),(0,1),(0,-1)):
                    q=(x+d[0],y+d[1])
                    if q in s.p and q not in m2: s.p[q]=sep
        for q in m2:
            c=f if isinstance(f,str) else (f(*q,*m[q]) if isinstance(m,dict) else f(*q))
            if c: s.p[q]=c
    def px(s,c,*L):
        for q in L: s.p[q]=c
    def bort(s,*L):
        for q in L: s.p.pop(q,None)
    def klar(s,kant=KANT,utan=()):
        if getattr(s,'putsa',True):
            for q in [q for q in s.p if sum((q[0]+a,q[1]+c) in s.p for a,c in ((1,0),(-1,0),(0,1),(0,-1)))<=1 and not ((q[0]+1,q[1]+1) in s.p and (q[0]+1,q[1]) not in s.p)]: s.p.pop(q)
        ut=dict(s.p)
        for (x,y) in s.p:
            if (x,y) in utan: continue
            for d in ((1,0),(-1,0),(0,1),(0,-1)):
                q=(x+d[0],y+d[1])
                if q not in s.p and 0<=q[0]<N and 0<=q[1]<N: ut[q]=kant
        im=Image.new('RGBA',(N,N),(0,0,0,0))
        for q,c in ut.items():
            if 0<=q[0]<N and 0<=q[1]<N: im.putpixel(q,rgb(c))
        return im
def uppe(m):
    """Avstånd från ovankanten för varje pixel i masken."""
    ut={}
    for (x,y) in m:
        n=0
        while (x,y-n-1) in m: n+=1
        ut[(x,y)]=n
    return ut
def nere(m):
    ut={}
    for (x,y) in m:
        n=0
        while (x,y+n+1) in m: n+=1
        ut[(x,y)]=n
    return ut


# Grodor och paddor
def oga(b,x,y,iris='#efba51',pupill='vag',lock=None,under=None):
    """Öga 5 × 4: iris runt en vågrät eller lodrät pupill, med ögonlock ovanför."""
    b.px(iris,*[(x+i,y+j) for i in range(5) for j in range(4) if not (i in(0,4) and j in(0,3))])
    if lock: b.px(lock,(x+1,y),(x+2,y),(x+3,y))
    if pupill=='vag': b.px(KANT,(x+1,y+1),(x+2,y+1),(x+3,y+1),(x+1,y+2),(x+2,y+2),(x+3,y+2)); b.px('#faf0d0',(x+3,y+1))
    else: b.px(KANT,(x+2,y),(x+2,y+1),(x+2,y+2),(x+2,y+3)); b.px('#faf0d0',(x+3,y+1))
    if under: b.px(under,*[q for q in ((x,y+3),(x+1,y+4),(x+2,y+4),(x+3,y+4),(x+4,y+3)) if q in b.p])
GRODA=dict(kropp=[(3.2,23),(4.6,18.4),(9,14),(14,11.4),(18.5,9.6),(23.5,8.8),(28,10.8),(30.4,14.2),(28.8,17.2),(25.4,19.2),(24.6,23),(22,26.4),(12,27),(5,26.6)],
 buk=[(32,14.6),(27,16.2),(21.5,16.4),(18.4,17.2),(17,21),(15,28),(26,28),(29,20),(32,18)],
 lar=(9.3,21.8,5.4,3.9,-24),fot=[(5,26,1),(10,26.3,1.1),(15.5,26.4,.9)],
 arm=[(19.4,19.4,1.7),(19.6,22.5,1.5),(21,25.4,1.1)],hand=[(20.5,26.1,.9),(26.4,26.3,.7)],oga=(20,8))
PADDA=dict(kropp=[(2.6,23),(3.6,17.6),(8,13),(13.5,11),(18.5,9.8),(23.5,9.2),(27.6,10.8),(29.4,14),(28.6,17.6),(26,20),(25,23.5),(22,26.6),(12,27.2),(4.6,26.8)],
 buk=[(32,15),(27,16.4),(21.5,16.8),(18.4,18),(16.5,22),(15,28),(26,28),(29,20),(32,18)],
 lar=(8.4,22.6,4.7,3.4,-12),fot=[(4.5,26.2,1),(9,26.4,1.1),(13.6,26.5,.9)],
 arm=[(19.2,19.8,2),(19.2,22.8,1.8),(20.8,25.4,1.3)],hand=[(20,26.2,1),(26,26.4,.8)],oga=(20,8))
def groda(F,hi,bas,lo,buk,skugga,mork,mun,monster=None,efter=None,iris='#efba51',pupill='vag',lar=None):
    b=Bild(); K=blob(F['kropp']); U=uppe(K); D=nere(K); b.K=K; b.U=U
    b.mala(K,lambda x,y:hi if U[x,y]<2 else bas)
    B=blob(F['buk'])&K; b.B=B
    if monster: monster(b,K-B,U)
    b.mala(B,lambda x,y:skugga if D[x,y]<2 or y>22 else buk)
    M=sorted(q for q in B if (q[0],q[1]-1) not in B and q[0]>=18); b.M=M; b.px(mun,*M)
    A=drag(F['arm'])[0]; b.A=A
    b.mala({q:1 for q in A}.keys(),lambda x,y:bas,sep=lo); b.mala(drag(F['hand'])[0],bas); b.px(hi,*[q for q in A if (q[0]-1,q[1]) not in A and q[1]<24])
    L=ell(*F['lar']); UL=uppe(L); b.L=L; b.UL=UL
    b.mala(drag(F['fot'])[0],lo,sep=mork)
    b.mala(L,lambda x,y:hi if UL[x,y]<2 else bas,sep=mork)
    if efter: efter(b)
    for q in [q for q in b.p if q[1]>26]: b.p.pop(q)
    oga(b,*F['oga'],iris,pupill,under=mork)
    return b
def flack(b,K,c,*E):
    for e in E: b.px(c,*[q for q in ell(*e) if q in K])
def prick(b,K,c,*L): b.px(c,*[q for q in L if q in K])
def band(b,c): b.px(c,*[q for q in b.L if (q[0]*2+q[1])%9 in(0,1) and b.UL[q]<5 and q[0]>5])
def vartor(b,K,ljus,mork,L):
    prick(b,K,ljus,*L); prick(b,K,mork,*[(x,y+1) for x,y in L],*[(x+1,y+1) for x,y in L])
VART=[(8,15),(12,13),(16,12),(6,18),(11,17),(15,16)]
def groddjur(n):
    if n=='vanlig-groda':
        def m(b,K,U): flack(b,K,'#6b4a3a',(10.8,14.8,1.8,1.1,-28),(6.6,18.2,1.1,1.1,0),(15,15.6,1.6,1,-10)); mask(b,'#4f3630')
        return groda(GRODA,'#bb9465','#9a704d','#78574b','#f0e4c0','#d6c398','#5a4038','#6b4a3a',m,lambda b:band(b,'#78574b'))
    if n=='akergroda':
        F=dict(GRODA,kropp=[(3.2,23),(4.6,18.6),(9,14.4),(14,11.8),(18.5,10),(23.5,9),(28,11.2),(31.4,14.6),(29,17),(25.4,19.2),(24.6,23),(22,26.4),(12,27),(5,26.6)])
        def m(b,K,U): b.px('#f2dfa8',*[q for q in K if U[q]<2 and q[0]<20]); b.px('#7d4a37',*[q for q in K if U[q]==2 and q[0]<19]); mask(b,'#4f302b')
        return groda(F,'#cf9a68','#b3754c','#8b5840','#f6eed6','#dccdaa','#653f36','#8b5840',m,lambda b:band(b,'#8b5840'))
    if n=='golgroda':
        def m(b,K,U): b.px('#dbe88f',*[q for q in K if U[q]<1 and q[0]<20]); flack(b,K,'#47693a',(11,15.6,1.4,1.1,0),(15.6,13.6,1.2,1,0),(6.6,18.4,1,1,0),(15.2,17.8,1.1,1,0))
        def e(b): b.mala(ell(23.4,18.6,2.6,2.3),'#eceee4',sep='#7d9190'); b.px('#b4c6c6',(22,20),(23,20),(24,20),(25,19)); prick(b,b.L,'#f2c94f',(6,23),(7,24),(10,22),(11,23),(12,20))
        return groda(GRODA,'#abcf57','#84b048','#5f8a3c','#f3efd0','#d9d9ac','#456a33','#5f8a3c',m,e)
    if n=='atlig-groda':
        def m(b,K,U): b.px('#c5df7c',*[q for q in K if U[q]<1 and q[0]<20]); flack(b,K,'#2c4a3c',(10.6,15.6,2,1.4,-25),(15.6,13.4,1.7,1.3,-10),(5.9,18.6,1.1,1.3,0),(14.8,17.8,1.5,1.1,0))
        return groda(GRODA,'#74b862','#4f9857','#397060','#f0f2de','#c9d3ba','#2a5247','#2f5d4e',m,lambda b:band(b,'#2c4a3c'))
    if n=='klockgroda':
        F=dict(PADDA,buk=[(32,14.4),(27,15.8),(21.5,16),(17,17),(13,19),(11,28),(26,28),(29,20),(32,18)])
        def m(b,K,U): flack(b,K,'#3f4a42',(10.4,14.8,1.5,1.1,0),(15.6,13.4,1.3,1.1,0),(6,18.4,1.2,1,0)); prick(b,K,'#6fae62',(8,15),(13,13),(13,16))
        def e(b): prick(b,b.B,'#2b3340',(25,17),(26,17),(23,19),(24,19),(24,20),(16,19),(15,20),(16,20),(15,24),(16,24),(23,23))
        return groda(F,'#98a081','#747d66','#565f55','#f58440','#dc5f38','#3a433f','#3a433f',m,e,iris='#d6a94e')
    if n=='gronflackig-padda':
        def m(b,K,U): flack(b,K,'#5c9a5f',(10,14.4,2,1.6,-20),(15.8,13.6,1.6,1.8,0),(5.4,18.8,1.4,1.7,0),(13.6,18,1.5,1.2,0),(26.2,13,1.3,1.2,0)); prick(b,K,'#db6550',(13,14),(7,16),(18,12),(17,16),(10,17))
        return groda(PADDA,'#f7f0dc','#e6dcc2','#bdb193','#faf5e6','#dcd2b6','#857d66','#a0967a',m,lambda b:prick(b,b.L,'#5c9a5f',(6,21),(7,21),(7,22),(6,22),(10,20),(11,20),(10,21),(11,21),(9,24),(10,24)))
    if n=='vanlig-padda':
        def m(b,K,U): vartor(b,K,'#d0a578','#6f4c3d',VART); flack(b,K,'#b98a62',(17,14.6,2,1,-10))
        return groda(PADDA,'#b58860','#95694c','#745242','#dfcaa4','#bfa780','#54392f','#614437',m,lambda b:vartor(b,b.L,'#d0a578','#6f4c3d',[(7,21),(10,21)]),iris='#ea7d42')
    if n=='strandpadda':
        def m(b,K,U): vartor(b,K,'#cf6b4e','#5f6a3f',VART[3:]+[(8,16),(13,15)]); b.px('#f6d65c',*[q for q in K if U[q]<2 and q[0]<20])
        return groda(PADDA,'#adb06c','#8c9552','#69723f','#ece6c6','#cbc69c','#4b5435','#5b6539',m,lambda b:vartor(b,b.L,'#cf6b4e','#5f6a3f',[(7,21),(10,21)]),iris='#dfd66e')
    if n=='lokgroda':
        F=dict(PADDA,kropp=[(2.6,23),(3.6,17.6),(8,13.4),(13.5,12.2),(17.5,9.6),(22.5,8),(27.4,9.8),(29.2,14),(28.4,17.6),(26,20),(25,23.5),(22,26.6),(12,27.2),(4.6,26.8)],oga=(20,9))
        def m(b,K,U): flack(b,K,'#7e5d4b',(10,15,2.4,1.3,-15),(16,13.8,1.8,1.3,0),(5.4,19,1.2,1.7,0),(14,18.2,1.7,1.1,0)); prick(b,K,'#dc7c50',(13,14),(8,17),(17,16),(11,17))
        return groda(F,'#e2d0aa','#c9b28d','#a48c6d','#f6eed9','#ddcfae','#68524a','#86705a',m,lambda b:prick(b,b.L,'#7e5d4b',(6,22),(7,22),(8,21),(11,21),(11,22),(8,24),(9,24)),iris='#efa94c',pupill='lod')
    if n=='lovgroda':
        F=dict(GRODA,buk=[(32,14.6),(27,15.8),(21.5,16),(17,17),(12,19.4),(11,28),(26,28),(29,20),(32,18)])
        def e(b):
            R=[q for q in b.B if (q[0],q[1]-1) not in b.B and q not in b.A and q not in b.L]; b.px('#5b4340',*[q for q in R if b.p[q]!='#5a9a3e' and q[0]<28 and q[0]>13])
            b.px('#f5b98c',(14,26),(15,26),(15,25),(24,26),(24,25)); 
        return groda(F,'#c2ea66','#8fce4a','#5a9a3e','#f8f3da','#e0dab4','#41783a','#5b4340',None,e)
    # långbensgroda i språnget
    b=Bild(); hi,bas,lo,mork='#e6c096','#cb9b6d','#a37652','#6f4e3e'
    b.mala(drag([(12,16,1.5),(6.5,17,1.4),(3,19.6,1),(.8,20.2,.7)])[0],lo)
    b.mala(drag([(21,15,1.2),(25.5,17.6,1),(29.6,17.6,.7)])[0],lo)
    K=blob([(7.5,20.5),(8.6,16.4),(13.5,12),(18,8.4),(22,6),(26.8,6.2),(30.6,9.4),(29,12.4),(25,14.6),(20.5,18),(14,21.2)]); U=uppe(K); D=nere(K); b.K=K
    b.mala(K,lambda x,y:hi if U[x,y]<2 else bas)
    B=blob([(32,10),(27,12),(22,13),(18,16.4),(11,21),(20,22),(28,16)])&K; b.mala(B,lambda x,y:'#ddcba6' if D[x,y]<1 else '#f8f0da')
    b.px(lo,*[q for q in B if (q[0],q[1]-1) not in B and q[0]>=20]); b.px('#54382f',(18,11),(19,11),(17,12),(18,12),(19,12),(17,13)); prick(b,K,lo,(12,16),(13,16),(14,14))
    b.mala(drag([(19,16.6,1.5),(22.5,20.4,1.2),(27.5,22.4,.8)])[0],bas,sep=mork)
    b.mala(drag([(6,24.4,1.2),(4.6,27,1),(1.6,28.6,.8)])[0],lo)
    S=drag([(13,18.4,2.9),(10,21.4,2.3),(6.2,24.4,1.4)])[0]; b.mala(S,lambda x,y,s,v:lo if s*3.2%1>.72 else hi if v>.35 else bas,sep=mork)
    oga(b,21,5,under=mork); return b
def mask(b,c): b.px(c,*[q for q in ((17,11),(18,11),(19,11),(16,12),(17,12),(18,12),(19,12),(16,13),(17,13),(18,13),(16,14),(17,14)) if q in b.K])
GRODDJUR='vanlig-groda akergroda langbensgroda golgroda atlig-groda lovgroda klockgroda lokgroda vanlig-padda strandpadda gronflackig-padda'.split()


# Ormar, ödlor och salamandrar
def punkt(b,x,y): b.px(KANT,(x,y),(x+1,y),(x,y+1),(x+1,y+1)); b.px('#faf0d0',(x+1,y))
def orm(P,f,sep,delar=((0,1),)):
    """Orm längs kurvan P (från svans till huvud). f(s,v,längd) ger färgen. Senare delar ligger över tidigare."""
    b=Bild(); M,L=drag(P); 
    b.mala(M,lambda x,y,s,v:f(s,v,L)); b.M=M; b.L=L; return b
S1=[(1.6,27.2,.5),(4,26.2,1),(5.8,23,1.5),(5.4,18.4,2),(5.2,13.4,2.3),(8,9.6,2.4),(12,10,2.5),(13.8,14,2.6),(14,19,2.6),(16,23.6,2.6),(20.4,24.4,2.5),(23.2,20.8,2.3),(23,16,1.9),(22.4,11.6,1.7),(23.6,8.8,1.9)]
def kraldjur(n):
    if n=='huggorm':
        P=[(7,4.4,.7),(3.8,7,1.7),(4,12.4,2.7),(6.4,18.4,3.2),(11,22.8,3.5),(17,23.4,3.6),(21.6,19.8,3.4),(21.4,14.6,2.8),(21.6,11,2.2)]
        def f(s,v,L):
            t=(s*L)%6.4; z=-.36 if t<3.2 else .36
            if abs(v-z)<.3 or (t%3.2<.9 and abs(v)<.6): return '#22283a'
            return '#8d9ba6' if v<-.6 else '#dfe2da' if v>.62 else '#b9c4c6'
        b=orm(P,f,None)
        H=blob([(18.6,11.4),(18.8,7.6),(21.6,5.2),(25.4,5.4),(29.4,8),(30.2,10.4),(28,12),(24,13)]); D=nere(H); b.mala(H,lambda x,y:'#eceee4' if D[x,y]<1 else '#dfe2da' if (x,y-1) not in H else '#b9c4c6')
        b.px('#22283a',(20,10),(21,10),(22,9),(23,9),(24,9),(21,7),(22,7),(23,6)); b.px('#db4b3c',(24,7),(25,7),(24,8),(25,8),(26,8)); b.px('#22283a',(25,7),(25,8)); b.px('#faf0d0',(26,7)); b.px('#22283a',(29,9))
        return b
    if n=='vanlig-snok':
        def f(s,v,L): return '#4c5c50' if v>.5 else '#91a184' if v<-.5 else '#53645a' if (s*L)%5<1 and abs(v)<.35 else '#6d806c'
        b=orm([(a,c,r*.96) for a,c,r in S1],f,None)
        H=blob([(21,10.6),(21,7),(23.6,4.8),(27,5),(30,7.4),(29.8,9.6),(26.6,10.8),(23,11.6)]); D=nere(H); U=uppe(H); b.mala(H,lambda x,y:'#eceee4' if D[x,y]<1 and x>24 else '#6d806c' if U[x,y]<1 else '#53645a')
        b.px('#fbd45a',(22,7),(22,8),(22,9),(23,8),(23,9),(23,10)); b.px('#22283a',(21,8),(21,9),(21,10),(22,10),(22,11),(23,11)); b.px('#efba51',(26,6),(25,7)); punkt(b,26,7); b.px('#efba51',(28,7)) ; return b
    if n=='hasselsnok':
        def f(s,v,L):
            if (s*L)%4.4<1.8 and abs(v)<.42: return '#654437'
            return '#d0ac83' if v<-.5 else '#8f6b52' if v>.6 else '#b38a65'
        b=orm([(a,c,r*.94) for a,c,r in S1],f,None)
        H=blob([(21,10.6),(21.2,7.2),(23.8,5.2),(27,5.4),(30,7.6),(29.8,9.4),(26.6,10.6),(23,11.4)]); D=nere(H); U=uppe(H); b.mala(H,lambda x,y:'#f0dfba' if D[x,y]<1 and x>22 else '#d0ac83' if U[x,y]<1 else '#b38a65')
        b.px('#654437',(22,8),(23,8),(24,8),(25,8),(28,8),(21,9),(22,6),(22,7),(23,6)); punkt(b,26,7); b.px('#e8953f',(26,8)) ; return b
    if n=='kopparodla':
        P=[(5,6,.8),(2.8,10,1.5),(3.4,15.6,2.1),(7.2,20.4,2.5),(12.6,20.6,2.8),(15.8,16,2.9),(18.4,11.6,2.9),(23.4,11.2,2.9),(27.6,13.4,2.3)]
        b=orm(P,lambda s,v,L:'#f8dba6' if -.6<v<-.26 else '#dfa268' if v<=-.6 else '#6f4a3b' if v>.5 else '#c07e4c' if v<.16 else '#a5683f',None)
        punkt(b,26,11); b.px('#6f4a3b',(28,15),(27,15),(29,14)); return b
    if n in('skogsodla','sandodla'):
        g=n=='sandodla'; b=Bild()
        ben,mork=('#5a9a44','#33563a') if g else ('#855f46','#4b3630')
        k=1 if g else .86
        def B(P):
            b.mala(drag([(x,y,r*k) for x,y,r in P])[0],ben)
            (x,y,_),(px,py,_)=P[-1],P[-2]
        B([(20.6,13,1.4),(17.6,9.6,1.1),(19.6,6.2,.9),(22,4.8,.8)]); B([(22,16,1.4),(24.8,19.2,1.1),(28,19.4,.9),(30,21,.8)])
        B([(10.6,19,1.5),(8,15.4,1.2),(9.6,12,.9),(11.4,10,.8)]); B([(13,21.6,1.5),(15.6,24.6,1.2),(13.2,27.2,.9),(10.6,28.4,.8)])
        for x,y in ((22,6),(20,4),(28,21),(30,19),(9,10),(12,11),(12,27),(10,30)): pass
        T=[(9.4,2.6,.5),(5,3.6,.8),(2.6,7.6,1.1),(2.6,13,1.5),(4.8,18,1.9),(9.4,20.4,2.5),(14.4,18.6,3.2),(19,15.4,3.1),(22.4,12.8,2.3),(25,11.4,2.4)]
        def f(x,y,s,v):
            if g:
                if s<.34: return '#b38a65' if v<0 else '#8a6750'
                if abs(v)<.34: return '#e7d2ab' if int(x+y)%5==0 else '#7a5744'
                if abs(v)<.5: return '#d0ac83'
                return '#a9d65f' if v<0 else '#6fb04c'
            if s<.34: return '#c39a6d' if v<-.1 else '#8f6b50'
            if v<-.45: return '#d9b182'
            if v<.12: return '#b78c62'
            if v<.45: return '#f0d2a0'
            return '#5d4236'
        M,L=drag([(a,c,r*k) for a,c,r in T]); b.mala(M,f,sep=mork)
        H=blob([(23,9.8),(25.4,7.6),(28.4,7),(30.6,8),(30.6,10.4),(28.6,12.6),(25.6,14),(23.4,13.4)]); U=uppe(H); D=nere(H)
        b.mala(H,(lambda x,y:'#c8e67c' if U[x,y]<1 else '#5a9a44' if D[x,y]<1 else '#8cc653') if g else (lambda x,y:'#d9b182' if U[x,y]<1 else '#855f46' if D[x,y]<1 else '#b78c62'))
        punkt(b,27,9); return b
    # salamandrar från sidan
    st=n=='storre-vattensalamander'
    hi,bas,mork,oran=('#66778c','#455269','#2f384c','#f08c3e') if st else ('#d6bd80','#b0965c','#75633f','#f09a4e')
    b=Bild()
    for P in ([(22,23,1.2),(24.6,25,1),(27.4,25.6,.8)],[(13.6,23.4,1.2),(16,25.2,1),(18.6,25.6,.8)]): b.mala(drag(P)[0],mork)
    # kammen ligger bakom kroppen
    if st:
        for x,h in ((11,3),(12,2),(13,5),(14,3),(15,7),(16,4),(17,8),(18,5),(19,8),(20,4),(21,5)): b.px('#36415a',*[(x,20-i) for i in range(h+1)])
    T=[(2,10.4,.6),(2.8,14.4,1.9),(5.2,18.4,2.6),(9,21,2.4),(11.6,21.6,2.2)]
    M,L=drag(T)
    b.mala(M,lambda x,y,s,v:('#c5d3da' if abs(v)<.3 and .1<s<.86 else hi if v<-.55 else bas) if st else (oran if v>.55 else hi if v<-.45 else bas))
    M,L=drag([(9.6,21.4,2.2),(14,22,2.8),(19,21.4,2.8),(23,19,2.3),(25.4,17,2.5)]); D=nere(M)
    b.mala(M,lambda x,y,s,v:oran if v>.34 else hi if v<-.6 else bas)
    H=blob([(22.8,17),(23.8,13.8),(26.6,12.8),(29.4,14),(31,16.2),(29.8,18.2),(26.4,19.4),(23.4,19.4)]); D=nere(H); U=uppe(H); b.mala(H,lambda x,y:oran if D[x,y]<1 else hi if U[x,y]<1 else bas)
    if st: b.px('#2b3347',(12,22),(15,21),(18,21),(13,24),(16,23),(23,20)); b.px('#c5d3da',(17,22),(14,22),(20,20))
    else: b.px('#5a4a34',(4,16),(6,18),(7,20),(10,20),(10,21),(13,21),(14,21),(17,20),(17,21),(20,20),(21,20),(23,17),(15,24),(18,23),(24,15),(25,15),(28,16),(29,16),(10,22),(14,22),(18,20),(18,21),(21,21))
    punkt(b,26,14)
    for P in ([(21,21.4,1.2),(20.6,24.4,1),(23.4,26.2,.85)],[(10.8,22,1.3),(9.6,24.6,1),(12.2,26.2,.85)]): b.mala(drag(P)[0],bas,sep=mork)
    b.putsa=not st
    return b
KRALDJUR='huggorm vanlig-snok hasselsnok kopparodla skogsodla sandodla storre-vattensalamander mindre-vattensalamander'.split()


def rita(n):
    return (groddjur if n in GRODDJUR else kraldjur)(n).klar()


if __name__ == "__main__":
    ut = Path(__file__).resolve().parent.parent / "grod-och-kraldjursmarkorer/egna"
    alla = GRODDJUR + KRALDJUR
    with Pool(6) as pool:
        for n, im in zip(alla, pool.map(rita, alla)):
            for px in (32, 96):
                (ut / f"{px}px").mkdir(parents=True, exist_ok=True)
                im.resize((px, px), 0).save(ut / f"{px}px/{n}.png", optimize=True)
    print(len(alla), "bilder ritade")
