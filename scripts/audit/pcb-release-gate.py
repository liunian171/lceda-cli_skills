#!/usr/bin/env python3
"""Unified offline PCB release gate for geometry/policy + required snapshot and layout-quality checks for release PASS.

Runs independent checks and returns one fail-closed verdict. Neither policy PASS alone nor
native DRC0 alone is accepted as full style/DFM release. Full release requires BOTH --snapshot
and --layout-spec (+ --placement-plan and --pcb-file or --footprint-silk-report). Omitting either
is a hard FAIL unless dev-only --allow-partial is passed; that path yields PARTIAL, releaseReady=false.

Required:
  --geometry <geo.json> --policy <project-policy.yaml|json> --out <gate.json>
Optional:
  --plan <layer-plan.json>             layer plan passed to low-level geometry audit
  --snapshot <snapshot.json>           enables reference-designator and same-net via placement checks
  --net GND                            target net for via placement (default GND)
  --allow-inside REF.PIN,...           geometry-only no-room waiver; NOT via-in-pad process approval
  --allow-hidden REF,...               documented hidden-reference compensation waiver (WARNING only)
  --ref-min-mm 0.45                    minimum board-level reference font height
  --allow-partial                      DEV ONLY: permit missing snapshot/layout checks as PARTIAL; never release-ready
  --layout-spec <quality-spec.yaml>    project layout/silk/mechanical quality assertions (required for release PASS)
  --placement-plan <plan.json>         placement plan with board/holes/components/order/priority classes
  --pcb-file <PCB1.epcb2>              raw PCB for footprint-silk geometry audit (or supply precomputed report)
  --footprint-silk-report <report.json> optional precomputed pcb-footprint-silk-audit report
  --arc-r-min-mm / --arc-r-max-mm / --max-long-diagonal-mm
                                       project-specific low-level profile thresholds
  --near-mm 1.0 --near-span-mm 5.0 --tol-mm 0.01
                                       P-10 advisory candidate thresholds

Sub-reports are written next to --out as <stem>.policy.json, <stem>.geometry.json, and
(when snapshot supplied) <stem>.gnd-via.json, <stem>.reference-silk.json, <stem>.pad-axis.json.
The low-level geometry audit defaults are a tight legacy profile; for other boards the project must
pass its own thresholds (or accept that documented default). Native DRC/DFM, current/temp/SI/EMI
and manufacturing artifacts are NOT executed or certified by this wrapper.
"""
import argparse,json,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
SCRIPTS=Path(__file__).resolve().parent


def run_check(name,script,args,report):
    cmd=[sys.executable,str(SCRIPTS/script),*args]
    p=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",errors="replace")
    data=None
    try: data=json.loads(Path(report).read_text(encoding="utf-8"))
    except Exception: pass
    ok=bool(p.returncode==0 and data is not None and data.get("ok") is True)
    return {"name":name,"ok":ok,"returncode":p.returncode,"report":report,"verdict":("PASS" if ok else (data.get("verdict") if data else "ERROR")),"errors":(len(data.get("errors",[])) if data else 0),"stderr":(p.stderr or "").strip()[-800:]}


def main():
    ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--geometry",required=True);ap.add_argument("--policy",required=True);ap.add_argument("--out",required=True)
    ap.add_argument("--plan");ap.add_argument("--snapshot");ap.add_argument("--net",default="GND")
    ap.add_argument("--allow-inside",default="");ap.add_argument("--allow-hidden",default="")
    ap.add_argument("--allow-partial",action="store_true",help="development only: allow missing snapshot/layout checks as PARTIAL; never release-ready")
    ap.add_argument("--layout-spec");ap.add_argument("--placement-plan");ap.add_argument("--pcb-file");ap.add_argument("--footprint-silk-report")
    ap.add_argument("--ref-min-mm",type=float,default=.45)
    ap.add_argument("--arc-r-min-mm",type=float);ap.add_argument("--arc-r-max-mm",type=float);ap.add_argument("--max-long-diagonal-mm",type=float)
    ap.add_argument("--near-mm",type=float,default=1.0);ap.add_argument("--near-span-mm",type=float,default=5.0);ap.add_argument("--tol-mm",type=float,default=.01)
    ap.add_argument("--expect",action="append",default=[])
    a=ap.parse_args()
    out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);stem=out.with_suffix("")
    checks=[]
    policy_rep=str(stem)+".policy.json"
    checks.append(run_check("policy","pcb-routing-policy-audit.py",["--geometry",a.geometry,"--policy",a.policy,"--out",policy_rep],policy_rep))
    geo_rep=str(stem)+".geometry.json"
    ga=[a.geometry,geo_rep]
    if a.plan:ga+=["--plan",a.plan]
    for flag,val in (("--arc-r-min-mm",a.arc_r_min_mm),("--arc-r-max-mm",a.arc_r_max_mm),("--max-long-diagonal-mm",a.max_long_diagonal_mm)):
        if val is not None:ga+=[flag,str(val)]
    checks.append(run_check("geometry","pcb-route-geometry-audit.py",ga,geo_rep))
    if a.snapshot:
        via_rep=str(stem)+".gnd-via.json"
        via_args=[a.geometry,a.snapshot,via_rep,"--net",a.net]
        if a.allow_inside:via_args+=["--allow-inside",a.allow_inside]
        checks.append(run_check("viaPlacement","pcb-gnd-via-placement-audit.py",via_args,via_rep))
        silk_rep=str(stem)+".reference-silk.json"
        silk_args=[a.snapshot,silk_rep,"--min-mm",str(a.ref_min_mm)]
        if a.allow_hidden:silk_args+=["--allow-hidden",a.allow_hidden]
        checks.append(run_check("referenceSilk",f"{SCRIPTS}/pcb-reference-silk-audit.py",silk_args,silk_rep))
        axis_rep=str(stem)+".pad-axis.json"
        axis_args=[a.snapshot,axis_rep,"--near-mm",str(a.near_mm),"--near-span-mm",str(a.near_span_mm),"--tol-mm",str(a.tol_mm)]
        for ex in a.expect:axis_args+=["--expect",ex]
        checks.append(run_check("padAxisAdvisory","pcb-pad-axis-alignment-audit.py",axis_args,axis_rep))
    missing_checks=[]
    snapshot_state="RAN" if a.snapshot else ("NOT_CHECKED_PARTIAL_ALLOWED" if a.allow_partial else "NOT_CHECKED")
    if not a.snapshot:
        missing_checks=["viaPlacement","referenceSilk","padAxisAdvisory"]
        if not a.allow_partial:
            checks.append({"name":"snapshotChecks","ok":False,"returncode":None,"report":None,"verdict":"NOT_CHECKED","errors":None,"stderr":"no --snapshot supplied: reference-designator and same-net via checks were not run; pass --snapshot for a release gate (--allow-partial is dev-only)"})
    layout_state="NOT_CHECKED"
    if not a.layout_spec:
        missing_checks.append("layoutQualityChecks")
        if not a.allow_partial:
            checks.append({"name":"layoutQualityChecks","ok":False,"returncode":None,"report":None,"verdict":"NOT_CHECKED","errors":None,"stderr":"no --layout-spec supplied: silk/reference proximity/font/functional-label/symmetry/dimensions/alignment/GND-via/hole-margin/priority assertions were not run; pass --layout-spec --placement-plan and --pcb-file (or --footprint-silk-report); --allow-partial is dev-only"})
    elif not a.snapshot or not a.placement_plan or not (a.pcb_file or a.footprint_silk_report):
        layout_state="ERROR"
        checks.append({"name":"layoutQualityChecks","ok":False,"returncode":None,"report":None,"verdict":"ERROR","errors":None,"stderr":"--layout-spec requires --snapshot, --placement-plan and either --pcb-file or --footprint-silk-report"})
    else:
        fpr=a.footprint_silk_report
        if not fpr:
            fpr=str(stem)+".footprint-silk.json"
            fp_cmd=[sys.executable,str(SCRIPTS/"pcb-footprint-silk-audit.py"),a.pcb_file,a.snapshot,fpr]
            fp_proc=subprocess.run(fp_cmd,capture_output=True,text=True,encoding="utf-8",errors="replace")
            if not Path(fpr).is_file():
                checks.append({"name":"layoutQualityChecks","ok":False,"returncode":fp_proc.returncode,"report":fpr,"verdict":"ERROR","errors":None,"stderr":(fp_proc.stderr or fp_proc.stdout or "footprint-silk audit produced no report")[-800:]})
                layout_state="ERROR"
        if layout_state!="ERROR":
            lq_rep=str(stem)+".layout-quality.json"
            lq_args=["--geometry",a.geometry,"--snapshot",a.snapshot,"--plan",a.placement_plan,"--spec",a.layout_spec,"--out",lq_rep,"--footprint-silk-report",fpr]
            checks.append(run_check("layoutQualityChecks","pcb-layout-quality-audit.py",lq_args,lq_rep))
            layout_state="RAN"
    failed=[c["name"] for c in checks if not c["ok"]]
    full=bool(a.snapshot and a.layout_spec and layout_state=="RAN")
    ok=not failed
    verdict="FAIL" if failed else ("PASS" if full else "PARTIAL")
    out_data={"schema":"lceda-pcb-release-gate-v1","ok":ok,"verdict":verdict,"failedChecks":failed,
              "snapshotChecks":snapshot_state,"layoutQualityChecks":layout_state,"missingChecks":missing_checks,"releaseReady":bool(full and not failed),
              "checks":checks,"scope":"offline generic policy/style + layout/silk usability gate; native DRC must be in geometry.drc and passed; not DFM/current/thermal/SI/3D/manufacturing signoff; release PASS requires --snapshot AND --layout-spec",
              "note":"referenceSilk/padAxisAdvisory may be warnings-only; their report ok semantics apply. Policy, geometry, layoutQualityChecks are hard. PARTIAL is development-only and is not release-ready."}

    out.write_text(json.dumps(out_data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"ok":out_data["ok"],"verdict":out_data["verdict"],"releaseReady":out_data["releaseReady"],"snapshotChecks":snapshot_state,"layoutQualityChecks":layout_state,"failedChecks":failed,"checks":[{k:c[k] for k in ("name","ok","errors")} for c in checks]},ensure_ascii=False))
    return 0 if out_data["ok"] else 1


if __name__=="__main__":
    raise SystemExit(main())
