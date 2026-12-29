#!/usr/bin/env python3
"""check.py font.ttf font.json [--points 12,17] text.txt...   Replay Terminal.app's column arithmetic on what CoreText returns and test every promise the font makes.

  grid     every character's glyph starts on that character's own column, and nothing after the word moves
  boxes    each colour run adds up to exactly its own columns (Terminal paints highlights and underlines from that sum)
  own widths  the font's own widths put everything in the same place as Terminal's columns do
  letters  the letters drawn are the ones Noto Sans Bengali itself draws for the whole word, in the same order
  spacing  one letter width and one gap per word; nothing sticks out of the word's columns, but for the 1/3 column that a tight word may take from the space in front of it
  headline no break in the top line between two letters that both carry it
  room     what a word does not use of its columns stands in front of it, so that a comma stands close behind; right behind a digit it stands at the end instead (৪র্থ). Equal gaps cannot share out every last step (1/24 column): up to 3/4 step per column stays behind
With --points the columns are as wide as Terminal makes them at these text sizes. It rounds them to whole points (cellSizeForProfile:, frinta at 0x1000678c0), so at 17 points a column is 4.7 % wider than the font's own, at 12 points 5.6 % narrower.
The top line has to hold there too. The gap behind a syllable of n columns changes by n times the difference, which no font can prevent: that is counted apart, as ROUNDED"""
import os,sys; here=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[here,here+'/../font']
import sys,json,re,subprocess,unicodedata,collections,random,bisect
ROUNDED='spacing off because Terminal rounds its column'
H,NUK,ZWJ,ZWNJ='\u09cd','\u09bc','\u200d','\u200c'
def width(ch): return 0 if unicodedata.category(ch)=='Mn' or 0x2066<=ord(ch)<=0x2069 else 1
PLAIN='[\u0964\u0965\u09e6-\u09ef\u09f2-\u09fd]'; LONGEST=24      # full stops, digits and symbols; words up to this many columns are spaced as one piece
WORD='[\u0980-\u09e3\u09f0\u09f1\u200c\u200d]+'            # digits and symbols end a word
MERGED='(?<![\u09dc\u09dd\u09df])\u09c7[\u09be\u09d7]'         # ে + া, ে + ৗ typed as two characters: macOS makes one of them before the font sees them, but not behind ড় ঢ় য় typed as one
def lowest(f,g,x):
    """lower edge of the ink of glyph g above place x"""
    v=[]
    for k in f.glyph(g):
        q=k[0][-2:]; pl=[q]
        for c in k[1:]:
            if c[0]=='Q': pl+=[tuple((1-t)**2*q[z]+2*t*(1-t)*c[1+z]+t*t*c[3+z] for z in(0,1)) for t in(.125,.25,.375,.5,.625,.75,.875,1)]
            else: pl.append(c[-2:])
            q=c[-2:]
        v+=[a[1]+(x-a[0])*(b[1]-a[1])/(b[0]-a[0]) for a,b in zip(pl,pl[1:]+pl[:1]) if (a[0]-x)*(b[0]-x)<0]
    return min(v)
def printed(f,w):
    """what print draws for word w, as Font.shape gives it. Noto Sans Bengali is the model, but for two things it does not do itself: chandrabindu typed before the vowel sign stands where it does when typed after it, and
    জ and ফ at the end of a conjunct stay joined when they carry a dot (ন্জ়, গল্ফ়): Noto sets such a pair apart, with a visible hasanta, although it joins the letters without the dot"""
    w=re.sub('\u0981([\u09be-\u09cc\u09d7])','\\1\u0981',w); apart=lambda t:f.shape('ক'+H)[-1][0] in [q[0] for q in f.shape(t)]; dots=[]
    while True:
        m=next((m for m in re.finditer('(?:[\u0995-\u09b9]\u09cd)+[জফ]\u09bc',w) if apart(m.group()) and not apart(m.group()[:-1])),None)
        if not m: break
        w=w[:m.end()-1]+w[m.end():]; dots.append((len(w[:m.start()].encode()),len(w[:m.end()-1].encode()),m.group()[:-1]))
    out=f.shape(w)
    for a,z,b in reversed(dots):
        one=[q for q in f.shape(b) if q[2]>0][-1]; g,d=[q for q in f.shape(b[-1]+NUK)][:2]; i=[i for i,q in enumerate(out) if a<=q[1]<z and q[0]==one[0]][-1]
        out.insert(i+1,(d[0],out[i][1],0,0,d[4],d[5]+min(0,lowest(f,one[0],one[2]+d[4])-lowest(f,g[0],g[2]+d[4]))))
    return out
class Checker:
    def __init__(s,font,meta,helper=None,noto=None,points=None):
        s.font=font; m=json.load(open(meta)); s.made=m['cell']; s.cell=s.column(points) if points else s.made; s.step=m['step']; s.kind={int(k):v for k,v in m['glyphs'].items()}; s.first={int(k):v for k,v in m['first'].items()}; s.meta=m; s.helper=helper or here+'/out/shape'
        s.touch={k[1]:k[5:7] if k[0]=='letter' else k[7:9] for k in s.kind.values() if k[0] in('letter','single')}      # source glyph -> does its top line reach the left, the right edge (scripts that ask by source glyph; a piece of a conjunct can differ, so the tests below take it from the glyph itself)
        s.fail=collections.defaultdict(list); s.apart={}; s.n=collections.Counter(); s.worst=collections.defaultdict(float); s.noto=noto; s.circle=noto.shape('\u25cc')[0][0] if noto else None
    def column(s,points): return round(s.made*points/1000)*1000/points      # as wide as Terminal makes it at this text size; 1000 = text size
    def shape(s,lines):
        r=subprocess.run([s.helper,s.font],input='\n'.join(lines)+'\n',capture_output=True,text=True); o=[json.loads(x) for x in r.stdout.splitlines()]; assert len(o)==len(lines),(len(o),len(lines),r.stderr[-300:]); return o
    def bad(s,what,line,note=''): s.n['FAIL '+what]+=1; s.fail[what].append((line.replace('\x1b','^'),note))
    def layout(s,text,runs):
        """Terminal 489.11, function at 0x10008acbc -> positions, per-run (start column, columns, sum)"""
        u=[]                                                 # UTF-16 units -> width (surrogate pairs count once, as 2)
        for ch in text: u+= [width(ch)] if ord(ch)<0x10000 else [2,0]
        g=[(b,i,ix,adv,r) for r,(b,gs) in enumerate(runs) for i,ix,adv in gs]; n=len(g); C=s.cell
        def cells(i):
            p=g[i][2]; q=g[i+1][2] if i+1<n else len(u); return sum(u[p:q]) if q>p else 0
        c=[cells(i) for i in range(n)]; adv=[x[3] for x in g]; sums=[0.0]*len(runs); rem=0.0
        for i in range(n-1):
            a,b=c[i],c[i+1]
            if b: adv[i]=C*a if a else rem; sums[g[i][4]]+=adv[i]
            else: rem=C*a-adv[i] if a else rem-adv[i]
        if n: adv[n-1]=C*c[n-1]; sums[g[n-1][4]]+=adv[n-1]
        x=0; pos=[]
        for a in adv: pos.append(x); x+=a
        return g,c,pos,x,sums,u
    def line(s,raw,runs,splits_inside=False):
        text=re.sub('\x1b\\[[0-9;]*m','',raw); s.n['lines']+=1
        if not text: return
        g,c,pos,end,sums,u=s.layout(text,runs); C=s.cell; col=[0]
        for w in u: col.append(col[-1]+w)
        total=col[-1]
        tail=len(u) and u[-1]==0
        if len(g) and abs(end-total*C)>2 and not tail: s.bad('grid',raw,'line ends at %.2f columns instead of %d'%(end/C,total))
        # owners sit on their own column
        for i,(b,gid,ix,adv,r) in enumerate(g):
            k=s.kind.get(gid) if b else None
            if b and k and k[0]=='work': s.bad('unfinished',raw,'glyph %d (%s) left over at character %d'%(gid,k[0],ix)); break
            own=(not b) or k is None or k[0] in('owner','single','jump')      # (a jump that has a column stands at the first character of a syllable)
            if own and c[i] and abs(pos[i]-col[ix]*C)>2: s.bad('grid',raw,'character %d sits at %.2f, its column is %d'%(ix,pos[i]/C,col[ix])); break
        # the font's own widths: programs that add them up (text being composed by an input method, printing) must get the same picture
        nat=[0.0]
        for x in g: nat.append(nat[-1]+x[3])
        i=0; foreign=False; odd=re.search(MERGED+'|(?<![\u0980-\u09ff])[\u200c\u200d]',text)      # macOS itself changes the width of these: a two-piece vowel typed as two characters, a joiner with nothing before it
        while i<len(g):
            if not g[i][0]: i+=1; continue
            j=i
            while j<len(g) and g[j][0]: j+=1
            if u[g[i][2]]==0: foreign=foreign or i>0          # begins with a sign that belongs to a character of another font
            elif not odd and s.cell==s.made:
                for q in range(i,j):
                    if s.kind.get(g[q][1],['plain'])[0] not in('letter','mark','single','gap','plain'): continue      # blank glyphs may stand anywhere
                    if abs((pos[q]-pos[i])-(nat[q]-nat[i]))>3+.1*(g[q][2]-g[i][2]): s.bad('own widths',raw,'character %d: Terminal puts it %.2f columns into the text, the font alone %.2f'%(g[q][2],(pos[q]-pos[i])/C,(nat[q]-nat[i])/C)); break
                if j<len(g) and abs((pos[j]-pos[i])-(nat[j]-nat[i]))>3+.1*(g[j-1][2]-g[i][2]): s.bad('own widths',raw,'text behind character %d stands %.2f columns off'%(g[j-1][2],((nat[j]-nat[i])-(pos[j]-pos[i]))/C))
            i=j
        u16=text.encode('utf-16-le'); foreign=foreign or any(x[0] and x[1] not in s.kind and u[x[2]]==0 and x[2]>0 and u16[2*x[2]-2:2*x[2]] in(b'\x0c\x20',b'\x0d\x20') for x in g)      # macOS deletes joiners, so a stray sign behind one cannot be helped either
        idx=[x[2] for x in g]
        if any(b<a for a,b in zip(idx,idx[1:])): s.bad('order',raw,'characters reordered')
        # colour runs: their boxes
        marks=[]; p=0
        for part in re.split('\x1b\\[[0-9;]*m',raw): marks.append((p,p+len(part.encode('utf-16-le'))//2)); p=marks[-1][1]
        spans=[q for q in marks if q[1]>q[0]]
        for lo,hi in spans:
            rs=[r for r,(b,gs) in enumerate(runs) if gs and lo<=min(x[1] for x in gs)<hi]
            if not rs: continue
            start=sum(sums[r] for r in range(rs[0])); w=sum(sums[r] for r in rs); s.n['boxes']+=1
            last=hi==len(u) and hi>0 and u[hi-1]==0          # known limit: a zero-width sign that ends the whole row
            if abs(start-col[lo]*C)>18 or abs(w-(col[hi]-col[lo])*C)>18: s.bad('box at row end' if last else 'box behind a sign on a foreign character' if foreign else 'box',raw,'characters %d-%d: box %.2f+%.2f, should be %d+%d'%(lo,hi,start/C,w/C,col[lo],col[hi]-col[lo]))
        s.words(raw,text,g,c,pos,col)
    def words(s,raw,text,g,c,pos,col):
        """group the drawn letters into words and test them"""
        C=s.cell; ST=s.step; letters=[]; lines=[]; lone=[]; own=0      # letters: [left edge, width, source glyph, width level, signs, character, length of its own bar, line reaches its left edge, right edge, column its syllable stands on]; lines: pieces of top line that are no part of a letter
        for i,(b,gid,ix,adv,r) in enumerate(g):
            if not b: continue
            k=s.kind.get(gid)
            if not k: letters.append(None); lone.append(ix); continue
            if k[0]=='letter': letters.append([pos[i],k[3]*ST,k[1],k[2],list(k[4]),ix,None,k[5],k[6],own])
            elif k[0]=='single':
                letters.append([pos[i]+round(k[5]*ST),k[3]*ST,k[1],k[2],list(k[4]),ix,k[6]*ST,k[7],k[8],col[ix]])
                if k[6]: lines.append((letters[-1][0]-k[6]*ST,letters[-1][0]+14))
            elif k[0]=='mark' and letters and letters[-1]: letters[-1][4].append(k[1])
            elif k[0]=='gap' and k[2]: lines.append((pos[i]-(k[3] if len(k)>3 else 44),pos[i]+k[1]*ST+14))
            elif k[0]=='jump':
                if c[i]: own=col[ix]                           # out of the first column of a syllable
                if len(k)>2: lines.append((pos[i]-14,pos[i]+k[2]*ST))      # back, and the line of the syllable runs on
        lines.sort(); starts=[x for x,_ in lines]; wider=C-s.made
        def closed(x0,x1):
            for a,b in lines[bisect.bisect_left(starts,x0-700):bisect.bisect_right(starts,x1)]:
                if a<=x0: x0=max(x0,b)
            return x0>=x1
        for m in re.finditer(WORD,text):
            at=len(text[:m.start()].encode('utf-16-le'))//2; to=at+len(m.group().encode('utf-16-le'))//2; L=[x for x in letters if x and at<=x[5]<to]; w=m.group()
            if not L:
                if w.strip(ZWJ+ZWNJ) and not any(at<=x<to for x in lone): s.bad('nothing drawn',raw,w)
                continue
            if re.search(MERGED,w): s.n['two-piece vowel, skipped']+=1; continue      # macOS merges it, Terminal counts two: one blank column follows
            s.n['words']+=1; s.n['letters']+=len(L)
            if s.noto and not any(at<=x<to for x in lone): s.compare(raw,w,L)
            elif s.noto: s.apart.setdefault(w,0)
            a,z=col[at]*C,col[to]*C; s.worst['sticks out left']=max(s.worst['sticks out left'],a-L[0][0]); s.worst['sticks out right']=max(s.worst['sticks out right'],L[-1][0]+L[-1][1]-z)
            out=a-3-(0 if m.start()>0 and re.match(PLAIN,text[m.start()-1]) else s.meta.get('hang',0)*ST)      # a word with little room may reach into the space in front of it, but not into a digit
            if L[0][0]<out or L[-1][0]+L[-1][1]>z+.13*C: s.bad('bounds' if L[0][0]<out or L[-1][0]+L[-1][1]-z+(col[to]-L[-1][9])*wider>.13*C else ROUNDED,raw,'%s covers %.2f..%.2f of columns 0..%d'%(w,(L[0][0]-a)/C,(L[-1][0]+L[-1][1]-a)/C,round((z-a)/C)))
            if col[to]-col[at]<=LONGEST and s.cell==s.made and unicodedata.category(w[0])=='Lo' and w[0]!=ZWJ:
                before,after=(L[0][0]-a)/ST,(z-L[-1][0]-L[-1][1])/ST; joined=m.start()>0 and re.match(PLAIN,text[m.start()-1])
                s.worst['steps behind a word']=max(s.worst['steps behind a word'],0 if joined or before>s.meta['front']-4 else after)
                if joined and before>1: s.bad('room behind a digit',raw,'%s begins %.2f columns behind it'%(w,before*ST/C))
                if not joined and after>4.6+.75*(col[to]-col[at]) and before<s.meta['front']-4: s.bad('room behind',raw,'%s: %.2f columns in front, %.2f behind'%(w,before*ST/C,after*ST/C))
            if len({x[3] for x in L})>1: s.bad('mixed widths' if len(L)<=11 else 'mixed widths (long word)',raw,w+' '+str([x[3] for x in L]))
            gaps=[]
            for p,q in zip(L,L[1:]):
                d=q[0]-p[0]-p[1]; slot=q[5]!=p[5] or q[2]==s.meta['aa'] or p[2] in s.meta['e'] or s.meta['hasanta'] in p[4]; join=p[8] and q[7]
                if not slot:
                    if abs(d)>2: s.bad('split conjunct',raw,'%s: %.0f units inside a syllable'%(w,d))
                    continue
                gaps.append((d,join,q[5]==p[5] and s.meta['hasanta'] not in p[4],d-(q[9]-p[9])*wider))
                if join and d>20 and not closed(p[0]+p[1]+10,q[0]-10): s.bad('headline',raw,'%s: gap of %.0f units without a line'%(w,d))
            for join,inside in((True,False),(False,False),(True,True),(False,True)):
                v=[d for d,j,i,_ in gaps if j==join and i==inside]; even=[d for _,j,i,d in gaps if j==join and i==inside]
                if len(v)>1:
                    e=max(v)-min(v); s.worst['uneven gaps']=max(s.worst['uneven gaps'],e); s.n['gap sets']+=1
                    if e>40: s.bad(ROUNDED if max(even)-min(even)<=40 else 'uneven' if len(L)<=11 else 'uneven (long word)',raw,'%s: gaps %s'%(w,[round(x) for x in v]))
            if gaps and min(q[0] for q in gaps)<-.14*C: s.bad('overlap' if min(q[3] for q in gaps)<-.14*C else ROUNDED,raw,'%s: gaps %s'%(w,[round(q[0]) for q in gaps]))
    def compare(s,raw,w,L):
        want=[]
        for gid,_,xa,ya,xo,yo in printed(s.noto,w):
            if gid==s.circle: continue                       # নাাা: Noto puts a dotted circle under the second া
            if xa>0 or not want: want.append([gid,[]])
            elif s.noto.glyph(gid): want[-1][1].append(gid)
        got=[[x[2],sorted(x[4])] for x in L]; want=[[a,sorted(b)] for a,b in want]; s.n['words compared']+=1
        if got!=want: s.bad('letters',raw,'%s: drew %s, Noto draws %s'%(w,got,want))
    def report(s,show=6):
        print(dict((k,v) for k,v in s.n.items() if not k.startswith('FAIL')),'worst',{k:round(v) for k,v in s.worst.items()})
        for k,v in s.fail.items():
            print('FAIL %s: %d'%(k,len(v)))
            for l,n in v[:show]: print('    ',n if len(n)<170 else n[:170]+'...','|',l[:70])
        if s.apart: print('not compared, because a sign in them belongs to no letter: %d words, %s'%(len(s.apart),' '.join(sorted(s.apart,key=lambda w:(len(w),w))[:12])))
        if not s.fail: print('ALL PASS')
        return not s.fail
def recolour(rnd,t,inside):
    """put colour changes at random places: between syllables, or anywhere"""
    cuts=[i for i in range(1,len(t)) if inside or not(width(t[i])==0 or t[i] in '\u09be\u09bf\u09c0\u09c7\u09c8\u09cb\u09cc\u09d7'+ZWJ+ZWNJ or t[i-1] in H+ZWJ or (t[i-1]==CB and t[i] in '\u09be'))]; k=min(len(cuts),rnd.randint(1,4)); o=list(t)
    for i in sorted(rnd.sample(cuts,k),reverse=True): o.insert(i,'\x1b[%dm'%rnd.choice((7,0,31)))
    return ''.join(o)
CB='\u0981'
if __name__=='__main__':
    from hbdraw import Font; import os
    pts=sys.argv.pop(sys.argv.index('--points')+1).split(',') if '--points' in sys.argv else []; a=[x for x in sys.argv[1:] if not x.startswith('--')]; noto=Font(os.path.expanduser('~/Library/Fonts/NotoSansBengali[wdth,wght].ttf'),wdth=100,wght=300); K=Checker(a[0],a[1],noto=noto); rnd=random.Random(7); L=[]
    for f in a[2:]: L+=[x for x in open(f,encoding='utf8').read().split('\n') if x.strip()]
    L=[re.sub('\x1b\\[[0-9;]*m','',x) for x in L]
    if pts:                                                  # the glyphs do not depend on the size, only the columns do
        R=K.shape(L); ok=True
        for p in pts:
            K=Checker(a[0],a[1],points=float(p)); print('=== %s points, a column is %.1f units wide (%+.1f %%)'%(p,K.cell,100*(K.cell/K.made-1)))
            for raw,r in zip(L,R): K.line(raw,r)
            ok&=K.report(3)
        sys.exit(0 if ok else 1)
    for raw,r in zip(L,K.shape(L)): K.line(raw,r)
    print('plain text:'); ok=K.report()
    K2=Checker(a[0],a[1]); M=[recolour(rnd,x,False) for x in L if len(x)>2]
    for raw,r in zip(M,K2.shape(M)): K2.line(raw,r)
    print('with colours changing between syllables:'); ok&=K2.report(); sys.exit(0 if ok else 1)
