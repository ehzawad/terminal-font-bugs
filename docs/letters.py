#!/usr/bin/env python3
"""Write letters.js: the letters of index.html and their places, before the fix and after it.

    git show origin/ubuntu:font/BanglaTerminal-Regular.ttf > ubuntu.ttf
    docs/letters.py ubuntu.ttf

Run it again when one of the two fonts has changed. Like font/build.py it needs macOS, HarfBuzz (brew install harfbuzz) and the
variable Noto Sans Bengali font in ~/Library/Fonts. All numbers are thousandths of the text size in macOS Terminal."""
import sys,os,json,subprocess,tempfile,unicodedata; HERE=os.path.dirname(os.path.abspath(__file__)); FONTS=os.path.join(HERE,'../font'); sys.path.insert(0,FONTS)
import ctypes as CT; from hbdraw import Font,hb,P as PTR,U
if len(sys.argv)!=2: sys.exit(__doc__)
NOTO=os.path.expanduser('~/Library/Fonts/NotoSansBengali[wdth,wght].ttf'); MAC=FONTS+'/BanglaTerminal-Light.ttf'; UB=sys.argv[1]
C=618.164; UBCOL=560                          # width of a column: SF Mono in Terminal, Ubuntu Sans Mono in Ubuntu's terminal
WORDS='ভালোবাসি বাংলাদেশ বিজ্ঞান আমার কে'.split(); LINE=['আমার সোনার বাংলা','আমি তোমায় ভালোবাসি']
light,regular=Font(NOTO,wght=300,wdth=100),Font(NOTO,wght=400,wdth=100); macf,ubf=Font(MAC),Font(UB)
def w(u): return 0 if unicodedata.category(u)=='Mn' else 1
SHAPES={}; ORDER=[]
def outline(font,gid): return [c for c in font.glyph(gid) if len({(s[-2],s[-1]) for s in c})>1]      # without the single points that BanglaTerminal-Regular has beside its letters: they tell the drawing library how much room to keep, and nobody sees them
def shape_id(font,gid,scale=1.0,tag=''):
    k=(tag,gid)
    if k not in SHAPES:
        d=''
        for c in outline(font,gid):
            for s in c: d+=s[0]+' '.join(('%d'%round(v*scale*(1 if i%2==0 else -1))) for i,v in enumerate(s[1:]))
            d+='Z'
        SHAPES[k]=(len(ORDER),d); ORDER.append(d)
    return SHAPES[k][0]
TOOL=tempfile.TemporaryDirectory(); subprocess.run(['swiftc','-suppress-warnings',HERE+'/pieces.swift','-o',TOOL.name+'/pieces'],check=True)
def pieces(font,text): return json.loads(subprocess.run([TOOL.name+'/pieces',*font],input=text+'\n',stdout=subprocess.PIPE,text=True,check=True).stdout)
def terminal(p,t):
    """macOS Terminal's own arithmetic (tests/picture.swift): place and number of columns of every piece"""
    n=len(p); cells=[]
    for i in range(n):
        s=p[i][2]; e=p[i+1][2] if i+1<n else len(t); cells.append(0 if s>=e else sum(w(c) for c in t[s:e]))
    adv=[q[3] for q in p]; rem=0.0
    for i in range(n-1):
        c=cells[i]
        if cells[i+1]!=0: adv[i]=C*c if c else rem
        else: rem=C*c-adv[i] if c else rem-adv[i]
    x=0.0; pos=[]
    for a in adv: pos.append(x); x+=a
    return pos,cells
def ink(font,gid):
    xs=[v for c in outline(font,gid) for s in c for v in s[1::2]]; return (min(xs),max(xs)) if xs else None
def units(t):
    """a letter with the vowel signs behind it, as VTE draws it: [(first column, columns, text)]"""
    out=[]; col=0
    for ch in t:
        if out and unicodedata.category(ch) in('Mn','Mc'): out[-1][2]+=ch; out[-1][1]+=w(ch)
        else: out.append([col,1,ch])
        col+=w(ch)
    return out
hb.hb_font_get_nominal_glyph.argtypes=[PTR,CT.c_uint32,CT.POINTER(CT.c_uint32)]
def nominal(font,ch): g=CT.c_uint32(); assert hb.hb_font_get_nominal_glyph(font.font,ord(ch),CT.byref(g)),ch; return g.value
def box(font,gs):
    """ink box of [(glyph, x, y)]"""
    b=[]
    for g,x,y in gs:
        for c in font.glyph(g):
            for q in c: b+=[(v+x,None) if i%2==0 else (None,v+y) for i,v in enumerate(q[1:])]
    X=[p[0] for p in b if p[0] is not None]; Y=[p[1] for p in b if p[1] is not None]; return min(X),max(X),min(Y),max(Y)
def typed(t):
    """what is stored: for every column its character, with the signs that have no column of their own; [[shape, x, y]...], middle of the ink"""
    out=[]
    for ch in t:
        if out and w(ch)==0: out[-1]+=ch
        else: out.append(ch)
    r=[]
    for s in out:
        if s==' ': r.append(None); continue
        if len(s)==1: gs=[(nominal(light,s),0,0)]
        else:
            gs=[]; x=0
            for gid,_,xa,ya,xo,yo in light.shape(s):
                if ink(light,gid): gs.append((gid,x+xo,yo))
                x+=xa
        b=box(light,gs); r.append({'g':[[shape_id(light,g,1,'L'),round(x),-round(y)] for g,x,y in gs],'m':[round((b[0]+b[1])/2),-round((b[2]+b[3])/2)],'s':s})
    return r
def filler(d): return d.count('M')==d.count('Z') and all(len(k.replace('L','M').split('M'))<=6 and 'Q' not in k for k in d.split('Z') if k)
def figure(t):
    cols=[]; x=0
    for ch in t: cols.append([ch,x,w(ch)]); x+=w(ch)
    n=x; out={'t':t,'n':n,'c':cols}
    p=pieces([NOTO,'300'],t); pos,cells=terminal(p,t); bepos=pos; x=0.0; pr=[]; be=[]; pair=[]
    for q,b,k in zip(p,pos,cells):
        i=ink(light,q[1]) if q[0] else None; y=-round(q[5])
        if i: s=shape_id(light,q[1],1,'L'); pr.append([s,round(x+q[4]),y,q[2]]); be.append([round(b+q[4]),k]); pair.append(pair[-1] if pair and w(t[q[2]])==0 else pair[-1]+1 if pair else 0)      # a dot below stays with its letter
        x+=q[3]
    out['print']={'w':round(x),'g':pr}; out['before']=be
    a=pieces([MAC],t); pos,_=terminal(a,t); out['mac']=[[shape_id(macf,q[1],1,'M'),round(b+q[4]),-round(q[5])] for q,b in zip(a,pos) if q[0] and ink(macf,q[1])]
    k=C/UBCOL; ub=[]
    for col,m,s in units(t):
        x=0.0; g=[]
        for gid,_,xa,ya,xo,yo in regular.shape(s):
            if ink(regular,gid): g.append([shape_id(regular,gid,k,'R'),round((x+xo)*k),-round(yo*k)])
            x+=xa
        ub.append([col,m,s,round(x*k),g])
    out['ubefore']=ub
    # the changed terminal draws every word with the font of the repository and moves it by its ink, as Terminal::bangla_word and Word::align do (branch ubuntu, ubuntu/vte). typing: how much further to the right the word stands while the cursor is right behind it
    g=[]; col=0; words=t.split(' ')
    for i,word in enumerate(words):
        m=sum(map(w,word)); outer=i in(0,len(words)-1); x=0.0; items=[]
        for gid,cl,xa,_,xo,yo in ubf.shape(word+'\ue000'*(1 if outer else 2)):      # U+E000: a quarter column of the blank beside the word that it may use. The first and the last word stand on the left, so they have one such blank
            if ink(ubf,gid): items.append((gid,x+xo,yo,cl))
            x+=xa
        left=min(q[1]+ink(ubf,q[0])[0] for q in items); right=max(q[1]+ink(ubf,q[0])[1] for q in items); margin=min(max((C*m-right+left)/2,0),C/12); dx=margin-left if outer else (C*m-right-left)/2
        starts=[len(word[:at].encode()) for at,ch in enumerate(word) if at==0 or not(unicodedata.category(ch) in('Mn','Mc') or word[at-1]=='\u09cd')]      # a syllable goes on with a sign, and with a letter behind a hasanta
        syl=[[v for q in items if a<=q[3]<b for v in(q[1]+dx+ink(ubf,q[0])[0],q[1]+dx+ink(ubf,q[0])[1])] for a,b in zip(starts,starts[1:]+[1<<30])]
        edges=[round(min(syl[0]))]+[round((max(p_)+min(n_))/2) for p_,n_ in zip(syl,syl[1:])]+[round(max(syl[-1]))]
        g.append({'edges':edges,'col':col,'typing':round(C*m-margin-right-dx),'g':[[shape_id(ubf,q[0],1,'U'),round(q[1]+dx),-round(q[2])] for q in items]}); col+=m+1
    out['ubuntu']=g; out['typed']=typed(t)
    b=[box(macf,[(q[1],p,0)]) for q,p in zip(a,pos) if q[0] and ink(macf,q[1])]; out['macink']=[round(min(v[0] for v in b)),round(max(v[1] for v in b))]
    out['mac']=[m+[1] if filler(ORDER[m[0]]) else m for m in out['mac']]; assert sum(len(m)==3 for m in out['mac'])==len(set(pair)),(t,pair); out['pair']=pair
    reach=[pos_+ink(light,q[1])[1] for q,pos_ in zip(p,bepos) if q[0] and ink(light,q[1])]+[u[0]*C+u[3] for u in ub]; out['reach']=round(max(reach)/C,2); return out
def plain(s,font=light):
    x=0.0; g=[]
    for gid,_,xa,ya,xo,yo in font.shape(s):
        if ink(font,gid): g.append([shape_id(font,gid,1,'L'),round(x+xo),-round(yo)])
        x+=xa
    return {'s':s,'w':round(x),'g':g}
def sign(ch): g=nominal(light,ch); b=box(light,[(g,0,0)]); return {'s':ch,'w':round(b[1]),'g':[[shape_id(light,g,1,'L'),0,0]],'m':[round((b[0]+b[1])/2),-round((b[2]+b[3])/2)]}
E={'joint':plain('জ্ঞ'),'typed3':[sign(c) for c in 'জ্ঞ'],'wide':[plain(c) for c in 'আকর']+[dict(sign('া'),w=round(light.shape('কা')[1][2]))]}
D={'extra':E,'C':C,'words':[figure(t) for t in WORDS],'line':[figure(t) for t in LINE]}; D['shapes']=ORDER
s=json.dumps(D,ensure_ascii=False,separators=(',',':')).replace('"shapes":[','"shapes":[\n').replace('Z","M','Z",\n"M')
open(HERE+'/letters.js','w',encoding='utf8').write(f'''// Letter shapes and their places, made by a script from Noto Sans Bengali and the two fonts of the repository (SIL Open Font License).
// Unit: 1/1000 of the text size. C is the width of a column. shapes are SVG paths, every other list holds [number of a shape, x, y].
const LETTERS={s};
'''); print(len(ORDER),'shapes')
