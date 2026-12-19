#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline end-to-end orchestrator for the generic schematic pipeline.

Stages (all pure Python, no EDA write calls):

    requirements.json
      -> selection.json          (requirements_to_selection.py)
      -> wiring-plan.json        (selection_to_wiring.py; one cluster per page cluster)
      -> page-plan.json          (cluster_to_pages.py)
      -> clusters/<id>.json      (one lceda-cluster-spec-v1 per cluster)
      -> clusters/<id>.src.js    (cluster_generator.py; optional)
      -> clusters/<id>.js        (composed apply script; optional)

The optional --cluster-assign file may be a wiring-plan-like JSON with
`clusters[].components[].ref`, or a simple mapping `{ref: clusterId}`.  It
annotates the selected components before the wiring stage.  Without it the
whole selection is treated as one cluster (as selection_to_wiring.py does).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parents[2]
DESIGN = Path(__file__).resolve().parent
if str(DESIGN) not in sys.path:
    sys.path.insert(0, str(DESIGN))

import cluster_generator  # noqa: E402
import cluster_to_pages  # noqa: E402
import requirements_to_selection as r2s  # noqa: E402
import selection_to_wiring as s2w  # noqa: E402


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _safe_name(raw: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(raw)).strip("_") or "cluster"


def _assignment_map(path: Path) -> tuple[dict, list]:
    """Return ({ref: clusterId}, cluster metas) from a cluster map or mapping."""
    d = _read_json(path)
    if isinstance(d, dict) and "clusters" in d:
        clusters = d.get("clusters") or []
        mapping: Dict[str, str] = {}
        metas: List[dict] = []
        for c in clusters:
            cid = str(c.get("id", c.get("cluster", c.get("name"))))
            metas.append({
                "id": cid,
                "name": c.get("name") or cid,
                "page": c.get("page"),
                "pageName": c.get("pageName") or c.get("pageName"),
            })
            for comp in c.get("components", []):
                ref = comp.get("ref") if isinstance(comp, dict) else comp
                if ref is not None:
                    mapping[str(ref)] = cid
        return mapping, metas
    if isinstance(d, dict):
        # allow {"assignments": {...}} or bare {ref: clusterId}
        raw = d.get("assignments", d)
        if isinstance(raw, dict):
            mapping = {str(k): str(v) for k, v in raw.items()}
            metas = [{"id": v, "name": v} for v in sorted(set(mapping.values()))]
            return mapping, metas
    raise ValueError(f"unsupported cluster assignment format: {path}")


def run(
    requirements_path: Path,
    out_dir: Path,
    *,
    catalog_path: Path = DESIGN / "catalog" / "parts.json",
    cluster_assign: Optional[Path] = None,
    connections_path: Optional[Path] = None,
    generate_js: bool = True,
    compose: bool = True,
    cluster_filter: Optional[Iterable[str]] = None,
) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    requirements = r2s.load_requirements(requirements_path)
    catalog = r2s.load_catalog(catalog_path)
    selection = r2s.build_selection(requirements, catalog, catalog_path=catalog_path)

    if cluster_assign is not None:
        mapping, metas = _assignment_map(Path(cluster_assign))
        missing = [c.get("ref") for c in selection["components"] if str(c.get("ref")) not in mapping]
        if missing:
            raise ValueError(f"cluster assignment has no cluster for refs: {missing}")
        for comp in selection["components"]:
            comp["cluster"] = mapping[str(comp["ref"])]
        selection["clusters"] = metas

    r2s.write_selection(selection, out_dir / "selection.json")
    connections = _read_json(Path(connections_path)) if connections_path else None
    wiring = s2w.plan(selection, connections)
    _write_json(out_dir / "wiring-plan.json", wiring)

    page_plan = cluster_to_pages.plan_pages(wiring)
    _write_json(out_dir / "page-plan.json", page_plan)

    clusters = wiring.get("clusters", [])
    cluster_filter = set(str(x) for x in cluster_filter) if cluster_filter else None
    generated: List[dict] = []
    for c in clusters:
        cid = str(c.get("id"))
        spec_dir = out_dir / "clusters"
        spec_path = spec_dir / (_safe_name(cid) + ".json")
        _write_json(spec_path, c)
        if not generate_js or (cluster_filter is not None and cid not in cluster_filter):
            continue
        src_path = spec_dir / (_safe_name(cid) + ".src.js")
        js_path = spec_dir / (_safe_name(cid) + ".js") if compose else None
        res = cluster_generator.generate(
            spec_path,
            src_path,
            compose_out=js_path,
            compose_script=ROOT / "scripts" / "lib" / "compose_code_file.py",
            template=ROOT / "scripts" / "templates" / "cluster-apply.src.js",
        )
        generated.append({
            "id": cid,
            "spec": str(spec_path),
            "src": str(src_path),
            "js": str(js_path) if js_path else None,
            "ok": bool(res.get("ok")),
            "errors": res.get("errors", []),
            "counts": res.get("counts"),
        })

    summary = {
        "schema": "lceda-pipeline-run-v1",
        "requirements": str(requirements_path),
        "selection": "selection.json",
        "wiringPlan": "wiring-plan.json",
        "pagePlan": "page-plan.json",
        "clusterAssignment": str(cluster_assign) if cluster_assign else None,
        "components": len(selection.get("components", [])),
        "selectionNets": len(selection.get("nets", [])),
        "selectionUnresolved": len(selection.get("unresolved", [])),
        "clusters": len(clusters),
        "wiredNets": (wiring.get("summary") or {}).get("wired_nets"),
        "wiringUnresolved": len(wiring.get("unresolved", [])),
        "wiringCrossings": (wiring.get("summary") or {}).get("crossings"),
        "pages": len(page_plan.get("pages", [])),
        "generated": generated,
    }
    _write_json(out_dir / "pipeline-summary.json", summary)
    return summary


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--requirements", "-r", required=True)
    ap.add_argument("--out-dir", "-o", required=True)
    ap.add_argument("--catalog", default=str(DESIGN / "catalog" / "parts.json"))
    ap.add_argument("--cluster-assign", default=None)
    ap.add_argument("--connections", default=None)
    ap.add_argument("--no-js", action="store_true", help="write cluster specs but do not generate apply JS")
    ap.add_argument("--no-compose", action="store_true", help="generate .src.js only, skip compose")
    ap.add_argument("--cluster", action="append", default=None, help="generate JS only for this cluster id (repeatable)")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    try:
        summary = run(
            Path(a.requirements), Path(a.out_dir),
            catalog_path=Path(a.catalog),
            cluster_assign=Path(a.cluster_assign) if a.cluster_assign else None,
            connections_path=Path(a.connections) if a.connections else None,
            generate_js=not a.no_js,
            compose=not a.no_compose,
            cluster_filter=a.cluster,
        )
    except Exception as exc:  # keep CLI output readable
        print(f"pipeline failed: {exc}", file=sys.stderr)
        return 1
    if not a.quiet:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if all(g.get("ok") for g in summary.get("generated", [])) else 1


if __name__ == "__main__":
    raise SystemExit(main())
