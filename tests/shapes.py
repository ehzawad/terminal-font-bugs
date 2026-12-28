#!/usr/bin/env python3
"""shapes.py font.ttf font.json words.txt... : does every letter look as Noto Sans Bengali itself draws it? check.py compares only which letters are drawn, not how.
Every word is laid over the same word in Noto, set in the width and weight from which its letters were taken (`levels` in the map).
  advance   every piece of a conjunct takes as much room as in print (else ক্ত reads as ত্ত, and ন্ন falls apart)
  ink       a letter with all its signs covers what it covers in print, stretched to its width: nothing misplaced, nothing missing
  top line  no hole in the finished top line, all glyphs laid over each other, where print has none; also at 17 points, the size (from 10 up) at which Terminal's rounded columns are widest for SF Mono
Strings: every syllable the font knows with the most telling vowel signs, between two letters with a plain top line, and all real words."""
import os,sys; here=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[here,here+'/../font']
import sys,os,re,collections
from check import *; from hbdraw import Font; from ink import polys; import clusters as Q
P=8; HEAD,HT=49,615*1.06; BOTTOM,ROOF=-228,936                 # dot size; thickness and upper edge of the top line; the room of a row
def squeeze(ys,LO,TOP):
    """heights of the source design -> heights here; what is too deep or too high for a row is pressed together, as in build.py"""
    up=lambda y:HT+(y-TOP)*.98 if y>=TOP else HT-(TOP-y)*HEAD/(TOP-LO) if y>=LO else (LO-140)*1.06+(y-LO+140)*(HT-HEAD-(LO-140)*1.06)/140 if y>LO-140 else y*1.06
    lo,hi=up(min(ys)),up(max(ys))
    def fy(y):
        y=up(y)
        if lo<BOTTOM and y<275: y=275-(275-y)*(275-BOTTOM)/(275-lo)
        if hi>ROOF and y>HT+20: y=HT+20+(y-HT-20)*(ROOF-HT-20)/(hi-HT-20)
        return y
    return fy
def dots(pls):
    """polygons -> {row: bits}, 8 units per dot"""
    ev=collections.defaultdict(list); out={}
    for pl in pls:
        for a,b in zip(pl,pl[1:]+pl[:1]):
            if a[1]==b[1]: continue
            lo,hi=min(a[1],b[1]),max(a[1],b[1]); d=1 if b[1]>a[1] else -1
            for r in range(int(lo//P),int(hi//P)+1):
                y=(r+.5)*P
                if lo<=y<hi: ev[r].append((a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1]),d))
    for r,v in ev.items():
        v.sort(); w=0; bits=0
        for x,d in v:
            if w==0: st=x
            w+=d
            if w==0:
                i,j=round(st/P)+400,round(x/P)+400
                if j>i>=0: bits|=((1<<(j-i))-1)<<i
        if bits: out[r]=bits
    return out
def grow(m,n=5):
    """every dot spread n dots to all sides"""
    o={}
    for r,b in m.items():
        for _ in range(n): b|=b<<1|b>>1
        for q in range(r-n,r+n+1): o[q]=o.get(q,0)|b
    return o
def away(a,b): return sum((bits&~b.get(r,0)).bit_count() for r,bits in a.items())
def spans(pls,y):
    ev=sorted((a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1]),1 if b[1]>a[1] else -1) for pl in pls for a,b in zip(pl,pl[1:]+pl[:1]) if (a[1]<=y)!=(b[1]<=y)); w=0; o=[]
    for x,d in ev:
        if w==0: st=x
        w+=d
        if w==0 and x-st>.5: o.append((st,x))
    return o
def holes(iv):
    o=[]; end=None
    for a,b in sorted(iv):
        if end is not None and a-end>3: o.append((end,a))
        end=b if end is None else max(end,b)
    return o
if __name__=='__main__':
    font,meta,*files=sys.argv[1:]; K=Checker(font,meta); WIDEST=max(range(10,49),key=K.column); T=Font(font); NOTO={}; LEVELS=K.meta['levels']
    def noto(wd,wg):
        if (wd,wg) not in NOTO: NOTO[wd,wg]=Font(os.path.expanduser('~/Library/Fonts/NotoSansBengali[wdth,wght].ttf'),wdth=wd,wght=wg)
        return NOTO[wd,wg]
    CIRCLE=noto(100,300).shape('\u25cc')[0][0]
    B=Q.inventory()+list(Q.INDEP)+['ৎ']; syl=['ন'+b+v+('ন' if v!=H else '') for b in B for v in(('','া','াা','ি','ু','ূ','ৃ','ে',H,CB) if b not in Q.INDEP and b!='ৎ' else ('',))]
    real=sorted({w for f in files for x in open(f,encoding='utf8').read().split('\n') for w in re.findall(WORD,x) if len(w)>1 and not re.search(MERGED,w)}); W=list(dict.fromkeys(syl+real)); mine={}; theirs=collections.defaultdict(dict); seen=set(); fail=collections.defaultdict(dict); n=0
    class Lines(dict):
        def __missing__(s,q): s[q]=spans(outline(T,q[0],mine),HT-HEAD+HEAD*q[1]); return s[q]
    line=Lines()                                             # (glyph, height within the top line) -> where it has ink
    def outline(F,g,mem):
        if g not in mem: mem[g]=polys(F.glyph(g),6)
        return mem[g]
    def shift(pls,dx,dy=0): return [[(x+dx,y+dy) for x,y in pl] for pl in pls]
    def note(kind,what,w,text):
        if what not in fail[kind]: fail[kind][what]=(w,text)
    def laid(w,r,column):
        """the word on columns of this width -> letters: [left edge, width, source glyph, width level, [(glyph, x)], character], and pieces of line between them"""
        K.cell=column; g,c,pos,end,sums,u=K.layout(w+'X',r); L=[]; bars=[]
        if any(b and gid not in K.kind for b,gid,*_ in g): return [],[]      # a stray sign: print has no picture of that
        for i,(b,gid,ix,_,_) in enumerate(g):
            k=K.kind.get(gid) if b else None
            if not k: continue
            if k[0]=='letter': L.append([pos[i],k[3]*K.step,k[1],k[2],[(gid,pos[i])],ix])
            elif k[0]=='single': L.append([pos[i]+k[5]*K.step,k[3]*K.step,k[1],k[2],[(gid,pos[i])],ix])
            elif k[0]=='mark' and L: L[-1][4].append((gid,pos[i]))
            elif k[0] in('gap','jump') and T.glyph(gid): bars.append((gid,pos[i]))
        return L,bars
    for w,r in zip(W,K.shape([w+'X' for w in W])):
        L,bars=laid(w,r,K.made)
        if not L: continue
        _,wd,sx,wg,LO,TOP=LEVELS[L[0][3]]; N=noto(wd,wg); their=theirs[wd,wg]; M=[]; x=0
        for gid,_,xa,ya,xo,yo in printed(N,w):
            if gid==CIRCLE: continue
            if xa>0 or not M: M.append([x,xa,gid,[(gid,x+xo,yo)]])
            elif N.glyph(gid): M[-1][3].append((gid,x+xo,yo))
            x+=xa
        if len(M)!=len(L): note('other number of letters',w,w,'%d instead of %d'%(len(L),len(M))); continue
        n+=len(L)
        for l,m,nx in zip(L,M,L[1:]+[None]):
            t=w[l[5]:] if nx is None else w[l[5]:nx[5]] or w[l[5]:l[5]+1]; key=(l[3],tuple((q,round((x-l[0])/2)) for q,x in l[4]),tuple((q,round((x-m[0])/2),round(y/2)) for q,x,y in m[3]))
            if key in seen: continue
            s=l[1]/m[1]; seen.add(key)
            if abs(l[1]-m[1]*sx)>K.step/2+7: note('advance',(l[2],round(m[1])),w,'letter %d (level %d) is %.0f units wide, print takes %.0f'%(l[2],l[3],l[1],m[1]*sx))
            a=dots([p for q,x in l[4] for p in shift(outline(T,q,mine),x-l[0]) if min(z[0] for z in p)>-900]); src=[p for q,x,y in m[3] for p in shift(outline(N,q,their),x-m[0],y)]; fy=squeeze([y for p in src for _,y in p],LO,TOP); b=dots([[(x*s,fy(y)) for x,y in p] for p in src])
            band=range(int((HT-HEAD-16)//P),int((HT+16)//P)+1); a0,b0=({r:v for r,v in q.items() if r not in band} for q in(a,b)); e=(away(a0,grow(b)),away(b0,grow(a)))      # the bar of a single letter lies in the top line, which is judged below
            if max(e)>12: note('ink',(l[2],tuple(q for q,_,_ in m[3]),l[3]),w,'letter %d with %s: %d dots where print has none, %d dots missing'%(l[2],[q for q,_,_ in m[3][1:]],*e))
        def to(v):                                           # a place in print -> the same place here, letter by letter
            i=max([j for j in range(len(M)) if M[j][0]<=v] or [0]); return L[i][0]+(v-M[i][0])*L[i][1]/M[i][1]
        for kind,column in(('top line',K.made),('top line at %d points'%WIDEST,K.column(WIDEST))):
            if column!=K.made: L,bars=laid(w,r,column)
            worst=(0,0)
            for f in(.15,.5,.85):
                o=holes([q for gid,x in [z for l in L for z in l[4]]+bars for q in [(a+x,b+x) for a,b in line[gid,f]]])
                p=holes([q for m in M for gid,x,y in m[3] for q in [(a+x,b+x) for a,b in spans(shift(outline(N,gid,their),0,y),LO+(TOP-LO)*f)]]) if o else []
                for a,b in o:
                    if b-a>14 and not any(to(p0)-45<b and to(p1)+45>a and p1-p0>7 for p0,p1 in p): worst=max(worst,(b-a,a))
            if worst[0]: i=max([j for j in range(len(L)) if L[j][0]<=worst[1]+1] or [0]); note(kind,(L[i][2],L[i+1][2] if i+1<len(L) else 0),w,'a hole of %.0f units behind letter %d'%(worst[0],i+1))
    print('=== shapes: %d strings, %d letters, %d different ones laid over print'%(len(W),n,len(seen)))
    for k,v in fail.items():
        print('FAIL %s: %d'%(k,len(v)))
        for w,text in list(v.values())[:12]: print('    ',w,'|',text)
    if not fail: print('ALL PASS')
    sys.exit(bool(fail))
