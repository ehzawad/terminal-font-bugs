#!/usr/bin/env python3
"""The ~/.zshenv lines must switch only new, interactive Terminal.app login shells, and must never get in the way."""
import os,pty,re,select,subprocess,sys,tempfile,time
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); H=os.path.expanduser('~/.local/share/bangla-terminal'); z=tempfile.mkdtemp()
subprocess.run([R+'/mac/hook','add',z+'/.zshenv'],check=True); open(z+'/.zshrc','w').write("PS1='%% '\n")
E={'HOME':os.path.expanduser('~'),'USER':os.environ['USER'],'LOGNAME':os.environ['USER'],'SHELL':'/bin/zsh','TERM':'xterm-256color','LANG':'en_US.UTF-8','PATH':'/usr/bin:/bin','ZDOTDIR':z,'TERM_PROGRAM':'Apple_Terminal','SHELL_SESSIONS_DISABLE':'1'}
Q="x=কে; print W=${(m)#x}, login=$options[login], again=${BANGLA_SHELL:-unset}, zero=$0"
def tty(argv,env,line=Q,t=6):
    pid,fd=pty.fork()
    if pid==0: os.execve('/bin/zsh',argv,env)
    out=b'';end=time.time()+t;sent=False;quiet=time.time()
    while time.time()<end:
        if select.select([fd],[],[],.05)[0]:
            try: b=os.read(fd,65536)
            except OSError: break
            if not b: break
            out+=b; quiet=time.time()
        elif time.time()-quiet>.35:
            if sent or not line: break
            os.write(fd,line.encode()+b'\r'); sent=True; quiet=time.time()
    try: os.kill(pid,9)
    except OSError: pass
    os.waitpid(pid,0); return out.decode('utf8','replace')
def grab(o): m=re.findall(r'W=(\d), login=(\w+), again=(\w+), zero=(\S+)',o); return m[-1] if m else o[-200:]
bad=0
def check(name,got,want):
    global bad; ok=got==want; bad+=not ok; print(('ok   ' if ok else 'FAIL ')+name+('' if ok else f': got {got!r}, wanted {want!r}'))
check('new Terminal window switches',grab(tty(['-zsh'],E)),('2','on','unset','-zsh'))
check('another terminal app is left alone',grab(tty(['-zsh'],{**E,'TERM_PROGRAM':'iTerm.app'})),('1','on','unset','-zsh'))
check('inside tmux is left alone',grab(tty(['-zsh'],{**E,'TERM':'tmux-256color'})),('1','on','unset','-zsh'))
check('typing "zsh" in a window is left alone',grab(tty(['zsh'],E))[:2],('1','off'))
run=lambda a,**k:subprocess.run(['/bin/zsh']+a,env=E,capture_output=True,text=True,timeout=10,**k).stdout.strip()
check('zsh -c',run(['-c','x=কে; print ${(m)#x}']),'1'); check('zsh -lc',run(['-lc','print hi']),'hi'); check('zsh -ilc (how apps read your settings)',run(['-ilc','print hi']),'hi')
check('zsh -ilc on a terminal',re.sub(r'\s','',re.sub(r'\x1b\][^\x07]*\x07|\x1b\[[0-9;?]*\w','',tty(['zsh','-ilc','print hi'],E,line=''))),'hi')
check('commands piped into zsh -l',run(['-l'],input='print piped\n'),'piped')
s=z+'/s.sh'; open(s,'w').write('#!/bin/zsh\nprint script $1\n'); check('scripts',run([s,'arg']),'script arg')
print('all good' if not bad else f'{bad} failed'); sys.exit(bool(bad))
