"""A small, dependency-free TrueType compiler: quadratic outlines + cmap + layout tables."""
import hashlib,struct
from collections import defaultdict
def _pad(b): return b+b'\0'*(-len(b)%4)
def _sum(b):
    b=_pad(b); return sum(struct.unpack('>%dI'%(len(b)//4),b))&0xffffffff
def to_points(contours):
    """[('M',x,y),('L',x,y),('Q',cx,cy,x,y)...] -> [[(x,y,on)...]...] with integer coordinates"""
    out=[]
    for k in contours:
        p=[]
        for c in k:
            if c[0]=='Q': p.append((round(c[1]),round(c[2]),0)); p.append((round(c[3]),round(c[4]),1))
            else: p.append((round(c[1]),round(c[2]),1))
        if len(p)>1 and p[0]==p[-1]: p.pop()
        q=[]
        for i,a in enumerate(p):       # drop duplicate on-curve points and exact implied midpoints
            b=p[i-1]; n=p[(i+1)%len(p)]
            if a[2] and b[2] and a[:2]==b[:2] and len(p)>3: continue
            if a[2] and not b[2] and not n[2] and 2*a[0]==b[0]+n[0] and 2*a[1]==b[1]+n[1]: continue
            q.append(a)
        if len(q)>=3 or len(k)==1: out.append(q)      # (a single point draws nothing, but it counts for the size of the glyph)
    return out
def glyf_simple(pts):
    if not pts: return b'',(0,0,0,0),0,0
    xs=[p[0] for k in pts for p in k]; ys=[p[1] for k in pts for p in k]; bb=(min(xs),min(ys),max(xs),max(ys))
    r=struct.pack('>hhhhh',len(pts),*bb); e=-1
    for k in pts: e+=len(k); r+=struct.pack('>H',e)
    r+=struct.pack('>H',0); fl=[];X=b'';Y=b'';lx=ly=0;first=True
    for k in pts:
        for x,y,on in k:
            f=1 if on else 0
            if first: f|=0x40; first=False      # OVERLAP_SIMPLE
            dx,dy=x-lx,y-ly;lx,ly=x,y
            if dx==0:f|=0x10
            elif -256<dx<256: f|=2|(0x10 if dx>0 else 0); X+=bytes([abs(dx)])
            else: X+=struct.pack('>h',dx)
            if dy==0:f|=0x20
            elif -256<dy<256: f|=4|(0x20 if dy>0 else 0); Y+=bytes([abs(dy)])
            else: Y+=struct.pack('>h',dy)
            fl.append(f)
    F=b'';i=0
    while i<len(fl):
        j=i
        while j+1<len(fl) and fl[j+1]==fl[i] and j-i<255:j+=1
        if j-i>=2:F+=bytes([fl[i]|8,j-i]);i=j+1
        else:F+=bytes([fl[i]]);i+=1
    return _pad(r+F+X+Y),bb,len(xs),len(pts)
def coverage(g):
    g=sorted(g); return struct.pack('>HH',1,len(g))+b''.join(struct.pack('>H',x) for x in g)
def lig_subtables(ligs,limit=40000):
    """ligs: {(g1,g2,...):lig}. Longest match first for every first glyph. A set too big for 16-bit offsets is cut into
    consecutive subtables, which are tried in order, so longest-first still holds."""
    sets=defaultdict(list)
    for seq,l in ligs.items(): sets[seq[0]].append((seq[1:],l))
    def blob(v):
        body=b'';off=[]
        for comps,l in v: off.append(2+2*len(v)+len(body)); body+=struct.pack('>HH',l,len(comps)+1)+b''.join(struct.pack('>H',c) for c in comps)
        if off[-1]>65535: raise ValueError('ligature set too large')
        return struct.pack('>H',len(v))+b''.join(struct.pack('>H',o) for o in off)+body
    pieces=[]
    for g in sorted(sets):
        v=sorted(sets[g],key=lambda t:(-len(t[0]),t[0])); cur=[];size=0
        for r in v:
            need=6+2*len(r[0])
            if cur and size+need>limit: pieces.append((g,blob(cur))); cur=[];size=0
            cur.append(r); size+=need
        pieces.append((g,blob(cur)))
    groups=[];size=0
    for g,b in pieces:
        if not groups or size+len(b)>limit or groups[-1][-1][0]==g: groups.append([]);size=0
        groups[-1].append((g,b));size+=len(b)
    out=[]
    for gr in groups:
        cov=coverage([g for g,_ in gr]);base=6+2*len(gr);o=base+len(cov);offs=[];body=b''
        for _,b in gr: offs.append(o+len(body)); body+=b
        if max(offs)>65535: raise ValueError('subtable too large')
        out.append(struct.pack('>HHH',1,base,len(gr))+b''.join(struct.pack('>H',x) for x in offs)+cov+body)
    return out
def gsub(stages,scripts=('DFLT',),features=('ccmp',)):
    """stages: list of {(g1,g2,...):lig}; each becomes one lookup, applied in order. Extension lookups keep offsets small."""
    lookups=[]
    for ligs in stages:
        subs=lig_subtables(ligs); lk=struct.pack('>HHH',7,0,len(subs)); hdr=len(lk)+2*len(subs); ext=b'';o=[]
        for i,s in enumerate(subs): o.append(hdr+8*i); ext+=struct.pack('>HHI',1,4,0)
        lookups.append([lk+b''.join(struct.pack('>H',x) for x in o),subs])
    n=len(lookups); pos=2+2*n; offs=[]; sizes=[]
    for h,subs in lookups: offs.append(pos); pos+=len(h)+8*len(subs)
    data=pos; blob=b''; ll=struct.pack('>H',n)+b''.join(struct.pack('>H',o) for o in offs)
    for (h,subs),o in zip(lookups,offs):
        ll+=h
        for i,s in enumerate(subs):
            at=o+len(h)+8*i; ll+=struct.pack('>HHI',1,4,data+len(blob)-at); blob+=_pad(s)
    ll+=blob; features=sorted(features)
    ft=struct.pack('>HH',0,n)+b''.join(struct.pack('>H',i) for i in range(n)); fl=struct.pack('>H',len(features)); fo=2+6*len(features)
    for i,f in enumerate(features): fl+=struct.pack('>4sH',f.encode(),fo+i*len(ft))
    fl+=ft*len(features)
    ls=struct.pack('>HHH',0,0xffff,len(features))+b''.join(struct.pack('>H',i) for i in range(len(features)))
    sc=struct.pack('>HH',4,0)+ls; scripts=sorted(scripts); sl=struct.pack('>H',len(scripts)); so=2+6*len(scripts)
    for i,s in enumerate(scripts): sl+=struct.pack('>4sH',s.encode(),so+i*len(sc))
    sl+=sc*len(scripts)
    return struct.pack('>HHHHH',1,0,10,10+len(sl),10+len(sl)+len(fl))+sl+fl+ll
def cmap(m):
    it=sorted(m.items()); seg=[]
    for c,g in it:
        if c>0xfffe: raise ValueError('only the Basic Multilingual Plane is supported')
        if seg and c==seg[-1][1]+1 and g-c==seg[-1][2]: seg[-1][1]=c
        else: seg.append([c,c,g-c])
    seg.append([0xffff,0xffff,1]); n=len(seg); e=0
    while 2**(e+1)<=n:e+=1
    f4=struct.pack('>HHHH',n*2,2*2**e,e,2*n-2*2**e)+b''.join(struct.pack('>H',s[1]) for s in seg)+b'\0\0'+b''.join(struct.pack('>H',s[0]) for s in seg)+b''.join(struct.pack('>H',s[2]&0xffff) for s in seg)+b'\0\0'*n
    f4=struct.pack('>HHH',4,len(f4)+6,0)+f4
    return struct.pack('>HHHHIHHI',0,2,0,3,20,3,1,20)+f4
def name(d):
    it=sorted(d.items()); s=b'';r=b''
    for i,v in it:
        e=v.encode('utf-16-be'); r+=struct.pack('>HHHHHH',3,1,0x409,i,len(e),len(s)); s+=e
    return struct.pack('>HHH',0,len(it),6+len(r))+r+s
def compile_glyph(contours): return glyf_simple(to_points(contours))
def composite(parts,done):
    """parts: [(glyph id, dx, dy)] placed copies of simple glyphs already compiled in `done` (id -> compile_glyph result)"""
    parts=[p for p in parts if done[p[0]][0]]
    if not parts: return b'',(0,0,0,0),0,0
    bb=[(done[g][1][0]+dx,done[g][1][1]+dy,done[g][1][2]+dx,done[g][1][3]+dy) for g,dx,dy in parts]
    b=(min(x[0] for x in bb),min(x[1] for x in bb),max(x[2] for x in bb),max(x[3] for x in bb)); r=struct.pack('>hhhhh',-1,*b)
    for i,(g,dx,dy) in enumerate(parts): r+=struct.pack('>HHhh',0x0003|(0x0400 if i==0 else 0)|(0x20 if i+1<len(parts) else 0),g,dx,dy)
    return _pad(r),b,sum(done[p[0]][2] for p in parts),sum(done[p[0]][3] for p in parts),len(parts)
def classes(m):
    """ClassDef format 2: {glyph: class} as ranges"""
    seg=[]
    for g,c in sorted(m.items()):
        if seg and g==seg[-1][1]+1 and c==seg[-1][2]: seg[-1][1]=g
        else: seg.append([g,g,c])
    return struct.pack('>HH',2,len(seg))+b''.join(struct.pack('>HHH',*x) for x in seg)
def ranges(gs):
    """Coverage format 2"""
    seg=[]
    for i,g in enumerate(sorted(gs)):
        if seg and g==seg[-1][1]+1: seg[-1][1]=g
        else: seg.append([g,g,i])
    return struct.pack('>HH',2,len(seg))+b''.join(struct.pack('>HHH',*x) for x in seg)
def pairs(width,second,unit):
    """width: {glyph: columns}. A glyph with a glyph of `second` behind it gives up its width. The second glyph is not touched (a value for it would make the engine skip the next pair)"""
    n=max(width.values())+1; rec=b''.join(struct.pack('>hh',0,-c*unit) for c in range(n)); cov=ranges(width); a=classes(width); b=classes({g:1 for g in second}); o=16+len(rec)
    assert o+len(cov)+len(a)<65536; return struct.pack('>HHHHHHHH',2,o,4,0,o+len(cov),o+len(cov)+len(a),n,2)+rec+cov+a+b
def gdef(n):
    """call all n glyphs base glyphs. Without this, Core Text takes the width away from every combining sign as soon as a font has a GPOS table"""
    return struct.pack('>HHHHHH',1,0,12,0,0,0)+struct.pack('>HHHHH',2,1,0,n-1,1)
def gpos(adv,follow=(),features=('dist','kern'),scripts=('DFLT',)):
    """adv: {glyph: change of its advance}; the way to give a glyph a negative advance. follow: arguments for pairs()"""
    g=sorted(adv); st=struct.pack('>HHHH',2,8+2*len(g),4,len(g))+b''.join(struct.pack('>h',adv[x]) for x in g)+coverage(g)
    lk=[struct.pack('>HHHH',1,0,1,8)+st]+[struct.pack('>HHHHHHI',9,0,1,8,1,2,8)+pairs(*f) for f in follow]; o=2+2*len(lk); ll=struct.pack('>H',len(lk)); body=b''
    for x in lk: ll+=struct.pack('>H',o+len(body)); body+=x
    assert o+len(body)-len(lk[-1])<65536; ll+=body; ft=struct.pack('>HH',0,len(lk))+b''.join(struct.pack('>H',i) for i in range(len(lk))); features=sorted(features)
    fl=struct.pack('>H',len(features))+b''.join(struct.pack('>4sH',f.encode(),2+6*len(features)) for f in features)+ft
    sc=struct.pack('>HH',4,0)+struct.pack('>HHH',0,0xffff,len(features))+b''.join(struct.pack('>H',i) for i in range(len(features)))
    sl=struct.pack('>H',len(scripts))+b''.join(struct.pack('>4sH',x.encode(),2+6*len(scripts)) for x in sorted(scripts))+sc
    return struct.pack('>HHHHH',1,0,10,10+len(sl),10+len(sl)+len(fl))+sl+fl+ll
def build(path,glyphs,cmap_,ligs,names,asc,desc,weight=400,bold=False,upem=1000,avg=600,scripts=('DFLT',),features=('ccmp',),revision=1.0,ulines=(-100,50),heights=(500,700),tables=None):
    """glyphs: [(advance, compile_glyph(contours))], glyph 0 = .notdef. '{id}' in a name becomes eight digits that stand for the contents of the font"""
    loca=[0];gl=[];mp=mc=cp=cc=ce=0;hm=b'';X0=Y0=99999;X1=Y1=-99999;aw=0;off=0;rsb=32767
    for adv,k in glyphs:
        b,bb,np,nc=k[:4]; gl.append(b);off+=len(b);loca.append(off);hm+=struct.pack('>Hh',round(adv),bb[0]);aw=max(aw,round(adv));
        if len(k)>4: cp=max(cp,np);cc=max(cc,nc);ce=max(ce,k[4])
        else: mp=max(mp,np);mc=max(mc,nc)
        if b:rsb=min(rsb,round(adv)-bb[2]);X0=min(X0,bb[0]);Y0=min(Y0,bb[1]);X1=max(X1,bb[2]);Y1=max(Y1,bb[3])
    n=len(glyphs); assert n<65535
    T={}
    T['head']=struct.pack('>IIIIHHQQhhhhHHhhh',0x10000,int(revision*65536),0,0x5F0F3CF5,3,upem,3881606400,3881606400,X0,Y0,X1,Y1,1 if bold else 0,6,2,1,0)
    T['hhea']=struct.pack('>IhhhHhhhhhhhhhhhH',0x10000,asc,desc,0,aw,X0,rsb,X1,1,0,0,0,0,0,0,0,n)
    T['maxp']=struct.pack('>IHHHHHHHHHHHHHH',0x10000,n,mp,mc,cp,cc,2,0,0,0,0,0,0,ce,1 if ce else 0)
    cps=sorted(cmap_)
    T['OS/2']=struct.pack('>HhHHHhhhhhhhhhhh10sIIII4sHHHhhhHHIIhhHHH',4,avg,weight,5,0,upem*13//20,upem*3//5,0,upem//13,upem*13//20,upem*3//5,0,upem*7//20,50,250,0,bytes([2,0,5,3,0,0,0,0,0,0]),1<<16,0,0,0,b'BNGT',(0x20 if bold else 0x40)|0x80,min(cps),min(0xffff,max(cps)),asc,desc,0,asc,-desc,1,0,*heights,0,32,max(len(q) for st in ligs for q in st) if ligs else 1)
    T['hmtx']=hm; T['cmap']=cmap(cmap_); T['loca']=b''.join(struct.pack('>I',o) for o in loca); T['glyf']=b''.join(gl)
    T['post']=struct.pack('>IIhhIIIII',0x30000,0,ulines[0],ulines[1],0,0,0,0,0); T['GSUB']=gsub(ligs,scripts,features) if ligs else None
    T.update(tables or {}); T={k:v for k,v in T.items() if v is not None}; ident=hashlib.sha256(b''.join(T[k] for k in sorted(T))).hexdigest()[:8]
    T['name']=name({k:v.replace('{id}',ident) for k,v in names.items()}); t=sorted(T); e=0
    while 2**(e+1)<=len(t):e+=1
    h=struct.pack('>IHHHH',0x10000,len(t),16*2**e,e,16*len(t)-16*2**e); o=12+16*len(t);body=b''
    for k in t: h+=struct.pack('>4sIII',k.encode(),_sum(T[k]),o+len(body),len(T[k])); body+=_pad(T[k])
    f=bytearray(h+body); adj=(0xB1B0AFBA-_sum(bytes(f)))&0xffffffff
    i=t.index('head'); ho=struct.unpack_from('>I',f,12+16*i+8)[0]; struct.pack_into('>I',f,ho+8,adj); open(path,'wb').write(f)
    return dict(glyphs=n,ligatures=sum(map(len,ligs)),bytes=len(f))
