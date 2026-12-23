#!/usr/bin/env python3
"""Offline 45-degree chamfer transform for degree-2 hard corners reported by geometry audit."""
import json,math,sys,re,copy
from pathlib import Path
ROOT=Path('design/uno-r3-pcb')
geo=json.load(open(ROOT/'evidence/final-geometry-reopened.json',encoding='utf-8'))['value']
audit=json.load(open(ROOT/'evidence/geometry-style-audit.json',encoding='utf-8'))
CAP=float(sys.argv[1]) if len(sys.argv)>1 else 0.25
lines={l['id']:dict(l) for l in geo['lines']}
errs=[e for e in audit['errors'] if e['code']=='ROUTE_SHARP_LINE_CORNER']
cuts={} # (id, endindex) -> cut length
corners=[]
for e in errs:
    d=e['detail']; ids=d['ids']; cx,cy=d['x'],d['y']
    info=[]
    for lid in ids:
        l=lines[lid]
        d1=math.hypot(l['x1']-cx,l['y1']-cy); d2=math.hypot(l['x2']-cx,l['y2']-cy)
        if min(d1,d2)>0.004: raise SystemExit('corner not at line endpoint '+str((lid,cx,cy,d1,d2)))
        idx=0 if d1<=d2 else 1
        length=math.hypot(l['x2']-l['x1'],l['y2']-l['y1'])
        info.append((lid,idx,length))
    # opposite length vector angle should be ~90; compute actual turn
    a=lines[ids[0]]; b=lines[ids[1]]
    def outgoing(l):
        if math.hypot(l['x1']-cx,l['y1']-cy)<math.hypot(l['x2']-cx,l['y2']-cy): return (l['x2']-cx,l['y2']-cy)
        return (l['x1']-cx,l['y1']-cy)
    va=outgoing(a); vb=outgoing(b); la=math.hypot(*va); lb=math.hypot(*vb)
    cosang=(va[0]*vb[0]+va[1]*vb[1])/(la*lb); turn=180-math.degrees(math.acos(max(-1,min(1,cosang))))
    if abs(turn-90)>1.0: raise SystemExit('non-90 corner turn %.3f ids %s'%(turn,ids))
    cuts_limit=min(CAP,0.45*info[0][2],0.45*info[1][2])
    if cuts_limit<0.04: raise SystemExit('too small cut limit '+str((cuts_limit,ids)))
    for lid,idx,length in info:
        prev=cuts.get((lid,idx),1e9); cuts[(lid,idx)]=min(prev,cuts_limit)
    corners.append((ids[0],ids[1],cuts_limit))
newlines=[]; changed={}
for lid,l in lines.items():
    # shorten from each corner end by its allocated cut length
    x1,y1,x2,y2=l['x1'],l['y1'],l['x2'],l['y2']; L=math.hypot(x2-x1,y2-y1); ux,uy=(x2-x1)/L,(y2-y1)/L
    c1=cuts.get((lid,0),0.0); c2=cuts.get((lid,1),0.0)
    if c1+c2>L-0.01: raise SystemExit('cuts overlap on line '+lid+' len '+str(L)+' cuts '+str((c1,c2)))
    if c1 or c2:
        changed[lid]=dict(c1=c1,c2=c2,old=[x1,y1,x2,y2])
        x1,y1=round(x1+ux*c1,4),round(y1+uy*c1,4); x2,y2=round(x2-ux*c2,4),round(y2-uy*c2,4)
    newlines.append({'id':'orig:'+lid,'net':l['net'],'layer':l['layer'],'x1':x1,'y1':y1,'x2':x2,'y2':y2,'w':l['w'],'origId':lid})
# add diagonal chamfers from the cut point on each adjacent line
for i,e in enumerate(errs):
    d=e['detail']; ids=d['ids']; cx,cy=d['x'],d['y']; c=cuts[(ids[0],0 if math.hypot(lines[ids[0]]['x1']-cx,lines[ids[0]]['y1']-cy)<=math.hypot(lines[ids[0]]['x2']-cx,lines[ids[0]]['y2']-cy) else 1)]
    pts=[]
    for lid in ids:
        l=lines[lid]; idx=0 if math.hypot(l['x1']-cx,l['y1']-cy)<=math.hypot(l['x2']-cx,l['y2']-cy) else 1
        ox,oy=(l['x1'],l['y1']) if idx==0 else (l['x2'],l['y2']); tx,ty=(l['x2'],l['y2']) if idx==0 else (l['x1'],l['y1']); L=math.hypot(tx-ox,ty-oy); ccut=cuts[(lid,idx)]
        pts.append((round(ox+(tx-ox)*ccut/L,4),round(oy+(ty-oy)*ccut/L,4)))
    a=lines[ids[0]]
    newlines.append({'id':'chamfer:%d'%i,'net':a['net'],'layer':a['layer'],'x1':pts[0][0],'y1':pts[0][1],'x2':pts[1][0],'y2':pts[1][1],'w':a['w']})
# validate unique ids and report
print('hard corners',len(errs),'chamfer lines',len(errs),'changed original lines',len(changed),'CAP',CAP)
print('cut range',min(cuts.values()),max(cuts.values()))
from collections import Counter
print('cuts by size',Counter(round(c,3) for c in cuts.values()).most_common(10))
# preview geometry
prev=copy.deepcopy(geo)
prev['lines']=[{k:n[k] for k in ['id','net','layer','x1','y1','x2','y2','w']} for n in newlines]
prev['counts']['lines']=len(newlines)
json.dump(prev,open(ROOT/'evidence/chamfered-geometry-preview.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'schema':'uno-pcb-chamfer-plan/v1','cap':CAP,'originalLines':len(lines),'chamferedLines':len(newlines),'corners':len(errs),'lines':newlines,'changed':changed},open(ROOT/'evidence/chamfer-plan.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)