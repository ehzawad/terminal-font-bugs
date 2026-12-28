#!/usr/bin/env python3
"""window.py [--gtk 3|4] [--lib DIR] [--cols N] [--rows N] [--font "NAME SIZE"] [--dark] [--out DIR] JOB.json
A window with a VTE terminal on the current X display (start it with xvfb-run), driven by a job:
  {"argv": ["bash", "--norc"], "steps": [{"feed": "bytes the terminal shows directly"}, {"keys": "text typed by the user"}, {"wait": 0.5},
    {"mouse": ["move 3.5 1", "down", "move 8 1", "up", "click 2", "hold ctrl", "release ctrl"]}  columns and rows, fractions allowed
    {"shot": "name"} writes name.png, {"selected": "name"} writes the selected text to name.sel]}
--lib takes the VTE library from there instead of the system's."""
import sys,os,json,argparse,subprocess,time
ap=argparse.ArgumentParser(); ap.add_argument('--gtk',type=int,default=3); ap.add_argument('--cols',type=int,default=80); ap.add_argument('--rows',type=int,default=24)
ap.add_argument('--font',default='Ubuntu Sans Mono 13'); ap.add_argument('--dark',action='store_true'); ap.add_argument('--out',default='.'); ap.add_argument('--lib'); ap.add_argument('job'); A=ap.parse_args()
if A.lib and os.environ.get('WINDOW_LIB')!=A.lib: os.environ.update(WINDOW_LIB=A.lib,LD_LIBRARY_PATH=A.lib); os.execv(sys.executable,[sys.executable]+sys.argv)
os.environ.update(GDK_BACKEND='x11',NO_AT_BRIDGE='1',GTK_A11Y='none')
import gi
gi.require_version('Gtk','%d.0'%A.gtk); gi.require_version('Vte','2.91' if A.gtk==3 else '3.91'); gi.require_version('Gdk','%d.0'%A.gtk)
from gi.repository import Gtk,Vte,GLib,Pango,Gdk
job=json.load(open(A.job,encoding='utf8')); steps=list(job['steps']); os.makedirs(A.out,exist_ok=True); Gtk.init(*([[]] if A.gtk==3 else []))
loop=GLib.MainLoop(); win=Gtk.Window(); t=Vte.Terminal(); t.set_size(A.cols,A.rows); t.set_font(Pango.FontDescription(A.font)); t.set_cursor_blink_mode(Vte.CursorBlinkMode.OFF); t.set_text_blink_mode(Vte.TextBlinkMode.NEVER)
def rgb(x): c=Gdk.RGBA(); c.parse(x); return c
P='171421 c01c28 26a269 a2734c 12488b a347ba 2aa1b3 d0cfcc 5e5c64 f66151 33d17a e9ad0c 2a7bde c061cb 33c7de ffffff'.split()
t.set_colors(rgb('#d0cfcc' if A.dark else '#171421'),rgb('#171421' if A.dark else '#ffffff'),[rgb('#'+p) for p in P]); win.set_title('window under test'); win.set_decorated(False)
if A.gtk==3: win.add(t); win.show_all()
else: win.set_child(t); win.present()
def x(*a): return subprocess.run(a,capture_output=True,text=True).stdout.strip()
def me(): return x('xdotool','search','--name','^window under test$').split('\n')[-1]
def mouse(m):
    f=t.get_scale_factor(); m=m.split()
    if m[0]=='move': x('xdotool','mousemove','--window',me(),str(round((float(m[1])*t.get_char_width()+1)*f)),str(round(((float(m[2])+.5)*t.get_char_height()+1)*f)))
    else: x('xdotool',*{'down':['mousedown','1'],'up':['mouseup','1'],'click':['click','--repeat',m[-1],'--delay','40','1'],'hold':['keydown',m[-1]],'release':['keyup',m[-1]]}[m[0]])
    end=time.time()+.12
    while time.time()<end: GLib.MainContext.default().iteration(False)
def run():
    while steps:
        s=steps.pop(0)
        if 'feed' in s: t.feed(s['feed'].encode())
        if 'keys' in s: t.feed_child(s['keys'].encode())
        for m in s.get('mouse',[]): mouse(m)
        if 'selected' in s: open(os.path.join(A.out,s['selected']+'.sel'),'w').write(t.get_text_selected(Vte.Format.TEXT) or '')
        if 'shot' in s: subprocess.run(['import','-window',me(),os.path.join(A.out,s['shot']+'.png')],check=True)
        w=s.get('wait',.15 if s.keys()&{'keys','feed','mouse'} else 0)
        if w: GLib.timeout_add(int(w*1000),run); return False
    loop.quit(); return False
def go():
    x('xdotool','windowfocus',me()); t.grab_focus()
    if 'argv' in job: t.spawn_async(Vte.PtyFlags.DEFAULT,os.path.expanduser('~'),job['argv'],['TERM=xterm-256color']+[k+'='+v for k,v in os.environ.items() if k not in('TERM','LD_LIBRARY_PATH','WINDOW_LIB')],GLib.SpawnFlags.SEARCH_PATH,None,None,-1,None,None)
    GLib.timeout_add(700 if 'argv' in job else 150,run); return False
def late(): print('window.py: too slow',file=sys.stderr); sys.stderr.flush(); os._exit(1)
GLib.timeout_add(500,go); GLib.timeout_add_seconds(55,late); loop.run(); os._exit(0)
