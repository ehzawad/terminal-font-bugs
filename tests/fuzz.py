#!/usr/bin/env python3
"""fuzz.py font.ttf font.json words.txt[,more.txt] [kind ...] [--seed N] : what the checker does not see in finished words.
  typing   every beginning of every word, alone and followed by a Latin letter: what stands on screen while somebody types
  cuts     every end of every word: rows that begin in the middle of a syllable
  colours  a colour change at every place in a word, also inside a syllable
  list     every syllable the font knows, alone and between two letters
  repeat   the same syllables again and again, up to 200 columns
  random   letters, signs, joiners, digits, Latin and symbols in any order
  mixed    words joined by digits, punctuation, spaces and Latin letters
  digits   every word right behind a digit, right before a full stop, and both
typing and list are also laid out on columns as wide as Terminal makes them at 17 points (see check.py, --points)"""
import os,sys; here=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[here,here+'/../font']
import sys,os,random,itertools,time
from check import *
a=[x for x in sys.argv[1:] if not x.startswith('--')]; seed=int(sys.argv[sys.argv.index('--seed')+1]) if '--seed' in sys.argv else 1
if '--seed' in sys.argv: a.remove(str(seed))
font,meta,words=a[:3]; kinds=a[3:] or ['typing','cuts','colours','list','repeat','random','mixed','digits']; R=random.Random(seed)
W=sorted({w for f in words.split(',') for x in open(f,encoding='utf8').read().split('\n') for w in re.findall('[\u0980-\u09ff\u200c\u200d]+',x)}); from hbdraw import Font; import clusters as Q
columns=lambda t:sum(map(width,t)); noto=Font(os.path.expanduser('~/Library/Fonts/NotoSansBengali[wdth,wght].ttf'),wdth=100,wght=300); SIGN=set('\u0981\u0982\u0983\u09bc\u09be\u09bf\u09c0\u09c1\u09c2\u09c3\u09c4\u09c7\u09c8\u09cb\u09cc\u09cd\u09d7\u200c\u200d')
SOFT={'own widths','uneven','uneven (long word)','mixed widths','mixed widths (long word)','headline','overlap','letters','bounds','split conjunct','room behind','room behind a digit'}   # how it looks; not judged where the text is no language
def run(name,lines,note='',letters=True,hard=False,wide=False):
    t=time.time(); lines=list(dict.fromkeys(lines)); K=Checker(font,meta,noto=noto if letters else None); size=max(range(10,49),key=K.column); V=Checker(font,meta,points=size) if wide else None
    for i in range(0,len(lines),4000):
        part=lines[i:i+4000]
        for raw,r in zip(part,K.shape(part)):
            K.line(raw,r)
            if wide: V.line(raw,r)
    if hard:
        n=sum(len(K.fail.pop(k)) for k in SOFT&set(K.fail)); note+=' (look not judged: %d remarks)'%n
    print('=== %s: %d strings, %.1fs %s'%(name,len(lines),time.time()-t,note)); K.report(4)
    if wide: print('=== %s, columns as at %d points'%(name,size)); V.report(4)
    return K
for kind in kinds:
    if kind=='typing': run(kind,[w[:i]+e for w in W for i in range(1,len(w)) for e in('','X')],wide=True)
    elif kind=='cuts': run(kind,[w[i:]+e for w in W for i in range(1,len(w)) for e in('','X')],'(orphan signs at the start are not compared with Noto)',letters=False)
    elif kind=='list':
        B=Q.inventory(); run(kind,[p+b+v+m+q for b in B for v in Q.VOWELS+[Q.H] for m in('',Q.CB,'\u0982') for p,q in(('',''),('ক','ক' if v!=Q.H else '')) if not(v==Q.H and m) and (m!=Q.CB or (v,m) in Q.signs(b))],wide=True)
    elif kind=='repeat':
        S=['ক','আ','ঝ','ঃ','খ','কি','কে','কো','কৌ','শু','ক্ষ','ক্তি','র্য','লি','ত্ত্ব','ক্ষ্ম্য','স্ত্রী','প্রা','ঙ্ক্ষা','ংক','আঁ']; run(kind,[x*i+y*j+'X' for x in S for y in S for i in(1,2,3,5,8,13,21,34) for j in(1,3,8)]+[x*60 for x in S],hard=True)
    elif kind=='random':
        P=[chr(c) for c in range(0x980,0xa00) if unicodedata.category(chr(c))!='Cn']+['\u200c','\u200d','।','a','X',' ','1','-','.','😀','é','中']; V=[w for w in W if len(w)<9]
        L=[''.join(R.choice(P) for _ in range(R.randint(1,24))) for _ in range(12000)]+[''.join(R.choice(V)[:R.randint(1,6)]+R.choice(['','',' ','্','X']) for _ in range(R.randint(2,8))) for _ in range(6000)]; run(kind,L,letters=False,hard=True)
    elif kind=='mixed': run(kind,[R.choice(W)+s+R.choice(W) for s in('0','১২','।','-','/','.',',','(',')',' ','X','’','—','\u00a0','?','!',':','"','ঃ ','%') for _ in range(400)])
    elif kind=='digits': run(kind,[p+w+q for w in W for p,q in(('৪',''),('','।'),('৪','।'))])
    elif kind=='colours':
        L=[]; plain=[]
        for w in R.sample(W,min(1500,len(W)))+sorted({w for x in open(here+'/regress.txt',encoding='utf8') for w in re.findall('[\u0980-\u09ff\u200c\u200d]+',x) if columns(w)<=20 and not re.search('[\u200c\u200d]|'+MERGED,w)}):      # (macOS itself drops a joiner that begins a colour run)
            for i in range(1,len(w)): L.append((w,i))
        K=Checker(font,meta); base={w:K.layout(w,r) for w,r in zip(sorted({w for w,_ in L}),K.shape(sorted({w for w,_ in L})))}; bad=collections.Counter(); show={}; inside=collections.Counter()
        rows=[w[:i]+'\x1b[7m'+w[i:]+'\x1b[0mX' for w,i in L]
        for (w,i),raw,r in zip(L,rows,K.shape(rows)):
            text=w+'X'; g,c,pos,end,sums,u=K.layout(text,r); g0,_,p0,_,_,_=base[w]; C=K.cell; tot=sum(u); err=None
            if [x[1] for x in g[:len(g0)]]!=[x[1] for x in g0]: err='other glyphs than without colour'
            elif any(abs(a-b)>1 for a,b in zip(pos,p0)): err='letters move'
            elif abs(end-tot*C)>2: err='row ends elsewhere'
            elif abs(sum(sums)-tot*C)>18: err='boxes add up to %.2f of %d columns'%(sum(sums)/C,tot)
            else:
                # Every character begins its own box. Only where a sign with a column stands right behind the letter (কি, কো, কা, কে) the whole syllable is one box: limit 3
                lo=len(w[:i].encode('utf-16-le'))//2; own=[x[2] for x,n in zip(g,c) if n and (not x[0] or x[1] not in K.kind or K.kind[x[1]][0] in('owner','single','jump'))]; edge=lo       # (digits have no entry in the map)
                if u[lo] and lo not in own:
                    edge=max([x for x in own if x<lo] or [0]); j=edge+1+(text[edge:edge+2] in('ড\u09bc','ঢ\u09bc','য\u09bc'))
                    if not u[j]: err='no highlight can begin in the middle of a conjunct'
                first=sum(sums[q] for q in range(len(sums)) if any(x[4]==q and x[2]<lo for x in g)); want=sum(u[:edge]); inside[edge!=lo]+=1
                if u[lo] and abs(first-want*C)>18: err='highlight begins at %.2f instead of %d'%(first/C,want)
            if err: bad[err.split(' at ')[0]]+=1; show.setdefault(err.split(' at ')[0],[]).append((raw.replace('\x1b','^'),err))
        print('=== colours: %d strings, %d highlights begin on their character, %d take the letter in front of a vowel sign along'%(len(L),inside[False],inside[True])); print('\n'.join('FAIL %s: %d'%q for q in bad.items()) or 'ALL PASS')
        for k,v in show.items():
            for x in v[:4]: print('     ',x)
