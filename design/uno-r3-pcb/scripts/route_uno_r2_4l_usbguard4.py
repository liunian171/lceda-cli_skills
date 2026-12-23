#!/usr/bin/env python3
"""UNO R3 PCB two-layer router (project-local, offline). Generates routing-plan.json."""
import json,math,heapq,time,sys,collections,os
import numpy as np
ROOT='design/uno-r3-pcb/'
SNAP=json.load(open(os.environ.get('SNAP_FILE',ROOT+'evidence/04-placed-geometry.json'),encoding='utf-8'))['value']
PLAN=json.load(open(os.environ.get('PLAN_FILE',ROOT+'placement-plan.json'),encoding='utf-8'))
W,H=PLAN['board']['width'],PLAN['board']['height']
LAYERS=[1,2,15,16]
NL=len(LAYERS)
LIDX={v:i for i,v in enumerate(LAYERS)}
G=0.2
NX=int(round(W/G))+1; NY=int(round(H/G))+1
CLR=0.18
VIA_D=0.6; VIA_R=VIA_D/2; DRILL=0.3
xs=np.arange(NX)*G; ys=np.arange(NY)*G
# nets and widths
WIDTH={}
for n in ['VBUS_IN','VBUS_FUSED','VIN','+5V']: WIDTH[n]=0.4
for n in ['+3V3','CH_V3','GND']: WIDTH[n]=0.3
for n in ['XTAL1','XTAL2']: WIDTH[n]=0.25
ALL=set(p['net'] for c in SNAP['components'].values() for p in c['pads'] if p['net'])
for n in ALL: WIDTH.setdefault(n,0.2)
# pads parsed into terminal objects; bbox actual mm from EDA
pads=[]; net_pads=collections.defaultdict(list)
for ref,c in SNAP['components'].items():
    for p in c['pads']:
        layers=LAYERS if (p.get('layer')==12 or p.get('hole') is not None) else [int(p['layer'])]
        o=dict(ref=ref,n=p['n'],net=p['net'],bbox=tuple(p['bbox']),cx=p['x'],cy=p['y'],layers=layers,shape=p['shape'],w=p['w'],h=p['h'])
        pads.append(o)
        if p['net']: net_pads[p['net']].append(o)
holes=PLAN['holes']
# routing state
tracks=[] # {net,layer,x1,y1,x2,y2,w}
vias=[] # {net,x,y,hole,dia}
# helper raster block rect on mask
def block_rect(mask, layer_idx, xmin,xmax,ymin,ymax):
    i0=max(0,int(math.ceil(xmin/G-1e-9))); i1=min(NX-1,int(math.floor(xmax/G+1e-9)))
    j0=max(0,int(math.ceil(ymin/G-1e-9))); j1=min(NY-1,int(math.floor(ymax/G+1e-9)))
    if i0<=i1 and j0<=j1: mask[layer_idx,i0:i1+1,j0:j1+1]=True
def block_circle(mask, layer_idx, cx,cy,r):
    i0=max(0,int(math.floor((cx-r)/G))); i1=min(NX-1,int(math.ceil((cx+r)/G)))
    j0=max(0,int(math.floor((cy-r)/G))); j1=min(NY-1,int(math.ceil((cy+r)/G)))
    if i0>i1 or j0>j1: return
    dx=xs[i0:i1+1][None,:]-cx; dy=ys[j0:j1+1][:,None]-cy
    pass
# Note mask shape [layer,i,j]; dx array shape(1,nxsub) -> need [i,j]
def block_circle2(mask, li, cx,cy,r):
    i0=max(0,int(math.floor((cx-r)/G))); i1=min(NX-1,int(math.ceil((cx+r)/G)))
    j0=max(0,int(math.floor((cy-r)/G))); j1=min(NY-1,int(math.ceil((cy+r)/G)))
    if i0>i1 or j0>j1: return
    dx=xs[i0:i1+1]-cx; dy=ys[j0:j1+1]-cy
    sub=(dx[:,None]**2+dy[None,:]**2)<=r*r+1e-12
    mask[li,i0:i1+1,j0:j1+1]|=sub
def block_seg(mask,li,x1,y1,x2,y2,rad):
    # capsule distance; orthogonal fast path, general via bbox+vector projection
    if abs(x1-x2)<1e-9:
        block_rect(mask,li,x1-rad,x1+rad,min(y1,y2)-rad,max(y1,y2)+rad); return
    if abs(y1-y2)<1e-9:
        block_rect(mask,li,min(x1,x2)-rad,max(x1,x2)+rad,y1-rad,y1+rad); return
    i0=max(0,int(math.floor((min(x1,x2)-rad)/G))); i1=min(NX-1,int(math.ceil((max(x1,x2)+rad)/G)))
    j0=max(0,int(math.floor((min(y1,y2)-rad)/G))); j1=min(NY-1,int(math.ceil((max(y1,y2)+rad)/G)))
    dx=xs[i0:i1+1][:,None]; dy=ys[j0:j1+1][None,:]
    vx=x2-x1; vy=y2-y1; L2=vx*vx+vy*vy
    t=np.clip(((dx-x1)*vx+(dy-y1)*vy)/L2,0,1)
    d2=(dx-(x1+t*vx))**2+(dy-(y1+t*vy))**2
    mask[li,i0:i1+1,j0:j1+1]|=(d2<=rad*rad+1e-12)
def build_masks(net,w):
    mask=np.zeros((NL,NX,NY),dtype=bool)
    # board edge copper clearance 0.30 + half width
    mrg=0.30+w/2+0.03
    for li in range(NL):
        ii=xs < mrg-1e-9; mask[li,ii,:]=True
        ii=xs > W-mrg+1e-9; mask[li,ii,:]=True
        jj=ys < mrg-1e-9; mask[li,:,jj]=True
        jj=ys > H-mrg+1e-9; mask[li,:,jj]=True
    if net=='USB_DP':
        block_rect(mask,LIDX[1],7.45,16.0,20.55,20.95)
    # J1 USB-C connector body / hidden footprint copper keepout (observed DRC ids ...e55/e56): no top copper left of SMD pad exit line
    for li in range(NL):
        ii=(xs < 6.4-1e-9); jj=(ys>=17.4-1e-9)&(ys<=24.6+1e-9); mask[li][ii[:,None]&jj[None,:]]=True
    # pads other net on their layers
    for p in pads:
        if p['net']==net: continue
        b=p['bbox']; expand=w/2+CLR
        for L in p['layers']: block_rect(mask,LIDX[L],b[0]-expand,b[2]+expand,b[1]-expand,b[3]+expand)
    # holes (NPTH) both layers
    for h in holes:
        for li in range(NL): block_circle2(mask,li,h['x'],h['y'],h['diameter']/2+w/2+0.23)
    # tracks other net
    for t in tracks:
        if t['net']==net: continue
        block_seg(mask,LIDX[t['layer']],t['x1'],t['y1'],t['x2'],t['y2'],w/2+t['w']/2+CLR)
    # vias other net
    for v in vias:
        if v['net']==net: continue
        for li in range(NL): block_circle2(mask,li,v['x'],v['y'],v['dia']/2+w/2+CLR)
    return mask
def build_via_mask(net):
    mask=np.zeros((NL,NX,NY),dtype=bool)
    if net=='USB_DP':
        for li in range(NL): block_rect(mask,li,7.4,16.0,20.0,21.5)
    mrg=0.30+VIA_R+0.03
    for li in range(NL):
        ii=xs < mrg-1e-9; mask[li,ii,:]=True; ii=xs > W-mrg+1e-9; mask[li,ii,:]=True
        jj=ys < mrg-1e-9; mask[li,:,jj]=True; jj=ys > H-mrg+1e-9; mask[li,:,jj]=True
    for li in range(NL):
        ii=(xs < 6.65-1e-9); jj=(ys>=17.2-1e-9)&(ys<=24.8+1e-9); mask[li][ii[:,None]&jj[None,:]]=True
    # no via in ANY SMD/TH pad; keep via center at least 0.34mm beyond bbox (pad bbox is copper, circle approx conservative)
    for p in pads:
        b=p['bbox']; e=(VIA_R+0.08) if p['net']==net else (VIA_R+CLR)
        for L in range(NL): block_rect(mask,L,b[0]-e,b[2]+e,b[1]-e,b[3]+e)
    for h in holes:
        for li in range(NL): block_circle2(mask,li,h['x'],h['y'],h['diameter']/2+VIA_R+0.23)
    for t in tracks:
        if t['net']==net: continue
        block_seg(mask,LIDX[t['layer']],t['x1'],t['y1'],t['x2'],t['y2'],t['w']/2+VIA_R+CLR)
    for v in vias:
        if v['net']==net: continue
        for li in range(NL): block_circle2(mask,li,v['x'],v['y'],v['dia']/2+VIA_R+CLR)
    return mask.any(axis=0)
def inside_pad(p,x,y,inset=0.02):
    b=p['bbox']; W=b[2]-b[0]; Hh=b[3]-b[1]; shape=p['shape'].upper() if p.get('shape') else 'RECT'
    if x<b[0]+inset or x>b[2]-inset or y<b[1]+inset or y>b[3]-inset: return False
    if shape=='ELLIPSE':
        rx=max(1e-9,W/2-inset); ry=max(1e-9,Hh/2-inset); return ((x-p['cx'])/rx)**2+((y-p['cy'])/ry)**2 <= 1.0+1e-9
    if shape=='OVAL':
        r=min(W,Hh)/2-inset
        if r<=0: return False
        if W>=Hh:
            a=b[0]+W/2; half=W/2-r; nx=min(max(x,a-half),a+half); return (x-nx)**2+(y-p['cy'])**2 <= r*r+1e-9
        else:
            a=b[1]+Hh/2; half=Hh/2-r; ny=min(max(y,a-half),a+half); return (x-p['cx'])**2+(y-ny)**2 <= r*r+1e-9
    return True
def access_nodes(p):
    b=p['bbox']; out=[]
    for inset in (0.03,0.015,0.0):
        i0=max(0,int(math.ceil((b[0]+inset)/G))); i1=min(NX-1,int(math.floor((b[2]-inset)/G)))
        j0=max(0,int(math.ceil((b[1]+inset)/G))); j1=min(NY-1,int(math.floor((b[3]-inset)/G)))
        if i0<=i1 and j0<=j1:
            for L in p['layers']:
                for i in range(i0,i1+1):
                    for j in range(j0,j1+1):
                        if p['ref']=='J1' and (p.get('hole') is None) and L==1 and i*G < 6.4-1e-9: continue
                        if inside_pad(p,i*G,j*G,inset): out.append((L,i,j))
            if out: break
    return out
# diagnostics
if __name__=='__main__' and len(sys.argv)>1 and sys.argv[1]=='stats':
    noaccess=[]; counts=[]
    for p in pads:
        a=access_nodes(p); counts.append(len(a))
        if not a: noaccess.append((p['ref'],p['n'],p['net'],p['bbox'],p['shape'],p['w'],p['h']))
    print('NX NY',NX,NY,'pads',len(pads),'noaccess',len(noaccess)); print(noaccess[:20]); print('access count min/median',min(counts),sorted(counts)[len(counts)//2])
    print('widths',collections.Counter(WIDTH[n] for n in ALL))
    raise SystemExit
# ---------------- A* router ----------------
DIRS=[(1,0),(-1,0),(0,1),(0,-1)]
TOPFACTOR=1.0
def astar(treeset, target_pads, allowed, via_mask, net, w, debug=False):
    targets=set();
    for p in target_pads: targets.update(access_nodes(p))
    if not targets: return None
    if debug: print('   astar start states',len(treeset),'target nodes',len(targets))
    # heuristic map to nearest target node
    hmap=np.full((NX,NY),1e9,dtype=np.float32)
    for (L,ti,tj) in targets:
        # temporary compute only in bounding rectangle? vectorized full grid cheap 344x268
        d=(np.abs(np.arange(NX)-ti)[:,None]+np.abs(np.arange(NY)-tj)[None,:]).astype(np.float32)
        np.minimum(hmap,d,out=hmap)
    hmap=hmap.ravel()
    nodes_per= NX*NY
    g={}; parent={}; pq=[]; counter=0
    for (L,i,j) in treeset:
        node=((LIDX[L])*NX+i)*NY+j; sid=node*5
        g[sid]=0.0; parent[sid]=-1; counter+=1; heapq.heappush(pq,(float(hmap[i*NY+j]),0.0,-counter,sid))
    goal=None; expanded=0
    while pq:
        f,negcost,_,sid=heapq.heappop(pq)
        ng=-negcost
        gg=g.get(sid)
        if gg is None or gg>ng+1e-9: continue
        node=sid//5; pd=sid%5; j=node%NY; i=(node//NY)%NX; li=LAYERS[node//nodes_per]
        if (li,i,j) in targets: goal=sid; break
        expanded+=1
        # move in 4 directions, no reversal necessary
        for di,(dx,dy) in enumerate(DIRS,1):
            if pd and ((pd==1 and di==2) or (pd==2 and di==1) or (pd==3 and di==4) or (pd==4 and di==3)): continue
            ni=i+dx; nj=j+dy
            if ni<0 or nj<0 or ni>=NX or nj>=NY: continue
            if allowed[LIDX[li],ni,nj]==False: continue
            cost=(gg+(TOPFACTOR if li==1 else 1.0)+(0.15 if pd and pd!=di else 0.0))
            nn=((LIDX[li])*NX+ni)*NY+nj; ns=nn*5+di
            if cost < g.get(ns,1e30)-1e-9:
                g[ns]=cost; parent[ns]=sid; counter+=1
                heapq.heappush(pq,(float(cost)+float(hmap[ni*NY+nj]),-cost,-counter,ns))
        # via to other layer at same node
        if not via_mask[i,j]:
            for nli in LAYERS:
                if nli==li: continue
                nn=((LIDX[nli])*NX+i)*NY+j; ns=nn*5
                cost=gg+10.0
                if cost < g.get(ns,1e30)-1e-9:
                    g[ns]=cost; parent[ns]=sid; counter+=1
                    heapq.heappush(pq,(float(cost)+float(hmap[i*NY+j]),-cost,-counter,ns))
    if goal is None:
        if debug: print('   astar FAILED expanded',expanded,'gstates',len(g),'targets',len(targets))
        return None
    path=[]; cur=goal
    while cur!=-1:
        node=cur//5; j=node%NY; i=(node//NY)%NX; li=LAYERS[node//nodes_per]; path.append((li,i,j)); cur=parent[cur]
    path.reverse();
    if debug: print('   astar expanded',expanded,'pathnodes',len(path),'via?',any(path[k][0]!=path[k+1][0] for k in range(len(path)-1)))
    return path
def path_to_prims(net,w,path,start_nodes):
    trs=[]; vs=[]; k=0; n=len(path)
    while k<n-1:
        li,i,j=path[k]; l2,i2,j2=path[k+1]
        if li!=l2: vs.append((round(i*G,4),round(j*G,4))); k+=1; continue
        di=i2-i; dj=j2-j; k2=k+1
        while k2<n-1 and path[k2+1][0]==li and path[k2+1][1]-path[k2][1]==di and path[k2+1][2]-path[k2][2]==dj: k2+=1
        a=(round(i*G,4),round(j*G,4)); b=(round(path[k2][1]*G,4),round(path[k2][2]*G,4))
        if a!=b: trs.append(dict(net=net,layer=li,x1=a[0],y1=a[1],x2=b[0],y2=b[1],w=w))
        k=k2
    return trs,vs
# preferred source pad by ref.pin; otherwise net pads[0]
SOURCES={
 '+5V':('U5','3'),'+3V3':('U3','2'),'GND':('J2','6'),'VBUS_IN':('J1','A4B9'),'VBUS_FUSED':('F1','2'),'VIN':('J2','8'),'CH_V3':('U2','4'),
 'XTAL1':('U1','7'),'XTAL2':('U1','8'),'USB_DP':('U2','5'),'USB_DN':('U2','6'),'RESET':('U1','29'),
 'CC1':('J1','A5'),'CC2':('J1','B5'),'DTR':('U2','13'),'D0':('U1','30'),'D1':('U1','31'),
}
if os.environ.get('SOURCE_OVERRIDES'): SOURCES.update(json.loads(os.environ['SOURCE_OVERRIDES']))
ORDER=['XTAL1','XTAL2','USB_DP','USB_DN','D1','D6','VBUS_IN','CC1','CC2','CH_V3','DTR','RESET','D0','D2','D3','D4','D5','D7','D8','D9','D10','D11','D12','D13','A0','A1','A2','A3','A4','A5','AREF','PWR_LED','TX_LED','RX_LED','D13_LED','VBUS_FUSED','VIN','+3V3','+5V','GND']
def main():
    global ORDER
    only=os.environ.get('ONLY_NETS','').strip()
    if only: ORDER=only.split(',')
    of=os.environ.get('ORDER_FILE','').strip()
    if of: ORDER=json.load(open(of,encoding='utf-8'))
    basef=os.environ.get('BASE_PLAN','').strip()
    if basef:
        bp=json.load(open(ROOT+basef,encoding='utf-8')); tracks.extend(bp['tracks']); vias.extend(bp['vias'])
    t0=time.time();
    if not only and not of: assert set(ORDER)==ALL,(set(ALL)-set(ORDER),set(ORDER)-set(ALL))
    # cache access nodes per pad object index
    access={id(p):access_nodes(p) for p in pads}
    failed=[]; stats=[]
    for net in ORDER:
        global TOPFACTOR
        TOPFACTOR=float(os.environ.get('TOP_COST','1.0')) if net in os.environ.get('PREFER_BOTTOM','').split(',') else 1.0
        w=WIDTH[net]; nps=list(net_pads[net]);
        if len(nps)<2: continue
        if net in SOURCES:
            src=next((p for p in nps if p['ref']==SOURCES[net][0] and p['n']==SOURCES[net][1]),None)
            if src is None: print('source missing',net,SOURCES[net]); src=nps[0]
        else:
            # start at middle pad of the net: prefer pad with most central location
            src=min(nps,key=lambda p:(p['cx']-W/2)**2+(p['cy']-H/2)**2)
        if len(nps)==2 and nps[1] is src: pass
        remaining=[p for p in nps if p is not src]
        tree=set(access[id(src)]); connected=[src]; tree_copper=[];
        # Build masks once for this net. Same-net tracks/vias added later ignored automatically.
        allowed=~build_masks(net,w); vmask=build_via_mask(net)
        nettr=[]; netvia=[]; ok=True; ts=time.time()
        while remaining:
            # choose nearest remaining pad to any connected pad center
            target=min(remaining,key=lambda p:min((p['cx']-q['cx'])**2+(p['cy']-q['cy'])**2 for q in connected))
            # target list just single pad
            path=astar(tree,[target],allowed,vmask,net,w,debug=bool(os.environ.get('ROUTE_DEBUG')))
            if path is None:
                print('FAIL',net,target['ref']+'.'+target['n'],'remaining-pads',len(remaining)+1,'time %.1f'%(time.time()-ts)); ok=False; failed.append((net,target['ref'],target['n'])); break
            trs,vs=path_to_prims(net,w,path,tree); nettr+=trs;
            for (x,y) in vs: netvia.append(dict(net=net,x=x,y=y,hole=DRILL,dia=VIA_D))
            tree.update((L,i,j) for (L,i,j) in path); connected.append(target); remaining.remove(target)
        if ok:
            tracks.extend(nettr); vias.extend(netvia)
        else:
            print('DISCARD_PARTIAL',net,'segments',len(nettr),'vias',len(netvia))
        stats.append(dict(net=net,pads=len(nps),connected=len(connected),segments=(len(nettr) if ok else 0),vias=(len(netvia) if ok else 0),failed=not ok,sec=round(time.time()-ts,1)))
        print('NET %-12s pads %2d conn %2d segs %2d vias %2d %s %.1fs'%(net,len(nps),len(connected),len(nettr),len(netvia),'OK' if ok else 'FAIL',time.time()-ts))
    print('TOTAL %.1fs tracks %d vias %d failed %s'%(time.time()-t0,len(tracks),len(vias),failed))
    out=dict(schema='uno-r3-pcb-routing-plan/v1',grid_mm=G,tracks=tracks,vias=vias,stats=stats,failed=failed)
    outfile=os.environ.get('ROUTE_OUT','evidence/route-plan.json')
    json.dump(out,open(ROOT+outfile,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('saved route-plan.json')
if __name__=='__main__':
    main()