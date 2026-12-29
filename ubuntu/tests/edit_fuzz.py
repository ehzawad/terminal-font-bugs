#!/usr/bin/env python3
"""Does the screen show what the program really holds?   This is the Linux version; the Mac has its own.

    edit_fuzz.py bash|zsh|vim|nano COMPARISONS SEED [PROGRAM [ARGS...]]

Runs the program on a pseudo-terminal, makes random edits in Bangla text and, after every one to three edits, compares the screen with
the program's own text and cursor. The screen is a small model of GNOME Terminal and Ptyxis (VTE): marks of category Mn and U+200B-200D
take no column and stay with the character before them, every other Bangla character takes one column. The exit status is 1 if a
comparison failed. bash has a fault of its own and fails in about 1 to 5 of 100 comparisons.

Settings are environment variables:
  COLS, ROWS   size of the screen, 72 x 24 (nano: from 46 columns)  VTE=1    a real VTE window instead of the model (start it with xvfb-run -a)
  JOINERS      0: no words with joiners, only: no other words     PLAIN=1  zsh without ../shell/bangla-terminal.sh
  EXTRA        more configuration lines (nano: more options)      SHOW=N   print the first N failures (2)
  INSIDE       tmux or screen: run the program inside it          INCONF   more lines for the configuration of tmux or screen
  QUIET        inside tmux or screen: seconds of silence before the screen is compared (.07); screen needs .4"""
import ctypes,fcntl,json,os,pty,random,re,select,shlex,shutil,signal,struct,sys,tempfile,termios,time,unicodedata
def zero(c): return unicodedata.category(c)=='Mn' or c in '\u200b\u200c\u200d'
def width(s): return sum(not zero(c) for c in s)
MN='[\u0981\u09bc\u09c1-\u09c4\u09cd\u09e2\u09e3\u09fe]'
SEQ=re.compile(r'\x1b\[([?>=!<]?)([0-9;:]*)([ -/]*)([@-~])'); ESC=re.compile(r'\x1b(?:\][^\x07\x1b]*(?:\x07|\x1b\\)|[P_^X][^\x1b]*\x1b\\|k[^\x1b]*\x1b\\|[ -/]+[0-~]|[0-OQ-WYZ\\`-jl-~])')
class Screen:
    """What VTE does with the text and the sequences that these programs send. c==cols: the last column is full, the next letter wraps."""
    def __init__(s,rows,cols): s.rows,s.cols=rows,cols; s.top,s.bot=0,rows-1; s.r=s.c=0; s.clear(); s.reply=b''; s.pend=b''; s.wrap=True; s.ins=False; s.last=' '; s.saved=(0,0); s.unknown=set()
    def clear(s): s.g=[[' ']*s.cols for _ in range(s.rows)]; s.soft=[False]*s.rows
    def text(s): return [''.join(r).rstrip() for r in s.g]
    def cursor(s): return s.r,s.c
    def feed(s,b):
        t=s.pend+b; s.pend=b''
        try: x=t.decode()
        except UnicodeDecodeError as e:
            if len(t)-e.start>3: x=t.decode(errors='replace')                      # broken characters
            else: s.pend=t[e.start:]; x=t[:e.start].decode()
        i=0
        while i<len(x):
            ch=x[i]
            if ch=='\x1b':
                m=SEQ.match(x,i)
                if m: s.csi(m[1]+m[3],[int(v) if v.isdigit() else 0 for v in m[2].split(';')],m[4]); i=m.end(); continue
                m=ESC.match(x,i)
                if not m: s.pend=x[i:].encode()+s.pend; return
                if m[0]=='\x1bM' and s.r==s.top: s.lines(s.top,-1)
                elif m[0]=='\x1bM': s.r=max(0,s.r-1)
                elif m[0]=='\x1bD': s.down()
                elif m[0]=='\x1bE': s.c=0; s.down()
                elif m[0]=='\x1b7': s.saved=(s.r,s.c)
                elif m[0]=='\x1b8': s.r,s.c=s.saved
                i=m.end(); continue
            i+=1
            if ch=='\r': s.c=0
            elif ch in '\n\x0b\x0c': s.c=min(s.c,s.cols-1); s.down()
            elif ch=='\b': s.c=max(0,min(s.c,s.cols-1)-1)
            elif ch=='\t': s.c=s.c if s.c>=s.cols else min(s.cols-1,(s.c//8+1)*8)
            elif ch>=' ' and ch!='\x7f': s.put(ch)
    def put(s,ch):
        if zero(ch):
            r,c=s.r,s.c
            if c==0 and r>0 and s.soft[r-1]: r,c=r-1,s.cols
            if c: s.g[r][c-1]+=ch
            return
        if s.c>=s.cols:
            if s.wrap: s.soft[s.r]=True; s.c=0; s.down()
            else: s.c=s.cols-1
        if s.ins: s.g[s.r].insert(s.c,ch); s.g[s.r].pop()
        else: s.g[s.r][s.c]=ch
        s.c+=1; s.last=ch
    def down(s):
        if s.r==s.bot: s.lines(s.top,1)
        elif s.r<s.rows-1: s.r+=1
    def lines(s,at,n):
        """n>0: delete n lines at row `at`, pulling up; n<0: insert, pushing down (inside the scroll region)"""
        for _ in range(min(abs(n),s.rows)):
            a,b=(at,s.bot) if n>0 else (s.bot,at)
            for l,new in((s.g,[' ']*s.cols),(s.soft,False)): l.pop(a); l.insert(b,new)
    def csi(s,p,n,f):
        a=n[0] or 1; b=(n[1] if len(n)>1 else 0); C=s.cols; g=s.g[s.r]
        if p=='?' and f in 'hl':
            if 7 in n: s.wrap=f=='h'
            if 1049 in n: s.clear()
        if p: return
        if f not in 'Kbmnhl': s.c=min(s.c,C-1)
        if f=='r': s.top=a-1; s.bot=(b or s.rows)-1; s.r=s.c=0
        elif f in 'LM':
            if s.top<=s.r<=s.bot: s.lines(s.r,a if f=='M' else -a); s.c=0
        elif f in 'ST': s.lines(s.top,a if f=='S' else -a)
        elif f=='C': s.c=min(C-1,s.c+a)
        elif f=='D': s.c=max(0,s.c-a)
        elif f=='A': s.r=max(s.top if s.r>=s.top else 0,s.r-a)
        elif f=='B': s.r=min(s.bot if s.r<=s.bot else s.rows-1,s.r+a)
        elif f in 'G`': s.c=min(a,C)-1
        elif f=='d': s.r=min(a,s.rows)-1
        elif f in 'Hf': s.r=min(a,s.rows)-1; s.c=min(b or 1,C)-1
        elif f=='K':
            if n[0]: s.c=min(s.c,C-1)
            lo,hi={0:(s.c,C),1:(0,s.c+1),2:(0,C)}[n[0]]; g[lo:hi]=[' ']*(hi-lo); s.soft[s.r]=s.soft[s.r] and n[0]==1
        elif f=='J' and n[0]==0:
            s.csi('',[0],'K')
            for i in range(s.r+1,s.rows): s.g[i]=[' ']*C; s.soft[i]=False
        elif f=='J' and n[0]==2: s.clear()
        elif f=='P': del g[s.c:s.c+a]; g+=[' ']*(C-len(g))
        elif f=='@': g[s.c:s.c]=[' ']*a; del g[C:]
        elif f=='X': hi=min(C,s.c+a); g[s.c:hi]=[' ']*(hi-s.c)
        elif f=='Z': s.c=max(0,((s.c+7)//8-a)*8)
        elif f=='I': s.c=min(C-1,(s.c//8+a)*8)
        elif f=='b': [s.put(s.last) for _ in range(a)]
        elif f in 'hl': s.ins=f=='h' if 4 in n else s.ins
        elif f=='n' and n[0]==6: s.reply+=b'\x1b[%d;%dR'%(s.r+1,min(s.c,C-1)+1)
        elif f=='c': s.reply+=b'\x1b[?62;22c'
        elif f not in 'Jmtqn': s.unknown.add(p+f)
class Window:
    """The same, but a real VTE window (GTK 3)"""
    def __init__(s,rows,cols):
        os.environ.update(GDK_BACKEND='x11',NO_AT_BRIDGE='1'); import gi; gi.require_version('Gtk','3.0'); gi.require_version('Vte','2.91')
        from gi.repository import Gtk,Vte,GLib
        s.rows,s.cols,s.reply,s.unknown,s.GLib,s.form=rows,cols,b'',set(),GLib,Vte.Format.TEXT; Gtk.init([]); s.window=Gtk.Window(); t=s.t=Vte.Terminal()
        t.set_size(cols,rows); t.set_scrollback_lines(0); s.window.add(t); s.window.show_all(); t.connect('commit',s.commit); s.wait(300)
    def commit(s,t,text,n): s.reply+=text.encode()
    def wait(s,ms):
        done=[]; s.GLib.timeout_add(ms,lambda:done.append(1) and False)
        while not done: s.GLib.MainContext.default().iteration(True)
    def feed(s,b): s.t.feed(b); s.wait(30)
    def first(s):
        """number of the first visible row: the terminal is asked where its cursor stands on the screen"""
        keep,s.reply=s.reply,b''; s.t.feed(b'\x1b[6n')
        while not s.reply.endswith(b'R'): s.GLib.MainContext.default().iteration(True)
        r=int(s.reply[2:].split(b';')[0]); s.reply=keep; return s.t.get_cursor_position()[1]-r+1
    def text(s): a=s.first(); return [(s.t.get_text_range_format(s.form,r,0,r,s.cols)[0] or '').rstrip('\n').rstrip() for r in range(a,a+s.rows)]
    def cursor(s): c,r=s.t.get_cursor_position(); return r-s.first(),c
class Program:
    """A program on a pseudo-terminal in front of a screen"""
    def __init__(s,argv,env,screen,cwd='/'):
        s.scr=screen; s.quiet=s.sent=s.had=0; s.m,s.s=pty.openpty(); fcntl.ioctl(s.s,termios.TIOCSWINSZ,struct.pack('HHHH',screen.rows,screen.cols,0,0)); s.pid=os.fork()
        if s.pid: return
        ctypes.CDLL(None).prctl(1,signal.SIGKILL); os.setsid(); fcntl.ioctl(s.s,termios.TIOCSCTTY,0)       # it ends together with this test
        for f in(0,1,2): os.dup2(s.s,f)
        os.closerange(3,64); os.chdir(cwd); os.execvpe(argv[0],argv,env)
    def process(s): return open('/proc/%d/stat'%s.pid).read().rsplit(')',1)[1].split()[0]                  # R running, S sleeping, Z ended
    def dead(s): return s.process() in 'ZX'
    def idle(s):
        """it has read all the keys that were sent, and sleeps (tmux and screen read them in another process)"""
        try: n=int(open('/proc/%d/io'%s.pid).read().split()[1])
        except PermissionError: return False                                                               # it is just ending; only root can read this then
        waiting=struct.unpack('i',fcntl.ioctl(s.s,termios.FIONREAD,b'\0'*4))[0]
        if not s.quiet and n-s.had<s.sent or waiting or s.process()!='S': return False
        s.had,s.sent=n,0; return True
    def pump(s,quiet=.003,limit=3.0):
        """show the program's output until the program is idle and nothing more has come for a moment"""
        end=time.time()+limit; quiet=max(quiet,s.quiet)
        while time.time()<end:
            rest=s.dead() or s.idle()
            if select.select([s.m],[],[],quiet if rest else .001)[0]:
                s.scr.feed(os.read(s.m,65536))
                if s.scr.reply: os.write(s.m,s.scr.reply); s.sent+=len(s.scr.reply); s.scr.reply=b''
            elif rest: return
    def send(s,k): s.sent+=len(k.encode())-k.count('\x03'); os.write(s.m,k.encode())            # the terminal turns Ctrl-C into a signal
    def key(s,k,quiet=.003): s.send(k); s.pump(quiet)
    def end(s):
        try: os.kill(s.pid,signal.SIGKILL); os.waitpid(s.pid,0)
        except OSError: pass
        os.close(s.m); os.close(s.s)
def env(home):
    return {'HOME':home,'ZDOTDIR':home,'USER':'u','LOGNAME':'u','SHELL':'/bin/bash','TERM':'xterm-256color','LANG':'C.UTF-8','PATH':'/usr/bin:/bin'}

WORDS='''আমার সোনার বাংলা আমি তোমায় ভালোবাসি স্ত্রী ক্ষমা রাষ্ট্রপতি স্বাধীনতা কে কি কেন কৃষ্ণচূড়া কর্তৃপক্ষ আর্থিক দুঃখ চাঁদ হ্যাঁ বিশ্ববিদ্যালয়
আস্সালামুলাইকুম পৌঁছে খুঁজে বড়\u09bcো ১২৩ ৳৫০ ok ls -la /tmp'''.split()
JOINED=['র\u200d্যাব','ক্\u200cষ','র\u200d্যাম্প','উদ্\u200cযাপন']                                       # words with joiners
LETTERS=[*'কখগতনপবমরলশসহ',*'ািীুূেৈোৌ্ঁং',' ','x']
OLD=['echo আমার সোনার বাংলা, আমি তোমায় ভালোবাসি','ls ছবি/কৃষ্ণচূড়া*',                                    # the shell's history, the editor's file
    'git commit -m "স্বাধীনতা দিবসের জন্য রাষ্ট্রপতির বক্তৃতা যোগ করা হয়েছে, আর বিশ্ববিদ্যালয়ের কর্তৃপক্ষের চিঠিও আছে"']
PROMPT='ঘর@কাজ','~/বাংলা ফাইল/ছবি','আমার সোনার','বাংলা দুই'
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../shell/bangla-terminal.sh'),encoding='utf-8') as f: ZSH=f.read()
VIM='''set nocompatible encoding=utf-8 noswapfile viminfo= backspace=indent,eol,start expandtab shiftwidth=4 ttimeoutlen=5
set nomore shortmess+=I noruler noshowcmd noshowmode laststatus=0 t_RV= t_u7= t_RB= t_RF=
func! Answer()
  let at=screenpos(win_getid(),line('.'),col('.'))
  let screen=map(range(1,&lines-1),{i,r->map(range(1,&columns),{j,c->screenstring(r,c)})})
  call writefile([json_encode({'at':[at.row-1,at.curscol-1],'text':getline(1,'$'),'screen':screen})."\\x01"],"%s")
  return ""
endf
inoremap <silent> <C-X><C-T> <C-R>=Answer()<CR>
nnoremap <silent> <C-X><C-T> :call Answer()<CR>
%s
'''
ARROWS={'left':'\x1b[D','right':'\x1b[C','up':'\x1b[A','down':'\x1b[B','bs':'\x7f','del':'\x1b[3~','home':'\x01','end':'\x05'}
NORMAL='\x1c\x0e'                                                                                          # vim: to normal mode without waiting
option=os.environ.get

class Test:
    """What the tests of all programs share. Each program has: command(), its start files; state(), what it holds; check(), what the screen should show; reset()"""
    def __init__(s,kind,rnd):
        s.kind,s.rnd=kind,rnd; s.rows,s.cols,s.extra=int(option('ROWS','24')),int(option('COLS','72')),option('EXTRA','')
        s.words={'0':WORDS,'only':JOINED}.get(option('JOINERS'),WORDS+JOINED); s.tmp=tempfile.mkdtemp(prefix='edit_fuzz.'); s.file=s.tmp+'/answer'
    def write(s,name,text):
        with open(s.tmp+'/'+name,'w') as f: f.write(text)
    def answer(s):
        """press our own key Ctrl-X Ctrl-T; the program then writes what it holds to a file that ends with the character 1"""
        if os.path.exists(s.file): os.remove(s.file)
        s.p.send('\x18\x14'); t=time.time()
        while not(os.path.exists(s.file) and open(s.file,'rb').read().rstrip(b'\n').endswith(b'\x01')):
            s.p.pump(.002,.02)
            if time.time()-t>5: raise SystemExit(s.kind+' stopped answering; its screen:\n'+'\n'.join(s.p.scr.text()))
        s.p.pump(); return open(s.file,encoding='utf-8').read().rstrip('\n')[:-1]
    def edit(s):
        """a random edit: its name and its keys"""
        x=s.rnd.random()
        if x<.30: k=s.rnd.choice(s.words)+s.rnd.choice([' ',' ','']); return k,k
        if x<.48: k=s.rnd.choice(LETTERS); return k,k
        k=s.rnd.choice(['left']*7+['right']*4+['bs']*4+[n for n in s.keys if n not in('left','right','bs')]); return k,s.keys[k]

class Shell(Test):
    def command(s,argv):
        a,b=('\\[','\\]') if s.kind=='bash' else ('%{','%}'); colour=lambda n,text:a+'\\e['+n+'m'+b+text; who,folder,up,low=PROMPT
        s.prompts=['$ ',who+':'+folder+'$ ',up+'\n'+low+'$ ']                                             # as they are shown: plain, coloured, two lines with a window title
        three=' '.join("$'%s'"%x for x in('$ ',colour('01;32',who)+colour('0',':')+colour('01;34',folder)+colour('0','$ '),a+'\\e]0;জানালা\\a'+b+up+'\\n'+low+'$ '))
        s.keys={**ARROWS,'word-back':'\x1bb','word-fwd':'\x1bf','ctrl-left':'\x1b[1;5D','ctrl-right':'\x1b[1;5C','ctrl-w':'\x17','alt-d':'\x1bd','alt-bs':'\x1b\x7f',
            'kill-end':'\x0b','kill-start':'\x15','yank':'\x19','swap':'\x14','mark':'\x00','paste':'PASTE','search':'SEARCH'}
        if s.kind=='bash':
            s.write('rc','P=(%s); _n=0; PROMPT_COMMAND=\'PS1=${P[_n=(_n+1)%%3]}\'\n'%three+
                '_answer() { printf \'%%s|%%s|%%s\\001\' "$_n" "$READLINE_POINT" "$READLINE_LINE" >"%s"; }\nbind -x \'"\\C-x\\C-t": _answer\'\n'%s.file+
                'unset HISTFILE\n'+''.join("history -s '%s'\n"%l for l in OLD)+s.extra+'\n'); return argv+['--rcfile',s.tmp+'/rc','-i']
        s.plain=option('PLAIN')=='1'
        s.write('.zshrc',('' if s.plain else ZSH)+'\nbindkey -e; bindkey "^[[1;5D" backward-word; bindkey "^[[1;5C" forward-word; bindkey "^[[3~" delete-char\n'
            'P=(%s); _n=0; precmd() { _n=$(( (_n+1)%%3 )); PS1=$P[_n+1] }\n'%three+
            '_answer() { print -rn -- "$_n|$CURSOR|$BUFFER"$\'\\1\' >|%s }; zle -N _answer; bindkey "^X^T" _answer\n'%s.file+
            'unset HISTFILE\n'+''.join("print -s -r -- '%s'\n"%l for l in OLD)+s.extra+'\n'); return argv+['-i']
    def ready(s): return any(l.endswith('$') for l in s.p.scr.text())                                      # it has read its start files
    def edit(s):
        k,q=Test.edit(s)
        if q=='PASTE': q='\x1b[200~'+' '.join(s.rnd.choice(s.words) for _ in range(3))+'\x1b[201~'
        if q=='SEARCH': q='\x12'+s.rnd.choice(' '.join(OLD).split())[:s.rnd.randint(1,5)]+'\x1b[C'
        return k,q
    def state(s): n,cur,text=s.answer().split('|',2); return s.prompts[int(n)],text,int(cur)
    def shown(s,text):
        """zsh writes a mark that has no letter to sit on as its code, for example <09c1>"""
        if s.kind=='bash': return text
        out='';base=False
        for c in text:
            if zero(c): out+=c if base and not s.plain else '<%04x>'%ord(c)
            else: out+=c; base=not c.isspace()
        return out
    def check(s,got,at,state):
        prompt,text,cur=state; before=s.shown(text[:cur]); x=Screen(3*s.rows,s.cols); x.feed((prompt+before).replace('\n','\r\n').encode()); r,c=x.cursor()
        if c==s.cols: r,c=r+1,0                                                                            # after the last column the shell is already on the next row
        if at[1]==s.cols: at=at[0]+1,0
        x.feed(s.shown(text)[len(before):].encode()); t=x.text()
        while len(t)>r+1 and not t[-1]: t.pop()
        if len(t)>s.rows-3: return
        top=at[0]-r; return t+['']*(s.rows-top-len(t)),(r,c),got[max(0,top):],(r if top>=0 else at[0],at[1])
    def reset(s): s.p.key('\x03',.03); s.p.key('\x0c',.03); s.p.key('\r'*s.rnd.choice([0,0,1,2,s.rows]),.03)

class Vim(Test):
    commands='''x X dw db de D dd p P J ~ rক u \x12 diw ciwনদী yiwP vep v3ly3p Vjy Vjp \x16jlx \x16jIক\x1c\x0e >> w b e ge fা oকু ggvG$y A। I“ 3h 4l j k %'''.split(' ')
    keys={**{k:v.replace('[','O') if len(v)==3 else v for k,v in ARROWS.items()},'home':'\x1bOH','end':'\x1bOF','enter':'\r','ctrl-w':'\x17','ctrl-u':'\x15',
        **{'normal '+c:NORMAL+c for c in [*commands,'cwকি ']}}
    mode='i'
    def command(s,argv):
        s.write('vimrc',VIM%(s.file,s.extra or 'set nowrap')); s.write('text','\n'.join(OLD)+'\n'); s.write('start','\n'.join(OLD)+'\n')
        return argv+['-u',s.tmp+'/vimrc','-i','NONE',s.tmp+'/text']
    def ready(s): return True
    def edit(s):
        k,q=Test.edit(s)
        if k.startswith('normal '): s.mode='n'
        elif s.mode=='n' and(k not in s.keys or k.startswith('ctrl') or s.rnd.random()<.5): q=NORMAL+'i'+q; s.mode='i'
        return k,q
    def state(s): return json.loads(s.answer())
    def shown(s,text): return re.sub('^(?=%s)'%MN,' ',re.sub('([\u200b-\u200d])%s*'%MN,lambda m:'<%04x>'%ord(m[1]),text))      # vim writes joiners as <200d>
    def check(s,got,at,state):
        text=state['text']; screen=[''.join(r).rstrip() for r in state['screen']]                          # vim's own idea of every cell
        if len(text)>s.rows-7: return
        if not s.extra and max(width(s.shown(l)) for l in text)<s.cols-1: screen=[s.shown(l).rstrip() for l in text]+['~']*(s.rows-1-len(text))      # short lines: from the text
        return screen,tuple(state['at']),got[:s.rows-1],at
    def reset(s): s.p.key(NORMAL+':%d|0r '+s.tmp+'/start|redraw!\ri',.03); s.mode='i'

class Nano(Test):
    keys={**ARROWS,'word-back':'\x1b[1;5D','word-fwd':'\x1b[1;5C','cut':'\x0b','paste':'\x15','enter':'\r','cut-word':'\x1b\x7f','undo':'\x1bu','redo':'\x1be'}
    def command(s,argv): s.write('text','\n'.join(OLD)+'\n'); return argv+['-I',*s.extra.split(),s.tmp+'/text']
    def ready(s): return True
    def state(s):
        """Ctrl-S saves the file, Ctrl-C tells the position"""
        s.p.key('\x13'); s.p.key('\x03'); m=None; end=time.time()+3
        while not m and time.time()<end: m=re.search(r'char +(\d+)/',s.p.scr.text()[s.rows-3]) or s.p.pump(.02)      # on a busy machine the answer to Ctrl-C can take a moment
        with open(s.tmp+'/text',encoding='utf-8') as f: text=f.read()
        before=text[:int(m[1])].split('\n'); return text.split('\n'),len(before)-1,len(before[-1])
    def check(s,got,at,state):
        text,line,cur=state; cols=s.cols; c=width(text[line][:cur]); got=got[1:s.rows-3]; rows=[]; x=Screen(1,3000)
        for l in text: x.clear(); x.c=0; x.feed(l.encode()); rows.append(x.g[0][:x.c])
        if '-S' in s.extra:                                                                                # long lines continue on the next row; a full row gets an empty one after it
            rows=[[''.join(r[i:i+cols]).rstrip() for i in range(0,len(r)+1,cols)] for r in rows]; out=sum(rows,[]); at_=1+len(sum(rows[:line],[]))+c//cols,c%cols
        else:                                                                                              # the line with the cursor moves sideways, the others are cut
            left=0 if c+2<cols else c-6-(c-6)%(cols-8); at_=line+1,c-left; out=[]
            for i,r in enumerate(rows):
                a=left if i==line else 0; y=r[a:a+cols]
                if a and r: y[0:1]=['<']
                if len(r)>a+cols: y[-1]='>'
                out.append(''.join(y).rstrip())
        return (out+['']*(s.rows-4-len(out)),at_,got,at) if len(out)<=s.rows-7 else None
    def reset(s): s.p.key('\x1b\\\x1bT\x0c',.03); s.p.key('\r'.join(OLD),.03)

def run(kind,comparisons,seed,argv):
    rnd=random.Random(seed); t={'vim':Vim,'nano':Nano}.get(kind,Shell)(kind,rnd); inside=option('INSIDE'); tmp=t.tmp; name=os.path.basename(tmp); argv=t.command(argv); bad=[]; done=edits=0; last=[]
    if inside=='tmux': t.write('tmux','set -g status off\n'+option('INCONF','')+'\n'); argv=['tmux','-S',tmp+'/s','-f',tmp+'/tmux','new',shlex.join(argv)]
    if inside=='screen': t.write('screenrc','escape ^]]\nstartup_message off\naltscreen on\n'+option('INCONF','')+'\n'); argv=['screen','-U','-c',tmp+'/screenrc','-S',name,*argv]
    scr=(Window if option('VTE')=='1' else Screen)(t.rows,t.cols); p=t.p=Program(argv,env(tmp),scr,tmp); p.quiet=float(option('QUIET','.07')) if inside else 0
    try:
        p.pump(.3,5)
        while not t.ready(): p.pump(.05)
        t.reset()
        while done<comparisons:
            for _ in range(rnd.choice([1,1,2,3])):
                k,q=t.edit(); last.append(k); edits+=1
                if k=='mark': p.pump()                                                                     # together with other text this key confuses bash 5.3, in every language
                if rnd.random()<.6: p.key(q)
                else: p.send(q)                                                                            # the next key comes at once
            p.pump(.005); got,at=scr.text(),scr.cursor()                                                   # look first and ask then: the answer may draw the line again
            x=t.check(got,at,t.state()); ok=x and x[0]==x[2] and x[1]==x[3]; done+=1                       # x is None when the text has become too long
            if x and not ok: bad.append((last[-5:],*x))
            if not ok or done%40==0: t.reset(); last=[]
    finally:
        if inside=='tmux': os.system('tmux -S %s/s kill-server'%tmp)
        if inside=='screen': os.system('screen -S %s -X quit >/dev/null'%name)
        p.end(); shutil.rmtree(tmp,ignore_errors=True)
    print('%s%s: %d edits, %d comparisons, %d left the screen wrong (%.1f%%)'%(kind,' in '+inside if inside else '',edits,done,len(bad),100*len(bad)/max(1,done))+('  unknown sequences: %s'%scr.unknown if scr.unknown else ''))
    for keys,want,cursor,got,at in bad[:int(option('SHOW','2'))]:
        print('  after',keys,'' if cursor==at else '   the cursor should be at %s, it is at %s'%(cursor,at))
        for i,(a,b) in enumerate(zip(want,got)):
            if a!=b: print('    row %d should be %r\n    %*s        is %r'%(i,a,len(str(i)),'',b))
    return bool(bad)
if __name__=='__main__':
    signal.signal(signal.SIGTERM,lambda *a:sys.exit(1)); sys.exit(run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4:] or [sys.argv[1]]))
