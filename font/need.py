"""need.py [options of build.py] words.txt... : where do letters have to stand, and do they have a glyph for that place? Follows the rules of build.py in plain Python, for real words (finished, half typed, cut off by the end of a row) and for words put together
from real syllables; on their own and right behind a digit, where the room that a word does not use goes elsewhere"""
import os,sys,re,collections,random
files=[f for f in sys.argv[1:] if f.endswith('.txt')]; sys.argv=['build.py',*(a for a in sys.argv[1:] if a not in files),'x']; src=open(os.path.dirname(os.path.abspath(__file__))+'/build.py',encoding='utf8').read(); exec(compile(src[:src.index('TABLES=[]')],'b','exec'))
def split(w):
    out=[]; i=0
    while i<len(w):
        n=ROOT; best=None; j=i
        while j<len(w) and w[j] in n.kids: n=n.kids[w[j]]; j+=1; best=(j,n)
        if best and best[1].S is not None and (A.vte or len(best[1].text)>1): out.append(('S',best[1].text)); i=best[0]
        elif cm.get(ord(w[i])) in SGL: out.append(('U',w[i])); i+=1
        else: return None
    return out
STRING={v:k for k,v in S.items()}
@lru_cache(None)
def shape_of(t,x):
    """[(letter with its signs, half gaps in front of it)], columns"""
    if t=='U': return ((SGL[cm[ord(x)]][1],2),),1
    ps,_,c=STRING[NODE[x].S]; o=[]; s=0
    for i in ps:
        if i in SLOT: s=SLOT[i]
        elif i in LETTER: o.append((LETTER[i],s)); s=0
    return tuple(o),c
def places(sy,digit=False,offer=0):
    """yields (kind, characters, width level, wanted place against the syllable's own column, gap, line across the gap, place it gets), and ('run', steps, place) where the line of a syllable has to run on behind its last letter"""
    q=[(t,x)+shape_of(t,x) for t,x in sy]; cols=sum(c for *_,c in q); w12=sum(round(natural(p[0])/CELL*12) for _,_,ls,_ in q for p,_ in ls); hang=HANG if digit else 0; k,_=fit(cols,w12+hang//2,HANG+6*offer); took=0
    if offer: one,two=(fit(cols,w12,6*n)[1] for n in(1,2)); pairs=lambda x:min(3,max(0,math.ceil(x/2))); n=max(pairs(one),pairs(two-6)); took=2*n+(2*pairs(two-2*n) if offer>1 else 0)      # as pass 3 does, which has to decide about the first offer before it sees a second one
    room=24*cols-hang+took-sum(steps(p[0],k) for _,_,ls,_ in q for p,_ in ls); raw=decide(room,sum(s for _,_,ls,_ in q for _,s in ls)); d=udec(k,raw); g0=DEC[d][0]; pen=0 if digit else DEC[raw][1]; col=0; on=False; first=True; last=None
    for t,x,ls,c in q:
        if t=='S': yield 'jump',x,k,pen-24*col,0,False,pen-24*col
        for p,s in ls:
            left,right=touch(*p); gap=0
            if last and on and left and run_on(last[0],LAP if t=='S' else over(k,d)): yield 'run',run_on(last[0],LAP if t=='S' else over(k,d)),k,last[1],0,True,0
            last=None
            if not first and s: gap=g0 if s==2 else inner(g0); pen+=gap
            first=False
            if t=='U': o=pen-24*col; at=stand(x,k,o,on and left); yield 'U',x,k,o,gap,on and left,at; pen=24*col+min(o,at)
            pen+=steps(p[0],k); on=right
        last=(c,pen-24*col) if t=='S' else None; col+=c
if __name__=='__main__':
    W=sorted({m for f in files for l in open(f,encoding='utf8') for m in re.findall('[\u0980-\u09e3\u200c\u200d]+',l)}); real=[s for s in map(split,W) if s]; print(len(W),'words,',len(real),'understood; not understood:',[w for w in W if not split(w)][:12])
    typed=[s for s in map(split,sorted({w[:i] for w in W for i in range(1,len(w))}-set(W))) if s]; cut=[s for s in map(split,sorted({w[i:] for w in W for i in range(1,len(w))}-set(W))) if s]
    R=random.Random(3); starts=[s[0] for s in real]; follow=collections.defaultdict(list)
    for s in real:
        for a,b in zip(s,s[1:]): follow[a].append(b)
    fake=[]
    for _ in range(60000):
        s=[R.choice(starts)]
        while len(s)<R.choice((2,3,3,4,4,5,6,7,8,9,10,11)) and follow[s[-1]]: s.append(R.choice(follow[s[-1]]))
        fake.append(s)
    everything=collections.defaultdict(lambda:[0,0]); ends=collections.defaultdict(lambda:[999,-999]); far=[0,0]
    for name,L in(('real words',real),('beginnings of real words',typed),('ends of real words',cut),('60,000 made-up words',fake)):
        for how,digit,offer in(('',False,0),(' behind a digit',True,0),*(((' with a quarter column more',False,1),(' with two quarters more',False,2)) if A.vte else ())):
            if how and len(L)==60000: continue
            runs=collections.defaultdict(list); per=collections.defaultdict(list); jumps=[]; step=collections.Counter(); out=collections.Counter(); n=0
            for s in L:
                if sum(width(x) for _,x in s)>24: continue
                n+=1; miss=0
                for t,x,k,o,g,b,at in places(s,digit,offer):
                    if t=='jump': jumps.append(o); continue
                    if t=='run': runs[x].append(o); continue
                    per[k].append(o); miss=max(miss,abs(o-at),key=abs); step[k]+=o-at==1
                out[min(miss,3)]+=1
            print('%s%s: %d. A letter one step to the left of its place: %d words, two or more steps (out of reach): %d; syllables stand %d ... %d steps from their column'%(name,how,n,out[1],out[2]+out[3],min(jumps),max(jumps))); far=[min(far[0],min(jumps)),max(far[1],max(jumps))]
            if runs: print('  the line runs on: '+'; '.join('%d steps %d x, ends at %d ... %d, outside RUNS %d'%(x,len(v),min(v),max(v),sum(not(x in RUNS and RUNS[x][0]<=e<=RUNS[x][1]) for e in v)) for x,v in sorted(runs.items())))
            for x,v in runs.items(): ends[x]=[min(ends[x][0],*v),max(ends[x][1],*v)]
            for k in sorted(per):
                v=sorted(per[k]); m=len(v); everything[k]=[min(everything[k][0],v[0]),max(everything[k][1],v[-1])]
                print('  width %.3f: %6d letters, %4d ... %3d, 0.1%% %4d, 1%% %4d, 99%% %3d, 99.9%% %3d, outside REACH %d, one step off %d'%(LEV[k],m,v[0],v[-1],v[m//1000],v[m//100],v[-m//100],v[-max(1,m//1000)],sum(not REACH[k][0]<=o<=REACH[k][1] for o in v),step[k]))
    print('all together: syllables %d ... %d; REACH %s; RUNS %s'%(*far,[tuple(everything[k]) for k in sorted(everything)],{x:tuple(v) for x,v in sorted(ends.items())}))
