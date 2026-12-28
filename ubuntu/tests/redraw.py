#!/usr/bin/env python3
"""redraw.py [--gtk 3|4] [--seed N] [--seconds S] [--out DIR] [--replay CHANGES] [--picture FILE]   looks at a real window with a VTE terminal on the current X display (start it with xvfb-run)
  --seed 0   case by case: a view between two lines, a hidden cursor, lines below a part of a word, links, lists and tables, Hebrew, the cost of long lines
  --seed N   random text, colours, cursor movements, selections, scrolling and sizes: after every small change the window must look as after a complete new drawing.
             What goes wrong is printed as a list of changes, as short as possible, that --replay repeats; pictures go to DIR.
  --picture  only a picture of some words"""
import sys,os,argparse,random,time,json,ctypes,unicodedata
from PIL import ImageChops,ImageGrab
ap=argparse.ArgumentParser(); ap.add_argument('--gtk',type=int,default=3); ap.add_argument('--seed',type=int,default=1); ap.add_argument('--seconds',type=float,default=30); ap.add_argument('--out',default='/tmp/redraw'); ap.add_argument('--font',default='Ubuntu Sans Mono 13'); ap.add_argument('--replay'); ap.add_argument('--picture')
A=ap.parse_args(); os.makedirs(A.out,exist_ok=True); r=random.Random(A.seed); os.environ.update(GDK_BACKEND='x11',NO_AT_BRIDGE='1',GTK_A11Y='none')
import gi
for n,v in ('Gtk','%d.0'%A.gtk),('Gdk','%d.0'%A.gtk),('GdkX11','%d.0'%A.gtk),('Vte','2.91' if A.gtk==3 else '3.91'): gi.require_version(n,v)
from gi.repository import Gtk,Gdk,GdkX11,Vte,GLib,Pango
import cairo
X=ctypes.CDLL('libX11.so.6'); XT=ctypes.CDLL('libXtst.so.6'); X.XOpenDisplay.restype=ctypes.c_void_p; X.XDefaultRootWindow.restype=X.XStringToKeysym.restype=ctypes.c_ulong; X.XKeysymToKeycode.restype=ctypes.c_ubyte
PALETTE='171421 c01c28 26a269 a2734c 12488b a347ba 2aa1b3 d0cfcc 5e5c64 f66151 33d17a e9ad0c 2a7bde c061cb 33c7de ffffff'.split()
def rgb(x): c=Gdk.RGBA(); c.parse('#'+x); return c
def width(s): return sum(unicodedata.category(c) not in('Mn','Me','Cf') for c in s)
def different(a,b): return a.size!=b.size or a.tobytes()!=b.tobytes()

class Window:
    def __init__(s,cols=44,rows=9,font=None):
        s.w=w=Gtk.Window(); s.t=t=Vte.Terminal(); w.set_decorated(False); t.set_size(cols,rows); t.set_font(Pango.FontDescription(font or A.font)); t.set_scrollback_lines(300); t.set_scroll_on_output(False)
        t.set_cursor_blink_mode(Vte.CursorBlinkMode.OFF); t.set_text_blink_mode(Vte.TextBlinkMode.NEVER); t.set_mouse_autohide(False); t.set_allow_hyperlink(True); t.set_colors(rgb('171421'),rgb('ffffff'),[rgb(p) for p in PALETTE])
        s.context=GLib.MainContext.default(); s.last=0.
        if A.gtk==3: w.add(t); w.move(0,0); w.show_all()
        else: w.set_child(t); w.present()
        s.spin(.5); g=w.get_window() if A.gtk==3 else w; g.get_frame_clock().connect('after-paint',s.painted); s.id=g.get_xid() if A.gtk==3 else GdkX11.X11Surface.get_xid(w.get_surface())
        s.d=ctypes.c_void_p(X.XOpenDisplay(None)); s.focus(True); t.grab_focus(); s.spin(.2); s.cw,s.ch=t.get_char_width(),t.get_char_height()
    def painted(s,*a): s.last=time.time()
    def spin(s,seconds):
        end=time.time()+seconds
        while True:
            while s.context.pending() and time.time()<end+.5: s.context.iteration(False)
            if time.time()>=end: return
            time.sleep(.001)
    def rest(s,least=.045):
        """until nothing has been drawn for a while"""
        a=time.time(); s.spin(least)
        while time.time()-s.last<.03 and time.time()-a<.6: s.spin(.005)
        Gdk.Display.get_default().sync()
    def feed(s,text,least=.045): s.t.feed(text.encode()); s.rest(least)
    def size(s): g=s.w.get_window() if A.gtk==3 else s.w; return g.get_width(),g.get_height()
    def shot(s): return ImageGrab.grab(xdisplay=os.environ['DISPLAY']).convert('RGB').crop((0,0)+s.size())
    def anew(s):
        """draws everything again"""
        if A.gtk==4: s.t.set_opacity(.5); s.t.queue_draw(); s.rest(.035); s.t.set_opacity(1.)
        s.t.queue_draw(); s.w.queue_draw(); s.rest(); return s.shot()
    def focus(s,on): X.XSetInputFocus(s.d,ctypes.c_ulong(s.id if on else X.XDefaultRootWindow(s.d)),1,0); X.XSync(s.d,0)
    def move(s,x,y,wait=.004): XT.XTestFakeMotionEvent(s.d,-1,int(x),int(y),0); X.XSync(s.d,0); s.spin(wait)
    def button(s,down): XT.XTestFakeButtonEvent(s.d,1,int(down),0); X.XSync(s.d,0); s.spin(.004)
    def ctrl(s,down): XT.XTestFakeKeyEvent(s.d,X.XKeysymToKeycode(s.d,ctypes.c_ulong(X.XStringToKeysym(b'Control_L'))),int(down),0); X.XSync(s.d,0)
    def scroll(s,to): v=s.t.get_vadjustment(); v.set_value(min(max(to,v.get_lower()),v.get_upper()-v.get_page_size()))
    def resize(s,w,h): s.w.resize(w,h) if A.gtk==3 else s.w.set_default_size(w,h)

if A.picture:
    W=Window(30,4); W.feed('\x1b[?25lআমার সোনার বাংলা, আমি\r\n\x1b[1mমুক্তিযুদ্ধের\x1b[0m \x1b[3mস্ত্রী\x1b[0m ক্ষ\x1b[31mমতা\x1b[0m'); W.shot().save(A.picture); sys.stdout.flush(); os._exit(0)

# ---- case by case
fail=0
def check(what,good,note=''):
    global fail; fail|=not good; print('ok   ' if good else 'WRONG','gtk%d'%A.gtk,what,note if not good else '')
def columns(p,row,test):
    """the first and the last column of pixels in a row of text that has a pixel like this"""
    y=range(1+row*W.ch,1+(row+1)*W.ch); xs=[x for x in range(p.size[0]) if any(test(p.getpixel((x,i))) for i in y)]; return (xs[0],xs[-1]) if xs else None
dark=lambda c: sum(c)<600
def view_between_lines():
    W.feed('\x1b[?25l'+'\r\n'.join(['plain text','\x1b[44mlatin\x1b[0m end','x \x1b[42mরক্ত দিয়ে\x1b[0m কেনা','ab \x1b[41mস্বাধীনতা\x1b[0m','রক্ত \x1b[43mকেনা\x1b[0m দিয়ে','স্বা\x1b[46mধীন\x1b[0mতা x']+['line %d'%i for i in range(20)])); W.scroll(0); W.rest(.15); base=W.anew(); bad=[]
    for part in (.25,.5,.75,1.,1.5):
        W.scroll(part); W.rest(.12); k=int(part*W.ch+.5); w,h=base.size[0],1+6*W.ch
        if different(base.crop((0,1+k,w,h)),W.shot().crop((0,1,w,h-k))): bad.append(part)
    check('the view between two lines is the same picture, moved',not bad,'different at %s lines'%bad)
def cursor_leaves():
    bad=[]
    for word in ('স্ত্রী','রাষ্ট্র','দ্বন্দ্ব','আমি'):
        for cursor in ('hidden','visible'):
            for start in ('','ls  ','abc '):
                for go in ('\x1b[1;1H','\r\n','\x1b[5;1Habc','\x1b[3;30H'):
                    W.feed('\x1b[2J\x1b[?25%s\x1b[3;1H%s%s'%('l' if cursor=='hidden' else 'h',start,word)); W.feed(go,.06); a=W.shot()
                    if different(a,W.anew()): bad.append((cursor,start+word,go))
    check('a word is in its new place as soon as the cursor has left it',not bad,'%d times not, first %s'%(len(bad),bad[:2]))
def lines_below():
    bad=[]; blue=lambda c: c[2]>200 and c[0]<120 and c[1]<120; red=lambda c: c[0]>150 and c[1]<140 and c[2]<140
    for a,b,c in (('রাষ্ট্র','পতি',''),('','রাষ্ট্র','পতি'),('','স্ত্রী','কে'),('উজ্জ্ব','ল','তা'),('','ডোডো',' আস'),('abc','def','ghi')):
        start='\x1b[2J\x1b[H\x1b[?25l'; W.feed(start+a+'\x1b[48;2;0;0;255m'+b+'\x1b[0m'+c); L,R=columns(W.shot(),0,blue)
        for name,style in ('single','4'),('double','21'),('curly','4:3'),('dotted','4:4'),('dashed','4:5'):
            W.feed(start+a+'\x1b[58:2::255:0:0;%sm'%style+b+'\x1b[0m'+c); g=columns(W.shot(),0,red)
            if not (g and L-1<=g[0]<=L+3 and R-W.cw/2<=g[1]<=R+1): bad.append((name,a,b,c,(L,R),g))
        W.feed(start+a+b+c); p=W.shot(); W.feed(start+a+'\x1b]8;;http://a.b\x1b\\'+b+'\x1b]8;;\x1b\\'+c); d=ImageChops.difference(p,W.shot()).getbbox()
        if not (d and L-1<=d[0]<=L+W.cw/2 and R-W.cw<=d[2]-1<=R+1): bad.append(('link',a,b,c,(L,R),d))
    check('lines below a part of a word are as long as its letters',not bad,bad[:3])
def pointer():
    bad=[]; y=1+W.ch+W.ch//2; CASES=[('স্ত্রী-রাষ্ট্রপতি','রাষ্ট্র'),('মুক্তিযুদ্ধের ইতিহাস','যুদ্ধ'),('ab https://bn.wikipedia.org/wiki/বাংলাদেশ x','https://[^ ]+'),('ab def gh','def')]
    def found(x):
        if A.gtk==4: return W.t.check_match_at(x,y)[0] is not None
        e=Gdk.Event.new(Gdk.EventType.BUTTON_PRESS); e.button.window=(W.t.get_window().get_children() or [W.t.get_window()])[0]; e.button.x=x; e.button.y=y; e.button.button=1; return W.t.match_check_event(e)[0] is not None
    for text,rx in CASES:
        W.t.match_remove_all(); W.move(3,3*W.ch); W.feed('\x1b[?25l\x1b[2J\x1b[2;1H'+text,.1); base=W.shot(); W.t.match_add_regex(Vte.Regex.new_for_match(rx,-1,0x400|0x80000),0)
        def lit(x): W.move(x,y,.03); W.rest(.01); d=ImageChops.difference(base,W.shot()).getbbox(); return d and (d[0],d[2]-1)
        line=next(filter(None,(lit(x) for x in range(5,base.size[0],9))),None)
        if not line: bad.append((text,'no line')); continue
        for x in sorted({x for e in line for x in range(max(1,e-12),e+13)}):
            inside=line[0]<=x<=line[1]
            if bool(lit(x))!=inside: bad.append((text,line,'pointer',x))
            if min(abs(x-e) for e in line)>1 and found(x)!=inside: bad.append((text,line,'click',x))
    W.t.match_remove_all(); check('the pointer finds a link where its letters are',not bad,bad[:4])
def lists():
    bad=[]; WORDS=('আমার','স্বরাষ্ট্রমন্ত্রী','কুকুর','স্ত্রী')
    for before,after in ('Dec 28 21:30 ',''),('| ',' |'),('│ ',' │'),('- ',''),('• ',''),('  * ',''),('1. ',''),('(১) ',''),('১। ',''),('  12 ',''),('ab  ','  cd'),('','\r\n'):
        W.feed('\x1b[?25l\x1b[2J\x1b[H'+'\r\n'.join(before+w+' '*(18-width(w) if after else 0)+after for w in WORDS)); p=W.shot(); x=1+width(before)*W.cw-3
        left=[columns(p.crop((x,0)+p.size),i,dark)[0] for i in range(len(WORDS))]
        if max(left)-min(left)>3: bad.append((before,left))
    check('names in lists and tables start at the same place',not bad,bad[:3])
def hebrew():
    W.feed('\x1b[?25l\x1b[2J\x1b[H\x1b[38;2;0;160;0mשלום\x1b[30m 12\x1b[38;2;255;0;0m৳টাকা\x1b[0m দাম'); p=W.shot(); H=columns(p,0,lambda c:c[1]>c[0]+60 and c[1]>c[2]+60); xs=[x for x in range(H[0]+3,H[1]-2) for y in range(1,1+W.ch) if p.getpixel((x,y))[0]>p.getpixel((x,y))[1]+90]
    check('Bangla letters are not drawn over a Hebrew word',not xs,'%s %s'%(H,sorted(set(xs))[:5]))
def cost():
    global W; words=open(os.path.dirname(os.path.abspath(__file__))+'/../../tests/words.txt',encoding='utf8').read().split(); bad=[]; W.w.destroy(); W.spin(.1); W=Window(600,30,'Ubuntu Sans Mono 4'); t=W.t
    def row(n,f):
        s=''; k=0
        for c in ''.join(r.choice(words) for _ in range(n)):
            if width(c): 
                if k==n: break
                s+=f(k); k+=1
            s+=c
        return s+'\x1b[0m'
    def ms(f,n):
        W.feed('\x1b[?25l\x1b[2J\x1b[H'+'\r\n'.join(row(n,f) for _ in range(30))); a=t.get_allocation(); best=1e9
        for _ in range(5):
            if A.gtk==3: s=cairo.ImageSurface(cairo.Format.RGB24,a.width,a.height); c=cairo.Context(s); t0=time.process_time(); t.draw(c); s.flush()
            else: s=Gtk.Snapshot(); t0=time.process_time(); Vte.Terminal.do_snapshot(t,s); s.to_node()
            best=min(best,(time.process_time()-t0)*1000)
        return best
    for name,f in ('letter',lambda k:'\x1b[3%dm'%(1+k%6)),('background',lambda k:'\x1b[4%dm'%(1+k%6)),('weight',lambda k:'\x1b[%dm'%(1 if k%2 else 22)):
        a,b=ms(f,150),ms(f,600)
        if b>8*a+3: bad.append('%s: %.1f ms for 150 columns, %.1f ms for 600'%(name,a,b))      # four times as much is right, sixteen times is wrong
    check('a long line without blanks costs as much as its length says',not bad,bad)
if A.seed==0:
    W=Window(44,8)
    for f in (view_between_lines,cursor_leaves,lines_below,pointer,lists,hebrew,cost): f(); W.t.reset(True,True); W.move(395,185); W.rest(); sys.stdout.flush()
    sys.stdout.flush(); os._exit(fail)

# ---- random changes
W=Window(); t=W.t
WORDS='কে আমি সোনার বাংলা ভালোবাসি রক্ত দিয়ে কেনা স্বাধীনতা মুক্তিযুদ্ধের ইতিহাস স্ত্রী ক্ষমা রাষ্ট্র কেমন আছেন কি না ফোনটা কর্তৃপক্ষ সূক্ষ্ম লক্ষ্মী উজ্জ্বল পূর্ণিমা দুর্গাঁ চাঁদ হৃৎপিণ্ড দ্বন্দ্ব সৌন্দর্যের ঊর্ধ্ব কর্ত্রী আর্দ্রতা ঐ ও এ ১২৩ ৪৫ ঢেঁকি র্কীঁ ন্ত্র্যূ ট্টূ ষ্ট্রৈঁ কোঁ'.split()
SIGNS=list('কখগরসতনম')+['া','ি','ী','ু','ূ','ে','ো','্','ং','ঁ','্র','র্','ৃ','ঃ','য়','১','২','।','ৈ']; BETWEEN=[' ',' ',' ','  ',', ','। ','? ',' "','" ',' (',') ',' a',' b ','=','-']
def text(): return ''.join(r.choice(WORDS)+r.choice(BETWEEN) for _ in range(r.randint(1,5)))
def place(): return '\x1b[%d;%dH'%(r.randint(1,9),r.randint(1,40))
def style(): return '\x1b[%sm'%r.choice(['0','0','1','3','4','7','9','31','42','53','4:3','38;5;4','48;5;11','1;44','2'])
CHANGES=[(10,lambda:['feed',place()+text()]),(18,lambda:['feed',place()+r.choice(SIGNS)]),(8,lambda:['feed',r.choice(SIGNS)]),(4,lambda:['feed',r.choice(['\b \b','\b \b','\b','\x1b[C','\x1b[D','\x1b[A','\x1b[B',' ','  '])]),
    (8,lambda:['feed',place()+style()+r.choice([r.choice(SIGNS),' ',r.choice(WORDS)])+'\x1b[0m']),(8,lambda:['feed',place()]),(4,lambda:['feed',place()+r.choice(['\x1b[%dP','\x1b[%d@','\x1b[%dX'])%r.randint(1,4)]),
    (3,lambda:['feed',place()+r.choice(['\x1b[K','\x1b[1K','\x1b[L','\x1b[M','\x1bM','\n','\r\n','\x1b[J'])]),(2,lambda:['feed','\x1b[%d;%dr'%(r.randint(1,4),r.randint(5,9))+place()+r.choice(['\x1b[S','\x1b[T','\x1b[2L','\x1b[2M'])+'\x1b[r']),
    (3,lambda:['feed','\x1b[%d q'%r.choice([0,2,4,6])]),(2,lambda:['feed',r.choice(['\x1b[?25l','\x1b[?25h','\x1b[?25h'])]),(1.5,lambda:['feed',r.choice(['\x1b[?1049h','\x1b[?1049l','\x1b[?1049l','\x1b[?5h','\x1b[?5l'])]),
    (2,lambda:['feed',place()+'\x1b]8;;http://a.b/%d\x1b\\'%r.randint(1,2)+r.choice(WORDS)+r.choice(['',' '+r.choice(WORDS)])+'\x1b]8;;\x1b\\']),(1.5,lambda:['feed','\r\n'.join(text() for _ in range(r.randint(1,12)))]),(1.5,lambda:['focus',r.randint(0,1)]),
    (3.5,lambda:['scroll',r.choice([-1,1,-3,.3,-.4,-.5,.5,-1.7,99,99])]),(5,lambda:['move',r.randint(0,380),r.randint(0,190)]),(7,lambda:['drag',r.randint(0,380),r.randint(0,190),r.randint(-90,90),r.choice([0,0,0,22,-22]),r.choice([0,0,0,1])]),
    (1.5,lambda:['click',r.randint(0,380),r.randint(0,190),r.randint(1,3)]),(1,lambda:[r.choice(['all','none'])]),(1.5,lambda:['find',r.choice(WORDS),r.randint(0,1)]),(1,lambda:['zoom',r.choice([1,1,1,.8,1.3])]),(1.5,lambda:['size',r.randint(180,400),r.randint(90,190)]),(1.5,lambda:['feed',style()])]
def change(): return r.choices([f for _,f in CHANGES],[n for n,_ in CHANGES])[0]()
def do(c):
    k,a=c[0],c[1:]
    if k=='feed': t.feed(a[0].encode())
    elif k=='focus': W.focus(a[0])
    elif k=='scroll': W.scroll(t.get_vadjustment().get_value()+a[0])
    elif k=='move': W.move(*a)
    elif k=='drag': x,y,dx,dy,block=a; W.ctrl(block); W.move(x,y); W.button(1); W.move(x+dx/2,y+dy/2); W.move(x+dx,y+dy); W.button(0); W.ctrl(0)
    elif k=='click':
        W.move(a[0],a[1])
        for _ in range(a[2]): W.button(1); W.button(0)
    elif k=='all': t.select_all()
    elif k=='none': t.unselect_all()
    elif k=='find': t.search_set_regex(Vte.Regex.new_for_search(a[0],-1,0x400|0x80000),0); (t.search_find_next if a[1] else t.search_find_previous)()
    elif k=='zoom': t.set_font_scale(a[0])
    elif k=='size': W.resize(*a)
def reset(): W.focus(1); t.set_font_scale(1); W.resize(400,190); t.unselect_all(); t.reset(True,True); t.feed(b'\x1b[?25h\x1b[0 q'); W.move(395,185,.02)
def wrong(wait=.045): W.rest(wait); a=W.shot(); b=W.anew(); return (a,b) if different(a,b) else None
def replay(changes,wait=.06): reset(); [do(c) for c in changes[:-1]]; W.rest(.09); W.anew(); do(changes[-1]); return wrong(wait)
def save(name,d): d[0].save('%s/%s-seen.png'%(A.out,name)); d[1].save('%s/%s-new.png'%(A.out,name))
if A.replay: d=replay(json.loads(A.replay),.3); print('DIFFERENT at %s'%(ImageChops.difference(*d).getbbox(),) if d else 'the same'); d and save('replay',d); sys.stdout.flush(); os._exit(bool(d))
end=time.time()+A.seconds; n=found=0
while time.time()<end and found<4:
    reset(); L=[['feed','\r\n'.join(text() for _ in range(8))]]; do(L[0]); W.rest(.1); W.anew()
    for _ in range(40):
        L.append(change()); do(L[-1]); n+=1; d=wrong()
        if not d:
            if time.time()>end: break
            continue
        if replay(L):                                        # leave out what does not matter
            i=0
            while i<len(L)-1:
                if replay(L[:i]+L[i+1:]): del L[i]
                else: i+=1
            d=replay(L,.25) or d
        found+=1; save('gtk%d-%d-%d'%(A.gtk,A.seed,found),d); print('DIFFERENT gtk%d-%d-%d at %s: --replay %r'%(A.gtk,A.seed,found,ImageChops.difference(*d).getbbox() if d[0].size==d[1].size else 'other size',json.dumps(L,ensure_ascii=False))); sys.stdout.flush(); break
print('gtk%d seed %d: %d changes, %d different'%(A.gtk,A.seed,n,found)); sys.stdout.flush(); os._exit(found>0)
