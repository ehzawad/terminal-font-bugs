#!/usr/bin/env python3
"""Build a Bangla font that spaces whole words evenly inside a terminal's fixed grid.

A terminal gives every Bangla character that takes room one column, whatever its real width. This font carries its own small
layout engine (Apple 'morx' state machines): it adds up a word's natural width and its columns, picks one letter width and one
gap for the whole word, puts the room that is left in front of it, and still hands every column back to the character that owns
it, so that the cursor, highlights and underlines stay where the terminal expects them."""
import os,math,time,argparse,unicodedata,multiprocessing,bisect
from functools import lru_cache
from itertools import chain
import ctypes as C
from hbdraw import Font,hb,P,U
from clusters import *
import ttf,aat
from aat import SETMARK,STAY
ap=argparse.ArgumentParser(); ap.add_argument('--src',default=os.path.expanduser('~/Library/Fonts/NotoSansBengali[wdth,wght].ttf')); ap.add_argument('--cell',type=float,default=618.164,help='column width, 1000 = font size'); ap.add_argument('--weight',type=float,default=300)
ap.add_argument('--stem',type=float,default=53); ap.add_argument('--head',type=float,default=49); ap.add_argument('--tall',type=float,default=1.06,help='letter height against the source design'); ap.add_argument('--style',default='Light'); ap.add_argument('--usweight',type=int,default=300); ap.add_argument('--family',default='Bangla Terminal')
ap.add_argument('--gapmax',type=int,help='widest gap between letters, 1/24 column (3; 5 with --vte)'); ap.add_argument('--inner',type=int,default=1,choices=(0,1,2),help='room inside a syllable (before া, after ে) in halves of the room between syllables'); ap.add_argument('--after',type=int,default=2,help='room behind a word, 1/24 column; what else a word does not use goes in front of it ...'); ap.add_argument('--front',type=int,default=54,help='... up to this much, beyond that both ends share'); ap.add_argument('--aim',type=float,default=1.06,help='the letter width every word aims at, against print. 1.06 with letters 1.06 times as tall is exactly the shape in print'); ap.add_argument('--hang',type=int,default=8,help='how far a word with little room may reach into the space in front of it, 1/24 column'); ap.add_argument('--bottom',type=int,default=-228); ap.add_argument('--top',type=int,default=936); ap.add_argument('--asc',type=int,default=952); ap.add_argument('--desc',type=int,default=-241); ap.add_argument('--vte',action='store_true',help='for the changed VTE library, which draws a word as a whole (see ubuntu/): single letters are placed like syllables, invisible joiners take no column, U+E000 behind a tight word gives it a quarter column more room, and x-height and cap height are the two edges of the top line'); ap.add_argument('--jobs',type=int,default=3); ap.add_argument('--stats',action='store_true'); ap.add_argument('--map',help='write what every glyph is, for tests/check.py'); ap.add_argument('out'); A=ap.parse_args()
JOINER[0]=0 if A.vte else 1; REPH_ON+=[*NUK[:2],'ম্ব'] if A.vte else []; t0=time.time(); CELL=A.cell; HT0=615; HT=HT0*A.tall; NONE=0xffff; DELETED=0xffff
STEP=CELL/24; UNIT=52; UPEM=round(1000*UNIT/STEP); SCALE=UNIT/STEP      # letter widths, gaps and positions are whole steps of 1/24 column, and a step is a whole number of font units, so nothing is ever rounded on the way
WIDER=max([26]+[round(CELL*pt/1000)*1000/pt-CELL for pt in range(10,49)])      # Terminal rounds its column to whole points: at 17 points SF Mono gets 11 instead of 10.51. So a real column can be this much wider than CELL, and the lines between letters have to hold all the same
if A.vte: WIDER=9                                             # there every letter stands where it should, to a quarter of a pixel
LEV=[.55]+[round(.66*(1.22/.66)**(i/6),3) for i in range(7)] if A.vte else [.55,.70,.86,.95,1.02,A.aim,1.10,1.16]; TOPLEV=len(LEV)-1  # letter widths a word can choose from
# ---------------------------------------------------------------- source design
hb.hb_font_get_nominal_glyph.restype=C.c_int; hb.hb_font_get_nominal_glyph.argtypes=[P,C.c_uint32,C.POINTER(U)]
WG=[100,140,180,200,220,240,260,280,300,320,340,360,380,420,460,500,560,620,700,800,900]
@lru_cache(None)
def inst(wdth,wght): return Font(A.src,wdth=wdth,wght=wght)
def nominal(f,ch):
    g=U(); return g.value if hb.hb_font_get_nominal_glyph(f.font,ord(ch),C.byref(g)) else 0
def crossings(ks,axis,at):
    v=[]
    for k in ks:
        q=[c[-2:] for c in k]
        for a,b in zip(q,q[1:]+q[:1]):
            if (a[axis]-at)*(b[axis]-at)<0: v.append(a[1-axis]+(b[1-axis]-a[1-axis])*(at-a[axis])/(b[axis]-a[axis]))
    return sorted(v)
@lru_cache(None)
def bar(wdth,wght):
    """(bottom, top) of the headline in this instance; it moves with weight"""
    f=inst(wdth,wght); return tuple(crossings(f.glyph(nominal(f,'ম')),0,30)[-2:])
@lru_cache(None)
def stem(wdth,wght): f=inst(wdth,wght); x=crossings(f.glyph(nominal(f,'া')),1,200); return x[-1]-x[0]
def pick_weight(wdth,sq,tone): return min(WG,key=lambda w:abs(stem(wdth,w)*sq**.45-A.stem*tone))   # widening thickens uprights but not bars: meet in the middle
REF=inst(100,300)
def advance(f,t): return sum(g[2] for g in f.shape(t))
SAMPLE='কমনরতদসলবহআ'; NARROW=[(w,advance(inst(w,300),SAMPLE)/advance(REF,SAMPLE)) for w in [62.5+2.5*i for i in range(16)]]
def level(s):
    """design width, sideways stretch and weight for letters s times their natural width"""
    wd,r=min(NARROW,key=lambda q:abs(q[1]-s)) if s<1 else (100,1.0); return wd,s/r,pick_weight(wd,s/r,min(1,max(.84,s**.35)))
LV=[level(s) for s in LEV]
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
def ymap(k,fy): return [(c[0],)+tuple(v if i%2==0 else fy(v) for i,v in enumerate(c[1:])) for c in k]
def heights(ks):
    ys=[c[i] for k in ks for c in k for i in range(2,len(c),2)]; return (min(ys),max(ys)) if ys else (0,0)
def vertical(lo,top):
    """same headline height and thickness everywhere, letters A.tall times taller, arches above the headline barely"""
    def fy(y):
        if y>=top: return HT+(y-top)*.98
        if y>=lo: return HT-(top-y)*A.head/(top-lo)
        if y>lo-140: return (lo-140)*A.tall+(y-(lo-140))*(HT-A.head-(lo-140)*A.tall)/140
        return y*A.tall
    return fy
def clamp(ks,pivot=275):
    """squeeze what sticks out of the line box"""
    lo,hi=heights(ks)
    def fy(y):
        if lo<A.bottom and y<pivot: y=pivot-(pivot-y)*(pivot-A.bottom)/(pivot-lo)
        if hi>A.top and y>HT+20: y=HT+20+(y-HT-20)*(A.top-HT-20)/(hi-HT-20)
        return y
    return [ymap(k,fy) for k in ks]
# ---------------------------------------------------------------- letters: one part = one glyph of the source font that takes room
AA=REF.shape('কা')[1][0]; HAS=REF.shape('ক'+H)[-1][0]      # া | the visible hasanta
def joined_forms():
    """ে and ৈ have a form for the start of a word and one that carries on the headline of the letter before; which pair depends on the next letter"""
    j={'ে':{},'ৈ':{}}
    for b in inventory():
        for v in j:
            a=REF.shape(b+v)[0][0]; m=REF.shape('ক'+b+v)[1][0]
            if a!=m: assert j[v].setdefault(a,m)==m          # (a pair that Noto does not join starts with its first letter, not with the sign)
    return j
JOIN=joined_forms(); JOINED={**JOIN['ে'],**JOIN['ৈ']}; FIRST={m:i for i,m in JOINED.items()}; E_FORMS=set(JOIN['ে'].values()); assert len(FIRST)==len(JOINED)
def joins(b): return HAS not in [q[0] for q in REF.shape(b)]
def lowest(f,g,x): return min(crossings(flat(f.glyph(g),8),0,x))      # of the ink above place x
def shaped(f,t):
    """[(glyph, advance, [(mark, dx, dy)])]: the letters of a syllable as font instance f sets them, each with the marks that hang on it; dx counts from the pen after the letter"""
    i=t.find(NUKTA); b=t[:i]
    if i>2 and t[i-2]==H and joins(b) and not joins(b+NUKTA):      # Noto falls apart when a dot follows a shape drawn in one piece (ন্জ়, জ্জ়, ল্ফ়): take the shape without the dot, and hang the dot where the last letter has it when it stands alone
        out=shaped(f,b+t[i+1:]); one=[q[0] for q in shaped(f,b)][-1]; j=[q[0] for q in out].index(one); g,a,ms=shaped(f,b[-1]+NUKTA)[0]; m,x,y=ms[0]; w=out[j][1]; out[j][2].insert(0,(m,x,y+min(0,lowest(f,one,w+x)-lowest(f,g,a+x)))); return out
    out=[]
    for g,_,xa,ya,xo,yo in f.shape(t):
        if xa>0 or not out: out.append((g,xa,[]))
        elif f.glyph(g): out[-1][2].append((g,xo,yo))
    return out
@lru_cache(None)
def own(g,k): return hb.hb_font_get_glyph_h_advance((REF if k<0 else inst(LV[k][0],LV[k][2])).font,g)/64      # k = width level, -1 = the source design
def adv(l,k): return own(l[0],k)+(l[1][k] if l[1] else 0)
def natural(l): return adv(l,-1)
@lru_cache(None)
def parts(t):
    """[(letter, marks)] of a syllable as it looks in the middle of a word. letter = (glyph, what print adds to its advance at every width level): the pieces of many conjuncts stand
    closer together or further apart than their own widths say (ন্ন, ল্প, ক্ত). marks = [(mark, dx, dy)] for every level and, last, for the source design"""
    if t in('ং','ঃ'): return parts('ক'+t)[-1:]
    if t.endswith('াা'): return parts(t[:-1])+(((AA,()),((),)*(len(LV)+1)),)      # নাাা, drawn out as in speech: Noto would put a dotted circle under the second sign
    at=[shaped(inst(wd,wg),t) for wd,_,wg in LV]+[shaped(REF,t)]; out=[]; assert len({tuple((g,tuple(m[0] for m in ms)) for g,_,ms in a) for a in at})==1,t
    for i,(g,_,_) in enumerate(at[-1]):
        more=tuple(round((a[i][1]-own(g,k))/12)*12 for k,a in zip([*range(len(LV)),-1],at)); l=(JOINED[g],()) if g in JOINED else (g,more if any(more) else ())
        out.append((l,tuple(tuple((m,x+a[i][1]-adv(l,k),y) for m,x,y in a[i][2]) for k,a in zip([*range(len(LV)),-1],at))))
    return tuple(out)
def whole(ms): return tuple((m,round(x),round(y)) for m,x,y in ms)
@lru_cache(None)
def contours(l,k,marks=()):
    """the outline of a letter with its marks as the font instance of level k has it"""
    wd,_,wg=LV[k]; f=inst(wd,wg); a=adv(l,k); return [*f.glyph(l[0]),*(move(c,1,a+x,y) for m,x,y in(marks[k] if marks else ()) for c in f.glyph(m))]
NEAR=min(range(len(LV)),key=lambda k:abs(LEV[k]-1))
@lru_cache(None)
def touch(l,marks=()):
    """does the top line reach the left and the right edge of this letter? Read from the ink, because the line can begin with a curl (শ) and end on a mark (the second letter of গ্ন)"""
    lo,top=bar(LV[NEAR][0],LV[NEAR][2]); ks=flat(contours(l,NEAR,marks),8); rows=[crossings(ks,1,lo+(top-lo)*q) for q in(.1,.3,.5,.7,.9)]
    return all(r and r[0]<=22 for r in rows),all(r and r[-1]>=adv(l,NEAR)-22 for r in rows)
@lru_cache(None)
def steps(l,k): return max(1,round(adv(l,k)*LV[k][1]/STEP))
def draw_part(l,k,marks=()):
    """outline of a letter and the marks fused to it at width level k, stretched to a whole number of steps, headline drawn right up to its edges"""
    wd,_,wg=LV[k]; a=adv(l,k); w=steps(l,k)*STEP; sx=w/a; lo,top=bar(wd,wg); fy=vertical(lo,top); raw=contours(l,k,marks); iv=headline(raw,top); add=[]
    if iv and min(i[0] for i in iv)<=22: add.append((-10,min(i[0] for i in iv)*sx+14))
    if iv and max(i[1] for i in iv)>=a-22: add.append((max(i[1] for i in iv)*sx-14,w+10))
    return clamp([ymap(move(c,sx,0),fy) for c in raw])+[rect(x0,x1,HT-A.head,HT) for x0,x1 in add if x1>x0]      # (a patch from right to left would run against the letter and cut a hole into the line)
def flat(ks,n=3):
    """outline -> polygons"""
    out=[]
    for k in ks:
        pl=[k[0][-2:]]
        for c in k[1:]:
            p=[pl[-1]]+[c[i:i+2] for i in range(1,len(c),2)]; m=len(p)-1; co={1:(1,1),2:(1,2,1),3:(1,3,3,1)}[m]
            for i in range(1,(n if m>1 else 1)+1): t=i/(n if m>1 else 1); pl.append(tuple(sum(co[j]*(1-t)**(m-j)*t**j*p[j][z] for j in range(m+1)) for z in(0,1)))
        out.append(pl)
    return out
def meet(P,Q):
    """do two sets of polygons overlap?"""
    o=lambda p,q,r:(q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    def inside(p,polys):
        n=0
        for pl in polys:
            for a,b in zip(pl,pl[1:]+pl[:1]):
                if (a[1]>p[1])!=(b[1]>p[1]) and p[0]<a[0]+(p[1]-a[1])*(b[0]-a[0])/(b[1]-a[1]): n+=1 if b[1]>a[1] else -1
        return n!=0
    box=lambda S:[f(p[z] for pl in S for p in pl) for z in(0,1) for f in(min,max)]
    if not P or not Q: return False
    (a0,a1,a2,a3),(b0,b1,b2,b3)=box(P),box(Q); x0,x1,y0,y1=max(a0,b0),min(a1,b1),max(a2,b2),min(a3,b3)
    if x0>x1 or y0>y1: return False
    edges=lambda S:[(a,b) for pl in S for a,b in zip(pl,pl[1:]+pl[:1]) if max(a[0],b[0])>=x0 and min(a[0],b[0])<=x1 and max(a[1],b[1])>=y0 and min(a[1],b[1])<=y1]      # only edges that reach the common box can cross
    near=edges(Q)
    for a,b in edges(P):
        l,r,u,v=min(a[0],b[0]),max(a[0],b[0]),min(a[1],b[1]),max(a[1],b[1])
        for c,d in near:
            if r<min(c[0],d[0]) or max(c[0],d[0])<l or v<min(c[1],d[1]) or max(c[1],d[1])<u: continue
            if o(a,b,c)*o(a,b,d)<0 and o(c,d,a)*o(c,d,b)<0: return True
    return any(inside(p[0],Q) for p in P) or any(inside(q[0],P) for q in Q)
@lru_cache(None)
def fused(l,ms):
    """which marks of this letter belong to the same drawing: those that touch it (or each other), and all below it when the whole has to be squeezed"""
    w=natural(l); near=[]; fy=vertical(*bar(100,300)); at=lambda q:flat([move(c,1,w+q[1],q[2]) for c in REF.glyph(q[0])]); shapes=[flat(REF.glyph(l[0]))]; todo=list(range(len(ms)))
    while True:
        hit=[j for j in todo if any(meet(at(ms[j]),s) for s in shapes)]
        if not hit: break
        near+=hit; shapes+=[at(ms[j]) for j in hit]; todo=[j for j in todo if j not in hit]
    span=lambda j:heights([move(c,1,0,ms[j][2]) for c in REF.glyph(ms[j][0])])
    if min([fy(span(j)[0]) for j in range(len(ms))]+[fy(heights(REF.glyph(l[0]))[0])])<A.bottom: near+=[j for j in todo if span(j)[1]<450]
    return tuple(sorted(near))
def msx(k): wd,_,_=LV[k]; return min(1,LEV[k])/dict(NARROW)[wd] if wd<100 else 1.0
@lru_cache(None)
def middle(m,k): xs=[c[z] for kk in inst(LV[k][0],LV[k][2]).glyph(m) for c in kk for z in range(1,len(c),2)]; return (min(xs)+max(xs))/2 if xs else 0
def draw_mark(m,k,dy):
    wd,_,wg=LV[k]; f=inst(wd,wg); sx=msx(k); fy=vertical(*bar(wd,wg))
    ks=[ymap(move(c,sx,0,dy),fy) for c in f.glyph(m)]; lo,hi=heights(ks); return clamp(ks,min(275,hi)) if lo<A.bottom or hi>A.top else ks
def boxed(ch,box=CELL,cx=None,mark=False):
    """a character on its own, inside its own column"""
    f=inst(100,min(WG,key=lambda w:abs(w-A.weight))); ks=f.glyph(nominal(f,ch))
    if A.vte and ch in SPLIT: a,b=(nominal(f,c) for c in SPLIT[ch]); ks=[*f.glyph(a),*(move(k,1,hb.hb_font_get_glyph_h_advance(f.font,a)/64) for k in f.glyph(b))]      # ো and ৌ without the dotted circle that Noto draws between their halves: they stand alone where a line of the terminal breaks in front of them
    xs=[c[i] for k in ks for c in k for i in range(1,len(c),2)]
    if not xs: return []
    w=max(xs)-min(xs); s=min(1,(box-40)/w) if not mark else 1; mid=(min(xs)+max(xs))/2*s; fy=vertical(*bar(100,300)); return clamp([ymap(move(k,s,(box/2 if cx is None else cx)-mid),fy) for k in ks])
# ---------------------------------------------------------------- glyph list
G=[]; cm={}; POOL=[]
def add(adv=0,art=None): G.append([adv,art]); return len(G)-1
def work():
    """an id that only lives between two of the passes below. The last pass gives these ids away to finished single letters, which nothing reads any more"""
    POOL.append(add()); return POOL[-1]
add(CELL,[rect(60,CELL-60,0,60)])
SINGLE=[c for c in CONS+'ৎ'+ASSAMESE+''.join(COMPOSED.values())+INDEP+'ংঃ']   # characters that form a syllable alone
SHOWN={c:n for n,c in COMPOSED.items()}
ALONE_TOO=[]
if A.vte: ALONE_TOO,SINGLE=SINGLE,[]
for c in range(0x0980,0x0a00):                               # every character on its own
    ch=chr(c)
    if not nominal(REF,ch): continue
    cat=unicodedata.category(ch)
    if cat=='Mn': cm[c]=add(0,boxed(ch,cx=-CELL/2,mark=True))
    else: cm[c]=add(CELL,boxed(ch,cx=CELL*.42 if ch in 'ংঃ' else None))
for c in COMPOSED.values(): cm.setdefault(ord(c),add(CELL,[]))
for c in(0x0964,0x0965): cm[c]=add(CELL,boxed(chr(c),cx=CELL*.34))
for c in(0x200c,0x200d): cm[c]=add(CELL*JOINER[0],[])
ROOM=[add(),add()] if A.vte else []                         # a quarter column more for a tight word: offered, taken
if A.vte: MARGIN=70; cm[0xe000]=ROOM[0]; cm[0xe001]=add(0,[[('M',0,0)]])
gl=lambda t:tuple(cm[ord(x)] for x in t)
# syllables of more than one character: typed spelling -> shown spelling
SYL={}
def syl(typed,shown=None):
    if len(typed)>1 or typed in ALONE_TOO: SYL.setdefault(typed,shown or typed)
INV=inventory(); FIRM=[b for b in INV if H in b and joins(b)]
INV=[b for b in INV if H not in b or ZWJ in b or joins(b) or any(b.startswith((x+H,x+NUKTA)) for x in FIRM)]      # letters that Noto itself keeps apart with a visible hasanta are two syllables (so ত্ + স্য in মত্স্য); only where a shorter conjunct would swallow the second letter (ন্স in ইন্স্পেক্টর, ল্ফ in গল্ফ়) the whole has to be known
for b in INV:
    forms={b}
    for n,c in COMPOSED.items():
        if n in b: forms.add(b.replace(n,c))                 # composed and decomposed nukta letters
    if b=='র'+ZWJ+H+'য': forms.add('র'+ZWNJ+H+'য')           # র‌্য with the other joiner, as in Unicode's own locale data
    if b[-4:]==H+'র'+H+'য': forms|={b[:-2]+j+H+'য' for j in ZWJ+ZWNJ}      # ব্র‍্যান্ড, গ্র‍্যাজুয়েট: some keyboards put a joiner behind every র that ্য follows
    for form in sorted(forms):
        for v,m in signs(b):                                 # chandrabindu can follow every syllable: চাঁদ, স্যাঁতসেঁতে, ব্ল্যাঁ
            syl(form+v+m,b+v+m)
            if m and v: syl(form+CB+v,b+v+m)                 # chandrabindu typed before the vowel sign
        if b in YA: continue
        syl(form+H,b+H); syl(form+H+ZWNJ,b+H)
        if ZWJ not in b:
            for n in range(2,6): syl(form+'া'*n,b+'া'*n)
        for t in('াে','াে'+CB,'া'+CB+'ে'): syl(form+t,b+'ো'+CB*(CB in t))      # আলােচনা: what converters from old fonts make of ো. Chrome and Firefox draw it like ো, so nobody notices, and the web is full of it
        for v,(e,rest) in SPLIT.items():
            syl(form+e+CB+rest,b+v+CB)                       # পেঁৗ: old typing order
            if form[-1] in COMPOSED.values(): syl(form+e+rest,b+v); syl(form+e+rest+CB,b+v+CB)      # ে + া typed one by one: macOS joins them, but not behind ড় ঢ় য় typed as one character
for v in INDEP:
    syl(v+CB)
    if v in 'অএআ':
        for t in(H+'য',H+'যা',H+'যা'+CB): syl(v+t)
for t in ALONE_TOO: syl(t,SHOWN.get(t))
for t in('র'+H+'ৎ','র'+H+'ঋ','ত'+H+ZWJ,'র'+H+'ত'+H+ZWJ): syl(t)     # ভর্ৎসনা, নৈর্ঋত, and the old spelling of khanda ta
MERGED={n:c for n,c in COMPOSED.items()}                    # ড় ঢ় য় typed as letter + dot: drawn by the same glyphs as the one-character spelling
class Node:
    def __init__(s,text,parent): s.text=text; s.up=parent; s.kids={}; s.S=None
ROOT=Node('',None); NODE={'':ROOT}
for typed in sorted(SYL):
    n=ROOT
    for ch in typed:
        if ch not in n.kids: q=Node(n.text+ch,n); n.kids[ch]=q; NODE[q.text]=q
        n=n.kids[ch]
for t,n in list(NODE.items()):                               # Assamese ৰ and ৱ behind a hasanta, and ৰ as a reph, are drawn like র and ব
    if t[-1:]==H and t not in('র'+H,'ৰ'+H):
        for a,b in zip(ASSAMESE,'রব'):
            if b in n.kids: n.kids.setdefault(a,n.kids[b])
for ch,q in NODE['র'+H].kids.items():
    if ch not in ZWJ+ZWNJ: NODE['ৰ'+H].kids.setdefault(ch,q)
def place(t):
    """which character of a syllable gives its place to the drawing. A sign without a column right behind the letter (ধ্য, কু, জ়ি) if there is one: the drawing then stands in the letter's own cell, and every later character
    keeps its column even when a highlight begins or ends between them. Otherwise (কি, কো) the last character with a column: Terminal gives the columns in front of a drawing to the colour run of the drawing"""
    b=2 if t[:2] in MERGED else 1; return 0 if len(t)==1 or t in MERGED else b if not width(t[b]) else max(i for i,ch in enumerate(t) if width(ch))
# ---------------------------------------------------------------- decisions
GM=A.gapmax or (5 if A.vte else 3)
def inner(g): return g*A.inner//2                        # room inside a syllable: ে and া stay closer to their letter than syllables to each other
if A.vte:                                                    # there the library sees what stands next to a word, so the font fills the columns with the letters first
    def pick_level(cols,w12):
        """columns and natural width (1/12 columns) of a word -> letter width"""
        if not w12: return TOPLEV
        r=cols*12/w12; s=r if r<=1.16 else min(LEV[-1],1.16+.5*(r-1.16)); return max([k for k in range(len(LEV)) if LEV[k]<=s+.012] or [0])
    GMIN=-3; HANG=0; PADS=[*range(GM//2+2,36,2),*range(38,88,4)]; DEC=[(g,max(0,g-min(g//2,A.after))) for g in range(GMIN,GM+1)]+[(GM,p) for p in PADS]     # (gap, room before the first letter)
    def decide(room,n):
        """room (steps) left by n half gaps (two between syllables, A.inner inside one) -> index into DEC. What the gaps do not take goes in front of the word, so that a comma or a question mark stands close behind it: the font cannot see
        those, because they come from another font. More than A.front steps would tear a hole into the line, so beyond that the end of the word gets its share"""
        g=2*room//max(n,1)
        if g<=GM: return max(g,GMIN)-GMIN
        spare=room-(n-2)*GM//2; p=min(spare-min(spare//2,A.after),max(A.front,spare//2+7)); return min((i for i in range(len(DEC)) if DEC[i][0]==GM),key=lambda i:abs(DEC[i][1]-p))
    TIGHT=3
    def edec(k,d): return d
    def udec(k,d):
        """the gap sizes each letter width really needs: narrower letters are only chosen when little room is left, so they never get the widest gaps"""
        if k==TOPLEV: return max(d,-1-GMIN)
        return min(max(DEC[d][0],-1 if k>=TOPLEV-2 else GMIN),GM if k==TOPLEV-1 else TIGHT)-GMIN
else:
    # Words have between 0.8 and 1.7 times the columns that they need in print, and something has to take the difference. What a reader notices first are letters of different sizes next to each other, then uneven gaps, and least of all the
    # white space between words, which every justified column of a newspaper varies. So a word may leave the usual letter width, the usual gap and its first column, and pays for each: 5 % of width cost as much as 1.5 steps of gap,
    # 7 steps of empty room in front or 5 steps into the space in front of it. The cheapest mixture wins. Almost all of ordinary text then has letters between 1.02 and 1.10 times their width in print
    GMIN=-2; HANG=A.hang; TIGHT=GM
    def toll(g,p): return ((g-1)/1.5)**2+(p/(7 if p>0 else 5))**2
    def taken(n,g): return (n-2)*(g/2-(.115 if g%2 else 0))      # steps that n half gaps take behind the first letter; an odd gap is rounded down inside a syllable, which is where 23 of 100 are
    @lru_cache(None)
    def pick_level(cols,w12):
        """columns and natural width (1/12 columns) of a word -> letter width"""
        if not w12: return LEV.index(A.aim)
        n=(0,2,3)[cols] if cols<3 else round(1.3*cols+.8); best=(9e9,0)      # half gaps in a word of so many columns, as a rule
        for k,s in enumerate(LEV):
            for g in range(GMIN,GM+1):
                room=24*cols-w12*2*s-taken(n,g); p=room-min(A.after,max(0,room))
                if p>=-HANG-.5: best=min(best,((math.log(s/A.aim)/.05)**2+toll(g,p),k))
        return best[1]
    HUNG=[*range(-HANG,0,3)]; DEC=[(g,p) for g,ps in ((-2,HUNG[:2]),(-1,HUNG),(0,(*HUNG,1)),(1,(*HUNG,1,4,7,10,13)),(2,(*range(1,29,3),32)),(3,(*range(7,40,3),42,46,51,56,62,69,77,86))) for p in ps]     # (gap, room before the first letter)
    @lru_cache(None)
    def decide(room,n):
        """room (steps) left by n half gaps (two between syllables, A.inner inside one) -> index into DEC. What the gaps do not take goes in front of the word, so that a comma or a question mark stands close behind it: the font cannot see
        those, because they come from another font. More than A.front steps would tear a hole into the line, so beyond that the end of the word gets its share"""
        wide=max(0,room-taken(n,GM)-A.front); best=(9e9,0)
        for i,(g,p) in enumerate(DEC):
            rest=room-taken(n,g)-p; best=min(best,((abs(p-A.front-wide/2) if g==GM else 999) if wide else toll(g,min(p,A.front))+((rest/.7)**2 if rest<-.3 else ((rest-A.after)/1.5)**2 if rest>A.after else 0),i))
        return best[1]
    SAME={g:min(i for i,q in enumerate(DEC) if q[0]==g) for g,_ in DEC}
    def edec(k,d):
        """the decisions a single letter at the end or the start of a word can carry. Narrow letters are only chosen where little room is left. (A word of more than 24 columns is set in pieces, and there a narrow letter can end a piece with more room: it gets the nearest one)"""
        most=4 if LEV[k]<1 else 16 if LEV[k]<A.aim else 99; g,p=DEC[d]; return d if p<=most else max((i for i,q in enumerate(DEC) if q[1]<=most),key=lambda i:(DEC[i][0]==g,DEC[i][1]))
    def udec(k,d): return SAME[DEC[d][0]]                # what a single letter has to know inside a word: only the gap
DMARK=len(DEC)
UDEC=[sorted({udec(k,d) for d in range(DMARK)}) for k in range(len(LEV))]
# ---------------------------------------------------------------- working glyphs: all blank
F=work(); REST=add(CELL)                                     # the first character of a syllable: holds its column and becomes the jump to the word position | any other character behind the drawing: one column of its own
BACK={c:work() for c in sorted({width(t) for t in SYL})}     # becomes the jump back, by the columns of the syllable
def run_on(c,reach):
    """Terminal puts every syllable on its own column. When its columns are wider than CELL, the gap behind a syllable of c columns grows by c times the difference. The line of the next letter, which runs `reach` units beyond the gap, does not
    reach far enough then: by how many steps does the syllable's own line have to run on to its right? (Letters draw their line 10 units beyond their edge, and two lines overlap by 6 at least)"""
    need=c*WIDER+6-reach; return 0 if need<=10 or A.vte else math.ceil(need/STEP-1e-6)
RUNS={1:(-10,100),2:(-44,150),3:(-10,144),4:(-12,144),5:(50,145),6:(66,164)} if A.vte else {1:(-10,100),2:(-78,154),3:(-18,154),4:(-44,146),5:(46,150),6:(62,168)}      # steps to run on -> where such a syllable ends, in steps from its first column (need.py measures it)
RUN={n:work() for n in RUNS}                                 # a jump back that also draws this line
EK=[work() for _ in LEV]; ED=[work() for _ in range(DMARK)]  # the same at the end of a word, once it knows the letter width, then the gap
ONES=[cm[ord(c)] for c in SINGLE]; EDEC=[[edec(k,d) for d in range(DMARK)] for k in range(len(LEV))]; UID=lambda u,k,d:UKD[u,k,d] if d in UDEC[k] else UEND[u,k,EDEC[k][d]]; UK={(u,k):work() for k in range(len(LEV)) for u in ONES}      # a single letter that knows its width, then its gap too
UKD={(u,k,d):work() for k in range(len(LEV)) for d in UDEC[k] for u in ONES}; UEND={(u,k,d):work() for k in range(len(LEV)) for d in sorted({*EDEC[k]}) if d not in UDEC[k] for u in ONES}      # UEND: the last letter of a word whose other part may have wider gaps than this letter itself, and on the Mac the first letter, which has to know the room in front of it too
def ahead(t): return width(t)-1 if width(t[place(t)]) else 0      # how many columns of the syllable lie in front of the holder behind its drawing
CLOSE={n:add(n*CELL) for n in sorted({ahead(t) for t in SYL})}      # Terminal hands the columns in front of a drawing to the last glyph that has none of its own, and paints exactly what the pen still lacks: so the pen has to be back at the column before that glyph. In কু or ধ্য this blank has no width, and the holder is the last glyph; the blank steps in where macOS leaves out the character behind it (a zero-width space, ে + া typed apart) and the holder gets that character's column. In কি or কো, where the holder has a column of its own, the blank is as wide as the n columns in front
GAP0={'first+':add(),'first':add(),'in+':add(),'in':add()}; GD={kind:[] for kind in GAP0}      # a gap: before a syllable or inside it, '+' where the headline has to run across | the same when its size is known
PART={}; MARK={}; SGL={}
def part_id(l,marks):
    if (l,marks) not in PART: PART[l,marks]=work()
    return PART[l,marks]
def mark_id(vec):
    if vec not in MARK: MARK[vec]=work()
    return MARK[vec]
@lru_cache(None)
def pieces(shown):
    """the glyph string that draws one syllable"""
    out=[]; line=True; apart=True
    for l,pl in parts(shown):
        ms=whole(pl[-1]); near=fused(l,ms) if ms else (); deep=tuple(whole(pl[k][j] for j in near) for k in range(len(LEV))) if near else (); left,right=touch(l,deep)
        if apart or l[0]==AA: out.append(GAP0[('first' if apart==True else 'in')+('+' if left and line else '')])      # room opens before a syllable, after ে and before া, never inside a conjunct or under an arch
        out.append(part_id(l,deep)); line=right; apart='in' if l[0] in E_FORMS else any(m[0]==HAS for m in ms)      # (behind a visible hasanta stands a letter of its own)
        for j in range(len(ms)):
            if j in near: continue
            vec=[]
            for k in range(len(LEV)): m,dx,dy=pl[k][j]; sx=steps(l,k)*STEP/adv(l,k); vec.append((m,round((dx*sx+middle(m,k)*(sx-msx(k)))/14)*14,round(dy/8)*8))
            out.append(mark_id(tuple(vec)))
    return tuple(out)
S={}
for text,n in NODE.items():
    if len(text)<2 and text not in SYL: continue
    shown=SYL.get(text) or text.replace(ZWNJ,'').rstrip(ZWJ); key=(pieces(shown) if place(text) or not A.vte else (F,*pieces(shown)),ahead(text),width(text))      # (a drawing that stands at the first character needs the jump to its place in front)
    if key not in S: S[key]=work()
    n.S=S[key]
HOLD={c:add(CELL) for c in sorted({c for *_,c in S})}         # stands at the place of the drawing: one column wide, and tells the passes how many columns the syllable has. With the jumps, every glyph's own width is what Terminal gives it, so the text also stands on the grid in programs that add up the font's widths
for c in SINGLE:
    t='ক'+c if c in 'ংঃ' else SHOWN.get(c,c); l,pl=parts(t)[-1]; SGL[cm[ord(c)]]=(c,(l,tuple(whole(pl[k]) for k in range(len(LEV))) if pl[-1] else ()))
SINGLE_OF={} if A.vte else {n:cm[ord(c)] for n,c in MERGED.items()}
if A.stats: print('syllable keys %d, drawings %d, letters %d, marks %d, singles %d, trie %d, longest string %d'%(len(SYL),len(S),len(PART),len(MARK),len(SGL),len(NODE),max(len(k[0]) for k in S)),'%.1fs'%(time.time()-t0))
PK={}; MK={}
for (l,deep),i in PART.items():
    for k in range(len(LEV)): PK[i,k]=add(steps(l,k)*STEP,('part',l,k,deep))
FK={(i,k):add(steps(l,k)*STEP,('part',(FIRST[l[0]],()),k,())) for (l,deep),i in PART.items() if l[0] in FIRST for k in range(len(LEV))}
base={}
def placed_mark(m,x,dy,k):
    q=(m,k,dy)
    if q not in base: base[q]=add(0,('mark',m,k,dy))
    if (q,x) not in base: base[q,x]=add(0,('copy',((base[q],round(x*SCALE),0),)))
    return base[q,x]
for vec,i in MARK.items():
    for k in range(len(LEV)): m,x,dy=vec[k]; MK[i,k]=placed_mark(m,x,dy,k)
LETTER={i:p for p,i in PART.items()}; SLOT={i:2 if kind[:2]!='in' else A.inner for kind,i in GAP0.items()}      # a gap counts in halves: two between syllables, A.inner inside one
WIDE=max(sum(steps(LETTER[i][0],TOPLEV) if i in LETTER else {2:GM,1:inner(GM)}[SLOT[i]] if SLOT.get(i) else 0 for i in ps) for ps,*_ in S)      # the widest syllable, in steps
SMIN,FAR=(-116,120) if A.vte else (-122,98); SMAX=FAR+WIDE                              # a syllable starts at most FAR steps right of its column (need.py: 91) and SMIN steps left of it (89, behind a digit), so inside its drawing the pen never leaves the places the last pass can tell apart, and always finds back
J={v:add(max(0,v*STEP)) for v in range(-SMAX,max(FAR,-SMIN)+1)}         # jumps, in steps; leftward ones get their negative width from GPOS
JRUN={(e,n):add(max(0,-e*STEP),[rect(-14,n*STEP,HT-A.head,HT)]) for n,(lo,hi) in RUNS.items() for e in range(lo,hi+1)}      # jumps back from e that let the line run on by n steps
LAP=2*WIDER-4                                                # so far the line across a gap reaches into the letter on its left: enough behind a syllable of two columns
def crosses(kind,g): return kind=='in+' and g>0 or kind=='first+' and g>=-1      # is there a line across a gap of this size? Where two syllables touch or overlap by a step, only a wider column needs it
NCAP=4                                                       # an open gap (no headline across it) looks wider, so it stays smaller
for kind in GD:
    for g,_ in DEC:
        if kind[:2]=='in': g=inner(g)
        cross=crosses(kind,g); w=g if cross else min(g,NCAP); GD[kind].append(add(max(0,w*STEP),[rect(-LAP if kind=='first+' else -44,g*STEP+14,HT-A.head,HT)] if cross else None))
# single letters: one glyph for every place the letter can take around its own column, with or without a headline running to its left
BLEN=[TIGHT*STEP+WIDER-4,GM*STEP+WIDER-4,560]; BARS=[add(0,[rect(-b,14,HT-A.head,HT)]) for b in BLEN]      # lines: for the gaps of narrow letters; for the two widest kinds, where even the short line on the right of খ, গ, ণ, শ is 165 long and hides what is not needed; for a letter that cannot get far enough to the left. The first two hold behind a syllable of one column, whatever the size of the text; behind others see run_on
def over(k,d): return round(BLEN[k>=TOPLEV-1]-DEC[d][0]*STEP,3)      # how far the line of a single letter runs beyond the gap in front of it
UART={(u,k):add(0,('part',s[0],k,s[1])) for u,(c,s) in SGL.items() for k in range(len(LEV))}; FINAL={}; RARE='ঐঔঊঢ' if A.vte else 'ঐঔঊঢঋঈঝঙঞঃঘঠ'
REACH=[(-8,10),(-10,12),(-14,20),(-22,32),(-30,34),(-42,48),(-60,62),(-102,84)] if A.vte else [(-8,8),(-14,22),(-20,30),(-36,36),(-38,36),(-42,48),(-60,58),(-112,86)]      # how far a letter can stand from its own column at each width, in steps: need.py measures it
FINE=[((-8,10),(-8,10)),((-10,12),(-10,12)),((-14,18),(-12,16)),((-20,28),(-18,22)),((-28,32),(-24,28)),((-38,42),(-32,36)),((-54,56),(-42,46)),((-72,74),(-50,56))] if A.vte else [((-8,8),(-8,8)),((-13,16),(-10,13)),((-16,26),(-14,20)),((-24,28),(-20,24)),((-30,32),(-24,28)),((-36,42),(-30,36)),((-42,46),(-32,38)),((-48,62),(-36,52))]      # and the part of it with a glyph for every step; further out there is one for every second step. The second pair is for a headline that starts afresh: behind ও, এ, ং, ঞ্চ or at the start of a word
OMIN,OMAX=min(lo for lo,_ in REACH),max(hi for _,hi in REACH)
def offsets(c,b,k):
    """places (steps from its own column) that letter c can take at width level k, with (b) or without a line on its left"""
    (lo,hi),fresh=REACH[k],not b and touch(*SGL[cm[ord(c)]][1])[0]; near=(-24,26) if c in RARE else FINE[k][fresh]
    if fresh and not A.vte: lo=max(lo,-92)
    return [o for o in range(lo,hi+1) if near[0]<=o<=near[1] or o%2==0]
OPT={(c,b,k):offsets(c,b,k) for c in SINGLE for b in(False,True) for k in range(len(LEV))}
def stand(c,k,o,b):
    """where letter c really stands when it should stand at o: there or at the next place on its left (the word then goes on from there, so only this one gap shrinks, by a step). A letter that cannot get so far to the left stands to the right of it"""
    q=OPT[c,bool(b),k]; return q[max(bisect.bisect_right(q,o)-1,0)]
def final(u,k,o,b):
    """glyph for single letter u at level k that should stand o steps from its own column, with a headline on its left or not"""
    at=stand(SGL[u][0],k,o,b); b=0 if not b else 3 if at>o else 2 if k>=TOPLEV-1 else 1; key=(u,k,at,b)
    if key not in FINAL: dx=at*UNIT; new=POOL.pop() if POOL else add(); FINAL[key]=new; G[new]=[CELL,('copy',((UART[u,k],dx,0),)+(((BARS[b-1],dx,0),) if b else ()))]
    return FINAL[key]
# ---------------------------------------------------------------- the state machines
def contextual(classes,rows,subs): return aat.contextual(max(classes.values())+1,classes,rows,subs)
def classmap(groups):
    """{key: glyph list} -> glyph classes numbered from 4, and key -> class"""
    num={}; cl={}
    for key,gs in groups.items():
        num[key]=4+len(num)
        for g in gs:
            assert g not in cl,(key,g); cl[g]=num[key]
    return cl,num
TABLES=[]
# 1. characters -> syllables. The first character keeps its place as a blank owner of its column; the place of another one (see place) becomes the
#    syllable; the characters behind that keep their columns as blank glyphs; all others disappear. The mark always stands on the place that will be decided next.
def m_syllables():
    abc=sorted({ch for t in SYL for ch in t}); cl,num=classmap({ch:[cm[ord(ch)]] for ch in abc}); inner=[n for n in NODE.values() if n.kids and n is not ROOT]; sid={n:2+i for i,n in enumerate(inner)}
    subs=[{cm[ord(c)]:x for c in abc} for x in(F,DELETED,REST,HOLD[1])]; OWN,GONE,LATER,ALONE=0,1,2,3; look={}
    def become(n):                                           # the glyph standing at that place -> the syllable
        q=(cm[ord(n.text[place(n.text)])],SINGLE_OF.get(n.text,n.S))
        if q not in look: look[q]=len(subs); subs.append({q[0]:q[1]})
        return look[q]
    start={None:(0,0,NONE,NONE)}
    for ch,n in ROOT.kids.items(): start[num[ch]]=(sid[n],SETMARK,NONE,NONE) if n in sid else (0,0,NONE,become(n) if n.S else NONE)
    for ch in ZWJ+ZWNJ: start[num[ch]]=(0,0,NONE,ALONE if JOINER[0] else GONE)      # a joiner that belongs to no syllable is one blank column of the word. Under its own glyph macOS would delete it afterwards, and its column would fall to the drawing in front
    rows=[start,start]
    for n in inner:
        t=n.text; bare=len(t)==1 and not n.S; end=NONE if bare else become(n); row=dict(start) if bare else {None:(0,0,end,NONE),**{c:(0,STAY,end,NONE) for c in num.values()}}; here=place(t)      # (no entry for deleted glyphs: this pass reads the typed characters, and nothing has been deleted yet)
        for ch,q in n.kids.items():
            there=place(q.text); moved=there!=here; old=(OWN if here==0 else GONE) if moved else NONE; rest=LATER if width(ch) else GONE     # what the marked place turns into when the syllable moves on, and a character behind the drawing
            if q in sid: row[num[ch]]=(sid[q],SETMARK if moved else 0,old,NONE if moved else rest)
            else: row[num[ch]]=(0,0,old if moved else become(q),become(q) if moved else rest)
        rows.append(row)
    return contextual(cl,rows,subs)
TABLES.append((m_syllables(),False))
# 2. syllable -> the glyphs that draw it, inserted before its holder, and then the way back
def m_insert(what):
    """what: [(glyph strings, syllable)]. A string that another one begins with does not take room of its own"""
    cl={s:4+i for i,(_,s) in enumerate(what)}; seq=[]; at={}; row={None:(0,0,NONE,NONE)}
    for ps,s in sorted(what,key=lambda q:-len(q[0])):
        if ps not in at:
            for n in range(len(ps)): at.setdefault(ps[:n+1],len(seq))
            seq.extend(ps)
        assert len(ps)<32; row[cl[s]]=(0,0x0800|len(ps)<<5,at[ps],NONE)
    assert len(seq)<65535; return aat.insertion(4+len(what),cl,[row,row],seq)
TABLES+=[(m_insert([(ps,s) for (ps,*_),s in S.items()]),False),(m_insert([((BACK[c],CLOSE[n]),s) for (_,n,c),s in S.items()]),False)]
TABLES.append((aat.noncontextual({s:HOLD[c] for (*_,c),s in S.items()}),False)); CS={c:[h] for c,h in HOLD.items()}; 
STRAY=[cm[c] for c in cm if unicodedata.category(chr(c))=='Mn']; INSIDE={cm[c]:add(CELL,boxed(chr(c),cx=CELL/2,mark=True)) for c in cm if unicodedata.category(chr(c))=='Mn'}   # a sign that fits no syllable stays with the letter before it and takes over its column (ttf.pairs)
PLAIN=sorted({g for c,g in cm.items() if g not in SGL and unicodedata.category(chr(c))!='Mn' and c not in(0x200c,0x200d,0xe000,0xe001)})    # digits, symbols, danda, letters no longer in use: one column each, outside words
HOLDERS=list(HOLD.values())
BLANK=[REST,*CLOSE.values(),*ROOM[1:]]; OFFER=ROOM[:1]; QUIET=[F,*BLANK,*GAP0.values(),*MARK.values(),*STRAY]
# 3. add up columns and natural width from left to right; the word's last glyph learns the letter width
def m_sum_level(tmax=24,wmax=504):
    grp={('S',c):v for c,v in CS.items()}; w12=lambda l:round(natural(l)/CELL*12)
    for (l,deep),i in PART.items(): grp.setdefault(('D',w12(l)),[]).append(i)
    for u,(c,s) in SGL.items(): grp.setdefault(('U',w12(s[0])),[]).append(u)
    grp['quiet']=QUIET; grp['E']=[*BACK.values()]; grp.update({'room':OFFER} if OFFER else {'plain':PLAIN}); cl,num=classmap(grp); subs=[{**{x:EK[k] for x in BACK.values()},**{u:UK[u,k] for u in SGL}} for k in range(len(LEV))]+[{x:ROOM[1]} for x in OFFER]
    T,W=tmax+1,wmax+1; sid=lambda t,w:2+min(w,wmax)*T+t; rows=[]
    def row(t,w,start=False):
        me=0 if start else sid(t,w); end=NONE if start or not(t or A.vte) else pick_level(t,w); r={None:(0,0,end,NONE),aat.DEL:(me,0,NONE,NONE),num['quiet']:(me,0,NONE,NONE),num['E']:(me,SETMARK,NONE,NONE)}
        if not OFFER: r[num['plain']]=(sid(0,HANG//2),0,end,NONE)      # right behind a digit there is no space to reach into: the word counts as so much wider
        if OFFER: r[num['room']]=(me,0,NONE,NONE) if start or LEV[pick_level(t,w)]>.95 else (sid(t,max(w-3,0)),0,NONE,len(LEV))
        for key,c in num.items():
            if key[0]=='D': r[c]=(sid(t,w+key[1]),0,NONE,NONE)
            elif key[0]=='S': r[c]=(sid(t+key[1],w),0,NONE,NONE) if t+key[1]<tmax else (0,0,pick_level(t+key[1],w),NONE)
            elif key[0]=='U': r[c]=(sid(t+1,w+key[1]),SETMARK,NONE,NONE) if t+1<tmax else (0,0,NONE,pick_level(t+1,w+key[1]))
        return r
    s=row(0,0,True); return contextual(cl,chain([s,s],(row(t,w) for w in range(W) for t in range(T))),subs)
TABLES.append((m_sum_level(),False))
# 4. carry it back from right to left: every letter takes its drawing for that width
def m_carry_level():
    grp={('K',k):[EK[k]]+[UK[u,k] for u in SGL] for k in range(len(LEV))}; grp['X']=list(PART.values())+list(MARK.values())+list(SGL); grp['quiet']=[F,*BACK.values(),*BLANK,*OFFER,*GAP0.values(),*HOLDERS,*STRAY]; cl,num=classmap(grp)
    subs=[{**{i:PK[i,k] for i in PART.values()},**{i:MK[i,k] for i in MARK.values()},**{u:UK[u,k] for u in SGL}} for k in range(len(LEV))]
    def row(me,k): return {None:(0,0,NONE,NONE),aat.DEL:(me,0,NONE,NONE),num['quiet']:(me,0,NONE,NONE),num['X']:(me,0,NONE,NONE if k is None else k),**{num['K',j]:(2+j,0,NONE,NONE) for j in range(len(LEV))}}
    return contextual(cl,[row(0,None)]*2+[row(2+k,k) for k in range(len(LEV))],subs)
TABLES.append((m_carry_level(),True))
# 5. now the exact room left over, and between how many letters; the last glyph learns the gap
def m_sum_gap(nmax=48,lo=-130,hi=230):                       # room in steps
    grp={('S',c):v for c,v in CS.items()}
    for x in sorted(set(PK.values())): grp.setdefault(('D',round(G[x][0]/STEP)),[]).append(x)
    for (u,k),x in UK.items(): grp.setdefault(('U',steps(SGL[u][1][0],k)),[]).append(x)
    taken=ROOM[1:]; grp['quiet']=sorted({F,*BLANK,*OFFER,*MK.values(),*STRAY}-{*taken}); grp.update({'room':taken} if taken else {}); grp['slot']=[GAP0['first+'],GAP0['first']]; grp['inner']=[GAP0['in+'],GAP0['in']]; grp['E']=[*BACK.values(),*EK]; grp.update({} if A.vte else {'plain':PLAIN}); cl,num=classmap(grp)
    subs=[{**{x:ED[d] for x in(*BACK.values(),*EK)},**{x:UID(u,k,d) for (u,k),x in UK.items()}} for d in range(DMARK)]; R=hi-lo+1; sid=lambda r,n:2+n*R+min(max(r,lo),hi)-lo
    def row(r,n,start=False):
        me=0 if start else sid(r,n); end=NONE if start or not(n or A.vte) else decide(r,n); q={None:(0,0,end,NONE),aat.DEL:(me,0,NONE,NONE),num['quiet']:(me,0,NONE,NONE),num['E']:(me,SETMARK,NONE,NONE),**({num['room']:(sid(r+6,n),0,NONE,NONE)} if taken else {}),num['slot']:(sid(r,min(n+2,nmax)),0,NONE,NONE),num['inner']:(sid(r,min(n+A.inner,nmax)),0,NONE,NONE)}
        if not A.vte: q[num['plain']]=(sid(-HANG,0),0,end,NONE)
        for key,c in num.items():
            if key[0]=='D': q[c]=(sid(r-key[1],n),0,NONE,NONE)
            elif key[0]=='S': q[c]=(sid(r+24*key[1],n),0,NONE,NONE) if n<nmax-6 else (0,0,decide(r+24*key[1],n),NONE)
            elif key[0]=='U': q[c]=(sid(r+24-key[1],n+2),SETMARK,NONE,NONE) if n+2<nmax-6 else (0,0,NONE,decide(r+24-key[1],n+2))
        return q
    s=row(0,0,True); return contextual(cl,chain([s,s],(row(r,n) for n in range(nmax+1) for r in range(lo,hi+1))),subs)
TABLES.append((m_sum_gap(),False))
# 6. carry the gap back. Every letter bounds the gap in front of it by its own width: a word of more than 24 columns is set in pieces, and a narrow last piece must not narrow the gaps of a wide first one. The state also
#    remembers how far the line of the letter on the right reaches, and a syllable that needs more lets its own line run on
def m_carry_gap():
    caps=sorted({tuple(udec(k,d) for d in range(DMARK)) for k in range(len(LEV))}); cap=[caps.index(tuple(udec(k,d) for d in range(DMARK))) for k in range(len(LEV))]
    reach=[None]+sorted(v for v in {LAP}|{over(k,d) for k in range(len(LEV)) for d in UDEC[k]} if run_on(max(BACK),v)); line=lambda u:touch(*SGL[u][1])[0]      # None: no line, or one that is long enough behind every syllable
    def meets(on,k,d): return reach.index(over(k,d)) if on and over(k,d) in reach else 0
    grp={('K',d,0):[ED[d]] for d in range(DMARK)}
    for (u,k,d),x in chain(UKD.items(),UEND.items()): grp.setdefault(('K',d,meets(line(u),k,udec(k,d))),[]).append(x)
    for (i,k),x in PK.items(): grp.setdefault(('W',cap[k]),[]).append(x)
    for (u,k),x in UK.items(): grp.setdefault(('one',line(u),k),[]).append(x)
    for c,x in BACK.items(): grp['B',c]=[x]
    for kind,x in GAP0.items(): grp['gap',kind]=[x]
    grp['quiet']=sorted({F,*BLANK,*OFFER,*EK,*HOLDERS,*MK.values(),*STRAY}); cl,num=classmap(grp); ends=2*DMARK
    subs=[{x:GD[kind][d] for kind,x in GAP0.items()} for d in range(DMARK)]+[{x:UKD[u,k,udec(k,d)] if A.vte else UID(u,k,d) for (u,k),x in UK.items()} for d in range(DMARK)]+[{x:UKD[u,k,udec(k,d)] for (u,k,d),x in UEND.items()} if A.vte else {}]+[{x:RUN[n] for x in BACK.values()} for n in RUN]
    sid=lambda c,d,v:2+(c*DMARK+d)*len(reach)+v
    def row(c,d,v):
        if d is None: return {None:(0,0,NONE,NONE),**{z:(sid(c,key[1],key[2]),0,NONE,ends) for key,z in num.items() if key[0]=='K'}}
        me=sid(c,d,v); q={None:(0,0,NONE,NONE),aat.DEL:(me,0,NONE,NONE),num['quiet']:(me,0,NONE,NONE)}
        for key,z in num.items():
            t=key[0]
            if t=='K': q[z]=(sid(c,key[1],key[2]),0,NONE,ends)
            elif t=='W': q[z]=(sid(key[1],d,v),0,NONE,NONE)
            elif t=='one': q[z]=(sid(c,d,meets(key[1],key[2],udec(key[2],d))),0,NONE,DMARK+d)
            elif t=='gap': q[z]=(sid(c,d,v if key[1][:2]=='in' else reach.index(LAP) if key[1]=='first+' and LAP in reach else 0),0,NONE,caps[c][d] if A.vte else d)
            elif t=='B': n=min(run_on(key[1],reach[v]),max(RUN)) if v else 0; q[z]=(me,0,NONE,ends+n if n else NONE)
        return q
    return contextual(cl,chain([row(0,None,0)]*2,(row(c,d,v) for c in range(len(caps)) for d in range(DMARK) for v in range(len(reach)))),subs)
TABLES.append((m_carry_gap(),True))
# 6b. only the first letter of a word has to know the room in front of the word. Every other single letter gets the id that stands for its gap alone, which keeps the tables of the walk small
def m_first():
    cl,num=classmap({'one':[*UKD.values(),*UEND.values()],'word':[*PK.values(),*(x for v in GD.values() for x in v),*HOLDERS,*PLAIN],'quiet':sorted({F,*BLANK,*MK.values(),*STRAY,*BACK.values(),*EK,*ED,*RUN.values()})})
    def row(me,act): return {None:(0,0,NONE,NONE),aat.DEL:(me,0,NONE,NONE),num['quiet']:(me,0,NONE,NONE),num['one']:(2,0,NONE,act),num['word']:(2,0,NONE,NONE)}
    return contextual(cl,[row(0,NONE),row(0,NONE),row(2,0)],[{x:UKD[u,k,udec(k,d)] for (u,k,d),x in UEND.items()}])
if not A.vte: TABLES.append((m_first(),False))
# 7. walk the word: the state is how far the pen stands from the current column. Jumps out, gaps, letters and jumps back all follow from it.
def m_walk():
    grp={('S',c):v for c,v in CS.items()}; rt=lambda p:touch(*p)[1]
    for p,i in PART.items():
        g=p[0][0]
        for k in range(len(LEV)): grp.setdefault(('D',steps(p[0],k),rt(p),g if g in FIRST else 0,k if g in FIRST else 0),[]).append(PK[i,k])
    firsts=sorted({0,*(p for g,p in DEC)}); span=SMAX-SMIN+1; sid=lambda s,on:2+(1 if on else 0)*span+min(max(s,SMIN),SMAX)-SMIN; fid=lambda p:2+2*span+firsts.index(p)
    near=lambda s:min(OMAX,max(OMIN-GM,s)); lined=lambda u,on:on and touch(*SGL[u][1])[0]
    def ugap(u,d,on): g=DEC[d][0]; return g if lined(u,on) else min(g,NCAP)
    @lru_cache(None)
    def behind(c,k,g,w,b): return tuple(min(o+g,stand(c,k,o+g,b))+w-24 for o in range(near(SMIN),near(SMAX)+1))      # where the pen stands behind a single letter, against the next column, for every place it can come from: letters for which this is the same share a class
    for (u,k,d),x in UKD.items(): w=steps(SGL[u][1][0],k); grp.setdefault(('U',*(behind(SGL[u][0],k,ugap(u,d,on),w,lined(u,on)) for on in(False,True)),w+DEC[d][1],w,rt(SGL[u][1])),[]).append(x)
    if not A.vte:
        for (u,k,d),x in UEND.items(): grp.setdefault(('V',steps(SGL[u][1][0],k)+DEC[d][1],rt(SGL[u][1])),[]).append(x)
    for kind in GD:
        for d in range(DMARK): grp['G',kind,d]=[GD[kind][d]]
    grp['quiet']=sorted({*BLANK,*OFFER,*MK.values()}); grp['P']=[F]; grp['N']=[*BACK.values(),*EK,*ED]
    for n,x in RUN.items(): grp['T',n]=[x]
    grp['stray']=STRAY; grp['plain']=PLAIN; cl,num=classmap(grp); subs=[]; memo={}
    def sub(m):
        q=tuple(sorted(m.items()))
        if q not in memo: memo[q]=len(subs); subs.append(m)
        return memo[q]
    out={s:sub({F:J[s]}) for s in range(SMIN-GMIN,FAR+1)}; back={s:sub({x:J[-s] for x in(*grp['N'],*RUN.values())}) for s in range(SMIN,SMAX+1)}; run={}
    for n in RUN:                                            # a syllable that ends where there is no line of n steps gets the nearest length there is
        for s in range(SMIN,SMAX+1):
            m=min((m for m in RUN if (s,m) in JRUN),key=lambda m:(abs(m-n),-m),default=None)
            if m: run[s,n]=sub({RUN[n]:JRUN[s,m]})
    pad=sub({GD[kind][d]:J[DEC[d][1]] for kind in GD for d in range(DMARK)}); joined=sub({GD[kind][d]:J[0] for kind in GD for d in range(DMARK)}); ujoined=sub({x:final(u,k,0,0) for (u,k,d),x in UKD.items()});      # right behind a digit: ৪র্থ, ১০টি
    cut=sub({GD['first+'][d]:J[min(DEC[d][0],NCAP)] for d in range(DMARK)})
    stray=sub(INSIDE); ul={}
    def usub(o,on):                                          # single letters, when the pen stands o steps from their own column
        if (o,on) not in ul: ul[o,on]=sub({x:final(u,k,o+ugap(u,d,on),lined(u,on)) for (u,k,d),x in UKD.items()})
        return ul[o,on]
    ustart=sub({x:final(u,k,DEC[d][1],0) for (u,k,d),x in chain(UKD.items(),() if A.vte else UEND.items())}); firstform=sub({PK[i,k]:FK[i,k] for i,k in FK})
    def row(s,on,start=False,first=False,plain=False):
        me=2+2*span+len(firsts) if plain else 0 if start else fid(s) if first else sid(s,on); q={None:(0,0,NONE,NONE),aat.DEL:(me,0,NONE,NONE),num['quiet']:(me,0,NONE,NONE)}; c0=min(max(s,SMIN-GMIN),FAR)      # a negative gap may follow and must not leave the range
        q[num['P']]=(me if start else sid(c0,on),0,NONE,out[c0]); q[num['N']]=(me,0,NONE,back[s]); q[num['stray']]=(me,0,NONE,NONE if start and not plain else stray); q[num['plain']]=(2+2*span+len(firsts),0,NONE,NONE)
        for key,c in num.items():
            t=key[0]
            if t=='D' and len(key)==5: q[c]=(sid(s+key[1],key[2]),0,NONE,firstform if first and key[3] else NONE)
            elif t=='S' and len(key)==2: q[c]=(sid(s-24*key[1],on),0,NONE,NONE)
            elif t=='T': q[c]=(me,0,NONE,run.get((s,key[1]),back[s]) if on else back[s])
            elif t=='G':
                g,p=DEC[key[2]]; plus=key[1].endswith('+'); cross=plus and (key[1]=='in+' or on); g=inner(g) if key[1][:2]=='in' else g
                q[c]=(fid(0),0,NONE,joined) if plain else (fid(p),0,NONE,pad) if start else (sid(s+(g if cross else min(g,NCAP)),on),0,NONE,cut if plus and not cross else NONE)
            elif t=='V': q[c]=(sid(key[1]-24,key[2]),0,NONE,ustart) if start else (0,0,NONE,NONE)      # the first letter of a word
            elif t=='U':
                if plain: q[c]=(sid(key[4]-24,key[5]),0,NONE,ujoined)
                elif start: q[c]=(sid(key[3]-24,key[5]),0,NONE,ustart)
                else: o=near(s); q[c]=(sid(key[2 if on else 1][o-near(SMIN)],key[5]),0,NONE,usub(o,on))
        return q
    z=row(0,False,True)
    def every():
        yield z; yield z
        for on in(False,True):
            for s in range(SMIN,SMAX+1): yield row(s,on)
        for p in firsts: yield row(p,False,False,True)
        yield row(0,False,True,False,True)
    for on in(False,True):
        for o in sorted({near(s) for s in range(SMIN,SMAX+1)}): usub(o,on)
    return contextual(cl,every(),subs)
if A.stats: print('before the walk',len(G),'glyphs')
TABLES.append((m_walk(),False))
if A.stats: print('glyphs',len(G),dict(letters=len(PK)+len(FK),syllables=len(S),marks=sum(1 for _,a in G if isinstance(a,tuple) and a[0]=='mark'),marks_placed=len(MK),single_carriers=len(UK)+len(UKD),single_final=len(FINAL),jumps=len(J)))
assert len(G)<65535,'too many glyphs'
if A.stats: print('tables KB',[len(t[0][1])//1024 for t in TABLES],'glyphs',len(G),'single finals',len(FINAL),'%.1fs'%(time.time()-t0))
# ---------------------------------------------------------------- outlines and output
def units(v): n=v/STEP; return round(n)*UNIT if abs(n-round(n))<1e-6 else round(v*SCALE)
def compiled(ks):
    """cairo places the box of a letter that stands between two pixels up to half a pixel beside the letter, and what is outside of the box can get lost when a part of the window is drawn again. Two points, which nobody sees, make the box so much bigger. U+E001 has only these points, so that the library knows the difference"""
    if A.vte and ks: lo,hi=heights(ks); xs=[c[i] for k in ks for c in k for i in range(1,len(c),2)]; ks=[*ks,[('M',min(xs)-MARGIN,lo-MARGIN)],[('M',max(xs)+MARGIN,hi+MARGIN)]]
    return ttf.compile_glyph([[(c[0],)+tuple(v*SCALE for v in c[1:]) for c in k] for k in ks])
def outline(job): return compiled(draw_part(job[1],job[2],job[3]) if job[0]=='part' else draw_mark(*job[1:]))
def chunk(p): return [outline(j) for j in p]
jobs=sorted({a for _,a in G if isinstance(a,tuple) and a[0]!='copy'},key=repr); size=len(jobs)//(A.jobs*6)+1; cuts=[jobs[i:i+size] for i in range(0,len(jobs),size)]
with multiprocessing.get_context('fork').Pool(A.jobs) as pool: art={j:o for p,r in zip(cuts,pool.map(chunk,cuts,chunksize=1)) for j,o in zip(p,r)}
done={i:art[a] if isinstance(a,tuple) else compiled(a or []) for i,(_,a) in enumerate(G) if not(isinstance(a,tuple) and a[0]=='copy')}
OUT=[(units(adv),ttf.composite(a[1],done) if isinstance(a,tuple) and a[0]=='copy' else done[i]) for i,(adv,a) in enumerate(G)]
# A program that runs keeps a font it has loaded for good and never looks again for another one of the same name. So every version of the font for the Mac has a name of its own, and mac/install can bring it into a Terminal that is open
fam=A.family; ps=fam.replace(' ','')+'-'+A.style+('' if A.vte else '-{id}'); plain=A.style in('Regular','Bold')
info=ttf.build(A.out,OUT,cm,[],{0:'Derived from Noto Sans Bengali, Copyright 2025 The Noto Project Authors (https://github.com/notofonts/bengali)',1:fam if plain else fam+' '+A.style,2:A.style if plain else 'Regular',3:ps+';2.0',4:fam+' '+A.style,5:'Version 2.0',6:ps,13:'This Font Software is licensed under the SIL Open Font License, Version 1.1.',14:'https://openfontlicense.org',16:fam,17:A.style},round(A.asc*SCALE),round(A.desc*SCALE),upem=UPEM,avg=round(600*SCALE),ulines=(round(-100*SCALE),round(50*SCALE)),heights=(round((HT-A.head)*SCALE),round(HT*SCALE)) if A.vte else (500,700),weight=A.usweight,bold=A.style=='Bold',revision=2.0,
    tables={'morx':aat.morx(TABLES),'GDEF':ttf.gdef(len(G)),'GPOS':ttf.gpos({**{x:v*UNIT for v,x in J.items() if v<0},**{x:-e*UNIT for (e,n),x in JRUN.items() if e>0},**{x:(inner(DEC[d][0]) if kind[:2]=='in' else DEC[d][0])*UNIT for kind in GD for d,x in enumerate(GD[kind]) if DEC[d][0]<0}},[({x:1 for x in(*FINAL.values(),*PLAIN,*INSIDE.values(),*HOLD.values(),REST)},list(INSIDE.values()),24*UNIT)])})
print(info,'%.1fs'%(time.time()-t0))
if A.map:
    import json
    M={}; mk={i:q[0] for q,i in base.items() if isinstance(q[0],tuple)}
    for x in(*GAP0.values(),*POOL,*SGL): M[x]=['work']
    M[REST]=['owner']
    for x in CLOSE.values(): M[x]=['blank']
    for c,x in HOLD.items(): M[x]=['holder',c]
    for v,x in J.items(): M[x]=['jump',v]
    for (e,n),x in JRUN.items(): M[x]=['jump',-e,n]      # draws a line of n steps
    for kind in GD:
        for d,x in enumerate(GD[kind]): g=inner(DEC[d][0]) if kind[:2]=='in' else DEC[d][0]; on=crosses(kind,g); M[x]=['gap',g if on else min(g,NCAP),int(on),LAP if kind=='first+' else 44]
    for (l,deep),i in PART.items():
        for k in range(len(LEV)):
            M[PK[i,k]]=['letter',l[0],k,steps(l,k),[m for m,_,_ in(deep[k] if deep else ())],*touch(l,deep)]
            if (i,k) in FK: M[FK[i,k]]=['letter',FIRST[l[0]],k,steps(l,k),[],*touch(l,deep)]
    for i,(m,k,dy) in mk.items(): M[i]=['mark',m,k]
    for (u,k,o,b),x in FINAL.items(): c,(l,ms)=SGL[u]; M[x]=['single',l[0],k,steps(l,k),[m for m,_,_ in(ms[k] if ms else ())],o,BLEN[b-1]*UPEM/1000/UNIT if b else 0,*touch(l,ms)]
    json.dump(dict(cell=CELL,step=1000*UNIT/UPEM,glyphs=M,levels=[(q,*l,*bar(l[0],l[2])) for q,l in zip(LEV,LV)],first=FIRST,aa=AA,hasanta=HAS,e=[*E_FORMS,*JOIN['ে']],names=len(G),gapmax=GM,ncap=NCAP,front=A.front,hang=HANG),open(A.map,'w'))
