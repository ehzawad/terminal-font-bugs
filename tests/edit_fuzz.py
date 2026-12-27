#!/usr/bin/env python3
"""Does the screen show what the program really holds?

Runs a shell (or vim) on a pseudo-terminal, applies random edits to Bangla text, and after every edit compares the screen of a
small terminal emulator that follows Terminal.app's width rules (vowel signs that take space: 1 cell, marks that do not: 0)
with the program's own buffer and cursor.      usage: edit_fuzz.py zsh|vim ROUNDS SEED PROGRAM [ARGS...]"""
import os,pty,random,re,select,sys,tempfile,time,unicodedata,fcntl,termios,struct
kind,rounds,seed,argv=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4:]; rnd=random.Random(seed); ROWS,COLS=30,200
WORDS='আমার সোনার বাংলা আমি তোমায় ভালোবাসি স্ত্রী ক্ষমা রাষ্ট্রপতি স্বাধীনতা কে কি কেন কৃষ্ণচূড়া কর্তৃপক্ষ আর্থিক দুঃখ চাঁদ হ্যাঁ বিশ্ববিদ্যালয় আস্সালামুলাইকুম পৌঁছে খুঁজে ১২৩ ok ls'.split()
if kind=='zsh' and os.environ.get('JOINERS','1')=='1': WORDS+=['র\u200d্যাব','ক্\u200cষ']           # vim shows joiners as <200d> by design, so they are left out there
LETTERS=list('কখগতনপবমরলশসহ')+list('ািীুূেৈোৌ')+['্','ঁ','ং',' ','x']
width=lambda s:sum(unicodedata.category(c)!='Mn' for c in s)
def zsh_view(s,start=''):
    """zsh writes a mark that has no letter to sit on (after a space, a joiner or at the start) as its code, e.g. <09c1>"""
    out='';base=False
    for c in s:
        if unicodedata.category(c)=='Mn': out+=c if base else '<%04x>'%ord(c)
        else: out+=c; base=not(c.isspace() or c in '\u200c\u200d')
    return out
class Screen:
    def __init__(s): s.g=[[' ']*COLS for _ in range(ROWS)]; s.r=s.c=0; s.top,s.bot=0,ROWS-1; s.reply=b''; s.pend=b''
    def feed(s,b):
        t=(s.pend+b); s.pend=b''
        try: x=t.decode()
        except UnicodeDecodeError as e:
            if len(t)-e.start>3: raise
            s.pend=t[e.start:]; x=t[:e.start].decode()
        i=0
        while i<len(x):
            ch=x[i]
            if ch=='\x1b':
                m=re.compile(r'\x1b\[([?>=!]?)([0-9;:]*)([ -/]*)([@-~])').match(x,i)
                if m: s.csi(m[1]+m[3],[int(v) if v.isdigit() else 0 for v in m[2].split(';')],m[4]); i=m.end(); continue
                m=re.compile(r'\x1b(?:\][^\x07\x1b]*(?:\x07|\x1b\\)|P[^\x1b]*\x1b\\|[()][A-Za-z0-9]|[=>78MDEHc])').match(x,i)
                if m:
                    if m[0]=='\x1bM':
                        if s.r==s.top: s.lines(s.top,-1)
                        else: s.r=max(0,s.r-1)
                    i=m.end(); continue
                s.pend=x[i:].encode(); return
            i+=1
            if ch=='\r': s.c=0
            elif ch=='\n':
                if s.r==s.bot: s.lines(s.top,1)
                else: s.r=min(ROWS-1,s.r+1)
            elif ch=='\b': s.c=max(0,s.c-1)
            elif ch=='\t': s.c=min(COLS-1,(s.c//8+1)*8)
            elif ch<' ' or ch=='\x7f': pass
            elif unicodedata.category(ch)=='Mn':
                if s.c: s.g[s.r][s.c-1]+=ch
            else: s.g[s.r][min(s.c,COLS-1)]=ch; s.c+=1
    def lines(s,at,n):
        """n>0: delete n lines at row `at`, pulling up; n<0: insert, pushing down (inside the scroll region)"""
        for _ in range(min(abs(n),ROWS)):
            if n>0: s.g.pop(at); s.g.insert(s.bot,[' ']*COLS)
            else: s.g.pop(s.bot); s.g.insert(at,[' ']*COLS)
    def csi(s,p,n,f):
        a=n[0] or 1
        if p: return
        if f=='r': s.top=a-1; s.bot=(n[1] if len(n)>1 and n[1] else ROWS)-1; s.r=s.c=0
        elif f in 'LM' and s.top<=s.r<=s.bot: s.lines(s.r,a if f=='M' else -a); s.c=0
        elif f in 'ST': s.lines(s.top,a if f=='S' else -a)
        if f=='C': s.c=min(COLS-1,s.c+a)
        elif f=='D': s.c=max(0,s.c-a)
        elif f=='A': s.r=max(0,s.r-a)
        elif f=='B': s.r=min(ROWS-1,s.r+a)
        elif f=='G': s.c=a-1
        elif f=='d': s.r=a-1
        elif f in 'Hf': s.r=a-1; s.c=(n[1] if len(n)>1 and n[1] else 1)-1
        elif f=='K':
            r=s.g[s.r]; lo,hi={0:(s.c,COLS),1:(0,s.c+1),2:(0,COLS)}[n[0]]; r[lo:hi]=[' ']*(hi-lo)
        elif f=='J':
            if n[0]==0: s.csi('',[0],'K'); [s.g.__setitem__(i,[' ']*COLS) for i in range(s.r+1,ROWS)]
            elif n[0]>=2: s.g=[[' ']*COLS for _ in range(ROWS)]
        elif f=='P': r=s.g[s.r]; del r[s.c:s.c+a]; r+=[' ']*(COLS-len(r))
        elif f=='@': r=s.g[s.r]; r[s.c:s.c]=[' ']*a; del r[COLS:]
        elif f=='X': r=s.g[s.r]; hi=min(COLS,s.c+a); r[s.c:hi]=[' ']*(hi-s.c)
        elif f=='n' and n[0]==6: s.reply+=b'\x1b[%d;%dR'%(s.r+1,s.c+1)
tmp=tempfile.mkdtemp(); dump=tmp+'/dump'
open(tmp+'/.zshrc','w').write('''PS1='%%%% '; unset RPS1; bindkey -e; KEYTIMEOUT=1; unsetopt zle_bracketed_paste 2>/dev/null; unset zle_bracketed_paste; WORDCHARS=${WORDCHARS}
_d() { print -r -- "$CURSOR|$BUFFER" > %s.new; mv %s.new %s }; zle -N _d; bindkey '^T' _d\n'''%(dump,dump,dump))
open(tmp+'/vimrc','w').write('''set nocompatible encoding=utf-8 nomore shortmess+=I noruler noshowcmd noshowmode laststatus=0 nowrap ttimeoutlen=5 noswapfile viminfo= t_RV= t_u7= t_RB= t_RF=
func! D()\n call writefile([(virtcol('.'))."|".line('.')]+getline(1,'$'),"%s.new")\n call rename("%s.new","%s")\n return ""\nendf
inoremap <silent> <C-T> <C-R>=D()<CR>\nnnoremap <silent> <C-T> :call D()<CR>\n'''%(dump,dump,dump))
env={'HOME':os.path.expanduser('~'),'USER':os.environ.get('USER','x'),'LOGNAME':os.environ.get('USER','x'),'SHELL':'/bin/zsh','TERM':'xterm-256color','LANG':'en_US.UTF-8','PATH':'/usr/bin:/bin','ZDOTDIR':tmp,'SHELL_SESSIONS_DISABLE':'1'}
if kind=='vim': argv=argv+['-u',tmp+'/vimrc','-i','NONE']
pid,fd=pty.fork()
if pid==0: os.chdir(tmp); os.execve(argv[0],argv,env)
fcntl.ioctl(fd,termios.TIOCSWINSZ,struct.pack('HHHH',ROWS,COLS,0,0)); scr=Screen()
def pump(quiet=.012,limit=1.0):
    end=time.time()+limit; last=time.time()
    while time.time()<end and time.time()-last<quiet:
        if select.select([fd],[],[],.004)[0]:
            scr.feed(os.read(fd,65536)); last=time.time()
            if scr.reply: os.write(fd,scr.reply); scr.reply=b''
def state():
    if os.path.exists(dump): os.remove(dump)
    os.write(fd,b'\x14'); t=time.time()
    while not os.path.exists(dump):
        pump(.004,.02)
        if time.time()-t>3: raise SystemExit('program stopped answering')
    pump(); r=open(dump,encoding='utf-8').read(); return r[:-1] if r.endswith('\n') else r
pump(.4,4); bad=[]; checks=0
K={'left':'\x1b[D','right':'\x1b[C','home':'\x01','end':'\x05','bs':'\x7f','word-back':'\x1bb','word-fwd':'\x1bf','del-word':'\x17','kill-end':'\x0b'} if kind=='zsh' else {'left':'\x1bOD','right':'\x1bOC','up':'\x1bOA','down':'\x1bOB','bs':'\x7f','enter':'\r','del-word':'\x17','home':'\x1bOH','end':'\x1bOF'}
if kind=='vim': os.write(fd,b'i'); pump()
hist=[]
for n in range(rounds):
    if kind=='zsh' and n%40==39: os.write(fd,b'\x03'); pump(.05); hist=[]; scr.g=[[' ']*COLS for _ in range(ROWS)]; os.write(fd,b'\x0c'); pump(.03)
    x=rnd.random()
    if x<.30: k=rnd.choice(WORDS)+' '; os.write(fd,k.encode())
    elif x<.50: k=rnd.choice(LETTERS); os.write(fd,k.encode())
    else: k=rnd.choice(['left']*6+['right']*3+['bs']*4+[q for q in K if q not in('left','right','bs')]); os.write(fd,K[k].encode())
    hist.append(k); pump(); s=state(); checks+=1
    if kind=='zsh':
        cur,buf=s.split('|',1); cur=int(cur); want='% '+zsh_view(buf); row=scr.r; got=''.join(scr.g[row]); col=2+width(zsh_view(buf[:cur]))
        if width(want)>=COLS-2: os.write(fd,b'\x03'); pump(.05); hist=[]; continue
        ok=got.rstrip()==want.rstrip() and scr.c==col
    else:
        h,*lines=s.split('\n'); v,l=map(int,h.split('|'))
        if len(lines)>ROWS-3 or max(map(width,lines))>COLS-5: os.write(fd,b'\x1bggdGi'); pump(.05); hist=[]; continue
        lines=[(' ' if q and unicodedata.category(q[0])=='Mn' else '')+q for q in lines]      # vim puts a stray mark on a blank
        got='\n'.join(''.join(scr.g[i]).rstrip() for i in range(len(lines))); want='\n'.join(q.rstrip() for q in lines); ok=got==want and (scr.r,scr.c)==(l-1,v-1); col=v-1
    if not ok:
        bad.append((n,hist[-4:],want,got.rstrip(),col,scr.c))
        if kind=='zsh': os.write(fd,b'\x03'); pump(.05); hist=[]; scr.g=[[' ']*COLS for _ in range(ROWS)]; os.write(fd,b'\x0c'); pump(.03)
        else: os.write(fd,b'\x1b:redraw!\ri'); pump(.05)
try: os.kill(pid,9); os.waitpid(pid,0)
except OSError: pass
print(f'{checks} edits checked, {len(bad)} left the screen wrong ({100*len(bad)/max(1,checks):.0f}%)')
for b in bad[:int(os.environ.get('SHOW','2'))]: print(f'   after {b[1]}: holds {b[2]!r}\n   {"":>10} shows {b[3]!r}  cursor should be {b[4]}, is {b[5]}')
sys.exit(bool(bad))
