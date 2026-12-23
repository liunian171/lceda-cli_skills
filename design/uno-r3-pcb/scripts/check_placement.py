import json,math,sys
imp=json.load(open('design/uno-r3-pcb/evidence/02-imported-geometry.json',encoding='utf-8'))['value']['components']
plan=json.load(open('design/uno-r3-pcb/placement-plan.json',encoding='utf-8'))
W,H=plan['board']['width'],plan['board']['height']
def rot(dx,dy,r):
    r%=360
    if r==0:return dx,dy
    if r==90:return -dy,dx
    if r==180:return -dx,-dy
    if r==270:return dy,-dx
    raise ValueError(r)
placed={}
for c in plan['components']:
    ref=c['ref']; src=imp[ref]
    ax0,ay0=src['x'],src['y']
    pads=[]
    for p in src['pads']:
        b=p['bbox']; corners=[(b[0]-ax0,b[1]-ay0),(b[2]-ax0,b[1]-ay0),(b[2]-ax0,b[3]-ay0),(b[0]-ax0,b[3]-ay0)]
        rc=[rot(x,y,c['rot']) for x,y in corners]
        bb=[min(x for x,y in rc)+c['x'],min(y for x,y in rc)+c['y'],max(x for x,y in rc)+c['x'],max(y for x,y in rc)+c['y']]
        x,y=rot(p['x']-ax0,p['y']-ay0,c['rot']); pads.append({'n':p['n'],'net':p['net'],'shape':p['shape'],'x':round(x+c['x'],4),'y':round(y+c['y'],4),'bbox':[round(v,4) for v in bb]})
    placed[ref]={'x':c['x'],'y':c['y'],'rot':c['rot'],'pads':pads,'role':c.get('role','')}
def gap(a,b):
    dx=max(a[0]-b[2],b[0]-a[2],0); dy=max(a[1]-b[3],b[1]-a[3],0); return math.hypot(dx,dy)
# edges and overlaps
outside=[]
for ref,c in placed.items():
    for p in c['pads']:
        b=p['bbox']; m=min(b[0],b[1],W-b[2],H-b[3]);
        if m<0.3-1e-6: outside.append((ref,p['n'],p['net'],round(m,3),p['bbox']))
print('pads outside/edge<0.30mm:',len(outside))
for x in sorted(outside,key=lambda t:t[3]):print('  ',x)
refs=list(placed); bad=[]; tight=[]
for i,ra in enumerate(refs):
    for rb in refs[i+1:]:
        for pa in placed[ra]['pads']:
            for pb in placed[rb]['pads']:
                g=gap(pa['bbox'],pb['bbox'])
                if g<0.15: bad.append((round(g,3),ra,pa['n'],pa['net'],rb,pb['n'],pb['net']))
                elif g<0.30: tight.append((round(g,3),ra,pa['n'],rb,pb['n']))
print('pad-pad <0.15mm:',len(bad));
for x in sorted(bad)[:80]:print('  ',x)
print('pad-pad 0.15..0.30:',len(tight))
for x in sorted(tight)[:40]:print('  ',x)
# holes vs pads and hole board margin
for h in plan['holes']:
    r=h['diameter']/2;
    for ref,c in placed.items():
        for p in c['pads']:
            b=p['bbox']; dx=max(b[0]-h['x'],h['x']-b[2],0); dy=max(b[1]-h['y'],h['y']-b[3],0); g=math.hypot(dx,dy)-r
            if g<0.3: print('HOLE_TIGHT',h['id'],ref,p['n'],round(g,3))
# all pad centers
print('min edge summary:',sorted(outside,key=lambda t:t[3])[:3])
# save computed
json.dump({'board':{'w':W,'h':H},'placed':placed,'computedFrom':'imported geometry + rotation math'},open('design/uno-r3-pcb/evidence/planned-geometry.json','w',encoding='utf-8'),indent=1,ensure_ascii=False)