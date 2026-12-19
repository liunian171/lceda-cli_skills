#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract generic ``lceda-cluster-spec-v1`` cluster specs from UNO R3 assets.

The UNO R3 project was built by hand-written apply scripts; this module turns
the recorded assets under ``design/`` into one generic wiring-plan
(``lceda-wiring-plan-v1``) that can be consumed by a cluster generator or used
as a regression fixture for the generic pipeline.

Data sources (all real repo files, read-only):

* ``design/uno-multipage-plan-v5.json`` - final page / cluster / box layout.
* ``design/uno-cluster-plan.json`` - cluster id/name/title/members.
* ``design/uno-plan.json`` - component key / name / LCSC / body info.
* ``design/uno-probeD.json`` - unrotated symbol pin offsets (per partKey).
* ``design/local-migration/after-e34-P{1,2,3}.json`` - final netMap, wires,
  labels, component ids, DRC (the L-072 baseline).
* ``design/local-migration/pages-pre-work.json`` - final-ish component anchors
  and absolute pins for P1/P2 (before the E30/E31 local rework).
* ``design/local-migration/l072-final-state.json`` - project UUID/path.
* ``design/local-migration/e27-summary.json`` - authoritative source-LINE
  segment counts per page (P1=34, P2=35, P3=79) used as a regression gate.

Fields not present in the final snapshots are taken from the recorded apply
logs / geometry dumps instead of being invented:

* final anchors/rotations for C1, C6 (E31/L-070 feedback), C7 (E30 U3 opt3)
  and R5/C5/R6/LED1/R7/LED2 (E30 c4/c5) come from the corresponding
  ``design/uno-*.json`` apply results;
* rotation for every component is independently re-derived by matching the
  probeD unrotated pin offsets against the recorded absolute pin positions
  (``world = anchor + R_ccw(rotation) * pin``) and must agree with the
  explicit log value where one exists;
* flag type/rot/showName come from the recorded apply logs
  (``uno-usb-opt-*``, ``uno-v9-apply-p1``, ``uno-usbgnd-merge-apply-p1``,
  ``uno-c1c6-*``, ``uno-u3-opt3-p2``, ``uno-c4c5-apply-p2``);
* P3 is unchanged since ``uno-mp-geom-now.json`` (wires/labels/comp pins
  identical to ``after-e34-P3``), so its pin geometry comes from there.

Wire geometry note: the final snapshot ``wires[].segs`` for P1/P2 are the
EDA ``getAll().line`` *pseudo geometry* of branch groups (it contains
zero-length, duplicated and diagonal artefact segments).  The real source
LINE tree is recovered deterministically by dropping zero-length and
non-orthogonal artefact segments and de-duplicating undirected edges; the
result is verified to be a connected acyclic tree per wire and the per-page
segment totals match ``e27-summary.json`` source-LINE counts exactly
(34 / 35 / 79).  P3 is already clean (79 single-segment wires).

Outputs (by default)::

    examples/uno-r3/generic/uno-r3.clusters.json   # lceda-wiring-plan-v1
    examples/uno-r3/generic/page-plan.json         # with --page-plan-out

CLI::

    python scripts/design/uno_to_generic.py \
        --out examples/uno-r3/generic/uno-r3.clusters.json \
        --page-plan-out examples/uno-r3/generic/page-plan.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "examples" / "uno-r3" / "generic" / "uno-r3.clusters.json"

PLACEHOLDER_COMPONENT_IDS = {
    "P1": {"84fdc4b60a693661"},  # non-electrical placeholder present in snapshot comps
    "P2": {"84fdc4b60a693661"},
    "P3": {"e01ecd2ca96a8319"},
}

# Flags whose Name attribute was recorded as hidden in the apply logs
# (P1: GND_U2, GND_LOWER_B1A12, GND_LOWER_SHELL; P2: C4_GND, C5_GND1, C5_GND2).
HIDDEN_FLAG_IDS = {
    "ffd8ea8f3377d6f3",  # P1 GND_U2 (uno-v9-apply-p1 flagAttrs vis=false)
    "a452109e5fbcac9b",  # P1 GND_LOWER_B1A12 (uno-usbgnd-merge-apply-p1 nameAttrs vis=false)
    "eebf4c55715d19c6",  # P1 GND_LOWER_SHELL (uno-usbgnd-merge-apply-p1 nameAttrs vis=false)
    "582f46991f8655a4",  # P2 C4_GND (uno-c4c5-apply-p2 flagsFinal vis=false)
    "15dc7e75026111dc",  # P2 C5_GND1 (uno-c4c5-apply-p2 flagsFinal vis=false)
    "211b3698529f8f08",  # P2 C5_GND2 (uno-c4c5-apply-p2 flagsFinal vis=false)
}

# Ground flags that are rotated 180 degrees (pin pointing down); all other
# final flags are rot=0.  Recorded in uno-usb-opt-reuse-groups-dryrun.json /
# uno-usb-opt-fix2-p1.json / uno-usb-opt-fix3-p1.json.
ROT180_FLAG_IDS = {
    "be3576e9bc2e64b5",  # GND_J1SH @(390,480) rot180
    "329e74df60120303",  # GND_R3 @(160,410) rot180
}

SOURCE_ASSETS = [
    "design/uno-cluster-plan.json",
    "design/uno-multipage-plan-v5.json",
    "design/uno-plan.json",
    "design/uno-probeD.json",
    "design/uno-mp-geom-now.json",
    "design/local-migration/after-e34-P1.json",
    "design/local-migration/after-e34-P2.json",
    "design/local-migration/after-e34-P3.json",
    "design/local-migration/pages-pre-work.json",
    "design/local-migration/l072-final-state.json",
    "design/local-migration/e27-summary.json",
    "design/uno-c1c6-adjust-c1.json",
    "design/uno-c1c6-feedback-apply.json",
    "design/uno-u3-opt3-p2.json",
    "design/uno-c4c5-apply-p2.json",
    "design/uno-c4c5-flagvis.json",
    "design/uno-usb-opt-apply-p1.json",
    "design/uno-usb-opt-fix2-p1.json",
    "design/uno-usb-opt-fix3-p1.json",
    "design/uno-usb-opt-reuse-groups-dryrun.json",
    "design/uno-usbgnd-merge-apply-p1.json",
    "design/uno-v9-apply-p1.json",
]

PAGE_SOURCE_SEG_COUNTS = {"P1": 34, "P2": 35, "P3": 79}


# ---------------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------------


def _load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def _unwrap(doc: Any) -> Any:
    """Return ``doc['value']`` for invoke envelopes, otherwise ``doc``."""
    if isinstance(doc, dict) and isinstance(doc.get("value"), dict):
        return doc["value"]
    return doc


def _rotate(x: float, y: float, rot: int) -> Tuple[float, float]:
    """R_ccw in the coordinate convention used by the repo (see schema doc)."""
    if rot == 0:
        return (x, y)
    if rot == 90:
        return (-y, x)
    if rot == 180:
        return (-x, -y)
    if rot == 270:
        return (y, -x)
    raise ValueError("rotation must be 0/90/180/270, got %r" % (rot,))


def _num(value: float) -> Any:
    """Emit integral floats as ints so JSON stays compact (20.0 -> 20)."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _norm_seg(seg: Sequence[float]) -> List[Any]:
    x1, y1, x2, y2 = seg
    return [_num(float(x1)), _num(float(y1)), _num(float(x2)), _num(float(y2))]


def _check_tree(segments: List[List[Any]], label: str) -> None:
    """Assert that segments form one connected acyclic tree of orthogonal edges."""
    vertices = set()
    adj: Dict[Tuple[Any, Any], set] = {}
    edges = 0
    for seg in segments:
        x1, y1, x2, y2 = seg
        if (x1, y1) == (x2, y2):
            raise ValueError("%s: zero-length segment %r" % (label, seg))
        if x1 != x2 and y1 != y2:
            raise ValueError("%s: non-orthogonal segment %r" % (label, seg))
        a, b = (x1, y1), (x2, y2)
        vertices.update((a, b))
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
        edges += 1
    if not vertices:
        raise ValueError("%s: wire has no segments" % label)
    start = next(iter(vertices))
    seen = {start}
    stack = [start]
    while stack:
        v = stack.pop()
        for w in adj.get(v, ()):
            if w not in seen:
                seen.add(w)
                stack.append(w)
    if len(seen) != len(vertices):
        raise ValueError("%s: wire is disconnected (%d/%d vertices)" % (label, len(seen), len(vertices)))
    if edges != len(vertices) - 1:
        raise ValueError("%s: wire has a cycle (edges=%d vertices=%d)" % (label, edges, len(vertices)))
    # no endpoint strictly inside another segment of the same wire
    for i, seg in enumerate(segments):
        x1, y1, x2, y2 = seg
        for j, other in enumerate(segments):
            if i == j:
                continue
            ox1, oy1, ox2, oy2 = other
            for px, py in ((x1, y1), (x2, y2)):
                if (px, py) in ((ox1, oy1), (ox2, oy2)):
                    continue
                if ox1 == ox2 == px and min(oy1, oy2) < py < max(oy1, oy2):
                    raise ValueError("%s: endpoint %r lies inside segment %r" % (label, (px, py), other))
                if oy1 == oy2 == py and min(ox1, ox2) < px < max(ox1, ox2):
                    raise ValueError("%s: endpoint %r lies inside segment %r" % (label, (px, py), other))


def _reconstruct_source_segments(segs: Iterable[Sequence[float]]) -> List[List[Any]]:
    """Recover real orthogonal source LINE segments from EDA pseudo geometry.

    P1/P2 snapshot ``getAll().line`` values contain zero-length duplicates,
    back-and-forth traversals and diagonal artefact segments for branch
    groups.  Keeping only unique orthogonal undirected edges recovers exactly
    the source-LINE tree (verified against ``e27-summary.json`` counts).
    """
    edges: List[List[Any]] = []
    seen = set()
    for seg in segs:
        x1, y1, x2, y2 = (float(v) for v in seg)
        if x1 == x2 and y1 == y2:
            continue
        if x1 != x2 and y1 != y2:
            continue
        a, b = (x1, y1), (x2, y2)
        key = tuple(sorted((a, b)))
        if key in seen:
            continue
        seen.add(key)
        edges.append(_norm_seg((x1, y1, x2, y2)))
    return edges


# ---------------------------------------------------------------------------
# geometry extraction
# ---------------------------------------------------------------------------


def _pin_map_from_abs(pins: Iterable[Dict[str, Any]]) -> Tuple[Dict[str, Tuple[Any, Any]], Dict[str, Any]]:
    abs_map: Dict[str, Tuple[Any, Any]] = {}
    nc_map: Dict[str, Any] = {}
    for p in pins:
        abs_map[p["n"]] = (_num(float(p["x"])), _num(float(p["y"])))
        if "nc" in p:
            nc_map[p["n"]] = bool(p["nc"])
    return abs_map, nc_map


def _build_final_geometry(repo: Path) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Return (geometry_by_ref, raw_docs)."""
    docs: Dict[str, Any] = {}
    docs["pre"] = _load_json(repo / "design/local-migration/pages-pre-work.json")["pages"]
    docs["geom_now"] = _unwrap(_load_json(repo / "design/uno-mp-geom-now.json"))["pages"]
    docs["c1_adjust"] = _unwrap(_load_json(repo / "design/uno-c1c6-adjust-c1.json"))
    docs["c6_feedback"] = _unwrap(_load_json(repo / "design/uno-c1c6-feedback-apply.json"))
    docs["u3_opt3"] = _unwrap(_load_json(repo / "design/uno-u3-opt3-p2.json"))
    docs["c4c5_apply"] = _unwrap(_load_json(repo / "design/uno-c4c5-apply-p2.json"))

    geometry: Dict[str, Dict[str, Any]] = {}

    # P1/P2: anchors + absolute pins from pages-pre-work (pre E30/E31)
    for tag in ("P1", "P2"):
        for comp in docs["pre"][tag]["comps"]:
            des = comp.get("des")
            if not des:
                continue
            abs_map, nc_map = _pin_map_from_abs(comp["pins"])
            geometry[des] = {
                "x": _num(float(comp["x"])),
                "y": _num(float(comp["y"])),
                "abs": abs_map,
                "nc": nc_map,
                "rotation": None,
                "primitiveId": comp.get("id"),
                "page": tag,
            }

    # P3: unchanged since geom-now (verified against after-e34-P3 below)
    for comp in docs["geom_now"]["P3"]["comps"]:
        des = comp.get("des")
        if not des:
            continue
        abs_map, nc_map = _pin_map_from_abs(comp["pins"])
        geometry[des] = {
            "x": _num(float(comp["x"])),
            "y": _num(float(comp["y"])),
            "abs": abs_map,
            "nc": nc_map,
            "rotation": None,
            "primitiveId": comp.get("id"),
            "page": "P3",
        }

    # --- overrides from recorded apply logs --------------------------------
    c1 = docs["c1_adjust"]
    mv = c1["mv"]
    c1_abs, _ = _pin_map_from_abs(c1["pins"])
    geometry["C1"] = {
        "x": _num(float(mv["x"])),
        "y": _num(float(mv["y"])),
        "abs": c1_abs,
        "nc": {},
        "rotation": int(mv["rotation"]),
        "primitiveId": mv.get("primitiveId") or geometry["C1"]["primitiveId"],
        "page": "P1",
    }

    fb = docs["c6_feedback"]
    c6_anchor = fb["c6"][0]
    c6_abs, _ = _pin_map_from_abs(fb["pins"])
    geometry["C6"] = {
        "x": _num(float(c6_anchor["x"])),
        "y": _num(float(c6_anchor["y"])),
        "abs": c6_abs,
        "nc": {},
        "rotation": int(c6_anchor["rot"]),
        "primitiveId": geometry["C6"]["primitiveId"],
        "page": "P1",
    }

    u3 = docs["u3_opt3"]
    c7mod = u3["c7mod"]
    c7_abs, _ = _pin_map_from_abs(u3["c7Pins"])
    geometry["C7"] = {
        "x": _num(float(c7mod["x"])),
        "y": _num(float(c7mod["y"])),
        "abs": c7_abs,
        "nc": {},
        "rotation": int(c7mod["rotation"]),
        "primitiveId": c7mod.get("primitiveId") or geometry["C7"]["primitiveId"],
        "page": "P2",
    }

    c45 = docs["c4c5_apply"]
    moves_by_des = {m["des"]: m for m in c45["moves"]}
    for des in ("R5", "C5", "R6", "LED1", "R7", "LED2"):
        move = moves_by_des[des]
        ret = move["ret"]
        abs_map, nc_map = _pin_map_from_abs(c45["actualMovedPins"][des])
        geometry[des] = {
            "x": _num(float(ret["x"])),
            "y": _num(float(ret["y"])),
            "abs": abs_map,
            "nc": nc_map,
            "rotation": int(ret["rotation"]),
            "primitiveId": ret.get("primitiveId") or geometry[des]["primitiveId"],
            "page": "P2",
        }

    return geometry, docs


def _derive_rotations(
    geometry: Dict[str, Dict[str, Any]], plan_components: Dict[str, Dict[str, Any]], probe: Dict[str, Any]
) -> Tuple[Dict[str, int], Dict[str, Dict[str, Tuple[Any, Any]]]]:
    """Derive/verify rotation per component and return world pin positions."""
    rotations: Dict[str, int] = {}
    world_pins: Dict[str, Dict[str, Tuple[Any, Any]]] = {}
    for ref in sorted(geometry):
        g = geometry[ref]
        key = plan_components[ref]["key"]
        probe_pins = probe[key]["pins"]
        local = {p["n"]: (p["x"], p["y"]) for p in probe_pins}
        actual = {n: (float(x) - float(g["x"]), float(y) - float(g["y"])) for n, (x, y) in g["abs"].items()}
        if set(local) != set(actual):
            raise ValueError(
                "component %s (%s): probeD pins %r do not match recorded pins %r"
                % (ref, key, sorted(local), sorted(actual))
            )
        candidates = []
        for rot in (0, 90, 180, 270):
            if all(_rotate(local[n][0], local[n][1], rot) == actual[n] for n in local):
                candidates.append(rot)
        if len(candidates) != 1:
            raise ValueError(
                "component %s (%s): cannot derive a unique rotation from recorded pins (candidates=%r)"
                % (ref, key, candidates)
            )
        rot = candidates[0]
        explicit = g.get("rotation")
        if explicit is not None and int(explicit) != rot:
            raise ValueError(
                "component %s: recorded rotation %r disagrees with pin-derived rotation %r"
                % (ref, explicit, rot)
            )
        rotations[ref] = rot
        g["rotation"] = rot
        wp: Dict[str, Tuple[Any, Any]] = {}
        for n, (lx, ly) in local.items():
            rx, ry = _rotate(lx, ly, rot)
            wx, wy = float(g["x"]) + rx, float(g["y"]) + ry
            if wx % 5 != 0 or wy % 5 != 0:
                raise ValueError("component %s pin %s world endpoint (%s,%s) off 5-grid" % (ref, n, wx, wy))
            expected = g["abs"][n]
            if (wx, wy) != (float(expected[0]), float(expected[1])):
                raise ValueError(
                    "component %s pin %s: computed world (%s,%s) != recorded %r"
                    % (ref, n, wx, wy, expected)
                )
            wp[n] = (_num(wx), _num(wy))
        world_pins[ref] = wp
    return rotations, world_pins


# ---------------------------------------------------------------------------
# flags / labels / wires / nets
# ---------------------------------------------------------------------------


def _build_flag_meta(repo: Path, docs: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Return flag id -> {net,type,x,y,rot,showName} from recorded data."""
    meta: Dict[str, Dict[str, Any]] = {}

    # P1 flags existing before local work (anchors/names from pages-pre-work)
    for comp in docs["pre"]["P1"]["comps"]:
        if comp.get("des"):
            continue
        fid = comp.get("id")
        if fid in PLACEHOLDER_COMPONENT_IDS["P1"]:
            continue
        net = comp.get("name")
        if not net:
            continue
        ftype = "Ground" if net == "GND" else "Power"
        meta[fid] = {
            "net": net,
            "type": ftype,
            "x": _num(float(comp["x"])),
            "y": _num(float(comp["y"])),
            "rot": 180 if fid in ROT180_FLAG_IDS else 0,
            "showName": fid not in HIDDEN_FLAG_IDS,
        }

    # P1 flags added by L-070 feedback (C1 GND, C6 GND, C6 +5V)
    c1 = docs["c1_adjust"]
    new_fid = c1["new"]["fid"]
    flag = c1["after"]["flag"][0]
    show = any(
        n.get("parent") == new_fid and n.get("val") == flag["net"] and bool(n.get("vis"))
        for n in c1["after"]["names"]
    )
    meta[new_fid] = {
        "net": flag["net"],
        "type": "Ground" if flag["net"] == "GND" else "Power",
        "x": _num(float(flag["x"])),
        "y": _num(float(flag["y"])),
        "rot": int(flag["rot"]),
        "showName": show,
    }
    fb = docs["c6_feedback"]
    for f in fb["flags"]:
        fid = f["id"]
        show = any(
            a.get("parent") == fid and a.get("key") == "Name" and a.get("val") == f["net"] and bool(a.get("vis"))
            for a in fb["attrs"]
        )
        meta[fid] = {
            "net": f["net"],
            "type": "Ground" if f["net"] == "GND" else "Power",
            "x": _num(float(f["x"])),
            "y": _num(float(f["y"])),
            "rot": int(f["rot"]),
            "showName": show,
        }

    # P2 flags from E30 U3 opt3
    u3 = docs["u3_opt3"]
    for f in u3["flags"]:
        name_attrs = f.get("nameAttr") or []
        show = bool(name_attrs[0]["vis"]) if name_attrs else False
        meta[f["flagId"]] = {
            "net": f["net"],
            "type": f["type"],
            "x": _num(float(f["x"])),
            "y": _num(float(f["y"])),
            "rot": int(f["rot"]),
            "showName": show,
        }

    # P2 flags from E30 c4/c5 apply
    c45 = docs["c4c5_apply"]
    final_by_id = {f["id"]: f for f in c45["flagsFinal"]}
    for f in c45["flagsCreated"]:
        fid = f["id"]
        final = final_by_id.get(fid)
        if final is None:
            raise ValueError("P2 flag %s missing from c4c5 flagsFinal" % fid)
        name_attrs = final.get("nameAttrs") or []
        show = bool(name_attrs[0]["vis"]) if name_attrs else False
        meta[fid] = {
            "net": f["net"],
            "type": f["type"],
            "x": _num(float(f["x"])),
            "y": _num(float(f["y"])),
            "rot": int(f["rot"]),
            "showName": show,
        }
    return meta


def _wire_cluster_assignment(
    pages_wires: Dict[str, List[Dict[str, Any]]],
    world_pins: Dict[str, Dict[str, Tuple[Any, Any]]],
    ref_to_cluster: Dict[str, int],
    clusters_meta: List[Dict[str, Any]],
) -> Tuple[Dict[int, List[Dict[str, Any]]], Dict[str, Tuple[int, str]]]:
    """Assign every wire to exactly one cluster (pin contact first, box fallback)."""
    # Coordinates are page-local: different pages may legitimately have pins
    # and wires at the same (x, y).  Build pin ownership per page.
    page_clusters: Dict[str, List[Dict[str, Any]]] = {}
    for meta in clusters_meta:
        page_clusters.setdefault(meta["page"], []).append(meta)
    pin_owner_by_page: Dict[str, Dict[Tuple[Any, Any], Tuple[int, str]]] = {}
    for tag, metas in page_clusters.items():
        owner: Dict[Tuple[Any, Any], Tuple[int, str]] = {}
        for meta in metas:
            cid = meta["id"]
            for ref in meta["members"]:
                for n, pt in world_pins[ref].items():
                    if pt in owner and owner[pt][0] != cid:
                        raise ValueError(
                            "pin endpoint %r shared by clusters %s and %s on page %s"
                            % (pt, owner[pt][0], cid, tag)
                        )
                    owner[pt] = (cid, "%s.%s" % (ref, n))
        pin_owner_by_page[tag] = owner

    by_cluster: Dict[int, List[Dict[str, Any]]] = {c["id"]: [] for c in clusters_meta}
    wire_owner: Dict[str, Tuple[int, str]] = {}
    for page_tag, wires in pages_wires.items():
        pin_owner = pin_owner_by_page.get(page_tag, {})
        boxes = {c["id"]: c["box"] for c in page_clusters.get(page_tag, [])}
        for wire in wires:
            endpoints = set()
            for x1, y1, x2, y2 in wire["segments"]:
                endpoints.add((x1, y1))
                endpoints.add((x2, y2))
            votes = set()
            for pt in endpoints:
                if pt in pin_owner:
                    votes.add(pin_owner[pt][0])
            if len(votes) > 1:
                raise ValueError(
                    "wire %s (%s) touches pins of multiple clusters %r on page %s"
                    % (wire["key"], wire["net"], sorted(votes), page_tag)
                )
            if len(votes) == 1:
                cid = next(iter(votes))
            else:
                # fallback: cluster box containing all endpoints
                containing = []
                for cand, box in boxes.items():
                    bx1, by1, bx2, by2 = box
                    if all(bx1 <= px <= bx2 and by1 <= py <= by2 for px, py in endpoints):
                        containing.append(cand)
                if len(containing) != 1:
                    raise ValueError(
                        "wire %s (%s) on %s cannot be assigned to a unique cluster (candidates=%r)"
                        % (wire["key"], wire["net"], page_tag, containing)
                    )
                cid = containing[0]
            # every wire must touch at least one pin of its assigned cluster
            if not any(pt in pin_owner and pin_owner[pt][0] == cid for pt in endpoints):
                raise ValueError(
                    "wire %s (%s) assigned to cluster %s has no pin endpoint in that cluster"
                    % (wire["key"], wire["net"], cid)
                )
            by_cluster[cid].append(wire)
            wire_owner[wire["key"]] = (cid, wire["net"])
    return by_cluster, wire_owner


def _assign_flags(
    final_flag_ids: Dict[str, List[str]],
    flag_meta: Dict[str, Dict[str, Any]],
    wire_by_cluster: Dict[int, List[Dict[str, Any]]],
    world_pins: Dict[str, Dict[str, Tuple[Any, Any]]],
    clusters_meta: List[Dict[str, Any]],
) -> Dict[int, List[Dict[str, Any]]]:
    page_of_cluster = {c["id"]: c["page"] for c in clusters_meta}
    members_of_cluster = {c["id"]: c["members"] for c in clusters_meta}
    by_cluster: Dict[int, List[Dict[str, Any]]] = {cid: [] for cid in wire_by_cluster}
    for page_tag, ids in final_flag_ids.items():
        if not ids:
            continue
        page_cids = [cid for cid, p in page_of_cluster.items() if p == page_tag]
        endpoint_owner: Dict[Tuple[Any, Any], Tuple[int, str]] = {}
        for cid in page_cids:
            for wire in wire_by_cluster.get(cid, []):
                for x1, y1, x2, y2 in wire["segments"]:
                    for pt in ((x1, y1), (x2, y2)):
                        prev = endpoint_owner.get(pt)
                        if prev is not None and prev != (cid, wire["net"]):
                            # endpoint shared across clusters/nets would be a short; reject
                            raise ValueError(
                                "wire endpoint %r on %s owned by %r and %r"
                                % (pt, page_tag, prev, (cid, wire["net"]))
                            )
                        endpoint_owner[pt] = (cid, wire["net"])
        page_pin_points = {
            pt
            for cid in page_cids
            for ref in members_of_cluster[cid]
            for pt in world_pins[ref].values()
        }
        for fid in ids:
            if fid not in flag_meta:
                raise ValueError("final flag %s on %s has no recorded metadata" % (fid, page_tag))
            m = flag_meta[fid]
            pt = (m["x"], m["y"])
            if pt in page_pin_points:
                raise ValueError("flag %s anchor %r coincides with a component pin" % (fid, pt))
            owner = endpoint_owner.get(pt)
            if owner is None:
                raise ValueError("flag %s anchor %r is not an endpoint of any wire" % (fid, pt))
            cid, wnet = owner
            if wnet != m["net"]:
                raise ValueError(
                    "flag %s net %r differs from wire net %r at %r" % (fid, m["net"], wnet, pt)
                )
            by_cluster.setdefault(cid, []).append(
                {
                    "key": fid,
                    "type": m["type"],
                    "net": m["net"],
                    "x": m["x"],
                    "y": m["y"],
                    "rot": m["rot"],
                    "showName": bool(m["showName"]),
                }
            )
    return by_cluster


def _label_rot_from_geometry(
    segments: List[List[Any]], x: Any, y: Any
) -> Optional[int]:
    orientation = None
    for x1, y1, x2, y2 in segments:
        if x1 == x2 and abs(x - x1) < 1e-6 and min(y1, y2) - 1e-6 <= y <= max(y1, y2) + 1e-6:
            orientation = "V" if orientation is None else orientation
        if y1 == y2 and abs(y - y1) < 1e-6 and min(x1, x2) - 1e-6 <= x <= max(x1, x2) + 1e-6:
            orientation = "H"
    if orientation is None:
        return None
    return 90 if orientation == "V" else 0


def _collect_labels(
    after_pages: Dict[str, Dict[str, Any]],
    pre_pages: Dict[str, Any],
    geom_now: Dict[str, Any],
    wire_by_cluster: Dict[int, List[Dict[str, Any]]],
    wire_owner: Dict[str, Tuple[int, str]],
    world_pins: Dict[str, Dict[str, Tuple[Any, Any]]],
    clusters_meta: List[Dict[str, Any]],
) -> Dict[int, List[Dict[str, Any]]]:
    pins_by_cluster = {
        meta["id"]: {pt for ref in meta["members"] for pt in world_pins[ref].values()}
        for meta in clusters_meta
    }
    by_cluster: Dict[int, List[Dict[str, Any]]] = {cid: [] for cid in wire_by_cluster}
    for page_tag, doc in after_pages.items():
        wire_by_key = {w["key"]: w for w in wire_by_cluster_all(wire_by_cluster)}
        pre_by_id = {}
        if page_tag in pre_pages:
            pre_by_id = {l["id"]: l for l in pre_pages[page_tag]["labels"]}
        geom_by_id = {}
        if page_tag == "P3":
            geom_by_id = {l["id"]: l for l in geom_now["P3"]["labels"]}
        for label in doc["labels"]:
            parent = label.get("parent")
            if parent not in wire_owner:
                continue  # component attribute or netflag Name, not a wire net label
            cid, wnet = wire_owner[parent]
            net = label.get("text")
            if net != wnet:
                raise ValueError(
                    "wire label %r on wire %s has text %r but wire net is %r"
                    % (label.get("id"), parent, net, wnet)
                )
            x, y = _num(float(label["x"])), _num(float(label["y"]))
            if x % 5 != 0 or y % 5 != 0:
                raise ValueError("label %s at (%s,%s) off 5-grid" % (label.get("id"), x, y))
            if (x, y) in pins_by_cluster.get(cid, set()):
                raise ValueError("label %s anchor (%s,%s) coincides with a pin" % (label.get("id"), x, y))
            rot: Optional[int] = None
            rec = pre_by_id.get(label["id"]) or geom_by_id.get(label["id"])
            if rec is not None and rec.get("rot") is not None:
                rot = int(rec["rot"])
            if rot is None:
                wire = wire_by_key[parent]
                rot = _label_rot_from_geometry(wire["segments"], x, y)
            if rot is None:
                raise ValueError(
                    "cannot determine rotation for label %s (%r) at (%s,%s): not on parent wire"
                    % (label.get("id"), net, x, y)
                )
            # verify the label anchor lies on a segment of its parent wire
            wire = wire_by_key[parent]
            if _label_rot_from_geometry(wire["segments"], x, y) is None:
                raise ValueError(
                    "label %s (%r) at (%s,%s) is not on any segment of parent wire %s"
                    % (label.get("id"), net, x, y, parent)
                )
            by_cluster.setdefault(cid, []).append(
                {
                    "net": net,
                    "x": x,
                    "y": y,
                    "rot": rot,
                    "id": label.get("id"),
                    "parentWire": parent,
                }
            )
    return by_cluster


def wire_by_cluster_all(wire_by_cluster: Dict[int, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for wires in wire_by_cluster.values():
        out.extend(wires)
    return out


# ---------------------------------------------------------------------------
# main extraction
# ---------------------------------------------------------------------------


def extract_uno_clusters(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """Build the ``lceda-wiring-plan-v1`` document from repo assets."""
    repo = Path(repo_root).resolve()
    mp = _load_json(repo / "design/uno-multipage-plan-v5.json")
    cluster_plan = _load_json(repo / "design/uno-cluster-plan.json")
    uno_plan = _load_json(repo / "design/uno-plan.json")
    probe = _unwrap(_load_json(repo / "design/uno-probeD.json"))["devs"]
    after_pages = {
        tag: _load_json(repo / ("design/local-migration/after-e34-%s.json" % tag))
        for tag in ("P1", "P2", "P3")
    }
    l072 = _load_json(repo / "design/local-migration/l072-final-state.json")
    e27 = _load_json(repo / "design/local-migration/e27-summary.json")

    plan_components = {c["ref"]: c for c in uno_plan["components"]}

    # --- cluster metadata (final layout) -----------------------------------
    clusters_meta: List[Dict[str, Any]] = []
    for page in mp["pages"]:
        tag = page["tag"]
        for cl in page["clusters"]:
            clusters_meta.append(
                {
                    "id": cl["id"],
                    "name": cl["name"],
                    "title": cl.get("title"),
                    "page": tag,
                    "pageName": page["name"],
                    "pageUuid": page["uuid"],
                    "schematicName": page.get("page_title"),
                    "box": list(cl["box"]),
                    "members": list(cl["members"]),
                }
            )
    clusters_meta.sort(key=lambda c: (["P1", "P2", "P3"].index(c["page"]), c["id"]))

    # sanity: cluster membership matches cluster-plan + uno-plan
    cp_members = {c["id"]: list(c["members"]) for c in cluster_plan["clusters"]}
    for meta in clusters_meta:
        if cp_members.get(meta["id"]) != meta["members"]:
            raise ValueError("cluster %s members differ between multipage-plan-v5 and cluster-plan" % meta["id"])
    all_refs = [ref for meta in clusters_meta for ref in meta["members"]]
    if len(all_refs) != len(set(all_refs)):
        raise ValueError("duplicate component ref across clusters")
    if set(all_refs) != set(plan_components):
        raise ValueError(
            "cluster members != uno-plan components (missing=%r extra=%r)"
            % (sorted(set(plan_components) - set(all_refs)), sorted(set(all_refs) - set(plan_components)))
        )
    ref_to_cluster = {ref: meta["id"] for meta in clusters_meta for ref in meta["members"]}

    # --- final component geometry / rotations ------------------------------
    geometry, docs = _build_final_geometry(repo)
    if set(geometry) != set(all_refs):
        raise ValueError(
            "final geometry refs mismatch: missing=%r extra=%r"
            % (sorted(set(all_refs) - set(geometry)), sorted(set(geometry) - set(all_refs)))
        )
    rotations, world_pins = _derive_rotations(geometry, plan_components, probe)

    # P3 geometry must still be the final P3 (after-e34-P3 wires/labels equal geom-now)
    p3_geom = docs["geom_now"]["P3"]
    p3_wires_now = {w["id"]: (w["net"], w["segs"]) for w in p3_geom["wires"]}
    p3_wires_final = {w["id"]: (w["net"], w["segs"]) for w in after_pages["P3"]["wires"]}
    if p3_wires_now != p3_wires_final:
        raise ValueError("P3 geometry in uno-mp-geom-now is no longer identical to after-e34-P3")

    # --- reconstruct source-LINE wire trees --------------------------------
    page_wires: Dict[str, List[Dict[str, Any]]] = {}
    for tag in ("P1", "P2", "P3"):
        wires: List[Dict[str, Any]] = []
        for w in after_pages[tag]["wires"]:
            if not isinstance(w.get("net"), str) or not w["net"]:
                raise ValueError("wire %s on %s has no net" % (w.get("id"), tag))
            segs = _reconstruct_source_segments(w["segs"])
            _check_tree(segs, "%s/%s" % (tag, w["id"]))
            wires.append({"key": w["id"], "net": w["net"], "segments": segs})
        total = sum(len(w["segments"]) for w in wires)
        expected = e27["pages"][tag]["sourceSegCount"]
        if total != expected or expected != PAGE_SOURCE_SEG_COUNTS[tag]:
            raise ValueError(
                "page %s source segment count %d != e27 sourceSegCount %d" % (tag, total, expected)
            )
        page_wires[tag] = wires

    # --- assign wires / flags / labels to clusters -------------------------
    wire_by_cluster, wire_owner = _wire_cluster_assignment(
        page_wires, world_pins, ref_to_cluster, clusters_meta
    )

    flag_meta = _build_flag_meta(repo, docs)
    final_flag_ids: Dict[str, List[str]] = {}
    for tag in ("P1", "P2", "P3"):
        ids = [
            c["id"]
            for c in after_pages[tag]["comps"]
            if not c.get("des") and c["id"] not in PLACEHOLDER_COMPONENT_IDS[tag]
        ]
        final_flag_ids[tag] = ids
    if final_flag_ids["P3"]:
        raise ValueError("P3 unexpectedly has netflag components: %r" % final_flag_ids["P3"])
    flags_by_cluster = _assign_flags(
        final_flag_ids, flag_meta, wire_by_cluster, world_pins, clusters_meta
    )
    labels_by_cluster = _collect_labels(
        after_pages,
        docs["pre"],
        docs["geom_now"],
        wire_by_cluster,
        wire_owner,
        world_pins,
        clusters_meta,
    )

    # --- nets from final netMap (all pages must agree) ---------------------
    net_map = after_pages["P1"]["netMap"]
    for tag in ("P2", "P3"):
        if after_pages[tag]["netMap"] != net_map:
            raise ValueError("netMap on %s differs from P1" % tag)

    nets_by_cluster: Dict[int, List[Dict[str, Any]]] = {}
    seen_pin_net: Dict[str, str] = {}
    union_check: Dict[str, set] = {net: set() for net in net_map}
    for meta in clusters_meta:
        cid = meta["id"]
        refs = set(meta["members"])
        nets: List[Dict[str, Any]] = []
        for net in sorted(net_map):
            members = [m for m in net_map[net] if m.split(".", 1)[0] in refs]
            if not members:
                continue
            for m in members:
                ref, pin = m.split(".", 1)
                if ref not in world_pins or pin not in world_pins[ref]:
                    raise ValueError("net %s member %s is not an existing component pin" % (net, m))
                if m in seen_pin_net:
                    raise ValueError("pin %s belongs to nets %r and %r" % (m, seen_pin_net[m], net))
                seen_pin_net[m] = net
                union_check[net].add(m)
            nets.append({"name": net, "members": members})
        nets_by_cluster[cid] = nets
    for net, members in net_map.items():
        if union_check[net] != set(members):
            raise ValueError(
                "cluster nets do not reproduce netMap[%s]: missing=%r extra=%r"
                % (net, sorted(set(members) - union_check[net]), sorted(union_check[net] - set(members)))
            )

    # --- consistency: wire/flag/label nets declared in their cluster -------
    for meta in clusters_meta:
        cid = meta["id"]
        declared = {n["name"] for n in nets_by_cluster[cid]}
        for wire in wire_by_cluster.get(cid, []):
            if wire["net"] not in declared:
                raise ValueError("cluster %s wire %s uses undeclared net %r" % (cid, wire["key"], wire["net"]))
        for flag in flags_by_cluster.get(cid, []):
            if flag["net"] not in declared:
                raise ValueError("cluster %s flag %s uses undeclared net %r" % (cid, flag["key"], flag["net"]))
        for label in labels_by_cluster.get(cid, []):
            if label["net"] not in declared:
                raise ValueError("cluster %s label %s uses undeclared net %r" % (cid, label.get("id"), label["net"]))
        if not wire_by_cluster.get(cid):
            raise ValueError("cluster %s has no wires" % cid)

    # --- assemble component / cluster objects ------------------------------
    def build_component(ref: str) -> Dict[str, Any]:
        g = geometry[ref]
        pmeta = plan_components[ref]
        key = pmeta["key"]
        probe_pins = probe[key]["pins"]
        pins_out: List[Dict[str, Any]] = []
        for p in probe_pins:
            pin: Dict[str, Any] = {
                "n": p["n"],
                "name": p.get("name"),
                "x": _num(float(p["x"])),
                "y": _num(float(p["y"])),
            }
            if p.get("side") is not None:
                pin["side"] = p["side"]
            if p["n"] in g.get("nc", {}):
                pin["nc"] = bool(g["nc"][p["n"]])
            pins_out.append(pin)
        return {
            "ref": ref,
            "partKey": key,
            "lcsc": pmeta.get("lcsc"),
            "name": pmeta.get("name"),
            "x": _num(float(g["x"])),
            "y": _num(float(g["y"])),
            "rotation": int(g["rotation"]),
            "pins": pins_out,
            "primitiveId": g.get("primitiveId"),
        }

    cluster_notes = [
        "Extracted from design/uno-multipage-plan-v5.json + design/local-migration/after-e34-P*.json.",
        "pins[].x/y are UNROTATED probeD symbol offsets; world pin = anchor + R_ccw(rotation) * pin.",
        "rotation derived from recorded absolute pin positions and verified against apply logs where present.",
        "wire segments reconstructed from final snapshot pseudo geometry; per-page segment totals match "
        "design/local-migration/e27-summary.json sourceSegCount (P1=34, P2=35, P3=79).",
        "flags/labels split from final snapshot comps/labels: wire-parent Name labels are net labels; "
        "netflag Name attributes are represented by flags[].showName.",
    ]

    clusters_out: List[Dict[str, Any]] = []
    for meta in clusters_meta:
        cid = meta["id"]
        clusters_out.append(
            {
                "schema": "lceda-cluster-spec-v1",
                "id": cid,
                "name": meta["name"],
                "page": meta["page"],
                "pageName": meta["pageName"],
                "pageUuid": meta["pageUuid"],
                "projectId": l072.get("projectUuid"),
                "schematicName": meta["schematicName"],
                "box": meta["box"],
                "title": meta["title"],
                "components": [build_component(ref) for ref in meta["members"]],
                "nets": nets_by_cluster[cid],
                "wires": wire_by_cluster.get(cid, []),
                "flags": flags_by_cluster.get(cid, []),
                "labels": labels_by_cluster.get(cid, []),
                "notes": cluster_notes,
            }
        )

    total_wires = sum(len(c["wires"]) for c in clusters_out)
    total_segs = sum(len(w["segments"]) for c in clusters_out for w in c["wires"])
    total_flags = sum(len(c["flags"]) for c in clusters_out)
    total_labels = sum(len(c["labels"]) for c in clusters_out)

    expected = {
        "netCount": len(net_map),
        "connCount": sum(len(v) for v in net_map.values()),
        "drcTotal": sum(int(after_pages[t]["drc"]["total"]) for t in ("P1", "P2", "P3")),
    }

    wiring = {
        "schema": "lceda-wiring-plan-v1",
        "id": "uno-r3-generic-v1",
        "title": "Arduino UNO R3 最小系统板 — generic cluster specs extracted from repo assets",
        "clusters": clusters_out,
        "unresolved": [],
        "project": {
            "sourceProjectUuid": l072.get("projectUuid"),
            "sourcePath": l072.get("projectPath"),
            "copyProjectUuid": None,
            "copyPath": None,
        },
        "expected": expected,
        "summary": {
            "pageCount": 3,
            "clusterCount": len(clusters_out),
            "componentCount": len(all_refs),
            "netCount": len(net_map),
            "connCount": sum(len(v) for v in net_map.values()),
            "wireCount": total_wires,
            "segmentCount": total_segs,
            "flagCount": total_flags,
            "labelCount": total_labels,
            "sourceSegCount": {t: sum(len(w["segments"]) for w in page_wires[t]) for t in ("P1", "P2", "P3")},
        },
        "sourceAssets": SOURCE_ASSETS,
        "notes": [
            "Generated by scripts/design/uno_to_generic.py from recorded UNO R3 assets; no invented fields.",
            "Rotation, flag showName and label rotation are reconstructed from recorded apply logs / final pin geometry "
            "because the final snapshots do not carry them.",
            "No unresolved fields: every component pin, net member, wire, flag and label resolves to real repo data.",
        ],
    }
    return wiring


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="uno_to_generic.py",
        description="Extract generic lceda-cluster-spec-v1 clusters from UNO R3 repo assets.",
    )
    parser.add_argument("--repo-root", default=str(REPO_ROOT), help="repository root (default: auto-detected)")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="output wiring-plan JSON")
    parser.add_argument("--page-plan-out", default=None, help="optional page-plan output (uses cluster_to_pages.py)")
    parser.add_argument("--indent", type=int, default=2)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo = Path(args.repo_root).resolve()
    try:
        wiring = extract_uno_clusters(repo)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print("uno_to_generic: error: %s" % exc, file=sys.stderr)
        return 2

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = repo / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(wiring, ensure_ascii=False, indent=args.indent) + "\n")
    print(
        "uno_to_generic: wrote %s (%d clusters, %d components, %d nets, %d wires, %d flags, %d labels)"
        % (
            out_path,
            len(wiring["clusters"]),
            wiring["summary"]["componentCount"],
            wiring["summary"]["netCount"],
            wiring["summary"]["wireCount"],
            wiring["summary"]["flagCount"],
            wiring["summary"]["labelCount"],
        )
    )

    if args.page_plan_out:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import cluster_to_pages  # noqa: E402

        plan = cluster_to_pages.plan_pages(
            wiring,
            config={
                "maxClustersPerPage": 3,
                "minClustersPerPage": 2,
                "titleBlockPolicy": "only-detail-page",
            },
        )
        plan_path = Path(args.page_plan_out)
        if not plan_path.is_absolute():
            plan_path = repo / plan_path
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        with open(plan_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(plan, ensure_ascii=False, indent=args.indent) + "\n")
        print(
            "uno_to_generic: wrote %s (%d pages, %d cross-page nets)"
            % (plan_path, len(plan["pages"]), len(plan.get("crossPageNets", [])))
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
