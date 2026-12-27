#!/usr/bin/env python3
"""Build a terminal-grid Bangla font: every syllable is one glyph drawn to fill exactly the cells the terminal gives it."""
import os,sys,time,argparse,unicodedata,multiprocessing
from functools import lru_cache
import ctypes as C
from hbdraw import Font,hb,P,U
from clusters import *
import ttf
ap=argparse.ArgumentParser(); ap.add_argument('--src',default=os.path.expanduser('~/Library/Fonts/NotoSansBengali[wdth,wght].ttf')); ap.add_argument('--cell',type=float,default=618.164); ap.add_argument('--weight',type=float,default=300)
ap.add_argument('--stem',type=float,default=53); ap.add_argument('--head',type=float,default=49); ap.add_argument('--style',default='Light'); ap.add_argument('--usweight',type=int,default=300); ap.add_argument('--family',default='Bangla Terminal'); ap.add_argument('--smax',type=float,default=1.14); ap.add_argument('--inner',type=float,default=0.12); ap.add_argument('--swide',type=float,default=1.4); ap.add_argument('--bottom',type=int,default=-228); ap.add_argument('--top',type=int,default=936)
ap.add_argument('--asc',type=int,default=952); ap.add_argument('--desc',type=int,default=-241); ap.add_argument('--quick',action='store_true'); ap.add_argument('--jobs',type=int,default=max(1,min(8,(os.cpu_count() or 2)-2))); ap.add_argument('out'); A=ap.parse_args()
CELL=A.cell; HT=615                                          # headline top in the source design
hb.hb_font_get_nominal_glyph.restype=C.c_int; hb.hb_font_get_nominal_glyph.argtypes=[P,C.c_uint32,C.POINTER(U)]
WD=[62.5+2.5*i for i in range(16)]; WG=[100,140,180,200,220,240,260,280,300,320,340,360,380,420,460,500,560,620,700,800,900]
@lru_cache(None)
def inst(wdth,wght): return Font(A.src,wdth=wdth,wght=wght)
def nominal(f,ch):
    g=U(); return g.value if hb.hb_font_get_nominal_glyph(f.font,ord(ch),C.byref(g)) else 0
@lru_cache(None)
def stem(wdth,wght):
    """vertical stem thickness of U+09BE and headline thickness of U+09AE"""
    f=inst(wdth,wght); y=200; xs=[]
    for k in f.glyph(nominal(f,'া')):
        q=[c[-2:] for c in k]
        for (x0,y0),(x1,y1) in zip(q,q[1:]+q[:1]):
            if (y0-y)*(y1-y)<0: xs.append(x0+(x1-x0)*(y-y0)/(y1-y0))
    xs.sort(); f2=f; ys=[]; x=30
    for k in f2.glyph(nominal(f2,'ম')):
        q=[c[-2:] for c in k]
        for (x0,y0),(x1,y1) in zip(q,q[1:]+q[:1]):
            if (x0-x)*(x1-x)<0: ys.append(y0+(y1-y0)*(x-x0)/(x1-x0))
    ys.sort(); return xs[-1]-xs[0],ys[-1]-max(v for v in ys if v<HT-20)
REF_STEM,REF_HEAD=A.stem,A.head
@lru_cache(None)
def pick_weight(wdth,sq,tone=1.0):
    return min(WG,key=lambda w:abs(stem(wdth,w)[0]*sq**.45-REF_STEM*tone))   # widening thickens uprights but not bars: meet in the middle
def advance(f,t): return sum(g[2] for g in f.shape(t))
@lru_cache(None)
def fit(t,cells):
    """choose the design width, stretch and weight that make syllable t fill its cells"""
    B=cells*CELL; f100=inst(100,300); a100=advance(f100,t)
    if a100<=B:
        r=B/a100; free=bridges(t)
        smax=A.smax if free and r<1.45 else A.swide if free else max(1.34,A.swide)
        s=min(r,smax); wd=100
    else:
        a62=advance(inst(62.5,300),t); w=100-37.5*(a100-B)/(a100-a62) if a100>a62 else 62.5
        wd=max([x for x in WD if x<=w+0.6] or [62.5]); s=None
    tone=round(min(1,max(.84,(B/a100)**.35)),2) if a100>0 else 1
    wg=pick_weight(wd,round(s or 1,2),tone); f=inst(wd,wg)
    if s is None:
        s=B/advance(f,t)
        if s<0.97: wg=pick_weight(wd,round(s,2),tone); f=inst(wd,wg); s=B/advance(f,t)
    return f,s,wd,wg,B
@lru_cache(None)
def bridges(t):
    """can the headline absorb spare width somewhere in this syllable?"""
    p=layout(inst(100,300),t,bar(100,300)[1]); hs=[touch(a,iv) for a,ks,iv,g in p]
    return hs[0][0] or hs[-1][1] or any(hs[i][1] and hs[i+1][0] for i in range(len(p)-1))
def layout(f,t,top):
    parts=[]                                                 # one entry per spacing glyph, marks travel with it
    for g,_,xa,ya,xo,yo in f.shape(t):
        ks=[move(k,1,xo,yo) for k in f.glyph(g)]
        if xa>0 or not parts: parts.append([xa,ks,headline(ks,top),g])
        else: parts[-1][1]+=[move(k,1,parts[-1][0]) for k in ks]
    return parts
def touch(a,iv):
    if not iv: return False,False
    return min(i[0] for i in iv)<=22, max(i[1] for i in iv)>=a-165
@lru_cache(None)
def bar(wdth,wght):
    """(bottom, top) of the headline in this instance; it moves with weight"""
    f=inst(wdth,wght); x=30; ys=[]
    for k in f.glyph(nominal(f,'ম')):
        q=[c[-2:] for c in k]
        for (x0,y0),(x1,y1) in zip(q,q[1:]+q[:1]):
            if (x0-x)*(x1-x)<0: ys.append(y0+(y1-y0)*(x-x0)/(x1-x0))
    ys.sort(); return ys[-2],ys[-1]
def headline(cs,top):
    """x-ranges where the outline runs dead flat along the top of the headline (curls that merely pass near it do not count)"""
    iv=[]
    for k in cs:
        n=len(k)
        for i in range(n):
            c0,c1=k[i],k[(i+1)%n]
            if i+1<n and c1[0]!='L': continue                # only straight edges, including the closing one
            (x0,y0),(x1,y1)=c0[-2:],c1[-2:]
            if abs(y0-top)<4 and abs(y1-top)<4 and abs(y0-y1)<1.5 and abs(x1-x0)>12: iv.append((min(x0,x1),max(x0,x1)))
    return iv
def move(k,sx,dx,dy=0): return [(c[0],)+tuple((v*sx+dx) if i%2==0 else v+dy for i,v in enumerate(c[1:])) for c in k]
def rect(x0,x1,y0,y1): return [('M',x0,y0),('L',x0,y1),('L',x1,y1),('L',x1,y0)]
HOOK=[nominal(inst(100,300),c) for c in 'িীৈ\u09d7']           # signs whose arc hangs over the neighbouring letter
def compose(t,cells):
    """outline of syllable t filling `cells` cells"""
    f,s,wd,wg,B=fit(t,cells); lo,top=bar(wd,wg); parts=layout(f,t,top); y0=HT-REF_HEAD
    nat=sum(p[0] for p in parts)*s; rem=max(0,B-nat); n=len(parts); ref=layout(inst(100,300),t,bar(100,300)[1])
    hs=[touch(p[0],p[2]) for p in (ref if len(ref)==n else parts)]
    gaps=[(min(0.35,A.inner) if parts[i][3] in HOOK or parts[i+1][3] in HOOK else A.inner) if hs[i][1] and hs[i+1][0] else 0.0 for i in range(n-1)]
    L=0.55 if hs[0][0] else 0.0; R=0.55 if hs[-1][1] else 0.0
    if L+R+sum(gaps)==0: L=R=0.5; gaps=[0.15]*(n-1)
    else:                                                    # a little air where there is no headline, never a hole
        air=min(0.05*CELL,rem*0.2); L=L or air/max(rem,1); R=R or air/max(rem,1)
    u=rem/(L+R+sum(gaps)); x=L*u; out=[]
    for i,(a,ks,iv,g) in enumerate(parts):
        out+=[move(k,s,x) for k in ks]; e=x+a*s; he=x+max([v[1] for v in iv],default=0)*s
        if i==0 and hs[0][0]: out.append(rect(-9,x+14,y0,HT))
        if i+1<n:
            w=gaps[i]*u
            if hs[i][1] and hs[i+1][0] and w>=1: out.append(rect(he-14,e+w+14,y0,HT))
            x=e+w
        elif hs[i][1]: out.append(rect(he-14,B+9,y0,HT))
    # keep headline thickness identical everywhere, then keep the drawing inside the line box
    def fy(y):
        if y>=top: return y+HT-top
        if y>=lo: return HT-(top-y)*REF_HEAD/(top-lo)
        if y>lo-140: return (lo-140)+(y-(lo-140))*((HT-REF_HEAD)-(lo-140))/140
        return y
    fixed=[]
    bars=[k for k in out if len(k)==4 and k[0][2]==y0 and k[1][2]==HT and k[0][1]==k[1][1]]
    for k in out: fixed.append(k if any(k is r for r in bars) else [(c[0],)+tuple(v if i%2==0 else fy(v) for i,v in enumerate(c[1:])) for c in k])
    return clamp(fixed),B
def clamp(ks):
    ys=[c[i] for k in ks for c in k for i in range(2,len(c),2)]
    if not ys: return ks
    lo,hi=min(ys),max(ys); p=260
    def fy(y):
        if lo<A.bottom and y<p: y=p-(p-y)*(p-A.bottom)/(p-lo)
        if hi>A.top and y>HT+20: y=HT+20+(y-HT-20)*(A.top-HT-20)/(hi-HT-20)
        return y
    return [[(c[0],)+tuple(v if i%2==0 else fy(v) for i,v in enumerate(c[1:])) for c in k] for k in ks]
def single(ch,box,cx=None,mark=False):
    f=inst(100,min(WG,key=lambda w:abs(w-A.weight))); ks=f.glyph(nominal(f,ch)); xs=[c[i] for k in ks for c in k for i in range(1,len(c),2)]
    if not xs: return []
    w=max(xs)-min(xs); s=min(1,(box-40)/w) if not mark else 1; mid=(min(xs)+max(xs))/2*s
    return clamp([move(k,s,(box/2 if cx is None else cx)-mid) for k in ks])
t0=time.time(); G=[(CELL,[rect(60,CELL-60,0,60)])]; cm={}; L0={}; L1={}; idx={}
def add(adv,ks): G.append((adv,ks)); return len(G)-1
def draw(t,cells): return ('job',t,cells)                  # drawn later, in parallel
f0=inst(100,300)
for c in range(0x0980,0x0a00):                               # every character on its own
    ch=chr(c)
    if not nominal(f0,ch): continue
    cat=unicodedata.category(ch)
    if cat=='Mn': cm[c]=add(0,single(ch,CELL,cx=-CELL/2,mark=True))
    elif cat=='Mc': cm[c]=add(CELL,single(ch,CELL) if ch not in 'ংঃ' else single(ch,CELL,cx=CELL*0.42))
    else: cm[c]=add(CELL,draw(ch,1) if cat in('Lo','Nd') and ch not in COMPOSED.values() else single(ch,CELL))
for n,c in COMPOSED.items(): cm[ord(c)]=add(CELL,draw(n,1))
for c in(0x0964,0x0965): cm[c]=add(CELL,single(chr(c),CELL,cx=CELL*0.34))
for c in(0x200c,0x200d): cm[c]=add(CELL,[])
def gids(t): return tuple(cm[ord(x)] for x in t)
def lig(text,shown=None,cells=None):
    if text in idx: return idx[text]
    q=gids(text); g=add((cells or width(text))*CELL,draw(shown or text,cells or width(text))); idx[text]=g; L0[q]=g
    return g
INV=inventory()
if A.quick: INV=[b for b in INV if len(b)<=3]
for b in INV:
    forms={b}
    for n,c in COMPOSED.items():
        if n in b: forms.add(b.replace(n,c))                 # composed and decomposed nukta letters
    for form in sorted(forms):
        for v in VOWELS:
            for m in('',CB):
                if form+v+m not in idx and len(form+v+m)>1:
                    g=lig(form+v+m,b+v+m)
                    if m and v: L0.setdefault(gids(form+CB+v),g)      # chandrabindu typed before the vowel sign
            if v in SPLIT:
                for m in('',CB): lig(form+SPLIT[v]+m,b+v+m)
        if len(b)<=2:
            if form+H not in idx: lig(form+H)
            lig(form+H+ZWNJ,b+H)
for v in INDEP:
    for t in(v+CB,v+'ং',v+'ঃ',v+CB+'ং'): lig(t)
    if v in 'অএআ':
        for t in('্য','্যা','্যা'+CB,'্যাং'): lig(v+t)
for t in('র'+H+'ৎ','ত'+H+ZWJ,'র'+H+'ত'+H+ZWJ): lig(t)     # ভর্ৎসনা, and the old spelling of khanda ta
# second stage: spread wide আ over the following syllable, and pull anusvara/visarga into the syllable before them
common=[b for b in INV if len(b)<=3 or b in REPH_ON or b.startswith('র'+H)]
A0=cm[ord('আ')]
for b in common:
    for v in VOWELS+([H] if len(b)<=2 else []):
        t=b+v; g=idx.get(t) or (cm[ord(t)] if len(t)==1 else None)
        if g is None: continue
        L1[(A0,g)]=add((1+width(t))*CELL,draw('আ'+t,1+width(t)))
        for m in('ং','ঃ') if len(b)<=2 else('ং',):
            L1[(g,cm[ord(m)])]=add((width(t)+1)*CELL,draw(t+m,width(t)+1))
def outline(job): return ttf.compile_glyph(compose(job[1],job[2])[0])
def outlines(jobs):
    n=A.jobs; jobs=sorted(jobs,key=lambda j:(j[1],j[2])); size=len(jobs)//(n*6)+1; parts=[jobs[i:i+size] for i in range(0,len(jobs),size)]
    with multiprocessing.get_context('fork').Pool(n) as p: done=p.map(chunk,parts,chunksize=1)
    return {j:o for part,res in zip(parts,done) for j,o in zip(part,res)}
def chunk(part): return [outline(j) for j in part]
art=outlines({k for _,k in G if isinstance(k,tuple)}); G=[(a,art[k] if isinstance(k,tuple) else ttf.compile_glyph(k)) for a,k in G]
fam=A.family; ps=fam.replace(' ','')+'-'+A.style
info=ttf.build(A.out,G,cm,[L0,L1],{0:'Derived from Noto Sans Bengali, Copyright 2025 The Noto Project Authors (https://github.com/notofonts/bengali)',1:fam if A.style in('Regular','Bold') else fam+' '+A.style,2:A.style if A.style in('Regular','Bold') else 'Regular',3:ps+';1.0',4:fam+' '+A.style,5:'Version 1.0',6:ps,13:'This Font Software is licensed under the SIL Open Font License, Version 1.1.',14:'https://openfontlicense.org',16:fam,17:A.style},A.asc,A.desc,weight=A.usweight,bold=A.style=='Bold')
print(info,'stem %.0f headline %.0f'%(REF_STEM,REF_HEAD),'%.1fs'%(time.time()-t0))
