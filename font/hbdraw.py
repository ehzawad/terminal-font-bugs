"""Minimal ctypes binding: shape text with HarfBuzz at a variable-font location and return quadratic outlines."""
import ctypes as C,os
MAC='/opt/homebrew/lib/libharfbuzz.dylib'; hb=C.CDLL(MAC if os.path.exists(MAC) else 'libharfbuzz.so.0')
P=C.c_void_p; U=C.c_uint; F=C.c_float
def sig(n,r,*a):
    f=getattr(hb,n); f.restype=r; f.argtypes=list(a); return f
sig('hb_blob_create_from_file',P,C.c_char_p); sig('hb_face_create',P,P,U); sig('hb_font_create',P,P); sig('hb_buffer_create',P)
sig('hb_buffer_add_utf8',None,P,C.c_char_p,C.c_int,U,C.c_int); sig('hb_buffer_guess_segment_properties',None,P); sig('hb_buffer_reset',None,P)
sig('hb_shape',None,P,P,P,U); sig('hb_buffer_get_glyph_infos',P,P,P); sig('hb_buffer_get_glyph_positions',P,P,P)
sig('hb_font_set_scale',None,P,C.c_int,C.c_int); sig('hb_draw_funcs_create',P); sig('hb_font_draw_glyph',None,P,U,P,P); sig('hb_font_get_glyph_h_advance',C.c_int,P,U)
class Var(C.Structure): _fields_=[('tag',C.c_uint32),('value',F)]
class Info(C.Structure): _fields_=[('gid',C.c_uint32),('mask',C.c_uint32),('cluster',C.c_uint32),('v1',C.c_uint32),('v2',C.c_uint32)]
class Pos(C.Structure): _fields_=[('xa',C.c_int32),('ya',C.c_int32),('xo',C.c_int32),('yo',C.c_int32),('v',C.c_uint32)]
sig('hb_font_set_variations',None,P,C.POINTER(Var),U)
tag=lambda s:int.from_bytes(s.encode(),'big')
MOVE=C.CFUNCTYPE(None,P,P,P,F,F,P); QUAD=C.CFUNCTYPE(None,P,P,P,F,F,F,F,P); CLOSE=C.CFUNCTYPE(None,P,P,P,P)
_out=None
def _m(a,b,c,x,y,u): _out.append([('M',x,y)])
def _l(a,b,c,x,y,u): _out[-1].append(('L',x,y))
def _q(a,b,c,cx,cy,x,y,u): _out[-1].append(('Q',cx,cy,x,y))
def _c(a,b,c,u): pass
_cb=(MOVE(_m),MOVE(_l),QUAD(_q),CLOSE(_c))
_df=hb.hb_draw_funcs_create()
for n,f,t in(('move_to',_cb[0],MOVE),('line_to',_cb[1],MOVE),('quadratic_to',_cb[2],QUAD),('close_path',_cb[3],CLOSE)):
    sig('hb_draw_funcs_set_%s_func'%n,None,P,t,P,P)(_df,f,None,None)
class Font:
    def __init__(s,path,**axes):
        s.face=hb.hb_face_create(hb.hb_blob_create_from_file(path.encode()),0); s.font=hb.hb_font_create(s.face); hb.hb_font_set_scale(s.font,64000,64000)
        v=(Var*len(axes))(*[Var(tag(k),float(x)) for k,x in axes.items()]); hb.hb_font_set_variations(s.font,v,len(axes)); s.buf=hb.hb_buffer_create(); s.cache={}
    def shape(s,text):
        hb.hb_buffer_reset(s.buf); b=text.encode(); hb.hb_buffer_add_utf8(s.buf,b,len(b),0,len(b)); hb.hb_buffer_guess_segment_properties(s.buf); hb.hb_shape(s.font,s.buf,None,0)
        n=U(); I=C.cast(hb.hb_buffer_get_glyph_infos(s.buf,C.byref(n)),C.POINTER(Info)); Q=C.cast(hb.hb_buffer_get_glyph_positions(s.buf,C.byref(n)),C.POINTER(Pos))
        return [(I[i].gid,I[i].cluster,Q[i].xa/64,Q[i].ya/64,Q[i].xo/64,Q[i].yo/64) for i in range(n.value)]
    def glyph(s,gid):
        global _out
        if gid not in s.cache: _out=[]; hb.hb_font_draw_glyph(s.font,gid,_df,None); s.cache[gid]=[[(c[0],)+tuple(v/64 for v in c[1:]) for c in k] for k in _out]
        return s.cache[gid]
    def text(s,t):
        """-> (contours, advance)"""
        x=0;out=[]
        for g,_,xa,ya,xo,yo in s.shape(t):
            for k in s.glyph(g): out.append([(c[0],)+tuple(v+(x+xo if i%2==0 else yo) for i,v in enumerate(c[1:])) for c in k])
            x+=xa
        return out,x
