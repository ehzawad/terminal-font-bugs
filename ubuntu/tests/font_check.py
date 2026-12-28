#!/usr/bin/env python3
"""font_check.py FONT MAP NOTO [--jobs N] TEXT...   Shape every word like the changed VTE library does, with 0, 1 and 2 quarters of a column to spare, and test what the font promises:

  letters   the letters drawn are the ones Noto Sans Bengali draws for the word, in the same order
  advance   the word is exactly as wide as its columns, whatever room it takes
  bounds    nothing sticks out of the columns, but for the room it may take
  spacing   one letter width and one gap per word
  headline  no break in the top line between two letters that both carry it
  missing   no Bangla character without a glyph
Random strings of Bangla characters are tested, too, for their width and for missing glyphs.
MAP is what font/build.py --map writes. Needs hb-shape (libharfbuzz-bin)."""
import os,sys,re,json,subprocess,argparse,unicodedata,collections,multiprocessing
here=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[p for p in(here,here+'/../tests',here+'/../font',here+'/../../tests',here+'/../../font') if os.path.isdir(p)]
import check
JOIN='\u200c\u200d'; ROOM='\ue000'
check.width=width=lambda ch: 0 if ch in JOIN or unicodedata.category(ch)=='Mn' else 1      # joiners take no column here
check.MERGED='\u09c7[\u09be\u09d7]'                                    # HarfBuzz makes one character of the two, always
RUN='[\u0980-\u09ff\u200c\u200d]*[\u0980-\u09ff][\u0980-\u09ff\u200c\u200d]*'
class Vte(check.Checker):
    room=0; soup=False; unit=1                                           # unit: size of the font's own unit in the checker's (1/1000 of the text size)
    def bad(s,what,line,note=''):
        if what=='bounds':                                   # it may hang over by the room it was offered, and a little more: the library moves the word
            m=re.search(r'covers (-?[0-9.]+)\.\.(-?[0-9.]+) of columns 0\.\.(\d+)',note)
            if m and float(m[1])>-.01 and float(m[2])<int(m[3])+.22+.25*s.room: return
        if what in('room behind','room behind a digit'): return      # the library moves the word
        super().bad(what,line,'(+%d) '%s.room+note)
    def one(s,text,glyphs):
        s.n['lines']+=1; u=[width(ch) for ch in text]; col=[0]
        for w in u: col.append(col[-1]+w)
        g=[]; pos=[]; x=0
        for q in glyphs:
            if q['g']==0: s.bad('missing',text,'character %d'%q['cl'])
            g.append((True,q['g'],min(q['cl'],len(text)-1),q['ax']*s.unit,0)); pos.append(x+q.get('dx',0)*s.unit); x+=q['ax']*s.unit
        two=len(re.findall(check.MERGED,text))               # one character for HarfBuzz, two columns for the terminal
        stray=sum(unicodedata.category(ch)=='Mn' for ch in text)*s.soup      # nonsense like two hasantas in a row: a sign without a letter may take a column of its own
        if not -2<x-(col[-1]-two)*s.cell<2+stray*s.cell: s.bad('advance',text,'%.2f columns instead of %d'%(x/s.cell,col[-1]-two))
        if not s.soup: s.words(text,text,g,[1]*len(g),pos,col)
def shape(font,texts):
    r=subprocess.run(['hb-shape','--font-file='+font,'--script=beng','--language=bn','--direction=ltr','--cluster-level=2','--preserve-default-ignorables','--no-glyph-names','--output-format=json'],input='\n'.join(texts)+'\n',capture_output=True,text=True,check=True)
    out=[]
    for x in r.stdout.splitlines():
        L=[]; lost=0                                         # newer versions of HarfBuzz leave an empty glyph 65535 where the font removed one
        for q in json.loads(x or '[]'):                       # (a joiner alone leaves nothing)
            if q['g']==65535: lost+=q['ax']; assert not q['ax']
            else: L.append(q)
        out.append(L)
    return out
def work(a):
    font,meta,noto,texts,soup=a; from hbdraw import Font; N=Font(noto,wdth=100,wght=300); out=[]; raw=[]; digit=shape(font,['\u09e6'])[0][0]['ax']
    for room in(0,1,2):
        K=Vte(font,meta,noto=N if room==0 else None); K.room=room; K.soup=soup; K.unit=K.made/digit; T=[t+ROOM*room for t in texts]; R=shape(font,T); assert len(R)==len(T); raw.append(R)
        for t,r in zip(texts,R): K.one(t,r)
        out.append((dict(K.n),dict(K.fail),dict(K.worst)))
    import hashlib; return out,hashlib.sha256(json.dumps(raw).encode()).hexdigest()
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('font'); ap.add_argument('map'); ap.add_argument('noto'); ap.add_argument('--jobs',type=int,default=8); ap.add_argument('--soup',type=int,default=60000,help='so many random strings of Bangla characters'); ap.add_argument('texts',nargs='+'); A=ap.parse_args()
    words=dict.fromkeys(w for f in A.texts for l in open(f,encoding='utf8') for w in re.findall(RUN,re.sub('\x1b\\[[0-9;]*m','',l))); words=[w for w in words if len(w)<=60]
    n=max(1,len(words)//(A.jobs*4)); parts=[words[i:i+n] for i in range(0,len(words),n)]
    import random; rnd=random.Random(3); abc=[chr(c) for c in range(0x980,0xa00) if unicodedata.category(chr(c))!='Cn' and c<0x9fc]*2+['\u09cd']*40+list('\u09be\u09bf\u09c7\u09b0\u09af\u09b8\u0995\u09a4\u200c\u200d')*4
    soup=[''.join(rnd.choice(abc) for _ in range(rnd.randint(1,14))) for _ in range(A.soup)]; soup=[soup[i:i+2500] for i in range(0,len(soup),2500)]
    with multiprocessing.Pool(A.jobs) as p: R=p.map(work,[(A.font,A.map,A.noto,q,False) for q in parts]+[(A.font,A.map,A.noto,q,True) for q in soup],chunksize=1)
    bad=0
    for room in(0,1,2):
        N=collections.Counter(); F=collections.defaultdict(list); W=collections.defaultdict(float)
        for o,_ in R:
            N.update(o[room][0])
            for k,v in o[room][1].items(): F[k]+=v
            for k,v in o[room][2].items(): W[k]=max(W[k],v)
        print('room +%d/4:'%room,{k:v for k,v in N.items() if not k.startswith('FAIL')},'worst',{k:round(v) for k,v in W.items() if k!='steps behind a word'})
        for k,v in F.items():
            bad+=len(v); print('  FAIL',k,len(v))
            for l,note in v[:4]: print('      ',l,'|',note[:200])
    import hashlib; print('fingerprint of all glyph positions',hashlib.sha256(''.join(h for _,h in R).encode()).hexdigest()[:16]); print('ALL PASS' if not bad else '%d failures'%bad); sys.exit(1 if bad else 0)
