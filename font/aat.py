"""Writers for Apple Advanced Typography tables: morx (state machines over glyphs) and kerx (advance changes)."""
import struct
def _pad(b): return b+b'\0'*(-len(b)%4)
def lookup(m,fill=None):
    """glyph -> uint16 lookup table: format 8 (array) where that is possible, else the smaller of formats 2 (ranges) and 6 (sorted pairs). An array covers every
    glyph between its first and last, so `fill` says what the glyphs in between, which are not in m, stand for. CoreText takes the longer to find a glyph the
    longer a list is (bench.swift: 3 of 5 ms per row went into that), so only short ones stay lists."""
    if not m: m={0xfffe:0}
    it=sorted(m.items()); seg=[]
    for g,v in it:
        if seg and g==seg[-1][1]+1 and v==seg[-1][2]: seg[-1][1]=g
        else: seg.append([g,g,v])
    def bs(unit,n):
        e=0
        while 2**(e+1)<=n:e+=1
        return struct.pack('>HHHHH',unit,n,unit*2**e,e,unit*(n-2**e))
    lo,hi=it[0][0],it[-1][0]; big=1<<30; s2=12+6*len(seg)+6; s6=12+4*len(it)+4; s8=6+2*(hi-lo+1)
    if 6*len(seg)>65535: s2=big
    if 4*len(it)>65535: s6=big
    if fill is None and len(it)<hi-lo+1: s8=big
    if min(s2,s6,s8)==big: raise ValueError('lookup too large')
    if s8<=min(s2,s6) or s8<big and min(len(seg),len(it))>12: return struct.pack('>HHH',8,lo,hi-lo+1)+b''.join(struct.pack('>H',m[g] if g in m else fill(g)) for g in range(lo,hi+1))
    if s2<=s6: return struct.pack('>H',2)+bs(6,len(seg))+b''.join(struct.pack('>HHH',b,a,v) for a,b,v in seg)+struct.pack('>HHH',0xffff,0xffff,0)
    return struct.pack('>H',6)+bs(4,len(it))+b''.join(struct.pack('>HH',g,v) for g,v in it)+struct.pack('>HH',0xffff,0)
EOT,OOB,DEL,EOL=0,1,2,3        # fixed classes; user classes start at 4
def machine(ncls,classes,rows,fmt,extra=()):
    """rows: list (one per state) of {class: entry tuple}; missing -> entry 'default' in rows[state][None]. Returns the state table with extra blocks."""
    ent={};order=[];arr=[]
    for r in rows:
        d=r[None]
        for c in range(ncls):
            e=r.get(c,d)
            if e not in ent: ent[e]=len(order); order.append(e)
            arr.append(ent[e])
    if len(order)>65535: raise ValueError('too many entries: %d for %d classes'%(len(order),ncls))
    ct=_pad(lookup(classes,lambda g:OOB)); hdr=16+4*len(extra); sa=hdr+len(ct); st=_pad(struct.pack('>%dH'%len(arr),*arr)); et=sa+len(st); eb=_pad(b''.join(struct.pack(fmt,*e) for e in order)); o=et+len(eb); xo=[];xb=b''
    for x in extra: xo.append(o+len(xb)); xb+=_pad(x)
    return struct.pack('>IIII',ncls,hdr,sa,et)+b''.join(struct.pack('>I',v) for v in xo)+ct+st+eb+xb
SETMARK,STAY=0x8000,0x4000
def contextual(ncls,classes,rows,subs):
    """entry = (newState, flags, markSub or 0xffff, curSub or 0xffff); subs = [{glyph:glyph}]"""
    off=b'';body=b'';base=4*len(subs)
    for s in subs: off+=struct.pack('>I',base+len(body)); body+=_pad(lookup(s,lambda g:g))
    return 1,machine(ncls,classes,rows,'>HHHH',(off+body,))
def noncontextual(m): return 4,lookup(m,lambda g:g)
def ligature(ncls,classes,rows,actions,comps,ligs):
    """entry = (newState, flags 0x8000 push 0x4000 stay 0x2000 act, action index)"""
    return 2,machine(ncls,classes,rows,'>HHH',(b''.join(struct.pack('>I',a) for a in actions),b''.join(struct.pack('>H',c) for c in comps),b''.join(struct.pack('>H',g) for g in ligs)))
def insertion(ncls,classes,rows,glyphs):
    """entry = (newState, flags, current insert index, marked insert index)"""
    return 5,machine(ncls,classes,rows,'>HHHH',(b''.join(struct.pack('>H',g) for g in glyphs),))
def morx(subtables):
    """subtables: [((type,data), descending)]"""
    b=b''
    for (t,d),desc in subtables: d=_pad(d); b+=struct.pack('>III',12+len(d),0x20000000|(0x40000000 if desc else 0)|t,1)+d
    feat=struct.pack('>HHII',0,0,1,0xffffffff)+struct.pack('>HHII',0,1,0,0xfffffffe)      # "all typographic features", on by default
    return struct.pack('>HHI',2,0,1)+struct.pack('>IIII',1,16+len(feat)+len(b),2,len(subtables))+feat+b
def kerx(pairs):
    """format 0: {(left,right): value}"""
    it=sorted(pairs.items()); n=len(it); e=0
    while 2**(e+1)<=n:e+=1
    d=struct.pack('>IIII',n,6*2**e,e,6*(n-2**e))+b''.join(struct.pack('>HHh',l,r,v) for (l,r),v in it)+struct.pack('>HHh',-1&0xffff,-1&0xffff,0); d=_pad(d)
    return struct.pack('>HHI',2,0,1)+struct.pack('>III',12+len(d),0,0)+d
