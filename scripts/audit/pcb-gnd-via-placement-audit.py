#!/usr/bin/env python3
"""Advisory same-net pad-edge via-placement audit (generic; default net GND).

Priority under audit: pad-outside tangent > slight edge overlap for connectivity > inside pad with named waiver.
This is a planning heuristic on circle-to-AABB geometry. It does not replace native DRC, connectivity
verification, via annular-ring/plugging DFM or current calculations.
IMPORTANT: --allow-inside only records that no outside/edge placement was available. It does NOT grant
via-in-pad process permission: a project `via_in_pad: forbid` still forbids it; `filled_only/restricted`
needs real fab plugging/filling/SMT evidence and explicit approval.

Usage:
  python scripts/audit/pcb-gnd-via-placement-audit.py geometry.json snapshot.json out.json \
      [--net GND] [--allow-inside 'U1.9,C3.2'] [--contact-mm 0.03] [--near-mm 0.15]
"""
import json,sys,math

def opt(argv,name,default):
    return argv[argv.index(name)+1] if name in argv else default

def main():
    argv=sys.argv
    geo=json.load(open(argv[1],encoding="utf-8"));snap=json.load(open(argv[2],encoding="utf-8"))
    geo=geo.get("value",geo);snap=snap.get("value",snap)
    net=opt(argv,"--net","GND")
    contact=float(opt(argv,"--contact-mm",0.03))
    near=float(opt(argv,"--near-mm",0.15))
    allow=set(str(opt(argv,"--allow-inside","")).split(","))-{""}
    pads=[]
    for ref,c in snap["components"].items():
        for p in c.get("pads",[]):
            if p.get("net")==net: pads.append((ref+"."+str(p["n"]),p["bbox"],p.get("layer")))
    rows=[];errors=[];warnings=[];infos=[]
    for v in geo.get("vias",[]):
        if v.get("net")!=net: continue
        x,y=v["x"],v["y"];r=v.get("dia",0.5)/2;hits=[]
        for name,(x1,y1,x2,y2),layer in pads:
            dx=max(x1-x,0,x-x2);dy=max(y1-y,0,y-y2);d=math.hypot(dx,dy)
            if d<=r+contact:
                inside=(x1<x<x2 and y1<y<y2)
                clearance=d-r
                tier="INSIDE_PAD" if inside else ("TANGENT" if abs(clearance)<=contact else "EDGE_OVERLAP")
                hits.append({"pad":name,"pad_layer":layer,"clearance_mm":round(clearance,4),"penetration_mm":round(max(0,-clearance),4),"tier":tier,"waived":name in allow if tier=="INSIDE_PAD" else None})
        if not hits: warnings.append({"code":"VIA_NOT_AT_SAME_NET_PAD","net":net,"via":v})
        for h in hits:
            if h["tier"]=="INSIDE_PAD" and not h["waived"]:
                errors.append({"code":"VIA_INSIDE_PAD_NEEDS_WAIVER","net":net,"via":v,"pad":h["pad"]})
            elif h["tier"]=="EDGE_OVERLAP":
                warnings.append({"code":"VIA_EDGE_OVERLAP_ACCEPTED_FOR_CONNECTIVITY","net":net,"via":v,"pad":h["pad"],"penetration_mm":h["penetration_mm"]})
            elif h["tier"]=="TANGENT":
                infos.append({"code":"VIA_OUTSIDE_PAD_TANGENT","net":net,"via":v,"pad":h["pad"],"clearance_mm":h["clearance_mm"]})
            elif h["tier"]=="INSIDE_PAD":
                infos.append({"code":"VIA_INSIDE_PAD_WAIVED","net":net,"via":v,"pad":h["pad"],"clearance_mm":h["clearance_mm"]})
        priority=["TANGENT","EDGE_OVERLAP","INSIDE_PAD"]
        rows.append({"x":x,"y":y,"hits":hits,"best":min((h["tier"] for h in hits),key=priority.index) if hits else None})
    out={"ok":not errors,"scope":"advisory circle-to-AABB same-net pad proximity; not DRC/DFM signoff",
         "net":net,"parameters":{"contact_tolerance_mm":contact,"unreferenced_via_warn_distance_mm":near},
         "rule":"same-net via placement preference: pad-outside tangent > small edge overlap for connectivity > inside pad with named waiver",
         "process_caveat":"inside-pad waiver is an adjacency/no-room acceptance only; it is not via-in-pad process approval and cannot override project via_in_pad forbid/filled_only/restricted rules",
         "errors":errors,"warnings":warnings,"infos":infos,"vias":rows}
    json.dump(out,open(argv[3],"w",encoding="utf-8"),ensure_ascii=False,indent=2)
    print(json.dumps({"ok":out["ok"],"net":net,"vias":len(rows),"errors":len(errors),"warnings":len(warnings),"tiers":[r["best"] for r in rows]},ensure_ascii=False))
    return 0 if out["ok"] else 1

if __name__=="__main__":
    raise SystemExit(main())
