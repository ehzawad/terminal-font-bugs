#!/usr/bin/env python3
"""ink.py font.ttf font.json words.txt [--every N] : do neighbouring letters or their signs run into each other where print keeps them apart?
Every letter with its signs is turned into a bitmap (8 units per dot, top line left out), put where Terminal puts it, and laid over the next two letters; the same is done with Noto Sans Bengali at its natural spacing, in the width and weight from which the word's letters were taken (`levels` in the map), and with the overlaps enlarged as much as the letters are."""
import os,sys; here=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[here,here+'/../font']
import sys,os,re,collections
from check import *; from hbdraw import Font
P=8; Y0,Y1=-420,1040; SHIFT=400                                     # dot size, rows, dots left of the pen
def polys(cs,n=4):
    out=[]
    for k in cs:
        pl=[k[0][-2:]]
        for c in k[1:]:
            p=[pl[-1]]+[c[i:i+2] for i in range(1,len(c),2)]; m=len(p)-1; co={1:(1,1),2:(1,2,1),3:(1,3,3,1)}[m]
            for i in range(1,(n if m>1 else 1)+1): t=i/(n if m>1 else 1); pl.append(tuple(sum(co[j]*(1-t)**(m-j)*t**j*p[j][z] for j in range(m+1)) for z in(0,1)))
        out.append(pl)
    return out
def raster(cs,s,band):
    """{row: bits}; s = scale to 1000 units; rows inside band (the top line) stay empty"""
    ev=collections.defaultdict(list)
    for pl in polys(cs):
        for a,b in zip(pl,pl[1:]+pl[:1]):
            ya,yb=a[1]*s,b[1]*s
            if ya==yb: continue
            d=1 if yb>ya else -1; lo,hi=min(ya,yb),max(ya,yb)
            for r in range(int((lo-Y0)//P),int((hi-Y0)//P)+1):
                y=Y0+(r+.5)*P
                if lo<=y<hi and not band[0]<=y<=band[1]: ev[r].append(((a[0]+(y-a[1]*s)/s*(b[0]-a[0])/(b[1]-a[1]))*s,d))
    out={}
    for r,v in ev.items():
        v.sort(); w=0; bits=0
        for x,d in v:
            if w==0: st=x
            w+=d
            if w==0:
                i,j=round(st/P)+SHIFT,round(x/P)+SHIFT
                if j>i>=0: bits|=((1<<(j-i))-1)<<i
        if bits: out[r]=bits
    return out
def merge(parts):
    """[(rows, dx dots)] -> rows"""
    o={}
    for rows,dx in parts:
        for r,b in rows.items(): o[r]=o.get(r,0)|(b<<dx if dx>=0 else b>>-dx)
    return o
def over(a,b,dx): return sum(((bits<<dx if dx>=0 else bits>>-dx)&a[r]).bit_count() for r,bits in b.items() if r in a)
if __name__=='__main__':
    font,meta,words=sys.argv[1:4]; step=int(sys.argv[sys.argv.index('--every')+1]) if '--every' in sys.argv else 1
    W=sorted({w for x in open(words,encoding='utf8').read().split('\n') for w in re.findall(WORD,x)})[::step]; W=[w for w in W if len(w)>1 and not re.search(MERGED,w)]
    K=Checker(font,meta); T=Font(font); NOTO={}; mem={}; nm={}; HTB=(652-49-10,652+10)
    def inst(wd,wg):
        if (wd,wg) not in NOTO: NOTO[wd,wg]=Font(os.path.expanduser('~/Library/Fonts/NotoSansBengali[wdth,wght].ttf'),wdth=wd,wght=wg)
        return NOTO[wd,wg]
    def G(g):
        if g not in mem: mem[g]=raster(T.glyph(g),1,HTB)
        return mem[g]
    def N(g):
        if (at,g) not in nm: nm[at,g]=raster(noto.glyph(g),1,(at[3]-12,at[4]+12))
        return nm[at,g]
    seen={}; bad=[]; pairs=0
    for w,r in zip(W,K.shape([w+'X' for w in W])):
        g,c,pos,end,sums,u=K.layout(w+'X',r); L=[]                 # [x of letter, [(glyph, x)], source glyph]
        for i,(b,gid,ix,adv,_) in enumerate(g):
            k=K.kind.get(gid) if b else None
            if not k: continue
            if k[0] in('letter','single'): L.append([pos[i]+(k[5]*K.step if k[0]=='single' else 0),[(gid,pos[i])],k[1],k[2]])
            elif k[0]=='mark' and L: L[-1][1].append((gid,pos[i]))
        if not L: continue
        at=tuple(K.meta['levels'][L[0][3]][1:]); noto=inst(at[0],at[2]); M=[]; x=0
        for gid,_,xa,ya,xo,yo in printed(noto,w):
            if xa>0 or not M: M.append([x,[(gid,x+xo,yo)]])
            elif noto.glyph(gid): M[-1][1].append((gid,x+xo,yo))
            x+=xa
        if len(M)!=len(L): continue
        def ours(l):
            q=tuple((gid,round((x-l[0])/P)) for gid,x in l[1])
            if q not in seen: seen[q]=merge([(G(a),d) for a,d in q])
            return seen[q]
        def theirs(l):
            q=tuple((gid,round((x-l[0])/P),round(y/P)) for gid,x,y in l[1])
            if (at,q) not in seen: seen[at,q]=merge([({r+dy:b for r,b in N(a).items()},d) for a,d,dy in q])
            return seen[at,q]
        for d in(1,2):
            for i in range(len(L)-d):
                a=over(ours(L[i]),ours(L[i+d]),round((L[i+d][0]-L[i][0])/P)); b=over(theirs(M[i]),theirs(M[i+d]),round((M[i+d][0]-M[i][0])/P)); b=round(b*at[1]*1.06); pairs+=1
                if a>b+4: bad.append((a-b,a,b,w,i,d,round((L[i+1][0]-L[i][0])/K.step)))
    bad.sort(reverse=True); print(len(W),'words,',pairs,'neighbours,',len(bad),'touch more than in print')
    by=collections.defaultdict(list)
    for q in bad: by[q[1]-q[2]>=25].append(q)
    worse=[q for q in bad if q[1]-q[2]>60]; print('FAIL letters run into each other: %d'%len(worse) if worse else 'ALL PASS')      # (49 at most, in ল্ট and ল্ড: the bowl of the upper letter gets a little closer to the lower one)
    print('clearly (25 dots or more):',len(by[True]),'| slightly:',len(by[False])); shown=set()
    for q in bad:
        if len(shown)>=45: break
        if q[3] not in shown: shown.add(q[3]); print('  %4d dots (print %3d)  letters %d and %d of %s'%(q[1],q[2],q[4]+1,q[4]+1+q[5],q[3]))
