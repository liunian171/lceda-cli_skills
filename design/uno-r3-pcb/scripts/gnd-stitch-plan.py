import os,sys,json,collections,math,heapq
os.environ.setdefault('SNAP_FILE','design/uno-r3-pcb/evidence/04b-placed-geometry-r4moved.json')
sys.path.insert(0,'design/uno-r3-pcb/scripts'); import route_uno as r
plan=json.load(open('design/uno-r3-pcb/evidence/route-plan-v3.json',encoding='utf-8')); r.tracks=plan['tracks']; r.vias=plan['vias']
drc=json.load(open('design/uno-r3-pcb/evidence/15-drc-after-pour-resolved.json',encoding='utf-8-sig'))['value']
unc=[(e['obj1']['ref'],e['obj1']['n']) for e in drc['errors'] if e['type']=='No Connection' and e['obj1']['kind']=='pad' and e['obj1']['net']=='GND']
print('unconnected GND pads',len(unc),unc)
net='GND'; w=0.3; allowed=~r.build_masks(net,w); vm=r.build_via_mask(net)
# do not place new via near already used GND vias or newly placed ones; do not overlap any via regardless of net within 0.45mm anyway
used=[]; outtracks=[]; outvias=[]; reports=[]
def nearest_via_path(start,pad_label):
    # BFS on top layer grid to nearest via-legal cell
    dq=collections.deque(); par={}; startset=set(start)
    for s in start: dq.append(s); par[s]=None
    goal=None; count=0
    while dq:
        i,j=dq.popleft(); count+=1
        if (i,j) not in startset and not vm[i,j]:
            ok=True
            for ux,uy in used:
                if math.hypot(i*r.G-ux,j*r.G-uy)<0.85: ok=False; break
            if ok: goal=(i,j); break
        for di,dj in r.DIRS:
            ni=i+di; nj=j+dj
            if ni<0 or nj<0 or ni>=r.NX or nj>=r.NY or (ni,nj) in par: continue
            if not allowed[0,ni,nj]: continue
            par[(ni,nj)]=(i,j); dq.append((ni,nj))
    if goal is None: return None,count
    path=[]; cur=goal
    while cur is not None: path.append((1,cur[0],cur[1])); cur=par[cur]
    path.reverse(); return path,count
for idx,(ref,n) in enumerate(unc):
    p=next((p for p in r.net_pads['GND'] if p['ref']==ref and p['n']==n),None)
    if p is None: print('PAD_NOT_FOUND',ref,n); continue
    start=[(i,j) for (L,i,j) in r.access_nodes(p) if L==1]
    if not start: print('NO_TOP_ACCESS',ref,n); continue
    path,count=nearest_via_path(start,ref+'.'+n)
    if path is None: print('NO_VIA_PATH',ref+'.'+n,'expanded',count); reports.append({'ref':ref,'n':n,'ok':False,'expanded':count}); continue
    trs,vs=r.path_to_prims('GND',w,path,start); outtracks+=trs
    vx=round(path[-1][1]*r.G,4); vy=round(path[-1][2]*r.G,4); outvias.append({'net':'GND','x':vx,'y':vy,'hole':0.3,'dia':0.6}); used.append((vx,vy))
    reports.append({'ref':ref,'n':n,'ok':True,'via':[vx,vy],'steps':len(path)-1,'length_mm':round((len(path)-1)*r.G,3),'tracks':len(trs),'expanded':count})
    print('STITCH %-5s.%-3s via(%.2f,%.2f) path %.2fmm segs %d'%(ref,n,vx,vy,(len(path)-1)*r.G,len(trs)))
print('tracks',len(outtracks),'vias',len(outvias),'failed',[(x['ref'],x['n']) for x in reports if not x['ok']])
json.dump({'schema':'uno-gnd-stitch-plan/v1','tracks':outtracks,'vias':outvias,'reports':reports},open('design/uno-r3-pcb/evidence/gnd-stitch-plan.json','w',encoding='utf-8'),indent=1,ensure_ascii=False)