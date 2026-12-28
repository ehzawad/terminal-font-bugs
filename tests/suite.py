#!/usr/bin/env python3
"""suite.py [--build] [--font t.ttf --map t.json] [--quick] : build the font and run every test, one after the other. Prints what fails and what is a documented limit."""
import sys,subprocess,os,re,time
here=os.path.dirname(os.path.abspath(__file__)); os.chdir(here); A=sys.argv; get=lambda n,d: A[A.index(n)+1] if n in A else d
font,meta=get('--font','out/test.ttf'),get('--map','out/test.json'); KNOWN={'box at row end','box behind a sign on a foreign character','spacing off because Terminal rounds its column'}; bad=0
def go(name,cmd):
    global bad
    t=time.time(); r=subprocess.run([sys.executable]+cmd,capture_output=True,text=True); out=r.stdout+r.stderr[-1500:]; part=name; n=0
    for l in out.split('\n'):
        if l.startswith('==='): part=l[4:]
        elif l.startswith('FAIL'):
            k,c=re.match('FAIL (.*): (\\d+)',l).groups(); hit=k not in KNOWN; bad+=hit; n+=hit; show=hit; print('  %s  %s | %s: %s'%('FAULT' if hit else 'limit',part[:60],k,c))
        elif l.startswith('     ') and 'show' in dir() and show: print(l[:230])
        elif l.startswith('not compared'): print('  '+l[:200])
    if name=='build' or 'Traceback' in out or 'rror' in out: print(out[-1500:]); bad+='Traceback' in out
    print('%-34s %s  %.0fs'%(name,'ok' if not n else 'FAULTS',time.time()-t),flush=True); return out
if '--build' in A: go('build',['../font/build.py','--stats','--jobs','2','--family','Bangla Test','--map',meta,font])
go('real text',['check.py',font,meta,'out/real.txt','regress.txt','long.txt'])
go('columns as at 12, 14, 17 points',['check.py',font,meta,'words.txt','long.txt','regress.txt','--points','12,14,17'])
go('letters as in print',['shapes.py',font,meta,'words.txt','long.txt','regress.txt'])
if '--quick' not in A:
    go('120,000 words nobody here chose',['check.py',font,meta,'out/lexicon.txt'])
    go('typing, cuts, colours, mixed, digits',['fuzz.py',font,meta,'words.txt,long.txt','typing','cuts','colours','mixed','digits'])
    go('every syllable, nonsense',['fuzz.py',font,meta,'words.txt','list','repeat','random'])
    print('\n'.join(go('letters that touch',['ink.py',font,meta,'words.txt','--every','3']).split('\n')[:12]))
print('RESULT:','%d kinds of fault'%bad if bad else 'no faults'); sys.exit(bool(bad))
