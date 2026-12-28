# trace.py font json word... : what every glyph is and where it lands
import os,sys; here=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[here,here+'/../font']
from check import *
K=Checker(sys.argv[1],sys.argv[2]); W=[w.replace('^[','\x1b[') for w in sys.argv[3:]]
for w,r in zip(W,K.shape(W)):
    t=re.sub('\x1b\\[[0-9;]*m','',w); g,c,pos,end,sums,u=K.layout(t,r); print('==',w.replace('\x1b','^'),'columns',sum(u),'end %.2f'%(end/K.cell),'sums',[round(x/K.cell,2) for x in sums])
    print('  '+'  '.join('%s@%d:%.2f'%('/'.join(map(str,(K.kind.get(x[1]) or ['?',x[1]])[:7])) if x[0] else 'latin',x[2],p/K.cell) for x,p in zip(g,pos)))
