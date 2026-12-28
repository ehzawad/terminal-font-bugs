#!/usr/bin/env python3
"""ls_test.py   lists of Bangla file names in bash and zsh, with the settings of the user who runs this: does every column of the list begin in one place?"""
import os,re,shutil,sys,tempfile
from edit_fuzz import Program,Screen
NAMES='আমার কাজ.txt|আমরা.txt|কাগজ.pdf|খাতা.odt|গান বাজনা.mp3|বাংলাদেশ.jpg|ভাষা.txt|কুকুর.png|চাঁদ.svg|তালিকা.csv|নজরুল.txt|মামা.jpg|মা.png|রবি.txt|দাদা.txt|report final.txt|a.c|স্ত্রী.txt|হাওয়া বাতাস.mp3|পাহাড়.jpg'.split('|')
def crooked(rows):
    starts=[]
    for r in rows:
        line=''.join(cell[:1] or ' ' for cell in r); starts.append([m.start()+(line[m.start()]=="'") for m in re.finditer(r"(?:(?<=  )|(?<=^ )|^)[^ ]",line)])      # a name in quotes begins one column earlier
    grid=max(starts,key=len); return any(s!=grid[:len(s)] for s in starts)
folder=tempfile.mkdtemp(); [open(folder+'/'+n,'w').close() for n in NAMES]; fail=0
for shell in ('bash','zsh'):
    n=bad=0
    for cols in (60,80,100,132):
        s=Screen(60,cols); p=Program([shell,'-i'],dict(os.environ,TERM='xterm-256color',LANG='C.UTF-8'),s,folder); p.pump(.4,8); p.key("PS1='$ '\r",.1)
        for command in ('ls','ls -x','ls -a')+(('la','l') if shell=='bash' else ()):
            p.key('\x0c',.05); p.send(command+'\r')
            while not(s.text()[0]=='$ '+command and '$' in s.text()[1:]): p.pump(.05)
            t=s.text(); rows=[r[:] for r in s.g][1:t.index('$',1)]; n+=1
            if len(rows)<2 or crooked(rows): bad+=1; example='\n'.join(t[1:t.index('$',1)])
        p.end()
    print('%s ls in %s: %d lists, %d crooked'%('WRONG' if bad else 'ok   ',shell,n,bad)); fail|=bad>0
    if bad and os.environ.get('SHOW'): print(example)
shutil.rmtree(folder); sys.exit(fail)
