#!/usr/bin/env python3
"""mac/install and mac/uninstall must bring back exactly what was there before. Runs copies of them in a throw-away home folder; Terminal, `defaults` and `open` are stand-ins, so your own settings are never touched."""
import json,os,shutil,stat,subprocess,sys,tempfile
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T=tempfile.mkdtemp(); bad=0
STAND_IN='''#!%s
import json,os,plistlib,sys
F=os.environ['STATE']; S=json.load(open(F)); me=os.path.basename(sys.argv[0]); a=sys.argv[1:]; P=S['profiles']; W=S['windows']
def names(n): assert n in P,n; return n
def end(code=0): json.dump(S,open(F,'w')); sys.exit(code)
if me=='defaults':
    if a[0]=='export': open(a[2],'w').write('settings from before')
    else: print(S[a[2].split()[0].lower()])
elif me=='open':      # Terminal names a profile after its file and opens a window with it
    n=os.path.basename(a[-1])[:-len('.terminal')]; assert n not in P,n; P[n]=plistlib.load(open(a[-1],'rb')); W.append([max([0]+[i for i,_ in W])+1,n])
elif S.get('deaf'): sys.exit('Terminal got an error: AppleEvent timed out. (-1712)')
elif a[0]=='-e':
    what=a[3]; n=a[a.index('--')+1]
    if 'exists' in what: print(str(n in P).lower())
    if 'id of every window' in what: print(', '.join(str(i) for i,_ in W))
    for k in('default','startup'):
        if 'set %%s settings'%%k in what: S[k]=names(n)
else:
    text=sys.stdin.read(); a=a[1:]
    if 'set name of settings set' in text:      # mac/install
        new,old,source,n=a[:4]; known=a[4:]
        def rename(x,y):
            P[y]=P.pop(names(x))
            for k in('default','startup'): S[k]=y if S[k]==x else S[k]
        if new in P:
            if n in P: rename(n,old)
            if S.get('cut')==1: end('the connection to Terminal was lost')
            rename(new,n)
        if S.get('cut')==2: end('the connection to Terminal was lost')
        for k in('default','startup'): S[k]=n if S[k]==old else S[k]
        W[:]=[[i,p] for i,p in W if not(p==new and known and str(i) not in known)]
        for w in W: w[1]=n if w[1] in(new,old,source,n) else w[1]
        P.pop(old,0)
    else:
        old=[x if x in P else names('Basic') for x in a[:2]]
        for n in a[2:]:
            for k,o in zip(('default','startup'),old): S[k]=o if S[k]==n else S[k]
            for w in W: w[1]=old[0] if w[1]==n else w[1]
            P.pop(n,0)
        print(S['default'])
end()
'''%sys.executable
HELPER='''#!%s
import json,os,plistlib,sys
job,*a=sys.argv[1:]; P=json.load(open(os.environ['STATE']))['profiles']; font='BanglaTerminal-Light'
if job=='name-of': print((font+'-'+open(a[0]).read()).removesuffix('-first'))
if job=='wait-for': assert os.path.exists(os.environ['HOME']+'/Library/Fonts/'+a[0]+'.ttf'),a
if job=='outdated': print('\\n'.join(n for n,p in P.items() if p.get('font',a[0])!=a[0]))
if job=='make': plistlib.dump({**P[a[0]],'font':a[2]},open(a[1],'wb'))
if job=='check': assert P[a[0]]['font']==a[1]
'''%sys.executable
def put(path,text):
    os.makedirs(os.path.dirname(path),exist_ok=True); open(path,'w').write(text); os.chmod(path,0o755)
for n in('osascript','defaults','open'): put(T+'/bin/'+n,STAND_IN)
shutil.copytree(R+'/mac',T+'/repo/mac'); put(T+'/repo/mac/make-profile.js',HELPER)
class Mac:
    """one imaginary Mac"""
    count=0
    def __init__(s,default='Pro',startup='Basic',profiles=('Basic','Pro','Ocean'),zshenv=None):
        Mac.count+=1; s.home='%s/home%d'%(T,Mac.count); os.makedirs(s.home); s.file=s.home+'.json'; s.set(default=default,startup=startup,profiles={p:{} for p in profiles},windows=[[1,default],[2,'Basic']]); s.font('one')
        if zshenv is not None: open(s.home+'/.zshenv','w').write(zshenv)
    def set(s,**k): d=json.load(open(s.file)) if os.path.exists(s.file) else {}; json.dump({**d,**k},open(s.file,'w'))
    def font(s,text): put(T+'/repo/font/BanglaTerminal-Light.ttf',text)
    def run(s,what): r=subprocess.run([T+'/repo/mac/'+what],env={'HOME':s.home,'STATE':s.file,'PATH':T+'/bin:/usr/bin:/bin'},capture_output=True,text=True); s.said=r.stdout+r.stderr; return r.returncode
    def state(s): return json.load(open(s.file))
    def terminal(s): d=s.state(); return d['default'],d['startup'],list(d['profiles']),[p for _,p in d['windows']]
    def fonts(s): return sorted(os.listdir(s.path('Library/Fonts')))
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
d=m.state(); d['profiles']['Pro Bangla']['size']=14; d['profiles']['My copy']=dict(d['profiles']['Pro Bangla']); d['windows'].append([7,'My copy']); m.set(**d); m.font('two'); state=m.terminal()
check('update: every profile with the font gets the new one, and so do open windows',m,(m.run('install'),m.terminal(),{n:p for n,p in m.state()['profiles'].items() if p},m.fonts(),'nothing to quit' in m.said),(0,state,{n:dict(font='BanglaTerminal-Light-two',size=14) for n in('Pro Bangla','My copy')},['BanglaTerminal-Light-two.ttf'],True))
state=m.terminal(),m.files(); check('... and once more changes nothing',m,(m.run('install'),(m.terminal(),m.files())),(0,state)); d=m.state(); del d['profiles']['My copy']; d['windows']=[[1,'Pro Bangla'],[2,'Basic']]; m.set(**d)
check('uninstall',m,(m.run('uninstall'),*m.terminal()),(0,*before)); check('... leaves only the copy of the settings',m,m.files(),sorted(REST+['.zshenv'])); check('... and your ~/.zshenv',m,m.read('.zshenv'),'export A=1\n')
check('uninstall again',m,(m.run('uninstall'),m.said),(0,'nothing to undo\n'))
m=Mac(); m.run('install'); m.set(default='Ocean'); check('another default chosen later: install',m,(m.run('install'),*m.terminal()[:2]),(0,'Ocean Bangla','Ocean Bangla')); check('... uninstall',m,(m.run('uninstall'),*m.terminal()[:3]),(0,'Ocean','Basic',['Basic','Pro','Ocean'])); check('... no files left',m,m.files(),REST)
m=Mac(); m.run('install'); m.set(deaf=1); check('Terminal does not answer: uninstall says so',m,(m.run('uninstall'),'remove there: Pro Bangla' in m.said),(1,True)); m.set(deaf=0); check('... and can be repeated',m,(m.run('uninstall'),*m.terminal()[:3],m.files()),(0,'Pro','Basic',['Basic','Pro','Ocean'],REST))
odd='-e "my" /pro:file\\ $HOME'; m=Mac(default=odd,startup=odd,profiles=['Basic',odd]); check('odd characters in the name',m,(m.run('install'),m.terminal()[0],m.run('uninstall'),*m.terminal()[:3],m.files()),(0,odd+' Bangla',0,odd,odd,['Basic',odd],REST))
m=Mac(profiles=['Basic','Pro','Pro Bangla']); check('a profile of that name that was yours is not touched',m,(m.run('install'),m.terminal()[0],m.run('install'),m.terminal()[0],m.run('uninstall'),*m.terminal()[:3]),(0,'Pro Bangla 2',0,'Pro Bangla 2',0,'Pro','Basic',['Basic','Pro','Pro Bangla']))
m=Mac(); m.run('install'); d=m.state()['profiles']; m.set(profiles={n:d[n] for n in('Basic','Pro Bangla')}); check('the old profile is gone: Basic instead',m,(m.run('uninstall'),*m.terminal()[:3]),(0,'Basic','Basic',['Basic']))
m=Mac(); m.run('install'); [os.remove(m.path(OURS+f)) for f in('made-profiles','previous-startup')]; check('installed by the first version: uninstall',m,(m.run('uninstall'),*m.terminal()[:3],m.files()),(0,'Pro','Pro',['Basic','Pro','Ocean'],REST))
m=Mac(); m.run('install'); [os.remove(m.path(OURS+f)) for f in('made-profiles','previous-startup')]; m.run('install'); check('... or updated first',m,(m.run('uninstall'),*m.terminal()[:3]),(0,'Pro','Pro',['Basic','Pro','Ocean']))
m=Mac(); m.font('first'); m.run('install'); check('installed when the font had only one name',m,(m.fonts(),m.state()['profiles']['Pro Bangla']['font']),(['BanglaTerminal-Light.ttf'],'BanglaTerminal-Light')); m.font('one'); check('... and updated',m,(m.run('install'),m.fonts(),m.state()['profiles']['Pro Bangla']['font'],*m.terminal()),(0,['BanglaTerminal-Light-one.ttf'],'BanglaTerminal-Light-one','Pro Bangla','Pro Bangla',['Basic','Pro','Ocean','Pro Bangla'],['Pro Bangla','Basic','Pro Bangla']))
m.set(deaf=1); m.font('two'); check('Terminal does not answer: the update stops and the old font stays',m,(m.run('install'),'does not answer' in m.said,m.fonts()),(1,True,['BanglaTerminal-Light-one.ttf','BanglaTerminal-Light-two.ttf'])); m.set(deaf=0)
new,old='bangla-terminal-new','bangla-terminal-old'; shutil.copytree(m.home,m.home+'x'); shutil.copy(m.file,m.home+'x.json')
for cut,left in((1,[new,old]),(2,[old,'Pro Bangla'])):
    for then in('run again','uninstalled instead'):
        shutil.rmtree(m.home); shutil.copytree(m.home+'x',m.home); shutil.copy(m.home+'x.json',m.file); m.set(cut=cut); check('cut off in the middle (%d)'%cut,m,(m.run('install'),m.terminal()[0],sorted(m.terminal()[2])),(1,old,sorted(['Basic','Pro','Ocean',*left]))); m.set(cut=0)
        if then=='run again': check('... and run again',m,(m.run('install'),m.fonts(),m.state()['profiles']['Pro Bangla']['font'],*m.terminal()),(0,['BanglaTerminal-Light-two.ttf'],'BanglaTerminal-Light-two','Pro Bangla','Pro Bangla',['Basic','Pro','Ocean','Pro Bangla'],['Pro Bangla','Basic','Pro Bangla']+['Pro Bangla']*(len(m.terminal()[3])-3)))
        else: check('... or uninstalled instead',m,(m.run('uninstall'),*m.terminal()[:3],m.files()),(0,'Pro','Basic',['Basic','Pro','Ocean'],REST))
m=Mac(); m.run('install'); d=m.state(); d['profiles']['Mine']=dict(font='BanglaTerminal-Light'); d['windows'].append([9,'Mine']); d.update(default='Ocean',startup='Mine'); m.set(**d); check('a window keeps its own profile, whatever the default is',m,(m.run('install'),*m.terminal()),(0,'Ocean Bangla','Ocean Bangla',['Basic','Pro','Ocean','Pro Bangla','Ocean Bangla','Mine'],['Pro Bangla','Basic','Pro Bangla','Mine','Ocean Bangla']))
m=Mac(zshenv='# mine\n'); m.run('install'); [os.remove(m.path(OURS+f)) for f in('made-profiles','previous-startup','previous-profile')]; m.run('uninstall'); check('nothing written down: the files still go',m,([f for f in m.files() if not f.endswith('.terminal')],m.read('.zshenv')),(sorted(REST+['.zshenv']),'# mine\n'))
shutil.rmtree(T); print('RESULT:','%d faults'%bad if bad else 'no faults'); sys.exit(bool(bad))
