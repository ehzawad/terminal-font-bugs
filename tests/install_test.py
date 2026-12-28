#!/usr/bin/env python3
"""mac/install and mac/uninstall must bring back exactly what was there before. Runs copies of them in a throw-away home folder; Terminal, `defaults` and `open` are stand-ins, so your own settings are never touched."""
import json,os,shutil,stat,subprocess,sys,tempfile
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T=tempfile.mkdtemp(); bad=0
STAND_IN='''#!%s
import json,os,plistlib,sys
F=os.environ['STATE']; S=json.load(open(F)); me=os.path.basename(sys.argv[0]); a=sys.argv[1:]
def names(n): assert n in S['profiles'],n; return n
if me=='defaults':
    if a[0]=='export': open(a[2],'w').write('settings from before')
    else: print(S[a[2].split()[0].lower()])
elif me=='open': S['profiles'].append(plistlib.load(open(a[-1],'rb'))['name']); S['windows'].append(S['profiles'][-1])
elif S.get('deaf'): sys.exit('Terminal got an error: AppleEvent timed out. (-1712)')
elif a[0]=='-e':
    what=a[3]; n=a[a.index('--')+1]
    if 'exists' in what: print(str(n in S['profiles']).lower())
    for k in('default','startup'):
        if 'set %%s settings'%%k in what: S[k]=names(n)
else:
    text=sys.stdin.read(); a=a[1:]
    if 'delete settings set' in text:
        old=[x if x in S['profiles'] else names('Basic') for x in a[:2]]
        for n in a[2:]:
            for k,o in zip(('default','startup'),old):
                if S[k]==n: S[k]=o
            S['windows']=[old[0] if w==n else w for w in S['windows']]; S['profiles']=[p for p in S['profiles'] if p!=n]
        print(S['default'])
    else: S['windows']=[a[1] if w==a[0] else w for w in S['windows']]
json.dump(S,open(F,'w'))
'''%sys.executable
MAKE='''#!%s
import plistlib,sys; plistlib.dump({'name':sys.argv[1],'from':sys.argv[3]},open(sys.argv[2],'wb'))
'''%sys.executable
def put(path,text):
    os.makedirs(os.path.dirname(path),exist_ok=True); open(path,'w').write(text); os.chmod(path,0o755)
for n in('osascript','defaults','open'): put(T+'/bin/'+n,STAND_IN)
shutil.copytree(R+'/mac',T+'/repo/mac'); put(T+'/repo/mac/make-profile.js',MAKE)
class Mac:
    """one imaginary Mac"""
    count=0
    def __init__(s,default='Pro',startup='Basic',profiles=('Basic','Pro','Ocean'),zshenv=None):
        Mac.count+=1; s.home='%s/home%d'%(T,Mac.count); os.makedirs(s.home); s.file=s.home+'.json'; s.set(default=default,startup=startup,profiles=list(profiles),windows=[default,'Basic']); s.font('one')
        if zshenv is not None: open(s.home+'/.zshenv','w').write(zshenv)
    def set(s,**k): d=json.load(open(s.file)) if os.path.exists(s.file) else {}; json.dump({**d,**k},open(s.file,'w'))
    def font(s,text): put(T+'/repo/font/BanglaTerminal-Light.ttf',text)
    def run(s,what): r=subprocess.run([T+'/repo/mac/'+what],env={'HOME':s.home,'STATE':s.file,'PATH':T+'/bin:/usr/bin:/bin'},capture_output=True,text=True); s.said=r.stdout+r.stderr; return r.returncode
    def terminal(s): d=json.load(open(s.file)); return d['default'],d['startup'],d['profiles'],d['windows']
    def path(s,p): return s.home+'/'+p
    def read(s,p): return open(s.path(p)).read() if os.path.exists(s.path(p)) else None
    def files(s): return sorted(os.path.relpath(os.path.join(d,f),s.home) for d,_,fs in os.walk(s.home) for f in fs)
def check(name,mac,got,want):
    global bad; ok=got==want; bad+=not ok; print(('ok   ' if ok else 'FAIL ')+name+('' if ok else ': got %r, wanted %r\n%s'%(got,want,mac.said)))
OURS='.local/share/bangla-terminal/'; REST=[OURS+'terminal-settings-before.plist']
m=Mac(zshenv='export A=1'); before=m.terminal()
check('install',m,(m.run('install'),*m.terminal()),(0,'Pro Bangla','Pro Bangla',['Basic','Pro','Ocean','Pro Bangla'],['Pro Bangla','Basic','Pro Bangla']))
check('... keeps a last line of ~/.zshenv without a line end',m,subprocess.run(['/bin/zsh','-fc','source ~/.zshenv; print $A'],env={'HOME':m.home},capture_output=True,text=True).stdout,'1\n')
state=m.terminal(),m.files(),m.read('.zshenv'); check('second run changes nothing',m,(m.run('install'),(m.terminal(),m.files(),m.read('.zshenv'))),(0,state))
m.font('two'); check('update replaces the font and says so',m,(m.run('install'),m.read('Library/Fonts/BanglaTerminal-Light.ttf'),'quit Terminal' in m.said),(0,'two',True))
m.set(windows=['Pro','Basic']); check('uninstall',m,(m.run('uninstall'),*m.terminal()),(0,*before)); check('... leaves only the copy of the settings',m,m.files(),sorted(REST+['.zshenv'])); check('... and your ~/.zshenv',m,m.read('.zshenv'),'export A=1\n')
check('uninstall again',m,(m.run('uninstall'),m.said),(0,'nothing to undo\n'))
m=Mac(); m.run('install'); m.set(default='Ocean'); check('another default chosen later: install',m,(m.run('install'),*m.terminal()[:2]),(0,'Ocean Bangla','Ocean Bangla')); check('... uninstall',m,(m.run('uninstall'),*m.terminal()[:3]),(0,'Ocean','Basic',['Basic','Pro','Ocean'])); check('... no files left',m,m.files(),REST)
m=Mac(); m.run('install'); m.set(deaf=1); check('Terminal does not answer: uninstall says so',m,(m.run('uninstall'),'remove there: Pro Bangla' in m.said),(1,True)); m.set(deaf=0); check('... and can be repeated',m,(m.run('uninstall'),*m.terminal()[:3],m.files()),(0,'Pro','Basic',['Basic','Pro','Ocean'],REST))
odd='-e "my" /profile\\ $HOME'; m=Mac(default=odd,startup=odd,profiles=['Basic',odd]); check('odd characters in the name',m,(m.run('install'),m.terminal()[0],m.run('uninstall'),*m.terminal()[:3],m.files()),(0,odd+' Bangla',0,odd,odd,['Basic',odd],REST))
m=Mac(profiles=['Basic','Pro','Pro Bangla']); check('a profile of that name that was yours is not touched',m,(m.run('install'),m.terminal()[0],m.run('install'),m.terminal()[0],m.run('uninstall'),*m.terminal()[:3]),(0,'Pro Bangla 2',0,'Pro Bangla 2',0,'Pro','Basic',['Basic','Pro','Pro Bangla']))
m=Mac(); m.run('install'); m.set(profiles=['Basic','Pro Bangla']); check('the old profile is gone: Basic instead',m,(m.run('uninstall'),*m.terminal()[:3]),(0,'Basic','Basic',['Basic']))
m=Mac(); m.run('install'); [os.remove(m.path(OURS+f)) for f in('made-profiles','previous-startup')]; check('installed by the first version: uninstall',m,(m.run('uninstall'),*m.terminal()[:3],m.files()),(0,'Pro','Pro',['Basic','Pro','Ocean'],REST))
m=Mac(); m.run('install'); [os.remove(m.path(OURS+f)) for f in('made-profiles','previous-startup')]; m.run('install'); check('... or updated first',m,(m.run('uninstall'),*m.terminal()[:3]),(0,'Pro','Pro',['Basic','Pro','Ocean']))
m=Mac(zshenv='# mine\n'); m.run('install'); [os.remove(m.path(OURS+f)) for f in('made-profiles','previous-startup','previous-profile')]; m.run('uninstall'); check('nothing written down: the files still go',m,([f for f in m.files() if not f.endswith('.terminal')],m.read('.zshenv')),(sorted(REST+['.zshenv']),'# mine\n'))
shutil.rmtree(T); print('RESULT:','%d faults'%bad if bad else 'no faults'); sys.exit(bool(bad))
