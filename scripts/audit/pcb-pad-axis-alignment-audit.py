#!/usr/bin/env python3
"""P-10 advisory audit: same-orientation component pairs with near-axis pads.

Reads a live snapshot (components[].x/y/rotation/pads[].bbox/net/n). Pads are compared by
their actual copper bbox centers. Only component pairs with equal normalized rotation
(mod 360) are considered. Reports:
  PAD_NEAR_AXIS_ALIGNED               same-net pad pair already on axis (delta <= tol)
  PAD_NEAR_AXIS_ALIGN_CANDIDATE       same-net pair: delta in (tol,near] on one axis, other axis in (near,span]
  PAD_EXPECTED_AXIS_ALIGNMENT_BROKEN  --expect REF1:REF2:x|y expected center delta >tol
Different-net pairs and opposite-orientation pairs are counted/ignored, never auto-recommended.
It is advisory (candidates WARN), never edits PCB, and never overrides DRC/DFM.
Usage: python scripts/audit/pcb-pad-axis-alignment-audit.py snapshot.json out.json
       [--near-mm 1.0] [--tol-mm 0.01] [--expect D7:D8:x --expect C1:C2:x ...]
"""
import json,sys,math,itertools
def center(p):
    b=p["bbox"];return ((b[0]+b[2])/2,(b[1]+b[3])/2)
def normrot(r):return round(float(r)%360,3)%360
def main():
    snap=json.load(open(sys.argv[1],encoding="utf-8"));snap=snap.get("value",snap)
    def opt(name,default):
        return float(sys.argv[sys.argv.index(name)+1]) if name in sys.argv else default
    near=opt("--near-mm",1.0);tol=opt("--tol-mm",0.01);span=opt("--near-span-mm",5.0)
    expects=[]
    for i,a in enumerate(sys.argv):
        if a=="--expect":expects.append(sys.argv[i+1].split(":"))
    comps=snap["components"];out={"ok":True,"rules":{"same_rotation_mod360_required":True,"near_axis_candidate_mm":near,"near_span_mm":span,"aligned_tolerance_mm":tol},"counts":{},"aligned":[],"candidates":[],"broken_expected":[],"excluded_opposite_orientation_near_pairs":0,"different_net_near_pairs":0,"waivable":True}
    # Expected declared alignment groups
    for ref1,ref2,axis in expects:
        if ref1 not in comps or ref2 not in comps:out["broken_expected"].append({"code":"PAD_EXPECTED_COMPONENT_MISSING","refs":[ref1,ref2],"axis":axis});continue
        c1,c2=comps[ref1],comps[ref2];a,b=normrot(c1.get("rotation",c1.get("rot",0))),normrot(c2.get("rotation",c2.get("rot",0)))
        delta=abs(c1["x"]-c2["x"]) if axis=="x" else abs(c1["y"]-c2["y"])
        ok=a==b and delta<=tol
        rec={"refs":[ref1,ref2],"axis":axis,"rotation":[a,b],"delta_mm":round(delta,4)}
        if ok:out["aligned"].append({**rec,"kind":"expected_component_axis","net":None})
        else:out["broken_expected"].append({**rec,"code":"PAD_EXPECTED_AXIS_ALIGNMENT_BROKEN","reason":"rotation differs" if a!=b else "delta > tol"})
    pairs=0
    for r1,r2 in itertools.combinations(sorted(comps),2):
        c1,c2=comps[r1],comps[r2];rot1,rot2=normrot(c1.get("rotation",c1.get("rot",0))),normrot(c2.get("rotation",c2.get("rot",0)))
        if not c1.get("pads") or not c2.get("pads"):continue
        near_any=False
        for p1,p2 in itertools.product(c1["pads"],c2["pads"]):
            x1,y1=center(p1);x2,y2=center(p2);dx=abs(x1-x2);dy=abs(y1-y2)
            if rot1!=rot2:
                if (0<dx<=near and dy>near) or (0<dy<=near and dx>near):near_any=True
                continue
            same_net=bool(p1.get("net")) and p1.get("net")==p2.get("net")
            for axis,d_same,d_other in (("x",dx,dy),("y",dy,dx)):
                if d_other<=near or d_other>span:continue
                base={"refs":[r1,r2],"pads":[str(p1.get("n")),str(p2.get("n"))],"axis":axis,"rotation":[rot1,rot2],"pad_centers":[[round(x1,4),round(y1,4)],[round(x2,4),round(y2,4)]],"delta_mm":round(d_same,4),"same_net":same_net,"net":p1.get("net") if same_net else None}
                if tol<d_same<=near:
                    if same_net:
                        out["candidates"].append({**base,"code":"PAD_NEAR_AXIS_ALIGN_CANDIDATE","priority":"same_net"});pairs+=1
                    else:out["different_net_near_pairs"]+=1
                elif d_same<=tol and same_net:
                    out["aligned"].append({**base,"kind":"pad_pair_aligned","code":"PAD_NEAR_AXIS_ALIGNED"})
        if near_any and rot1!=rot2:out["excluded_opposite_orientation_near_pairs"]+=1
    # deterministic priority ordering
    out["candidates"].sort(key=lambda x:(x["priority"]!="same_net",x["refs"],x["pads"],x["axis"]))
    out["counts"]={"components":len(comps),"candidates":len(out["candidates"]),"same_net_candidates":sum(c["priority"]=="same_net" for c in out["candidates"]),"aligned_reported":len(out["aligned"]),"broken_expected":len(out["broken_expected"]),"excluded_opposite_orientation_near_pairs":out["excluded_opposite_orientation_near_pairs"]}
    out["ok"]=not out["broken_expected"]
    json.dump(out,open(sys.argv[2],"w",encoding="utf-8"),ensure_ascii=False,indent=2)
    print(json.dumps({"ok":out["ok"],**out["counts"]},ensure_ascii=False));return 0 if out["ok"] else 1
if __name__=="__main__":raise SystemExit(main())
