#!/usr/bin/env python3
"""search_test.py bash|zsh [PROGRAM]   the history search with Ctrl-R, on an empty line and behind text that is already there: the whole screen after every key of the
search, then text and cursor after the right arrow ends it. The three prompts of edit_fuzz.py take turns. ENGLISH=1: only English text and prompts, to compare. EMPTY=1: only searches that
start on an empty line. VI=1: zsh's other search, with / in vi mode, ended with Enter. LONG=1: zsh, search texts that need more than one row: how many of the rows
above the prompt are left? (zsh alone loses one or two of them too, see with PLAIN=1.) COLS: 28 or more, the prompts must fit into one row.
The exit status is 1 if something is wrong. bash never passes when the text is Bangla: these are its own faults, see ../bash."""
import sys; import edit_fuzz as e; from edit_fuzz import *
kind=sys.argv[1]; prog=(sys.argv[2:] or [kind])[0]; english=os.environ.get('ENGLISH')=='1'
TYPED=['','cd ','আমার ','কুকুর তুমি','git ছবি/']; FIND=['echo','সোনার','ls','commit','বক্তৃতা','কৃষ্ণ','git']
if english:
    TYPED=['','cd ','some ','hello there','git pics/']; FIND=['echo','world','ls','commit','letter','exam','git']; e.PROMPT=('me@pc','~/some dir/pictures','first line','second line')
    e.OLD=['echo hello world, this is one line','ls pictures/example*','git commit -m "a long message for the national holiday that goes on and on, and the letter of the university is here too"']
if os.environ.get('EMPTY')=='1': TYPED=['']
vi=os.environ.get('VI')=='1'
if vi: os.environ['EXTRA']="bindkey -v; KEYTIMEOUT=1; bindkey '^X^T' _answer; bindkey -M vicmd '^X^T' _answer"
t=Shell(kind,random.Random(1)); argv=t.command([prog]); s=Screen(t.rows,t.cols); p=t.p=Program(argv,env(t.tmp),s,t.tmp); p.pump(.3,5); rows=lambda:[l for l in s.text() if l]
while not t.ready(): p.pump(.05)
n=during=after=cursor=0; first=[]; bad=False
if os.environ.get('LONG')=='1':
    for text in ('commit -m "স্বাধীনতা দিবসের জন্য রাষ্ট্রপতির বক্তৃতা যোগ করা হয়েছে, আর বিশ্ববিদ্যালয়ের','স্ত্রী ও শিশুদের বুদ্ধি দিয়ে মুগ্ধ করে দ্রুত কুমিল্লা ও কুষ্টিয়ার মুক্তিযুদ্ধের বইগুলো কিনুন'):         # one is found, the other is not
        p.key('\x03',.03); p.key('\x0c',.03); p.key('seq 101 110\r',.1); p.key('\x12'); [p.key(c,.004) for c in text]; p.key('\x05',.03); x=t.check(s.text(),s.cursor(),t.state()); left=sum(l in rows() for l in map(str,range(101,111)))
        print('zsh Ctrl-R, %d columns, a search text of %d letters (%s): %d of 10 rows above the prompt are left, the line in the end is %s'%(t.cols,len(text),'found' if text in e.OLD[2] else 'not found',left,'right' if x[0]==x[2] else 'WRONG'))
        bad=bad or left<8 or x[0]!=x[2]
    p.end(); shutil.rmtree(t.tmp,ignore_errors=True); sys.exit(bad)
def picture(text): x=Screen(t.rows,t.cols); x.feed(text.replace('\n','\r\n').encode()); return [l for l in x.text() if l]
for typed in TYPED:
    for find in FIND:
        for prompt in range(3):
            p.key('\x03',.01); p.key('\x0c',.01); shown=next(q for q in t.prompts if rows()==[l.rstrip() for l in q.split('\n')]); n+=1; wrong=''
            for c in typed: p.key(c,.003)
            if vi: p.key('\x1b',.03)
            for i,c in enumerate(['/' if vi else '\x12',*find]):
                p.key(c,.003); word=find[:i]; line=typed if vi else next((h for h in [typed,*reversed(e.OLD)] if word in h),'')      # the text on the line is searched too; / shows nothing before Enter
                if kind=='bash': want=picture(shown[:shown.rfind('\n')+1]+"(reverse-i-search)`%s': %s"%(word,line))
                else: want=picture(shown+t.shown(line)+('\n?' if vi else '\nbck-i-search: ')+t.shown(word)+'_')
                if rows()!=want and not wrong: wrong='%r then Ctrl-R %r: %s instead of %s'%(typed,word,rows(),want)
            p.key('\r' if vi else '\x1b[C',.005); got,at=s.text(),s.cursor(); x=t.check(got,at,t.state()); during+=bool(wrong)
            if x: after+=x[0]!=x[2]; cursor+=x[1]!=x[3]
            if wrong and len(first)<int(os.environ.get('SHOW','2')): first.append(wrong)
p.end(); shutil.rmtree(t.tmp,ignore_errors=True)
print('%s %s, %d columns%s: %d searches; wrong during the search %d; after it: text wrong %d, cursor wrong %d'%(os.path.basename(prog),'vi mode, /' if vi else 'Ctrl-R',t.cols,', English' if english else '',n,during,after,cursor)); [print('   ',f) for f in first]; sys.exit(bool(during or after or cursor))
