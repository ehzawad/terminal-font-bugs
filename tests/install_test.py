#!/usr/bin/env python3
"""mac/install and mac/uninstall must bring back exactly what was there before. Runs copies of them in a throw-away home folder; Terminal, `defaults`, `open` and make-profile.js are stand-ins, so your own settings are never touched; the AppleScript in both and make-profile.js itself have to be tried in Terminal after a change to them."""
import json,os,shutil,subprocess,sys,tempfile,threading
from concurrent.futures import ThreadPoolExecutor
from itertools import count
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T=tempfile.mkdtemp(); mine=threading.local(); GROUPS=[]
STAND_IN='''#!%s
import json,os,plistlib,sys
F=os.environ['STATE']; S=json.load(open(F)); me=os.path.basename(sys.argv[0]); a=sys.argv[1:]; P=S['profiles']; W=S['windows']
def names(n): assert n in P,n; return n
def end(code=0): json.dump(S,open(F,'w')); sys.exit(code)
if me=='defaults':
    if a[0]=='export': open(a[2],'w').write('settings with '+', '.join(P))
    else: print(S[a[2].split()[0].lower()])
elif me=='open':      # Terminal names a profile after its file and opens a window with it
    n=os.path.basename(a[-1])[:-len('.terminal')]; assert n not in P,n; P[n]=plistlib.load(open(a[-1],'rb')); S.get('drops') and P[n].pop('font'); W.append([max([0]+[i for i,_ in W])+1,n])
elif S.get('deaf'): sys.exit('Terminal got an error: AppleEvent timed out. (-1712)')
elif a[0]=='-e':
    what=a[3]; n=a[a.index('--')+1]
    if 'exists' in what: print(str(n in P).lower())
    if 'id of every window' in what: print(', '.join(str(i) for i,_ in W))
    if 'delete' in what:
        P.pop(names(n))
        for w in W: w[1]=S['default'] if w[1]==n else w[1]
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
if job=='uses': print('yes' if 'font' in P.get(a[0],{}) else '')
if job=='make': plistlib.dump({**P[a[0]],'font':a[2]},open(a[1],'wb'))
if job=='check': assert P[a[0]]['font']==a[1]
'''%sys.executable
def put(path,text):
    os.makedirs(os.path.dirname(path),exist_ok=True); open(path,'w').write(text); os.chmod(path,0o755)
for n in('osascript','defaults','open'): put(T+'/bin/'+n,STAND_IN)
shutil.copytree(R+'/mac',T+'/repo/mac'); put(T+'/repo/mac/make-profile.js',HELPER)
class Mac:
    """one imaginary Mac, with a repository of its own"""
    numbers=count(1)
    def __init__(s,default='Pro',startup='Basic',profiles=('Basic','Pro','Ocean'),zshenv=None):
        s.home='%s/home%d'%(T,next(Mac.numbers)); os.makedirs(s.home); s.repo=s.home+'-repo'; shutil.copytree(T+'/repo',s.repo); s.file=s.home+'.json'; s.set(default=default,startup=startup,profiles={p:{} for p in profiles},windows=[[1,default],[2,'Basic']]); s.font('one')
        if zshenv is not None: open(s.home+'/.zshenv','w').write(zshenv)
    def set(s,**k): d=json.load(open(s.file)) if os.path.exists(s.file) else {}; json.dump({**d,**k},open(s.file,'w'))
    def font(s,text): put(s.repo+'/font/BanglaTerminal-Light.ttf',text)
    def run(s,what): r=subprocess.run([s.repo+'/mac/'+what],env={'HOME':s.home,'STATE':s.file,'PATH':T+'/bin:/usr/bin:/bin'},capture_output=True,text=True); s.said=r.stdout+r.stderr; return r.returncode
    def state(s): return json.load(open(s.file))
    def terminal(s): d=s.state(); return d['default'],d['startup'],list(d['profiles']),[p for _,p in d['windows']]
    def fonts(s): return sorted(os.listdir(s.path('Library/Fonts')))
    def path(s,p): return s.home+'/'+p
    def read(s,p): return open(s.path(p)).read() if os.path.exists(s.path(p)) else None
    def files(s): return sorted(os.path.relpath(os.path.join(d,f),s.home) for d,_,fs in os.walk(s.home) for f in fs)
def check(name,mac,got,want): ok=got==want; mine.said.append((ok,('ok   ' if ok else 'FAIL ')+name+('' if ok else ': got %r, wanted %r\n%s'%(got,want,mac.said))))
def group(f): GROUPS.append(f); return f
def played(f): mine.said=[]; f(); return mine.said
OURS='.local/share/bangla-terminal/'; REST=[OURS+'terminal-settings-before.plist']
@group
def install_and_back():
    m=Mac(zshenv='export A=1'); before=m.terminal()
    check('install',m,(m.run('install'),*m.terminal()),(0,'Pro Bangla','Pro Bangla',['Basic','Pro','Ocean','Pro Bangla'],['Pro Bangla','Basic','Pro Bangla']))
    check('... keeps a last line of ~/.zshenv without a line end',m,subprocess.run(['/bin/zsh','-fc','source ~/.zshenv; print $A'],env={'HOME':m.home},capture_output=True,text=True).stdout,'1\n')
    state=m.terminal(),m.files(),m.read('.zshenv'); check('second run changes nothing',m,(m.run('install'),(m.terminal(),m.files(),m.read('.zshenv'))),(0,state))
    d=m.state(); d['profiles']['Pro Bangla']['size']=14; d['profiles']['My copy']=dict(d['profiles']['Pro Bangla']); d['windows'].append([7,'My copy']); m.set(**d); m.font('two'); state=m.terminal()
    check('update: every profile with the font gets the new one, and so do open windows',m,(m.run('install'),m.terminal(),{n:p for n,p in m.state()['profiles'].items() if p},m.fonts(),'nothing to quit' in m.said),(0,state,{n:dict(font='BanglaTerminal-Light-two',size=14) for n in('Pro Bangla','My copy')},['BanglaTerminal-Light-two.ttf'],True))
    state=m.terminal(),m.files(); check('... and once more changes nothing',m,(m.run('install'),(m.terminal(),m.files())),(0,state)); d=m.state(); del d['profiles']['My copy']; d['windows']=[[1,'Pro Bangla'],[2,'Basic']]; m.set(**d)
    check('uninstall',m,(m.run('uninstall'),*m.terminal()),(0,*before)); check('... leaves only the copy of the settings',m,m.files(),sorted(REST+['.zshenv'])); check('... and your ~/.zshenv',m,m.read('.zshenv'),'export A=1\n')
    check('uninstall again',m,(m.run('uninstall'),m.said),(0,'nothing to undo\n'))
@group
def another_default():
    m=Mac(); m.run('install'); m.set(default='Ocean'); check('another default chosen later: install (the startup profile has the font and stays)',m,(m.run('install'),*m.terminal()[:2]),(0,'Ocean Bangla','Pro Bangla')); check('... uninstall',m,(m.run('uninstall'),*m.terminal()[:3]),(0,'Ocean','Basic',['Basic','Pro','Ocean'])); check('... no files left',m,m.files(),REST)
@group
def no_answer():
    m=Mac(); m.run('install'); m.set(deaf=1); check('Terminal does not answer: uninstall says so',m,(m.run('uninstall'),'remove there: Pro Bangla' in m.said),(1,True)); m.set(deaf=0); check('... and can be repeated',m,(m.run('uninstall'),*m.terminal()[:3],m.files()),(0,'Pro','Basic',['Basic','Pro','Ocean'],REST))
@group
def odd_name():
    odd='-e "my" /pro:file\\ $HOME'; m=Mac(default=odd,startup=odd,profiles=['Basic',odd]); check('odd characters in the name',m,(m.run('install'),m.terminal()[0],m.run('uninstall'),*m.terminal()[:3],m.files()),(0,odd+' Bangla',0,odd,odd,['Basic',odd],REST))
@group
def name_taken():
    m=Mac(profiles=['Basic','Pro','Pro Bangla']); check('a profile of that name that was yours is not touched',m,(m.run('install'),m.terminal()[0],m.run('install'),m.terminal()[0],m.run('uninstall'),*m.terminal()[:3]),(0,'Pro Bangla 2',0,'Pro Bangla 2',0,'Pro','Basic',['Basic','Pro','Pro Bangla']))
@group
def profile_gone():
    m=Mac(); m.run('install'); d=m.state()['profiles']; m.set(profiles={n:d[n] for n in('Basic','Pro Bangla')}); check('the old profile is gone: Basic instead',m,(m.run('uninstall'),*m.terminal()[:3]),(0,'Basic','Basic',['Basic']))
@group
def first_version():
    m=Mac(); m.run('install'); [os.remove(m.path(OURS+f)) for f in('made-profiles','previous-startup')]; check('installed by the first version: uninstall',m,(m.run('uninstall'),*m.terminal()[:3],m.files()),(0,'Pro','Pro',['Basic','Pro','Ocean'],REST))
@group
def first_version_updated():
    m=Mac(); m.run('install'); [os.remove(m.path(OURS+f)) for f in('made-profiles','previous-startup')]; m.run('install'); check('... or updated first',m,(m.run('uninstall'),*m.terminal()[:3]),(0,'Pro','Pro',['Basic','Pro','Ocean']))
@group
def one_font_name():
    m=Mac(); m.font('first'); m.run('install'); check('installed when the font had only one name',m,(m.fonts(),m.state()['profiles']['Pro Bangla']['font']),(['BanglaTerminal-Light.ttf'],'BanglaTerminal-Light')); m.font('one'); check('... and updated',m,(m.run('install'),m.fonts(),m.state()['profiles']['Pro Bangla']['font'],*m.terminal()),(0,['BanglaTerminal-Light-one.ttf'],'BanglaTerminal-Light-one','Pro Bangla','Pro Bangla',['Basic','Pro','Ocean','Pro Bangla'],['Pro Bangla','Basic','Pro Bangla']))
    m.set(deaf=1); m.font('two'); check('Terminal does not answer: the update stops and the old font stays',m,(m.run('install'),'does not answer' in m.said,m.fonts()),(1,True,['BanglaTerminal-Light-one.ttf','BanglaTerminal-Light-two.ttf'])); m.set(deaf=0)
    new,old='bangla-terminal-new','bangla-terminal-old'; shutil.copytree(m.home,m.home+'x'); shutil.copy(m.file,m.home+'x.json')
    for cut,left in((1,[new,old]),(2,[old,'Pro Bangla'])):
        for then in('run again','uninstalled instead'):
            shutil.rmtree(m.home); shutil.copytree(m.home+'x',m.home); shutil.copy(m.home+'x.json',m.file); m.set(cut=cut); check('cut off in the middle (%d)'%cut,m,(m.run('install'),m.terminal()[0],sorted(m.terminal()[2])),(1,old,sorted(['Basic','Pro','Ocean',*left]))); m.set(cut=0)
            if then=='run again': check('... and run again',m,(m.run('install'),m.fonts(),m.state()['profiles']['Pro Bangla']['font'],*m.terminal()),(0,['BanglaTerminal-Light-two.ttf'],'BanglaTerminal-Light-two','Pro Bangla','Pro Bangla',['Basic','Pro','Ocean','Pro Bangla'],['Pro Bangla','Basic','Pro Bangla']+['Pro Bangla']*(len(m.terminal()[3])-3)))
            else: check('... or uninstalled instead',m,(m.run('uninstall'),*m.terminal()[:3],m.files()),(0,'Pro','Basic',['Basic','Pro','Ocean'],REST))
@group
def own_profiles():
    m=Mac(); m.run('install'); d=m.state(); d['profiles']['Mine']=dict(font='BanglaTerminal-Light'); d['windows'].append([9,'Mine']); d.update(default='Ocean',startup='Mine'); m.set(**d); check('a window keeps its own profile, whatever the default is, and a startup profile with the font stays',m,(m.run('install'),*m.terminal()),(0,'Ocean Bangla','Mine',['Basic','Pro','Ocean','Pro Bangla','Ocean Bangla','Mine'],['Pro Bangla','Basic','Pro Bangla','Mine','Ocean Bangla']))
@group
def own_copy():
    m=Mac(); m.run('install'); d=m.state(); d['profiles']['My copy']=dict(d['profiles']['Pro Bangla']); d.update(default='My copy',startup='My copy'); m.set(**d); m.font('two'); state=m.terminal(); check('your own copy is the default: it stays and gets the new font',m,(m.run('install'),m.terminal(),m.state()['profiles']['My copy']['font'],m.read(OURS+'previous-profile')),(0,state,'BanglaTerminal-Light-two','Pro\n'))
@group
def renamed():
    m=Mac(); m.run('install'); d=m.state(); d['profiles']['Work']=d['profiles'].pop('Pro Bangla'); d.update(default='Work',startup='Work',windows=[[1,'Work']]); m.set(**d); state=m.terminal(); check('the profile was renamed: no second one',m,(m.run('install'),m.terminal()),(0,state)); check('... uninstall',m,(m.run('uninstall'),*m.terminal()[:3]),(0,'Work','Work',['Basic','Pro','Ocean','Work']))
@group
def chosen_again():
    m=Mac(); m.run('install'); m.set(default='Ocean'); m.run('install'); m.set(default='Pro Bangla'); check('the first one was chosen again: it stays',m,(m.run('install'),*m.terminal()[:2]),(0,'Pro Bangla','Pro Bangla')); check('... uninstall removes both',m,(m.run('uninstall'),*m.terminal()[:3],m.files()),(0,'Ocean','Basic',['Basic','Pro','Ocean'],REST))
@group
def font_dropped():
    m=Mac(); m.set(drops=1); check('Terminal drops the font: the run stops',m,(m.run('install'),'did not take over the font' in m.said,*m.terminal()[:2]),(1,True,'Pro','Basic')); m.set(drops=0); check('... and the next one starts afresh',m,(m.run('install'),*m.terminal()[:3],m.state()['profiles']['Pro Bangla'].get('font')),(0,'Pro Bangla','Pro Bangla',['Basic','Pro','Ocean','Pro Bangla'],'BanglaTerminal-Light-one'))
    m.font('two'); m.set(drops=1); check('... the same with an update: the old one stays',m,(m.run('install'),m.state()['profiles']['Pro Bangla']['font'],'BanglaTerminal-Light-one.ttf' in m.fonts()),(1,'BanglaTerminal-Light-one',True)); m.set(drops=0); check('... until the next run',m,(m.run('install'),m.terminal()[2],m.state()['profiles']['Pro Bangla'].get('font'),m.fonts()),(0,['Basic','Pro','Ocean','Pro Bangla'],'BanglaTerminal-Light-two',['BanglaTerminal-Light-two.ttf']))
    m.font('three'); m.set(windows=[]); check('an update without a window leaves none behind',m,(m.run('install'),m.terminal()[3]),(0,[]))
@group
def installed_again():
    m=Mac(); m.run('install'); m.run('uninstall'); d=m.state()['profiles']; m.set(profiles={**d,'Newer':{}}); m.run('install'); check('installed again later: a new copy of the settings',m,m.read(OURS+'terminal-settings-before.plist'),'settings with Basic, Pro, Ocean, Newer'); m.run('install'); check('... which a second run keeps',m,m.read(OURS+'terminal-settings-before.plist'),'settings with Basic, Pro, Ocean, Newer')
@group
def nothing_noted():
    m=Mac(zshenv='# mine\n'); m.run('install'); [os.remove(m.path(OURS+f)) for f in('made-profiles','previous-startup','previous-profile')]; m.run('uninstall'); check('nothing written down: the files still go',m,([f for f in m.files() if not f.endswith('.terminal')],m.read('.zshenv')),(sorted(REST+['.zshenv']),'# mine\n'))
try:
    with ThreadPoolExecutor(4) as pool: said=[x for r in pool.map(played,GROUPS) for x in r]      # most of the time goes by while macOS checks the new zsh
finally: shutil.rmtree(T)
print('\n'.join(t for _,t in said)); bad=sum(not ok for ok,_ in said); print('RESULT:','%d faults'%bad if bad else 'no faults in %d checks'%len(said)); sys.exit(bool(bad))
