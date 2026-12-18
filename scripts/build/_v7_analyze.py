# -*- coding: utf-8 -*-
import json
ROOT='D:/666Workplace/LCEDA-Pro/'
v6=json.load(open(ROOT+'design/uno-mp-geom-v6-virtual.json',encoding='utf-8'))['pages']
base=json.load(open(ROOT+'design/uno-mp-geom-now.json',encoding='utf-8'))['value']['pages']
snap=json.load(open(ROOT+'design/snapshots/after-layout5.json',encoding='utf-8'))['value']
pin_net={}
for net,mem in snap['netMap'].items():
    for m in mem: pin_net[m]=net
# orig dir from v5 geom
orig={}
for tag,gp in base.items():
    pin_at={}
    for c in gp['comps']:
        if not c.get('des'): continue
        for p in c['pins']: pin_at[(round(p['x'],1),round(p['y'],1))]=c['des']+'.'+p['n']
    for w in gp['wires']:
        x1,y1,x2,y2=w['segs'][0]
        k1=pin_at.get((round(x1,1),round(y1,1))); k2=pin_at.get((round(x2,1),round(y2,1)))
        if k1 and not k2: dx,dy=x2-x1,y2-y1; k=k1
        elif k2 and not k1: dx,dy=x1-x2,y1-y2; k=k2
        else: raise SystemExit('amb %s'%w['id'])
        orig[k]='R' if dx>0 else ('L' if dx<0 else ('U' if dy>0 else 'D')) if abs(dx)>=abs(dy) else ('U' if dy>0 else 'D')
flip={'L':'R','R':'L','U':'D','D':'U'}
for tag,gp in v6.items():
    print('=====',tag)
    for c in gp['comps']:
        ref=c['des']
        print('-- %s @ (%s,%s) rot %s bbox %s'%(ref,c['x'],c['y'],c['rotation'],c['bbox']))
        for p in c['pins']:
            key=ref+'.'+p['n']
            net=pin_net.get(key,'-')
            d=orig.get(key,'?')
            if c['rotation']==180: d=flip.get(d,'?')
            print('   %-6s %-6s @(%6.1f,%6.1f) %-3s net=%-9s %s'%(p['n'],p.get('name') or '',p['x'],p['y'],d,net,'NC' if p.get('nc') else ''))
