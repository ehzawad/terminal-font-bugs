#!/usr/bin/env python3
"""fuzz.py [--gtk 3|4] [--seed N] [--seconds S] --words FILE   random Bangla and other text, control sequences, sizes, scrolling and mouse movements into a terminal, drawn after every step.
Left and right margins and the sequences for the direction of text are left out (--without): with them Ubuntu's own VTE library hangs or crashes now and then, without any Bangla."""
import sys,os,re,argparse,time,random,faulthandler
ap=argparse.ArgumentParser(); ap.add_argument('--gtk',type=int,default=3); ap.add_argument('--seed',type=int,default=1); ap.add_argument('--seconds',type=float,default=30); ap.add_argument('--least',type=int,default=2,help='fewest columns (1 makes Ubuntu\'s own library crash on a wide letter)'); ap.add_argument('--without',default='margins,bidi',help='leave these out: insert margins region nowrap bidi alt'); ap.add_argument('--words',required=True); ap.add_argument('--hex',help='feed only these bytes, in a terminal of --least columns'); ap.add_argument('--log'); ap.add_argument('--steps',type=int,default=10**9); A=ap.parse_args()
import ctypes; ctypes.CDLL(None).prctl(0x59616d61,ctypes.c_ulong(-1),0,0,0)      # a debugger may look at this process
os.environ.update(GDK_BACKEND='x11',NO_AT_BRIDGE='1',GTK_A11Y='none')
import gi
gi.require_version('Gtk','%d.0'%A.gtk); gi.require_version('Vte','2.91' if A.gtk==3 else '3.91'); gi.require_version('Gdk','%d.0'%A.gtk)
from gi.repository import Gtk,Vte,GLib,Pango,Gdk
import cairo
Gtk.init([]) if A.gtk==3 else Gtk.init()
r=random.Random(A.seed); win=Gtk.Window(); t=Vte.Terminal(); t.set_size(40,8); t.set_font(Pango.FontDescription('Ubuntu Sans Mono 11')); t.set_scrollback_lines(200); t.set_enable_bidi(True); t.set_mouse_autohide(False)
if A.gtk==3: win.add(t); win.show_all()
else: win.set_child(t); win.present()
ctx=GLib.MainContext.default()
def spin(s=0):
    e=time.time()+s; hard=time.time()+max(s,.25)
    while (ctx.pending() and time.time()<hard) or time.time()<e: ctx.iteration(False)
spin(.7); W=open(A.words,encoding='utf8').read().split()
BN=[chr(c) for c in range(0x980,0xa00)]+list('\u09cd\u09be\u09bf\u09c7\u09c0\u09c1\u0981\u200c\u200d\u0964\u0965')*3; OTHER=list('abc ,.?!()"-/\t')+['漢','字','ア','é','e\u0301','ا','ل','ع','ש','ל','हि','न्दी','ไ','🙂','👨\u200d👩\u200d👧','\u200b','\ue000','\ufeff','\u00ad','\u202e','\u2066']
def chunk():
    k=r.random()
    if k<.30: return ' '.join(r.choice(W) for _ in range(r.randint(1,6)))+r.choice(['',' ',', ','। ','? '])
    if k<.45: return ''.join(r.choice(BN) for _ in range(r.randint(1,12)))
    if k<.55: return ''.join(r.choice(OTHER) for _ in range(r.randint(1,8)))
    if k<.57: return r.choice(W)[:2]*r.randint(10,60)
    return r.choice(['\r\n','\r','\n','\b'*r.randint(1,5),'\x1b[%d;%dH'%(r.randint(1,12),r.randint(1,50)),'\x1b[%dm'%r.choice([0,1,2,3,4,5,7,8,9,21,31,42,53,97,107]),'\x1b[4:3m','\x1b[38;2;%d;9;200m'%r.randint(0,255),'\x1b[%dK'%r.randint(0,2),'\x1b[%dJ'%r.randint(0,3),'\x1b[%dP'%r.randint(1,9),'\x1b[%d@'%r.randint(1,9),'\x1b[%dX'%r.randint(1,9),'\x1b[%dL'%r.randint(1,4),'\x1b[%dM'%r.randint(1,4),
        '\x1b[4h','\x1b[4l','\x1b[?7l','\x1b[?7h','\x1b[?5h','\x1b[?5l','\x1b[%d q'%r.randint(0,6),'\x1b[%d;%dr'%(r.randint(1,4),r.randint(4,9)),'\x1b[r','\x1b[?1049h','\x1b[?1049l','\x1b[8h','\x1b[8l','\x1b[?2501h','\x1b[?2501l','\x1b[?1243h','\x1b[1 k','\x1b[2 k','\x1b[?25l','\x1b[?25h','\x1b#8','\x1bM','\x1b[?69h\x1b[3;20s','\x1b[?69l','\x1b]8;;http://a.b\x1b\\','\x1b]8;;\x1b\\','\x1b[%db'%r.randint(1,30),'\x1b[?1003h\x1b[?1006h','\x1b[?1003l'])
OUT={k:re.compile(v) for k,v in {'':'(?!)','insert':r'\x1b\[4h','margins':r'\x1b\[\?69h\x1b\[3;20s','region':r'\x1b\[\d+;\d+r','nowrap':r'\x1b\[\?7l','bidi':r'\x1b\[8[hl]|\x1b\[\?2501[hl]|\x1b\[\?1243h|\x1b\[[12] k','alt':r'\x1b\[\?1049[hl]'}.items()}
def draw():
    if A.gtk==3:
        _,nat=t.get_preferred_size(); a=Gdk.Rectangle(); a.width,a.height=max(nat.width,t.get_allocated_width(),1),max(nat.height,t.get_allocated_height(),1); t.size_allocate(a)
        s=cairo.ImageSurface(cairo.Format.ARGB32,a.width,a.height); t.draw(cairo.Context(s))
    else:
        p=Gtk.WidgetPaintable.new(t); s=Gtk.Snapshot(); p.snapshot(s,t.get_width(),t.get_height()); n=s.to_node()
        if n and r.random()<.3: c=cairo.ImageSurface(cairo.Format.ARGB32,600,300); n.draw(cairo.Context(c))
def mouse():
    if A.gtk==3:
        w=t.get_window(); dev=Gdk.Display.get_default().get_default_seat().get_pointer(); x,y=r.uniform(-5,t.get_allocated_width()+5),r.uniform(-5,t.get_allocated_height()+5)
        for kind in r.choice([(Gdk.EventType.MOTION_NOTIFY,),(Gdk.EventType.BUTTON_PRESS,Gdk.EventType.MOTION_NOTIFY,Gdk.EventType.MOTION_NOTIFY,Gdk.EventType.BUTTON_RELEASE),(Gdk.EventType.BUTTON_PRESS,Gdk.EventType.BUTTON_RELEASE,Gdk.EventType.BUTTON_PRESS,Gdk.EventType._2BUTTON_PRESS,Gdk.EventType.BUTTON_RELEASE)]):
            e=Gdk.Event.new(kind); q=e.motion if kind==Gdk.EventType.MOTION_NOTIFY else e.button; q.window=w; q.x,q.y=x,y; q.time=int(time.time()*1000)&0xffffffff; q.state=Gdk.ModifierType(r.choice([0,1,1<<8,1<<2]))
            if kind!=Gdk.EventType.MOTION_NOTIFY: q.button=1
            e.set_device(dev); t.event(e); x+=r.uniform(-60,60); y+=r.uniform(-20,20)
        t.get_text_selected(Vte.Format.TEXT); t.get_text_selected(Vte.Format.HTML)
    else: r.choice([t.select_all,t.unselect_all])()
if A.hex: b=bytes.fromhex(A.hex); t.set_size(A.least,4); spin(.2); win.resize(1,1); spin(.5); t.feed(b); spin(.6); draw(); print('gtk%d: %r in %d column(s), no complaint'%(A.gtk,b,t.get_column_count())); sys.stdout.flush(); os._exit(0)
faulthandler.dump_traceback_later(A.seconds+4,exit=False)
end=time.time()+A.seconds; n=0; log=open(A.log,'wb',buffering=0) if A.log else None
while time.time()<end and n<A.steps:
    data=''.join(chunk() for _ in range(r.randint(1,12)))
    for w in A.without.split(','): data=OUT[w].sub('',data)
    data=data.encode('utf8'); k=r.random()
    if log: log.write(data)
    t.feed(data)
    if k<.04: t.set_size(r.randint(A.least,90),r.randint(1,14))
    elif k<.06: t.set_font_scale(r.choice([.5,.8,1,1.3,2.5]))
    elif k<.07: t.set_cell_width_scale(r.choice([1,1.2,2]))
    elif k<.11: v=t.get_vadjustment(); v.set_value(r.uniform(v.get_lower(),max(v.get_lower(),v.get_upper()-v.get_page_size())))
    elif k<.35: mouse()
    elif k<.36: t.reset(True,r.random()<.5)
    spin(); draw(); n+=1
print('gtk%d seed %d: %d steps, no complaint'%(A.gtk,A.seed,n)); sys.stdout.flush(); os._exit(0)
