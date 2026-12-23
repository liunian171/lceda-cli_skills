#!/usr/bin/env python3
"""Assert PCB components have visible silkscreen reference designators, or an explicitly registered
hidden-reference waiver when the project supplies an assembly-drawing/BOM/placement compensation.
Checks exact designator string on board-level Top/Bottom Silk strings; font height and component-axis alignment
are advisory/assertion metrics. Native EDA ATTRs and footprint graphics are not read by this script.
Usage: python scripts/audit/pcb-reference-silk-audit.py snapshot.json out.json [--min-mm 0.45] [--allow-hidden REF,...]
--allow-hidden only registers the project's documented compensation choice as WARNING; it does not create evidence.
"""
import json,sys
def main():
    snap=json.load(open(sys.argv[1],encoding="utf-8"));snap=snap.get("value",snap)
    outpath=sys.argv[2];minmm=float(sys.argv[sys.argv.index("--min-mm")+1]) if "--min-mm" in sys.argv else 0.45
    allow_hidden=set(sys.argv[sys.argv.index("--allow-hidden")+1].split(",")) if "--allow-hidden" in sys.argv else set()
    texts=[s for s in snap.get("strings",[]) if s.get("layer") in (3,4) and s.get("visible",True)]
    errors=[];warnings=[];rows=[]
    for ref,c in sorted(snap["components"].items()):
        hits=[s for s in texts if s.get("text")==ref]
        if not hits:
            if ref in allow_hidden:
                warnings.append({"code":"REF_SILK_HIDDEN_WITH_COMPENSATION_WAIVER","ref":ref,"msg":"no visible board-level designator; project must provide assembly drawing/BOM/placement compensation evidence"})
                rows.append({"ref":ref,"found":False,"hidden_waived":True,"compensation_required":True});continue
            errors.append({"code":"REF_SILK_MISSING","ref":ref,"msg":"no visible Top/Bottom Silk designator text and no hidden-reference waiver"});rows.append({"ref":ref,"found":False});continue
        s=hits[0];fs=float(s.get("fontSize",0));layer=s["layer"];dx=abs(s["x"]-c["x"]);dy=abs(s["y"]-c["y"])
        axis="XY" if dx<=.1 and dy<=.1 else ("X" if dx<=.1 else ("Y" if dy<=.1 else None));side="Top" if layer==3 else "Bottom"
        if fs+1e-9<minmm:errors.append({"code":"REF_SILK_TOO_SMALL","ref":ref,"font_mm":fs,"min_mm":minmm})
        if axis is None:warnings.append({"code":"REF_SILK_NOT_AXIS_ALIGNED","ref":ref,"dx_mm":round(dx,3),"dy_mm":round(dy,3),"side":side})
        rows.append({"ref":ref,"found":True,"side":side,"font_mm":fs,"text_center":[s["x"],s["y"]],"component_center":[c["x"],c["y"]],"aligned_axis":axis,"mirror":s.get("mirror")})
    out={"ok":not errors,"scope":"board-level silk STRING coverage only; native ATTR/footprint graphics and physical rendering are separate checks","rules":{"default_visible_reference_required":True,"hidden_requires_documented_compensation_waiver":True,"min_font_mm":minmm,"preferred_axis_alignment":True},"component_count":len(snap["components"]),"with_reference":sum(r.get("found",False) for r in rows),"hidden_waived":sum(bool(r.get("hidden_waived")) for r in rows),"top_refs":sum(r.get("side")=="Top" for r in rows),"bottom_refs":sum(r.get("side")=="Bottom" for r in rows),"allow_hidden":sorted(allow_hidden),"errors":errors,"warnings":warnings,"rows":rows}
    json.dump(out,open(outpath,"w",encoding="utf-8"),ensure_ascii=False,indent=2)
    print(json.dumps({k:out[k] for k in ("ok","component_count","with_reference","top_refs","bottom_refs")},ensure_ascii=False), "errors",len(errors),"warnings",len(warnings));return 0 if out["ok"] else 1
if __name__=="__main__":raise SystemExit(main())
