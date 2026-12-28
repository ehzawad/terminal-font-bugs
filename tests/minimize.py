#!/usr/bin/env python3
"""minimize.py font.ttf font.json KIND[,KIND] [--seed N] [--n COUNT] [--file f.txt] : shrink strings that fail with KIND to their shortest form and count the shapes that remain"""
import os,sys; here=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[here,here+'/../font']
import sys,random,unicodedata,collections,re,os
from check import *
def opt(n,d): return type(d)(sys.argv[sys.argv.index(n)+1]) if n in sys.argv else d
font,meta=sys.argv[1:3]; want=set(sys.argv[3].split(',')); R=random.Random(opt('--seed',1)); N=opt('--n',6000)
P=[chr(c) for c in range(0x980,0xa00) if unicodedata.category(chr(c))!='Cn']+['\u200c','\u200d','।','a','X',' ','1','-','.','😀','é','中']
K0=Checker(font,meta)
def kinds(texts):
    out=[]
    for t,r in zip(texts,K0.shape(texts)):
        K=Checker.__new__(Checker); K.__dict__.update(K0.__dict__); K.fail=collections.defaultdict(list); K.n=collections.Counter(); K.worst=collections.defaultdict(float); K.line(t,r); out.append(set(K.fail)&want)
    return out
def shrink(cur):
    done=set(); cur=list(dict.fromkeys(cur))
    while cur:
        cand=[]; own=[]
        for i,t in enumerate(cur):
            for j in range(len(t)):
                q=t[:j]+t[j+1:]
                if q: cand.append(q); own.append(i)
        ks=kinds(cand) if cand else []; nxt={}
        for q,i,k in zip(cand,own,ks):
            if k and i not in nxt: nxt[i]=q
        done|={t for i,t in enumerate(cur) if i not in nxt}; cur=[q for q in dict.fromkeys(nxt.values()) if q not in done]
    return sorted(done,key=lambda t:(len(t),t))
def cls(ch):
    n=unicodedata.name(ch,'?').replace('BENGALI ',''); c=ord(ch)
    if ch in '\u200c\u200d': return 'ZWNJ' if ch=='\u200c' else 'ZWJ'
    if 0x980<=c<0xa00: return n if unicodedata.category(ch) in('Mn','Mc','So','Sc','No','Po','Cf') else 'digit' if unicodedata.category(ch)=='Nd' else 'letter'
    return 'other'
if __name__=='__main__':
    L=open(opt('--file',''),encoding='utf8').read().split('\n') if '--file' in sys.argv else [''.join(R.choice(P) for _ in range(R.randint(1,24))) for _ in range(N)]
    L=[x for x in L if x]; F=[t for t,k in zip(L,kinds(L)) if k]; print(len(F),'of',len(L),'fail'); M=shrink(F); print(len(M),'shortest forms'); shapes=collections.defaultdict(list)
    for t in M: shapes[' + '.join(cls(c) for c in t)].append(t)
    for s,v in sorted(shapes.items(),key=lambda q:-len(q[1]))[:45]: print('%4d  %-70s %s'%(len(v),s,' '.join(repr(x) for x in v[:3])))
