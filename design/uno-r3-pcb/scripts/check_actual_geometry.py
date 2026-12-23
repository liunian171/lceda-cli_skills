import json,math,collections
snap=json.load(open('design/uno-r3-pcb/evidence/04-placed-geometry.json',encoding='utf-8'))['value']; comps=snap['components']; W,H=68.58,53.34
def gap(a,b):
    dx=max(a[0]-b[2],b[0]-a[2],0); dy=max(a[1]-b[3],b[1]-a[3],0); return math.hypot(dx,dy)
byref={r:{'x':c['x'],'y':c['y'],'rot':c['rot'],'pads':c['pads']} for r,c in comps.items()}
edge=[]; overlap=[]; tight=[]; inside=0
for r,c in comps.items():
    for p in c['pads']:
        b=p['bbox']; m=min(b[0],b[1],W-b[2],H-b[3])
        if m<0.30-1e-6: edge.append((r,p['n'],p['net'],round(m,3)))
refs=sorted(comps)
for i,ra in enumerate(refs):
    for rb in refs[i+1:]:
        for pa in comps[ra]['pads']:
            for pb in comps[rb]['pads']:
                g=gap(pa['bbox'],pb['bbox'])
                if g<0.15-1e-6: overlap.append((round(g,3),ra,pa['n'],pa['net'],rb,pb['n'],pb['net']))
                elif g<0.25: tight.append((round(g,3),ra,pa['n'],rb,pb['n']))
print('pads edge<0.30:',edge); print('cross-component pad gap <0.15:',overlap); print('0.15..0.25 tight count',len(tight)); print(tight[:20])
# min pair gap
allmin=1e9; pair=None
for i,ra in enumerate(refs):
 for rb in refs[i+1:]:
  for pa in comps[ra]['pads']:
   for pb in comps[rb]['pads']:
    g=gap(pa['bbox'],pb['bbox'])
    if g<allmin: allmin=g; pair=(ra,pa['n'],rb,pb['n'])
print('min cross-component pad gap',round(allmin,3),pair)
# holes from plan (readback confirms positions) tolerance check vs all pads bbox as conservative
plan=json.load(open('design/uno-r3-pcb/placement-plan.json',encoding='utf-8'))
for h in plan['holes']:
 r=h['diameter']/2; m=1e9; who=None
 for ref,c in comps.items():
  for p in c['pads']:
   b=p['bbox']; dx=max(b[0]-h['x'],h['x']-b[2],0); dy=max(b[1]-h['y'],h['y']-b[3],0); g=math.hypot(dx,dy)-r
   if g<m:m=g;who=(ref,p['n'])
 print('hole',h['id'],'min bbox clearance',round(m,3),who,'edge margins',round(h['x']-r,2),round(W-h['x']-r,2),round(h['y']-r,2),round(H-h['y']-r,2))
# sort pads by net count matches
nets=collections.Counter(p['net'] for c in comps.values() for p in c['pads'] if p['net'])
print('nets',len(nets),'pins',sum(nets.values()),'top5',nets.most_common(5))