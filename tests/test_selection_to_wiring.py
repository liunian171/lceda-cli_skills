#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for scripts/design/selection_to_wiring.py (T3 selection -> wiring plan).

Run directly:  python tests/test_selection_to_wiring.py
or via unittest:  python -m unittest tests.test_selection_to_wiring -v

The geometry assertions below are written independently of the module's own validator
(cell connectivity, acyclicity, endpoint/T-junction rules, crossing legality, pin
coincidence, flag/label rules) so that a bug in ``validate_plan`` cannot hide a bug in
the planner.  ``validate_plan`` is additionally asserted to be clean.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "design" / "selection_to_wiring.py"
EXAMPLES = ROOT / "examples" / "wiring"
sys.path.insert(0, str(ROOT / "scripts" / "design"))

import selection_to_wiring as stw  # noqa: E402

GRID = 5
GEN_MARGIN = 20  # cluster_generator preflight margin (OUTSIDE_BOX uses 20)
FLAG_TYPES = {"Power", "Ground", "AnalogGround", "ProtectGround"}


# ---------------------------------------------------------------------------
# Independent geometry helpers
# ---------------------------------------------------------------------------

def seg_cells(seg):
    x1, y1, x2, y2 = seg
    cells = set()
    if x1 == x2:
        for y in range(min(y1, y2), max(y1, y2) + 1, GRID):
            cells.add((x1, y))
    else:
        for x in range(min(x1, x2), max(x1, x2) + 1, GRID):
            cells.add((x, y1))
    return cells


def cells_connected(cells):
    if not cells:
        return False
    start = next(iter(cells))
    seen = {start}
    dq = deque([start])
    while dq:
        x, y = dq.popleft()
        for nb in ((x + GRID, y), (x - GRID, y), (x, y + GRID), (x, y - GRID)):
            if nb in cells and nb not in seen:
                seen.add(nb)
                dq.append(nb)
    return len(seen) == len(cells)


def absolute_pins(cluster):
    out = {}
    for comp in cluster["components"]:
        for pin in comp["pins"]:
            rx, ry = rot_ccw(pin["x"], pin["y"], comp.get("rotation", 0))
            out[(comp["ref"], pin["n"])] = (comp["x"] + rx, comp["y"] + ry)
    return out


def rot_ccw(x, y, rotation):
    """R(90)(x,y)=(-y,x), R(180)=(-x,-y), R(270)=(y,-x) (same as T1/T5 contract)."""
    r = int(rotation) % 360
    if r == 90:
        return (-y, x)
    if r == 180:
        return (-x, -y)
    if r == 270:
        return (y, -x)
    return (x, y)


def infer_kind(comp):
    """Test-side mirror of the T5 orientation kind (ref / partKey / role / name)."""
    kind = comp.get("kind")
    if isinstance(kind, str) and kind:
        return kind
    import re
    ref = str(comp.get("ref") or "")
    m = re.match(r"^([A-Za-z]+)", ref)
    prefix = m.group(1).upper() if m else ""
    if prefix == "LED":
        return "led"
    if prefix == "C":
        return "cap"
    if prefix == "R":
        return "resistor"
    if prefix == "D":
        return "diode"
    pk = str(comp.get("partKey") or "").upper()
    first = re.split(r"[_\-]", pk)[0] if pk else ""
    if first == "LED":
        return "led"
    if first in ("C", "CAP", "CAPACITOR"):
        return "cap"
    if first in ("R", "RES", "RESISTOR"):
        return "resistor"
    if first in ("D", "DIODE"):
        return "diode"
    role = str(comp.get("role") or "").lower()
    name = str(comp.get("name") or "").lower()
    if "cap" in role or "capacitor" in name:
        return "cap"
    if "resistor" in role or role.startswith("res"):
        return "resistor"
    if "led" in role:
        return "led"
    if "diode" in role:
        return "diode"
    return None


def flag_body_sign(flag_type, rot):
    """Independent mirror of L-077 body geometry: +1 body extends +y (up), -1 down, None horizontal.

    Power rot0 body +y / rot180 body -y; Ground/AnalogGround/ProtectGround rot0 body -y /
    rot180 body +y (measured EDA geometry, AGENTS 15).
    """
    r = int(rot) % 360
    if r == 0:
        return 1 if flag_type == "Power" else -1
    if r == 180:
        return -1 if flag_type == "Power" else 1
    return None


def flag_incoming_points(segments, x, y):
    """Other endpoints of every wire segment of the group that lands on anchor (x, y)."""
    out = []
    for s in segments:
        sx1, sy1, sx2, sy2 = s
        if (sx1, sy1) == (x, y) and (sx2, sy2) != (x, y):
            out.append((sx2, sy2))
        elif (sx2, sy2) == (x, y) and (sx1, sy1) != (x, y):
            out.append((sx1, sy1))
    return out


def assert_clean_plan(tc, plan, selection=None):
    """Independent full re-check of a wiring plan (plus module validator == [])."""
    tc.assertEqual(plan["schema"], "lceda-wiring-plan-v1")
    tc.assertIsInstance(plan["clusters"], list)
    tc.assertTrue(len(plan["clusters"]) >= 1, "at least one cluster expected")
    tc.assertIsInstance(plan["unresolved"], list)
    tc.assertIsInstance(plan.get("warnings", []), list)

    net_types = (plan.get("summary") or {}).get("net_types") or {}
    seen_refs = set()
    seen_cluster_ids = set()
    for cl in plan["clusters"]:
        tc.assertEqual(cl["schema"], "lceda-cluster-spec-v1")
        for key in ("id", "name", "page", "pageName", "box", "components", "nets",
                    "wires", "flags", "labels"):
            tc.assertIn(key, cl, f"cluster missing required key {key}")
        tc.assertNotIn(cl["id"], seen_cluster_ids)
        seen_cluster_ids.add(cl["id"])
        x1, y1, x2, y2 = cl["box"]
        tc.assertLess(x1, x2)
        tc.assertLess(y1, y2)
        for v in (x1, y1, x2, y2):
            tc.assertEqual(v % GRID, 0, f"box coordinate {v} off grid")
        margin = GEN_MARGIN  # T5 preflight margin (OUTSIDE_BOX uses 20)

        # ---- components: grid, relative pins, no overlap -------------------
        abs_pins = {}
        pin_extent = {}
        for comp in cl["components"]:
            tc.assertNotIn(comp["ref"], seen_refs, "component refs must be unique across clusters")
            seen_refs.add(comp["ref"])
            rot = comp.get("rotation", 0)
            tc.assertIn(rot, (0, 90, 180, 270), f"{comp['ref']} rotation {rot!r} invalid")
            tc.assertEqual(rot, int(rot))
            kind = infer_kind(comp)
            if kind == "cap":
                tc.assertIn(rot, (90, 270), f"{comp['ref']} is a capacitor and must be vertical (90/270), got {rot}")
            if kind in ("resistor", "diode", "led"):
                tc.assertIn(rot, (0, 180), f"{comp['ref']} ({kind}) must be horizontal (0/180), got {rot}")
            tc.assertEqual(comp["x"] % GRID, 0)
            tc.assertEqual(comp["y"] % GRID, 0)
            tc.assertGreaterEqual(comp["x"], x1 + margin)
            tc.assertLessEqual(comp["x"], x2 - margin)
            tc.assertGreaterEqual(comp["y"], y1 + margin)
            tc.assertLessEqual(comp["y"], y2 - margin)
            for key in ("partKey", "name"):
                tc.assertTrue(isinstance(comp.get(key), str) and comp[key])
            xs, ys = [], []
            for pin in comp["pins"]:
                rx, ry = rot_ccw(pin["x"], pin["y"], rot)
                ax, ay = comp["x"] + rx, comp["y"] + ry
                tc.assertEqual(ax % GRID, 0, f"{comp['ref']}.{pin['n']} abs x off grid")
                tc.assertEqual(ay % GRID, 0, f"{comp['ref']}.{pin['n']} abs y off grid")
                tc.assertGreaterEqual(ax, x1 + margin)
                tc.assertLessEqual(ax, x2 - margin)
                tc.assertGreaterEqual(ay, y1 + margin)
                tc.assertLessEqual(ay, y2 - margin)
                tc.assertNotIn((ax, ay), abs_pins.values(),
                               f"{comp['ref']}.{pin['n']} coincides with another pin")
                abs_pins[(comp["ref"], pin["n"])] = (ax, ay)
                xs.append(rx)
                ys.append(ry)
            tc.assertTrue(xs, f"{comp['ref']} has no pins")
            # rotated bbox corners extend the pin extent
            if selection is not None:
                sel = next((c for c in selection["components"] if c["ref"] == comp["ref"]), None)
                bbox = sel.get("bbox") if sel else None
                if isinstance(bbox, dict):
                    if "minX" in bbox:
                        bx1, by1, bx2, by2 = bbox["minX"], bbox["minY"], bbox["maxX"], bbox["maxY"]
                    elif "x1" in bbox:
                        bx1, by1, bx2, by2 = bbox["x1"], bbox["y1"], bbox["x2"], bbox["y2"]
                    else:
                        bx1, by1 = bbox.get("x", 0), bbox.get("y", 0)
                        bx2, by2 = bx1 + bbox["w"], by1 + bbox["h"]
                    for bx, by in ((bx1, by1), (bx1, by2), (bx2, by1), (bx2, by2)):
                        rx, ry = rot_ccw(bx, by, rot)
                        xs.append(rx)
                        ys.append(ry)
            pin_extent[comp["ref"]] = (
                comp["x"] + min(xs), comp["y"] + min(ys),
                comp["x"] + max(xs), comp["y"] + max(ys),
            )
            # relative pins are preserved verbatim from the selection
            if selection is not None:
                sel = next((c for c in selection["components"] if c["ref"] == comp["ref"]), None)
                if sel is not None:
                    sel_rel = {p["n"]: (p["x"], p["y"]) for p in sel["pins"]}
                    out_rel = {p["n"]: (p["x"], p["y"]) for p in comp["pins"]}
                    tc.assertEqual(sel_rel, out_rel, f"{comp['ref']} relative pins changed")

        refs = list(pin_extent)
        for i in range(len(refs)):
            for j in range(i + 1, len(refs)):
                a, b = pin_extent[refs[i]], pin_extent[refs[j]]
                tc.assertFalse(
                    a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3],
                    f"components {refs[i]} and {refs[j]} overlap: {a} vs {b}",
                )
        # selection bboxes must not overlap either (when a selection is given)
        if selection is not None:
            boxes = {}
            for comp in cl["components"]:
                sel = next((c for c in selection["components"] if c["ref"] == comp["ref"]), None)
                bbox = sel.get("bbox") if sel else None
                if not isinstance(bbox, (list, tuple, dict)):
                    continue
                if isinstance(bbox, dict):
                    if "minX" in bbox:
                        bx1, by1, bx2, by2 = bbox["minX"], bbox["minY"], bbox["maxX"], bbox["maxY"]
                    elif "x1" in bbox:
                        bx1, by1, bx2, by2 = bbox["x1"], bbox["y1"], bbox["x2"], bbox["y2"]
                    else:
                        bx1, by1 = bbox.get("x", 0), bbox.get("y", 0)
                        bx2, by2 = bx1 + bbox["w"], by1 + bbox["h"]
                else:
                    bx1, by1, bx2, by2 = bbox
                rot = comp.get("rotation", 0)
                rpts = [rot_ccw(bx, by, rot) for bx, by in
                        ((bx1, by1), (bx1, by2), (bx2, by1), (bx2, by2))]
                boxes[comp["ref"]] = (
                    comp["x"] + min(p[0] for p in rpts), comp["y"] + min(p[1] for p in rpts),
                    comp["x"] + max(p[0] for p in rpts), comp["y"] + max(p[1] for p in rpts),
                )
            brefs = list(boxes)
            for i in range(len(brefs)):
                for j in range(i + 1, len(brefs)):
                    a, b = boxes[brefs[i]], boxes[brefs[j]]
                    tc.assertFalse(
                        a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3],
                        f"selection bboxes overlap: {brefs[i]} vs {brefs[j]}",
                    )

        # ---- nets ------------------------------------------------------------
        net_members = {}
        for net in cl["nets"]:
            tc.assertNotIn(net["name"], net_members)
            tc.assertTrue(net["members"])
            for m in net["members"]:
                ref, pn = m.rsplit(".", 1)
                tc.assertIn((ref, pn), abs_pins, f"net member {m} not in cluster components")
            net_members[net["name"]] = net["members"]
        pin_net = {}
        for name, members in net_members.items():
            for m in members:
                tc.assertNotIn(m, pin_net, f"pin {m} in two nets")
                pin_net[m] = name

        # ---- wires -----------------------------------------------------------
        wire_cells_by_net = {}
        endpoint_cells = {}
        through_cells = {}
        all_seg_keys = set()
        all_segments = []
        for w in cl["wires"]:
            tc.assertIn(w["net"], net_members, "wire net must be declared in nets[]")
            tc.assertNotIn(w["net"], wire_cells_by_net, "one WIRE group per net per cluster")
            tc.assertTrue(w["segments"])
            cells = set()
            ends = set()
            through = {}
            unit_edges = 0
            for s in w["segments"]:
                tc.assertEqual(len(s), 4)
                sx1, sy1, sx2, sy2 = s
                for v in s:
                    tc.assertEqual(v % GRID, 0, f"segment {s} off grid")
                tc.assertTrue(sx1 == sx2 or sy1 == sy2, f"diagonal segment {s}")
                tc.assertFalse(sx1 == sx2 and sy1 == sy2, f"zero-length segment {s}")
                unit_edges += (abs(sx2 - sx1) + abs(sy2 - sy1)) // GRID
                key = tuple(sorted([(sx1, sy1), (sx2, sy2)]))
                tc.assertNotIn(key, all_seg_keys, f"duplicate segment {s}")
                all_seg_keys.add(key)
                all_segments.append((w["net"], s))
                for c in seg_cells(s):
                    cells.add(c)
                    tc.assertGreaterEqual(c[0], x1 + margin)
                    tc.assertLessEqual(c[0], x2 - margin)
                    tc.assertGreaterEqual(c[1], y1 + margin)
                    tc.assertLessEqual(c[1], y2 - margin)
                ends.add((sx1, sy1))
                ends.add((sx2, sy2))
                if sx1 == sx2:
                    for yy in range(min(sy1, sy2) + GRID, max(sy1, sy2), GRID):
                        through[(sx1, yy)] = "V"
                else:
                    for xx in range(min(sx1, sx2) + GRID, max(sx1, sx2), GRID):
                        through[(xx, sy1)] = "H"
            through = {c: o for c, o in through.items() if c not in ends}
            tc.assertTrue(cells_connected(cells), f"wire {w['net']} is not connected")
            tc.assertEqual(unit_edges, len(cells) - 1, f"wire {w['net']} is not an acyclic tree")
            for m in net_members[w["net"]]:
                pt = abs_pins[tuple(m.rsplit(".", 1))]
                tc.assertIn(pt, cells, f"member pin {m} not reached by wire {w['net']}")
                tc.assertIn(pt, ends, f"member pin {m} is not a segment endpoint of wire {w['net']}")
            wire_cells_by_net[w["net"]] = cells
            endpoint_cells[w["net"]] = ends
            through_cells[w["net"]] = through
        tc.assertEqual(set(wire_cells_by_net), set(net_members),
                         "every declared net must have exactly one wire")

        # different nets: only perpendicular interior-to-interior crossings may share cells
        names = list(wire_cells_by_net)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                inter = wire_cells_by_net[names[i]] & wire_cells_by_net[names[j]]
                for c in inter:
                    oa = through_cells[names[i]].get(c)
                    ob = through_cells[names[j]].get(c)
                    tc.assertTrue(
                        oa is not None and ob is not None and oa != ob,
                        f"illegal shared cell {c} between nets {names[i]!r} and {names[j]!r} "
                        f"(overlap / T-junction / same-direction crossing)",
                    )

        # wires must not pass through pins of other nets (or unconnected pins)
        for name, cells in wire_cells_by_net.items():
            for key, pt in abs_pins.items():
                if pt in cells:
                    tc.assertEqual(pin_net.get(f"{key[0]}.{key[1]}"), name,
                                   f"wire {name!r} passes through unrelated pin {key}")

        # no segment endpoint strictly inside another segment; no collinear overlap
        for i, (na, sa) in enumerate(all_segments):
            ax1, ay1, ax2, ay2 = sa
            for j, (nb_, sb) in enumerate(all_segments):
                if i == j:
                    continue
                bx1, by1, bx2, by2 = sb
                for px, py in ((ax1, ay1), (ax2, ay2)):
                    if bx1 == bx2 == px and min(by1, by2) < py < max(by1, by2):
                        tc.fail(f"endpoint ({px},{py}) of {na} {sa} lies inside {nb_} {sb}")
                    if by1 == by2 == py and min(bx1, bx2) < px < max(bx1, bx2):
                        tc.fail(f"endpoint ({px},{py}) of {na} {sa} lies inside {nb_} {sb}")
                if na == nb_:
                    continue
                if ay1 == ay2 == by1 == by2 and \
                        max(min(ax1, ax2), min(bx1, bx2)) < min(max(ax1, ax2), max(bx1, bx2)):
                    tc.fail(f"collinear overlap between {na} {sa} and {nb_} {sb}")
                if ax1 == ax2 == bx1 == bx2 and \
                        max(min(ay1, ay2), min(by1, by2)) < min(max(ay1, ay2), max(by1, by2)):
                    tc.fail(f"collinear overlap between {na} {sa} and {nb_} {sb}")

        # ---- flags -----------------------------------------------------------
        flag_points = set()
        flag_nets = []
        for f in cl["flags"]:
            for req in ("key", "type", "net", "x", "y", "rot", "showName"):
                tc.assertIn(req, f)
            tc.assertIn(f["type"], FLAG_TYPES)
            tc.assertIn(f["net"], net_members)
            # L-077: rot 0 or 180 depending on the last wire segment; never a blind rot0.
            tc.assertIn(f["rot"], (0, 180), f"flag {f['key']} rot {f.get('rot')!r} not in (0, 180)")
            tc.assertIs(f["showName"], True)
            tc.assertEqual(f["x"] % GRID, 0)
            tc.assertEqual(f["y"] % GRID, 0)
            tc.assertIn((f["x"], f["y"]), endpoint_cells[f["net"]],
                        f"flag {f['key']} is not at an endpoint of a wire of net {f['net']}")
            tc.assertNotIn((f["x"], f["y"]), abs_pins.values(),
                           f"flag {f['key']} coincides with a component pin")
            tc.assertNotIn((f["x"], f["y"]), flag_points, "two flags coincide")
            flag_points.add((f["x"], f["y"]))
            flag_nets.append(f["net"])
            # body must be on the opposite side of every vertical incoming segment at the
            # anchor; a horizontal incoming segment keeps the upright default rot 0.
            segs = next(w for w in cl["wires"] if w["net"] == f["net"])["segments"]
            incoming = flag_incoming_points(segs, f["x"], f["y"])
            tc.assertEqual(len(incoming), 1,
                           f"flag {f['key']} must terminate the wire group (one incoming segment), "
                           f"got {incoming}")
            ix, iy = incoming[0]
            if ix == f["x"]:
                wire_side = 1 if iy > f["y"] else -1
                body = flag_body_sign(f["type"], f["rot"])
                tc.assertIsNotNone(body, f"flag {f['key']} with a vertical wire must use rot 0/180")
                tc.assertEqual(
                    body, -wire_side,
                    f"flag {f['key']} ({f['type']} rot {f['rot']}) body side {body:+d} is on the same "
                    f"side as its vertical incoming wire at ({f['x']},{f['y']}) from ({ix},{iy})",
                )
            else:
                tc.assertEqual(iy, f["y"], f"flag {f['key']} incoming segment is neither horizontal nor vertical")
                tc.assertEqual(
                    f["rot"], 0,
                    f"flag {f['key']} with a horizontal incoming wire must keep the upright rot 0, "
                    f"got {f['rot']}",
                )
        tc.assertEqual(len(flag_nets), len(set(flag_nets)), "at most one flag per net per cluster")
        for name in net_members:
            kind = net_types.get(name, stw.classify_net(name))
            if kind in FLAG_TYPES:
                tc.assertEqual(flag_nets.count(name), 1,
                               f"special net {name!r} needs exactly one netflag, got {flag_nets.count(name)}")
            else:
                tc.assertEqual(flag_nets.count(name), 0,
                               f"signal net {name!r} must not have a netflag")

        # L-077: single pin + single netflag => one straight orthogonal segment aligned
        # with the pin, endpoints exactly pin & flag, length >= 20 (no dog-leg).
        flag_by_net = {f["net"]: f for f in cl["flags"]}
        wire_by_net = {w["net"]: w for w in cl["wires"]}
        for net, f in flag_by_net.items():
            if len(net_members.get(net, [])) != 1:
                continue
            pin_ref, pin_n = net_members[net][0].rsplit(".", 1)
            pin_pt = abs_pins[(pin_ref, pin_n)]
            w = wire_by_net[net]
            tc.assertEqual(len(w["segments"]), 1,
                           f"single pin + single flag net {net!r} must be one straight segment, "
                           f"got {w['segments']}")
            sx1, sy1, sx2, sy2 = w["segments"][0]
            tc.assertTrue(sx1 == sx2 or sy1 == sy2, f"single-pin flag net {net!r} segment not orthogonal")
            tc.assertEqual({(sx1, sy1), (sx2, sy2)}, {tuple(pin_pt), (f["x"], f["y"])},
                           f"single-pin flag net {net!r} segment endpoints must be exactly the pin "
                           f"{pin_pt} and flag ({f['x']},{f['y']})")
            tc.assertTrue(pin_pt[0] == f["x"] or pin_pt[1] == f["y"],
                          f"single-pin flag net {net!r} must be aligned with its pin (same x or same y)")
            tc.assertGreaterEqual(abs(sx2 - sx1) + abs(sy2 - sy1), 20,
                                  f"single-pin flag net {net!r} stub must be >= 20 units")

        # ---- labels ----------------------------------------------------------
        label_points = set()
        for lb in cl["labels"]:
            for req in ("net", "x", "y", "rot"):
                tc.assertIn(req, lb)
            tc.assertIn(lb["net"], net_members)
            tc.assertEqual(lb["rot"], 0)
            tc.assertEqual(lb["x"] % GRID, 0)
            tc.assertEqual(lb["y"] % GRID, 0)
            tc.assertIn((lb["x"], lb["y"]), wire_cells_by_net[lb["net"]],
                        f"label {lb['net']} is not on its wire")
            tc.assertNotIn((lb["x"], lb["y"]), abs_pins.values(), "label coincides with a pin")
            tc.assertNotIn((lb["x"], lb["y"]), flag_points, "label coincides with a flag")
            tc.assertNotIn((lb["x"], lb["y"]), label_points, "two labels coincide")
            label_points.add((lb["x"], lb["y"]))
            tc.assertNotIn(lb["net"], flag_nets, f"special net {lb['net']!r} must not have a plain label")

    errors = stw.validate_plan(plan, selection)
    tc.assertEqual(errors, [], f"validate_plan reported errors: {errors}")


# ---------------------------------------------------------------------------
# Synthetic selections
# ---------------------------------------------------------------------------

def _pin(n, name, x, y, side=None):
    return {"n": str(n), "name": name, "x": x, "y": y, "side": side}


def _comp(ref, part, name, pins, bbox=None, role="part", **extra):
    d = {
        "ref": ref, "role": role, "partKey": part, "lcsc": None, "name": name,
        "pins": pins, "reason": "synthetic test part", "confidence": 1.0, "source": "synthetic",
    }
    if bbox is not None:
        d["bbox"] = bbox
    d.update(extra)
    return d


def simple_selection():
    return json.loads((EXAMPLES / "simple.selection.json").read_text(encoding="utf-8"))


def simple_nets():
    return [
        {"name": "+5V", "members": ["U1.1", "C1.1"], "type": "power"},
        {"name": "GND", "members": ["U1.2", "R1.2", "C1.2"], "type": "ground"},
        {"name": "SIG", "members": ["U1.3", "R1.1"], "type": "signal"},
    ]


def big_selection():
    """6 components, 8 nets, 20 pins: dense enough that tier-1 needs help."""
    return {
        "schema": "lceda-selection-v1",
        "requirementsId": "req-big",
        "components": [
            _comp("U1", "U_TEST", "TEST-MCU", [
                _pin(1, "VCC", -30, 0, "left"), _pin(2, "GND", -30, 10, "left"),
                _pin(3, "AGND", -30, 20, "left"), _pin(4, "SIG_A", 30, 0, "right"),
                _pin(5, "SIG_B", 30, 10, "right"), _pin(6, "SIG_C", 30, 20, "right"),
                _pin(7, "EN", 0, -25, "top"),
            ], [-20, -15, 20, 25], "mcu"),
            _comp("R1", "R_10K", "R-10K", [
                _pin(1, "1", -15, 0, "left"), _pin(2, "2", 15, 0, "right")], [-10, -5, 10, 5], "resistor"),
            _comp("R2", "R_10K", "R-10K", [
                _pin(1, "1", -15, 0, "left"), _pin(2, "2", 15, 0, "right")], [-10, -5, 10, 5], "resistor"),
            _comp("C1", "C_100N", "C-100N", [
                _pin(1, "1", 0, -15, "top"), _pin(2, "2", 0, 15, "bottom")], [-10, -10, 10, 10], "decoupling-cap"),
            _comp("C2", "C_100N", "C-100N", [
                _pin(1, "1", 0, -15, "top"), _pin(2, "2", 0, 15, "bottom")], [-10, -10, 10, 10], "decoupling-cap"),
            _comp("J1", "HDR_5", "HDR-5", [
                _pin(i, f"P{i}", -20, -20 + 10 * (i - 1), "left") for i in range(1, 6)
            ], [-10, -25, 10, 25], "header"),
        ],
        "nets": [
            {"name": "+5V", "members": ["U1.1", "C1.1", "C2.1"], "type": "power"},
            {"name": "GND", "members": ["U1.2", "R1.2", "R2.2", "C1.2", "J1.4"], "type": "ground"},
            {"name": "AGND", "members": ["U1.3", "C2.2"]},
            {"name": "SIG_A", "members": ["U1.4", "R1.1"]},
            {"name": "SIG_B", "members": ["U1.5", "R2.1", "J1.2"]},
            {"name": "SIG_C", "members": ["U1.6", "J1.3"]},
            {"name": "EN", "members": ["U1.7", "J1.1"]},
            {"name": "PE", "members": ["J1.5"]},
        ],
    }


def buried_selection():
    """Simple selection plus X1 whose pin 1 is buried inside its own body bbox."""
    sel = simple_selection()
    sel["components"].append(_comp("X1", "X_TRAP", "TRAP-PART", [
        _pin(1, "BURIED", 0, 0, None),
        _pin(2, "OPEN", 25, 0, "right"),
    ], [-20, -20, 20, 20], "trap"))
    return sel


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class SelectionToWiringTests(unittest.TestCase):
    maxDiff = None

    # ---- 1. simple example contract -------------------------------------
    def test_01_simple_example_contract(self):
        sel = simple_selection()
        plan = stw.plan(sel)
        self.assertEqual(plan["schema"], "lceda-wiring-plan-v1")
        self.assertEqual(plan["unresolved"], [])
        self.assertEqual(len(plan["clusters"]), 1)
        cl = plan["clusters"][0]
        self.assertEqual(cl["schema"], "lceda-cluster-spec-v1")
        self.assertEqual({c["ref"] for c in cl["components"]}, {"U1", "R1", "C1"})
        self.assertEqual([n["name"] for n in cl["nets"]], ["+5V", "GND", "SIG"])
        self.assertEqual([w["net"] for w in cl["wires"]], ["+5V", "GND", "SIG"])
        self.assertEqual([f["net"] for f in cl["flags"]], ["+5V", "GND"])
        self.assertEqual([lb["net"] for lb in cl["labels"]], ["SIG"])
        self.assertEqual(plan["summary"]["crossings"], 0)
        self.assertEqual(plan["summary"]["wired_nets"], 3)
        self.assertEqual(plan["summary"]["unresolved"], 0)
        assert_clean_plan(self, plan, sel)

        # pin coordinates: absolute = anchor + relative, relative kept from selection
        comps = {c["ref"]: c for c in cl["components"]}
        self.assertEqual(comps["U1"]["pins"][0]["x"], -30)
        self.assertEqual(comps["U1"]["pins"][0]["y"], 0)
        self.assertEqual(
            (comps["U1"]["x"] + comps["U1"]["pins"][0]["x"], comps["U1"]["y"] + comps["U1"]["pins"][0]["y"]),
            (comps["U1"]["x"] - 30, comps["U1"]["y"]),
        )
        # every wire's cells include all its member pins (already in assert_clean_plan)
        wires = {w["net"]: w for w in cl["wires"]}
        self.assertGreaterEqual(len(wires["GND"]["segments"]), 1)
        for w in cl["wires"]:
            self.assertGreater(len(w["segments"]), 0)

        # AGENTS 18 / T5 preflight: C1 is vertical, R1 horizontal.  This synthetic fixture
        # has pins already vertical (0,-15)/(0,15) with pin1.x == pin2.x, so it uses the
        # documented legacy fallback (rot90); the library-style left/right pin pair is
        # covered in test_21/test_19 (pin1 left -> rot270).
        self.assertEqual(comps["C1"]["rotation"], 90)
        self.assertEqual(comps["C1"].get("kind"), "cap")
        self.assertEqual(comps["R1"]["rotation"], 0)
        self.assertEqual(comps["R1"].get("kind"), "resistor")
        self.assertEqual(comps["U1"]["rotation"], 0)
        # pins[].x/y stay the UNROTATED symbol offsets; world pin = anchor + R(90)·pin
        self.assertEqual((comps["C1"]["pins"][0]["x"], comps["C1"]["pins"][0]["y"]), (0, -15))
        self.assertEqual(stw.absolute_pin_position(comps["C1"], comps["C1"]["pins"][0]),
                         (comps["C1"]["x"] + 15, comps["C1"]["y"]))
        self.assertEqual(stw.absolute_pin_position(comps["C1"], comps["C1"]["pins"][1]),
                         (comps["C1"]["x"] - 15, comps["C1"]["y"]))
        # box keeps >= 20 units of margin around all geometry (T5 preflight margin)
        x1, y1, x2, y2 = cl["box"]
        pts = [(c["x"], c["y"]) for c in cl["components"]]
        for c in cl["components"]:
            for pin in c["pins"]:
                pts.append(stw.absolute_pin_position(c, pin))
        for w in cl["wires"]:
            for s in w["segments"]:
                pts += [(s[0], s[1]), (s[2], s[3])]
        pts += [(f["x"], f["y"]) for f in cl["flags"]]
        pts += [(lb["x"], lb["y"]) for lb in cl["labels"]]
        for px, py in pts:
            self.assertGreaterEqual(px, x1 + GEN_MARGIN, f"({px},{py}) violates box margin 20")
            self.assertLessEqual(px, x2 - GEN_MARGIN, f"({px},{py}) violates box margin 20")
            self.assertGreaterEqual(py, y1 + GEN_MARGIN, f"({px},{py}) violates box margin 20")
            self.assertLessEqual(py, y2 - GEN_MARGIN, f"({px},{py}) violates box margin 20")

    # ---- 2. determinism ---------------------------------------------------
    def test_02_deterministic_output(self):
        sel = simple_selection()
        a = stw.plan(sel)
        b = stw.plan(copy.deepcopy(sel))
        self.assertEqual(json.dumps(a, ensure_ascii=False, sort_keys=False),
                         json.dumps(b, ensure_ascii=False, sort_keys=False))
        c = stw.plan_from_files(str(EXAMPLES / "simple.selection.json"))
        self.assertEqual(a, c)
        # dense case must be deterministic too (tier-2 fallback path)
        big = big_selection()
        d1 = stw.plan(big)
        d2 = stw.plan(copy.deepcopy(big))
        self.assertEqual(json.dumps(d1, ensure_ascii=False), json.dumps(d2, ensure_ascii=False))
        # input order of components is preserved in placement order
        self.assertEqual([c["ref"] for c in a["clusters"][0]["components"]], ["U1", "R1", "C1"])

    # ---- 3. pin coordinate helpers ---------------------------------------
    def test_03_pin_coordinate_helpers(self):
        sel = simple_selection()
        plan = stw.plan(sel)
        cl = plan["clusters"][0]
        flat = stw.cluster_absolute_pins(cl)
        self.assertEqual(len(flat), 7)
        by_key = {(p["ref"], p["n"]): (p["x"], p["y"]) for p in flat}
        for comp in cl["components"]:
            for pin in comp["pins"]:
                rx, ry = rot_ccw(pin["x"], pin["y"], comp.get("rotation", 0))
                self.assertEqual(
                    stw.absolute_pin_position(comp, pin),
                    (comp["x"] + rx, comp["y"] + ry),
                )
                self.assertEqual(by_key[(comp["ref"], pin["n"])],
                                 (comp["x"] + rx, comp["y"] + ry))
                self.assertEqual(by_key[(comp["ref"], pin["n"])][0] % GRID, 0)
                self.assertEqual(by_key[(comp["ref"], pin["n"])][1] % GRID, 0)
        # the rotated cap (C1, rot 90) really is vertical: pins above/below its anchor
        c1 = next(c for c in cl["components"] if c["ref"] == "C1")
        self.assertEqual(c1["rotation"], 90)
        self.assertEqual(by_key[("C1", "1")], (c1["x"] + 15, c1["y"]))
        self.assertEqual(by_key[("C1", "2")], (c1["x"] - 15, c1["y"]))
        # helper is pure: works on a plain dict too (rotation defaults to 0)
        self.assertEqual(stw.absolute_pin_position({"x": 10, "y": 20}, {"x": -5, "y": 15}), (5, 35))
        self.assertEqual(stw.absolute_pin_position({"x": 10, "y": 20, "rotation": 90}, {"x": -5, "y": 15}),
                         (10 - 15, 20 - 5))
        self.assertEqual(stw.absolute_pin_position({"x": 10, "y": 20, "rotation": 180}, {"x": -5, "y": 15}),
                         (15, 5))
        self.assertEqual(stw.absolute_pin_position({"x": 10, "y": 20, "rotation": 270}, {"x": -5, "y": 15}),
                         (25, 25))

    # ---- 4. netflag / label rules ----------------------------------------
    def test_04_flag_and_label_rules(self):
        sel = simple_selection()
        plan = stw.plan(sel)
        cl = plan["clusters"][0]
        flags = {f["net"]: f for f in cl["flags"]}
        self.assertEqual(set(flags), {"+5V", "GND"})
        self.assertEqual(flags["+5V"]["type"], "Power")
        self.assertEqual(flags["GND"]["type"], "Ground")
        for f in cl["flags"]:
            self.assertIs(f["showName"], True)
            self.assertEqual(f["rot"], 0)
        # no plain labels for power/ground nets
        label_nets = {lb["net"] for lb in cl["labels"]}
        self.assertEqual(label_nets, {"SIG"})
        self.assertFalse(label_nets & {"+5V", "GND"})
        # flags sit at wire endpoints, not on pins
        abs_pin_pts = set(absolute_pins(cl).values())
        wires = {w["net"]: w for w in cl["wires"]}
        for net, f in flags.items():
            ends = set()
            for s in wires[net]["segments"]:
                ends.add((s[0], s[1]))
                ends.add((s[2], s[3]))
            self.assertIn((f["x"], f["y"]), ends)
            self.assertNotIn((f["x"], f["y"]), abs_pin_pts)
        # the single signal label lies on the SIG wire
        sig_cells = set()
        for s in wires["SIG"]["segments"]:
            sig_cells |= seg_cells(s)
        for lb in cl["labels"]:
            self.assertIn((lb["x"], lb["y"]), sig_cells)
            self.assertNotIn((lb["x"], lb["y"]), abs_pin_pts)
        # special net types reported in summary
        self.assertEqual(plan["summary"]["net_types"],
                         {"+5V": "Power", "GND": "Ground", "SIG": "Signal"})

    # ---- 5. multi-cluster grouping + cross-cluster nets -------------------
    def test_05_multi_cluster_grouping(self):
        sel = json.loads((EXAMPLES / "multi-cluster.selection.json").read_text(encoding="utf-8"))
        plan = stw.plan(sel)
        self.assertEqual(plan["unresolved"], [])
        self.assertEqual([c["id"] for c in plan["clusters"]], ["mcu", "power", "io"])
        by_id = {c["id"]: c for c in plan["clusters"]}
        self.assertEqual((by_id["mcu"]["name"], by_id["mcu"]["page"], by_id["mcu"]["pageName"]),
                         ("MCU", 1, "Main"))
        self.assertEqual((by_id["power"]["name"], by_id["power"]["page"], by_id["power"]["pageName"]),
                         ("Power", 1, "Main"))
        self.assertEqual((by_id["io"]["name"], by_id["io"]["page"], by_id["io"]["pageName"]),
                         ("IO", 2, "Connectors"))
        self.assertEqual([c["ref"] for c in by_id["mcu"]["components"]], ["U1", "R1"])
        self.assertEqual([c["ref"] for c in by_id["power"]["components"]], ["C1", "C2"])
        self.assertEqual([c["ref"] for c in by_id["io"]["components"]], ["J1"])
        self.assertEqual({n["name"] for n in by_id["mcu"]["nets"]}, {"+5V", "GND", "SIG"})
        self.assertEqual({n["name"] for n in by_id["power"]["nets"]}, {"+5V", "GND"})
        self.assertEqual({n["name"] for n in by_id["io"]["nets"]}, {"GND"})
        # union of per-cluster members == original net members
        union = {}
        for c in plan["clusters"]:
            for n in c["nets"]:
                union.setdefault(n["name"], set()).update(n["members"])
        self.assertEqual(union["+5V"], {"U1.1", "C1.1", "C2.1"})
        self.assertEqual(union["GND"], {"U1.2", "R1.2", "C1.2", "C2.2", "J1.1"})
        self.assertEqual(union["SIG"], {"U1.3", "R1.1"})
        # one flag per special net per cluster; io has a single-pin GND net -> stub + flag
        self.assertEqual({f["net"] for f in by_id["mcu"]["flags"]}, {"+5V", "GND"})
        self.assertEqual({f["net"] for f in by_id["power"]["flags"]}, {"+5V", "GND"})
        self.assertEqual({f["net"] for f in by_id["io"]["flags"]}, {"GND"})
        io_wire = by_id["io"]["wires"][0]
        self.assertEqual(io_wire["net"], "GND")
        self.assertGreaterEqual(len(io_wire["segments"]), 1)
        self.assertEqual(by_id["mcu"]["labels"][0]["net"], "SIG")
        # cluster-local boxes start at the origin and stay on the grid
        for c in plan["clusters"]:
            self.assertEqual(c["box"][0], 0)
            self.assertEqual(c["box"][1], 0)
        # capacitors are vertical in every cluster (AGENTS 18 / T5 preflight)
        for c in plan["clusters"]:
            for comp in c["components"]:
                if comp["ref"] in ("C1", "C2"):
                    self.assertEqual(comp["rotation"], 90, f"{comp['ref']} in {c['id']}")
                    self.assertEqual(comp.get("kind"), "cap")
                else:
                    self.assertEqual(comp["rotation"], 0, f"{comp['ref']} in {c['id']}")
        self.assertEqual(plan["summary"]["crossings"], 0)
        assert_clean_plan(self, plan, sel)

        # clusterId alias and single-cluster metadata without component cluster fields
        sel2 = simple_selection()
        sel2["clusters"] = [{"id": "main", "name": "Main", "page": 3, "pageName": "P3"}]
        plan2 = stw.plan(sel2)
        self.assertEqual(len(plan2["clusters"]), 1)
        self.assertEqual(plan2["clusters"][0]["id"], "main")
        self.assertEqual(plan2["clusters"][0]["name"], "Main")
        self.assertEqual(plan2["clusters"][0]["page"], 3)
        self.assertEqual(plan2["clusters"][0]["pageName"], "P3")
        assert_clean_plan(self, plan2, sel2)

    # ---- 6. dense cluster: all nets routed, geometry still legal ----------
    def test_06_dense_cluster_routes_all_nets(self):
        sel = big_selection()
        plan = stw.plan(sel)
        self.assertEqual(plan["unresolved"], [], f"unresolved: {plan['unresolved']}")
        self.assertEqual(len(plan["clusters"]), 1)
        cl = plan["clusters"][0]
        self.assertEqual(len(cl["components"]), 6)
        self.assertEqual({n["name"] for n in cl["nets"]},
                         {"+5V", "GND", "AGND", "SIG_A", "SIG_B", "SIG_C", "EN", "PE"})
        self.assertEqual(len(cl["wires"]), 8)
        flags = {f["net"]: f["type"] for f in cl["flags"]}
        self.assertEqual(flags, {"+5V": "Power", "GND": "Ground", "AGND": "AnalogGround",
                                 "PE": "ProtectGround"})
        self.assertEqual({lb["net"] for lb in cl["labels"]},
                         {"SIG_A", "SIG_B", "SIG_C", "EN"})
        by_ref = {c["ref"]: c for c in cl["components"]}
        self.assertEqual(by_ref["C1"]["rotation"], 90)
        self.assertEqual(by_ref["C2"]["rotation"], 90)
        self.assertEqual(by_ref["R1"]["rotation"], 0)
        self.assertEqual(by_ref["R2"]["rotation"], 0)
        self.assertEqual(by_ref["J1"]["rotation"], 0)
        self.assertEqual(by_ref["U1"]["rotation"], 0)
        # legal interior crossings are allowed only as the tier-2 fallback and are reported
        if plan["summary"]["crossings"] > 0:
            self.assertTrue(any(w["kind"] == "wire_crossings" for w in plan["warnings"]))
            self.assertEqual(len(cl["flags"]) + len(cl["labels"]), 8)
        assert_clean_plan(self, plan, sel)

    # ---- 7. explicit --connections override -------------------------------
    def test_07_explicit_connections_override(self):
        sel = simple_selection()
        conn = {"schema": "lceda-connections-v1", "nets": simple_nets()}
        p_conn = stw.plan(sel, conn)
        p_plain = stw.plan(sel)
        self.assertEqual(p_conn, p_plain)

        # bare list form
        self.assertEqual(stw.plan(sel, simple_nets()), p_plain)
        # {name: members} mapping form
        mapping = {"+5V": ["U1.1", "C1.1"], "GND": ["U1.2", "R1.2", "C1.2"], "SIG": ["U1.3", "R1.1"]}
        self.assertEqual(stw.plan(sel, mapping), p_plain)

        # connections replace selection.nets (not merge)
        override = {"nets": [
            {"name": "GND", "members": ["U1.2", "R1.2", "C1.2"], "type": "ground"},
            {"name": "SIG", "members": ["U1.3", "R1.1"], "type": "signal"},
        ]}
        p_over = stw.plan(sel, override)
        self.assertEqual([n["name"] for n in p_over["clusters"][0]["nets"]], ["GND", "SIG"])
        self.assertEqual({f["net"] for f in p_over["clusters"][0]["flags"]}, {"GND"})
        self.assertNotIn("+5V", p_over["summary"]["net_types"])
        self.assertEqual(p_over["unresolved"], [])
        assert_clean_plan(self, p_over, sel)

        # selection with NO nets + connections file works (the "explicit netlist" path)
        sel_no_nets = copy.deepcopy(sel)
        sel_no_nets.pop("nets")
        self.assertEqual(stw.plan(sel_no_nets, conn), p_plain)
        # selection without nets and no connections -> no wires, no unresolved net errors
        p_empty = stw.plan(sel_no_nets)
        self.assertEqual(p_empty["unresolved"], [])
        self.assertEqual(p_empty["clusters"][0]["wires"], [])
        self.assertEqual(p_empty["clusters"][0]["nets"], [])
        self.assertEqual(len(p_empty["clusters"][0]["components"]), 3)

    # ---- 8. unresolved: unknown member / unknown pin / bad member ---------
    def test_08_unresolved_unknown_member_and_unknown_pin(self):
        sel = simple_selection()
        sel["nets"] = simple_nets() + [
            {"name": "BAD", "members": ["U1.1", "U9.1"]},
            {"name": "BADPIN", "members": ["U1.9", "R1.1"]},
            {"name": "BADFMT", "members": ["U1"]},
        ]
        plan = stw.plan(sel)
        kinds = {(u["kind"], u.get("net")) for u in plan["unresolved"]}
        self.assertIn(("unknown_member", "BAD"), kinds)
        self.assertIn(("unknown_pin", "BADPIN"), kinds)
        self.assertIn(("invalid_member", "BADFMT"), kinds)
        cl = plan["clusters"][0]
        self.assertEqual([n["name"] for n in cl["nets"]], ["+5V", "GND", "SIG"])
        self.assertEqual([w["net"] for w in cl["wires"]], ["+5V", "GND", "SIG"])
        self.assertEqual(plan["summary"]["wired_nets"], 3)
        assert_clean_plan(self, plan, sel)

    # ---- 9. unresolved: geometrically buried pin --------------------------
    def test_09_unresolved_geometric_buried_pin(self):
        sel = buried_selection()
        sel["nets"] = simple_nets() + [{"name": "TRAP_NET", "members": ["X1.1", "X1.2"]}]
        plan = stw.plan(sel)
        self.assertEqual(len(plan["unresolved"]), 1, plan["unresolved"])
        u = plan["unresolved"][0]
        self.assertEqual(u["kind"], "unroutable_net")
        self.assertEqual(u["net"], "TRAP_NET")
        self.assertEqual(u["cluster"], "c1")
        self.assertEqual(u["members"], ["X1.1", "X1.2"])
        cl = plan["clusters"][0]
        self.assertIn("X1", {c["ref"] for c in cl["components"]})
        self.assertEqual([n["name"] for n in cl["nets"]], ["+5V", "GND", "SIG"])
        self.assertNotIn("TRAP_NET", {w["net"] for w in cl["wires"]})
        # other nets still route cleanly
        self.assertEqual(plan["summary"]["wired_nets"], 3)
        assert_clean_plan(self, plan, sel)

        # single-pin buried net (signal): cannot even hang a label stub
        sel2 = buried_selection()
        sel2["nets"] = simple_nets() + [{"name": "LOST", "members": ["X1.1"]}]
        plan2 = stw.plan(sel2)
        self.assertEqual(len(plan2["unresolved"]), 1, plan2["unresolved"])
        self.assertEqual(plan2["unresolved"][0]["kind"], "label_placement_failed")
        self.assertEqual(plan2["unresolved"][0]["net"], "LOST")
        assert_clean_plan(self, plan2, sel2)

        # single-pin buried net on a special net: no flag stub possible
        sel3 = buried_selection()
        sel3["nets"] = simple_nets() + [{"name": "+3V3", "members": ["X1.1"]}]
        plan3 = stw.plan(sel3)
        self.assertEqual(len(plan3["unresolved"]), 1, plan3["unresolved"])
        self.assertEqual(plan3["unresolved"][0]["kind"], "flag_placement_failed")
        assert_clean_plan(self, plan3, sel3)

    # ---- 10. unsupported rotation / off-grid pin / duplicate refs ---------
    def test_10_rejects_nonzero_rotation_and_offgrid_pin(self):
        sel = simple_selection()
        # rotation 45 is not a valid symbol angle: rejected, its nets become unresolved
        sel["components"].append(_comp("U2", "U_TEST", "ROTATED", [
            _pin(1, "A", -10, 0, "left"), _pin(2, "B", 10, 0, "right")], [-10, -10, 10, 10],
            rotation=45))
        sel["nets"] = simple_nets() + [{"name": "ROTN", "members": ["U2.1", "U1.3"]}]
        plan = stw.plan(sel)
        kinds = {(u["kind"], u.get("ref") or u.get("net")) for u in plan["unresolved"]}
        self.assertIn(("unsupported_rotation", "U2"), kinds)
        self.assertIn(("excluded_component_member", "ROTN"), kinds)
        cl = plan["clusters"][0]
        self.assertNotIn("U2", {c["ref"] for c in cl["components"]})
        self.assertEqual([n["name"] for n in cl["nets"]], ["+5V", "GND", "SIG"])
        assert_clean_plan(self, plan, sel)

        # off-grid pin (relative x=3) -> component rejected
        sel2 = simple_selection()
        sel2["components"].append(_comp("U3", "U_TEST", "OFFGRID", [
            _pin(1, "A", 3, 0, "left"), _pin(2, "B", 20, 0, "right")], [-10, -10, 20, 10]))
        sel2["nets"] = simple_nets() + [{"name": "OFFN", "members": ["U3.1", "R1.1"]}]
        plan2 = stw.plan(sel2)
        kinds2 = {(u["kind"], u.get("ref") or u.get("net")) for u in plan2["unresolved"]}
        self.assertIn(("invalid_pins", "U3"), kinds2)
        self.assertIn(("excluded_component_member", "OFFN"), kinds2)
        self.assertNotIn("U3", {c["ref"] for c in plan2["clusters"][0]["components"]})
        assert_clean_plan(self, plan2, sel2)

        # duplicate ref / duplicate pin number / duplicate pin position
        sel3 = simple_selection()
        sel3["components"].append(_comp("U1", "U_TEST", "DUP", [_pin(1, "A", 0, 0)]))
        sel3["components"].append(_comp("U4", "U_TEST", "DUPPIN", [
            _pin(1, "A", 0, 0), _pin(1, "B", 10, 0)]))
        sel3["components"].append(_comp("U5", "U_TEST", "DUPPOS", [
            _pin(1, "A", 0, 0), _pin(2, "B", 0, 0)]))
        sel3["nets"] = simple_nets()
        plan3 = stw.plan(sel3)
        kinds3 = {(u["kind"], u.get("ref")) for u in plan3["unresolved"]}
        self.assertIn(("duplicate_ref", "U1"), kinds3)
        self.assertIn(("invalid_pins", "U4"), kinds3)
        self.assertIn(("invalid_pins", "U5"), kinds3)
        self.assertEqual({c["ref"] for c in plan3["clusters"][0]["components"]}, {"U1", "R1", "C1"})
        assert_clean_plan(self, plan3, sel3)

    # ---- 11. pin in multiple nets -> conflict, both nets dropped ----------
    def test_11_pin_in_multiple_nets_conflict(self):
        sel = simple_selection()
        sel["nets"] = simple_nets() + [{"name": "SHORT", "members": ["U1.1", "R1.1"]}]
        plan = stw.plan(sel)
        self.assertEqual(len(plan["unresolved"]), 2, plan["unresolved"])
        by_member = {u["member"]: u for u in plan["unresolved"]}
        self.assertEqual(set(by_member), {"U1.1", "R1.1"})
        self.assertTrue(all(u["kind"] == "pin_in_multiple_nets" for u in plan["unresolved"]))
        self.assertEqual(set(by_member["U1.1"]["nets"]), {"+5V", "SHORT"})
        self.assertEqual(set(by_member["R1.1"]["nets"]), {"SIG", "SHORT"})
        cl = plan["clusters"][0]
        # every net touching a conflicted pin is dropped; only GND survives
        self.assertEqual([n["name"] for n in cl["nets"]], ["GND"])
        self.assertEqual([w["net"] for w in cl["wires"]], ["GND"])
        self.assertEqual([f["net"] for f in cl["flags"]], ["GND"])
        self.assertEqual(cl["labels"], [])
        assert_clean_plan(self, plan, sel)

    # ---- 12. net classification -------------------------------------------
    def test_12_net_classification(self):
        cases = {
            "GND": "Ground", "GND_U3": "Ground", "USB_GND": "Ground", "VSS": "Ground",
            "0V": "Ground", "DGND": "Ground",
            "AGND": "AnalogGround", "GNDA": "AnalogGround", "AVSS": "AnalogGround",
            "PGND": "ProtectGround", "PE": "ProtectGround", "EARTH": "ProtectGround",
            "CHASSIS": "ProtectGround",
            "+5V": "Power", "+3V3": "Power", "3V3": "Power", "VCC": "Power",
            "VDD33": "Power", "VDD18": "Power", "VIN": "Power", "VBUS": "Power",
            "AVCC": "Power", "PWR_5V": "Power", "+1V8": "Power", "-5V": "Power",
            "SIG": None, "RESET": None, "CH_V3": None, "PWR_LED": None, "D13_LED": None,
            "USB_DP": None, "XTAL1": None, "AREF": None, "D0": None, "LED_A": None,
        }
        for name, expected in cases.items():
            self.assertEqual(stw.classify_net(name), expected, f"classify_net({name!r})")
        # explicit net.type wins over the name heuristic
        self.assertEqual(stw.classify_net("WHATEVER", {"type": "ground"}), "Ground")
        self.assertEqual(stw.classify_net("GND", {"type": "signal"}), None)
        self.assertEqual(stw.classify_net("+5V", {"type": "power"}), "Power")
        self.assertEqual(stw.classify_net("AGND", {"type": "analog_ground"}), "AnalogGround")
        self.assertEqual(stw.classify_net("PE", {"type": "protect ground"}), "ProtectGround")
        self.assertEqual(stw.classify_net("VCC", {"type": "signal"}), None)

        # explicit type in the netlist is honoured end-to-end
        sel = simple_selection()
        sel["nets"] = [
            {"name": "RAIL_A", "members": ["U1.1", "C1.1"], "type": "power"},
            {"name": "RETURN_B", "members": ["U1.2", "R1.2", "C1.2"], "type": "ground"},
            {"name": "SIG", "members": ["U1.3", "R1.1"]},
        ]
        plan = stw.plan(sel)
        self.assertEqual({f["net"]: f["type"] for f in plan["clusters"][0]["flags"]},
                         {"RAIL_A": "Power", "RETURN_B": "Ground"})
        self.assertEqual([lb["net"] for lb in plan["clusters"][0]["labels"]], ["SIG"])
        assert_clean_plan(self, plan, sel)

    # ---- 13. validator catches broken plans -------------------------------
    def test_13_validator_catches_broken_plans(self):
        sel = simple_selection()
        good = stw.plan(sel)
        self.assertEqual(stw.validate_plan(good, sel), [])

        def mutated(fn):
            p = copy.deepcopy(good)
            fn(p)
            return stw.validate_plan(p, sel)

        # diagonal segment
        def make_diagonal(p):
            seg = p["clusters"][0]["wires"][0]["segments"][0]
            seg[2] += GRID
            seg[3] += GRID
        errs = mutated(make_diagonal)
        self.assertTrue(any("diagonal" in e for e in errs), errs)

        # off-grid endpoint
        def make_offgrid(p):
            seg = p["clusters"][0]["wires"][0]["segments"][0]
            seg[0] += 1
            seg[2] += 1
        errs = mutated(make_offgrid)
        self.assertTrue(any("off the 5-unit grid" in e for e in errs), errs)

        # duplicate segment
        def make_duplicate(p):
            w = p["clusters"][0]["wires"][0]
            w["segments"].append(list(w["segments"][0]))
        errs = mutated(make_duplicate)
        self.assertTrue(any("duplicate segment" in e for e in errs), errs)

        # disconnected wire (drop one segment of the GND wire)
        def make_disconnected(p):
            for w in p["clusters"][0]["wires"]:
                if w["net"] == "GND":
                    w["segments"] = w["segments"][:-1]
        errs = mutated(make_disconnected)
        self.assertTrue(any("not connected" in e or "does not reach" in e for e in errs), errs)

        # flag anchor moved onto a component pin
        def flag_on_pin(p):
            cl = p["clusters"][0]
            comp = cl["components"][0]
            pin = comp["pins"][0]
            cl["flags"][0]["x"] = comp["x"] + pin["x"]
            cl["flags"][0]["y"] = comp["y"] + pin["y"]
        errs = mutated(flag_on_pin)
        self.assertTrue(any("coincides with component pin" in e for e in errs), errs)

        # plain label on a power net
        def label_on_power(p):
            cl = p["clusters"][0]
            cl["labels"].append({"net": "+5V", "x": cl["flags"][0]["x"], "y": cl["flags"][0]["y"], "rot": 0})
        errs = mutated(label_on_power)
        self.assertTrue(any("must use a netflag" in e for e in errs), errs)

        # component anchor off grid
        def comp_offgrid(p):
            p["clusters"][0]["components"][0]["x"] += 1
        errs = mutated(comp_offgrid)
        self.assertTrue(any("must be on the 5-unit grid" in e for e in errs), errs)

        # relative pin modified (differs from selection)
        def pin_changed(p):
            p["clusters"][0]["components"][0]["pins"][0]["x"] -= 5
        errs = mutated(pin_changed)
        self.assertTrue(any("relative pin" in e for e in errs), errs)

        # overlapping component anchors
        def overlap(p):
            cs = p["clusters"][0]["components"]
            cs[1]["x"] = cs[0]["x"]
            cs[1]["y"] = cs[0]["y"]
        errs = mutated(overlap)
        self.assertTrue(any("overlap" in e for e in errs), errs)

        # capacitor forced horizontal -> AGENTS 18 / T5 CAP_NOT_VERTICAL rule
        def cap_horizontal(p):
            for c in p["clusters"][0]["components"]:
                if c["ref"] == "C1":
                    c["rotation"] = 0
        errs = mutated(cap_horizontal)
        self.assertTrue(any("must be 90/270" in e for e in errs), errs)

        # geometry too close to the box edge (< 20 margin) -> generator OUTSIDE_BOX equivalent
        def outside_margin(p):
            cl = p["clusters"][0]
            cl["box"] = [cl["box"][0] + 30, cl["box"][1] + 30, cl["box"][2] - 30, cl["box"][3] - 30]
        errs = mutated(outside_margin)
        self.assertTrue(any("outside box margin" in e for e in errs), errs)

    # ---- 14. CLI ----------------------------------------------------------
    def test_14_cli_out_stdout_strict_connections(self):
        sel_path = EXAMPLES / "simple.selection.json"
        plan_path = EXAMPLES / "simple.wiring-plan.json"
        expected = json.loads(plan_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            out = td / "plan.json"
            r = subprocess.run(
                [sys.executable, str(SCRIPT), "--selection", str(sel_path), "--out", str(out)],
                capture_output=True, text=True, cwd=str(ROOT),
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(out.exists())
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), expected)
            self.assertIn("selection_to_wiring:", r.stderr)

            # stdout mode
            r2 = subprocess.run(
                [sys.executable, str(SCRIPT), "--selection", str(sel_path)],
                capture_output=True, text=True, cwd=str(ROOT),
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertEqual(json.loads(r2.stdout), expected)

            # --connections file (bare nets list) overrides selection.nets
            conn_path = td / "conn.json"
            conn_path.write_text(json.dumps({"nets": simple_nets()}), encoding="utf-8")
            out2 = td / "plan_conn.json"
            r3 = subprocess.run(
                [sys.executable, str(SCRIPT), "--selection", str(sel_path),
                 "--connections", str(conn_path), "--out", str(out2)],
                capture_output=True, text=True, cwd=str(ROOT),
            )
            self.assertEqual(r3.returncode, 0, r3.stderr)
            self.assertEqual(json.loads(out2.read_text(encoding="utf-8")), expected)

            # selection without nets + connections file -> same plan
            sel_no_nets = simple_selection()
            sel_no_nets.pop("nets")
            snn = td / "sel_no_nets.json"
            snn.write_text(json.dumps(sel_no_nets), encoding="utf-8")
            out3 = td / "plan_conn2.json"
            r4 = subprocess.run(
                [sys.executable, str(SCRIPT), "--selection", str(snn),
                 "--connections", str(conn_path), "--out", str(out3)],
                capture_output=True, text=True, cwd=str(ROOT),
            )
            self.assertEqual(r4.returncode, 0, r4.stderr)
            self.assertEqual(json.loads(out3.read_text(encoding="utf-8")), expected)

            # --strict: unroutable example -> exit 1; without --strict -> exit 0
            unr = EXAMPLES / "unroutable.selection.json"
            out4 = td / "unroutable.json"
            r5 = subprocess.run(
                [sys.executable, str(SCRIPT), "--selection", str(unr), "--out", str(out4)],
                capture_output=True, text=True, cwd=str(ROOT),
            )
            self.assertEqual(r5.returncode, 0, r5.stderr)
            p_unr = json.loads(out4.read_text(encoding="utf-8"))
            self.assertTrue(any(u["kind"] == "unroutable_net" for u in p_unr["unresolved"]))
            r6 = subprocess.run(
                [sys.executable, str(SCRIPT), "--selection", str(unr), "--out", str(out4), "--strict"],
                capture_output=True, text=True, cwd=str(ROOT),
            )
            self.assertEqual(r6.returncode, 1, r6.stderr)

            # --origin shifts every coordinate rigidly (routing is translation invariant)
            out5 = td / "plan_origin.json"
            r7 = subprocess.run(
                [sys.executable, str(SCRIPT), "--selection", str(sel_path),
                 "--origin", "20,30", "--out", str(out5)],
                capture_output=True, text=True, cwd=str(ROOT),
            )
            self.assertEqual(r7.returncode, 0, r7.stderr)
            shifted = json.loads(out5.read_text(encoding="utf-8"))
            dx, dy = 20, 30
            for a, b in zip(shifted["clusters"][0]["components"], expected["clusters"][0]["components"]):
                self.assertEqual((a["x"], a["y"]), (b["x"] + dx, b["y"] + dy))
            for wa, wb in zip(shifted["clusters"][0]["wires"], expected["clusters"][0]["wires"]):
                for sa, sb in zip(wa["segments"], wb["segments"]):
                    self.assertEqual(sa, [sb[0] + dx, sb[1] + dy, sb[2] + dx, sb[3] + dy])
            for fa, fb in zip(shifted["clusters"][0]["flags"], expected["clusters"][0]["flags"]):
                self.assertEqual((fa["x"], fa["y"]), (fb["x"] + dx, fb["y"] + dy))
            self.assertEqual(shifted["clusters"][0]["box"],
                             [expected["clusters"][0]["box"][0] + dx,
                              expected["clusters"][0]["box"][1] + dy,
                              expected["clusters"][0]["box"][2] + dx,
                              expected["clusters"][0]["box"][3] + dy])

    # ---- 15. committed examples are exactly what the script generates -----
    def test_15_examples_up_to_date(self):
        pairs = [
            ("simple.selection.json", "simple.wiring-plan.json"),
            ("multi-cluster.selection.json", "multi-cluster.wiring-plan.json"),
            ("unroutable.selection.json", "unroutable.wiring-plan.json"),
        ]
        for sel_name, plan_name in pairs:
            sel_path = EXAMPLES / sel_name
            plan_path = EXAMPLES / plan_name
            self.assertTrue(sel_path.exists(), sel_path)
            self.assertTrue(plan_path.exists(), plan_path)
            expected = json.loads(plan_path.read_text(encoding="utf-8"))
            actual = stw.plan_from_files(str(sel_path))
            self.assertEqual(actual, expected,
                             f"{plan_name} is stale; regenerate with selection_to_wiring.py")
            # the example selection itself must be a valid lceda-selection-v1 document
            sel = json.loads(sel_path.read_text(encoding="utf-8"))
            self.assertEqual(sel["schema"], "lceda-selection-v1")
            for key in ("requirementsId", "components", "bom", "assumptions", "unresolved"):
                self.assertIn(key, sel)
            assert_clean_plan(self, actual, sel)

    # ---- 16. bbox forms / pin extents -------------------------------------
    def test_16_bbox_forms_and_pin_extents(self):
        forms = [
            None,
            [-10, -5, 10, 5],
            {"minX": -10, "minY": -5, "maxX": 10, "maxY": 5},
            {"x1": -10, "y1": -5, "x2": 10, "y2": 5},
            {"x": -10, "y": -5, "w": 20, "h": 10},
            {"w": 20, "h": 10},
        ]
        for bbox in forms:
            sel = simple_selection()
            for comp in sel["components"]:
                if comp["ref"] == "R1":
                    if bbox is None:
                        comp.pop("bbox", None)
                    else:
                        comp["bbox"] = bbox
            plan = stw.plan(sel)
            self.assertEqual(plan["unresolved"], [], f"bbox form {bbox!r}: {plan['unresolved']}")
            assert_clean_plan(self, plan, sel)
            # a wide bbox must push the next component away (no bbox overlap)
            r1 = next(c for c in plan["clusters"][0]["components"] if c["ref"] == "R1")
            u1 = next(c for c in plan["clusters"][0]["components"] if c["ref"] == "U1")
            self.assertLess(u1["x"] + 35, r1["x"] - 15)

        # unrecognised bbox -> warning + pin extents
        sel = simple_selection()
        for comp in sel["components"]:
            if comp["ref"] == "R1":
                comp["bbox"] = "nonsense"
        plan = stw.plan(sel)
        self.assertTrue(any(w["kind"] == "bbox_ignored" for w in plan["warnings"]))
        self.assertEqual(plan["unresolved"], [])
        assert_clean_plan(self, plan, sel)

    # ---- 17. single-pin nets -> stub + label / flag ------------------------
    def test_17_single_pin_nets_get_stub_and_label_or_flag(self):
        sel = {
            "schema": "lceda-selection-v1",
            "requirementsId": "req-single",
            "components": [
                _comp("U1", "U_TEST", "TEST-MCU", [
                    _pin(1, "GND", -30, 0, "left"), _pin(2, "SIG", 30, 0, "right")], [-20, -10, 20, 10]),
                _comp("R1", "R_10K", "R-10K", [_pin(1, "1", -15, 0, "left")], [-10, -5, 10, 5]),
                _comp("C1", "C_100N", "C-100N", [_pin(1, "1", 0, -15, "top")], [-10, -10, 10, 10]),
            ],
            "nets": [
                {"name": "GND", "members": ["U1.1", "R1.1"], "type": "ground"},
                {"name": "+3V3", "members": ["C1.1"], "type": "power"},
                {"name": "SIG", "members": ["U1.2"]},
            ],
        }
        plan = stw.plan(sel)
        self.assertEqual(plan["unresolved"], [])
        cl = plan["clusters"][0]
        self.assertEqual([n["name"] for n in cl["nets"]], ["GND", "+3V3", "SIG"])
        self.assertEqual({f["net"]: f["type"] for f in cl["flags"]},
                         {"GND": "Ground", "+3V3": "Power"})
        self.assertEqual([lb["net"] for lb in cl["labels"]], ["SIG"])
        for w in cl["wires"]:
            self.assertGreaterEqual(len(w["segments"]), 1)
        # single-pin SIG net: the label sits on a stub that ends at a free grid point
        sig = next(w for w in cl["wires"] if w["net"] == "SIG")
        label = cl["labels"][0]
        sig_ends = {(s[0], s[1]) for s in sig["segments"]} | {(s[2], s[3]) for s in sig["segments"]}
        self.assertIn((label["x"], label["y"]), sig_ends)
        # single pin + single flag (C1.1 -> +3V3 Power): one straight aligned stub,
        # endpoints exactly pin and flag, length >= 20, no dog-leg.
        pins_abs = absolute_pins(cl)
        c1p1 = pins_abs[("C1", "1")]
        plus = next(w for w in cl["wires"] if w["net"] == "+3V3")
        flag = next(f for f in cl["flags"] if f["net"] == "+3V3")
        self.assertEqual(len(plus["segments"]), 1, plus["segments"])
        sx1, sy1, sx2, sy2 = plus["segments"][0]
        self.assertEqual({(sx1, sy1), (sx2, sy2)}, {c1p1, (flag["x"], flag["y"])})
        self.assertTrue(sx1 == sx2 or sy1 == sy2)
        self.assertTrue(c1p1[0] == flag["x"] or c1p1[1] == flag["y"])
        self.assertGreaterEqual(abs(sx2 - sx1) + abs(sy2 - sy1), 20)
        assert_clean_plan(self, plan, sel)

    # ---- 18. optional integration with T1's schema validator --------------
    def test_18_t1_schema_validator_accepts_examples(self):
        validator = ROOT / "scripts" / "design" / "schema_validate.py"
        if not validator.exists():
            self.skipTest("scripts/design/schema_validate.py (T1) not present")
        for sel_name, plan_name in [
            ("simple.selection.json", "simple.wiring-plan.json"),
            ("multi-cluster.selection.json", "multi-cluster.wiring-plan.json"),
            ("unroutable.selection.json", "unroutable.wiring-plan.json"),
        ]:
            r = subprocess.run(
                [sys.executable, str(validator), str(EXAMPLES / plan_name), str(EXAMPLES / sel_name)],
                capture_output=True, text=True, cwd=str(ROOT),
            )
            self.assertEqual(r.returncode, 0, f"{plan_name} rejected by T1 validator:\n{r.stdout}\n{r.stderr}")

    # ---- 19. orientation normalisation + rotated world pins ----------------
    def test_19_orientation_normalisation_and_rotated_world_pins(self):
        sel = {
            "schema": "lceda-selection-v1",
            "requirementsId": "req-orient",
            "components": [
                _comp("U1", "U_TEST", "TEST-MCU", [
                    _pin(1, "VCC", -30, 0, "left"), _pin(2, "GND", -30, 10, "left"),
                    _pin(3, "SIG", 30, 0, "right")], [-20, -10, 20, 15], "mcu"),
                _comp("R1", "R_10K", "R-10K", [
                    _pin(1, "1", -15, 0, "left"), _pin(2, "2", 15, 0, "right")], [-10, -5, 10, 5], "resistor"),
                _comp("C1", "C_100N", "C-100N", [
                    _pin(1, "1", 0, -15, "top"), _pin(2, "2", 0, 15, "bottom")], [-10, -10, 10, 10], "decoupling-cap"),
                # requested 90 but is a resistor -> normalised to 0 (horizontal)
                _comp("R2", "R_10K", "R-10K", [
                    _pin(1, "1", -15, 0, "left"), _pin(2, "2", 15, 0, "right")], [-10, -5, 10, 5], "resistor", rotation=90),
                # requested 270 -> kept (vertical)
                _comp("C2", "C_100N", "C-100N", [
                    _pin(1, "1", -20, 0, "left"), _pin(2, "2", 20, 0, "right")], [-10, -10, 10, 10], "capacitor", rotation=270),
                # requested 180 -> normalised to upright vertical 270 for this left/right cap
                # (pin1=(-20,0) is left of pin2=(20,0): rot270 keeps pin 1 up; rot90 would be pin1-down)
                _comp("C3", "C_100N", "C-100N", [
                    _pin(1, "1", -20, 0, "left"), _pin(2, "2", 20, 0, "right")], [-10, -10, 10, 10], "cap", rotation=180),
                # generic part with rotation 90 -> honoured
                _comp("U2", "U_TEST", "ROTATED-MCU", [
                    _pin(1, "A", -20, 0, "left"), _pin(2, "B", 20, 0, "right")], [-15, -15, 15, 15], "mcu", rotation=90),
                # diode / LED requested 90 -> normalised to 0
                _comp("D1", "D_SS14", "D-SS14", [
                    _pin(1, "K", -15, 0, "left"), _pin(2, "A", 15, 0, "right")], [-10, -5, 10, 5], "diode", rotation=90),
                _comp("LED2", "LED_G", "LED-G", [
                    _pin(1, "1", -20, 0, "left"), _pin(2, "2", 20, 0, "right")], [-15, -10, 15, 10], "led", rotation=270),
                # generic part requested 180 -> honoured
                _comp("Q1", "Q_NPN", "Q-NPN", [
                    _pin(1, "B", 0, -15, "top"), _pin(2, "E", 0, 15, "bottom")], [-10, -10, 10, 10], "transistor", rotation=180),
            ],
            "nets": [
                {"name": "+5V", "members": ["U1.1", "C1.1", "C2.1", "C3.1"], "type": "power"},
                {"name": "GND", "members": ["U1.2", "R1.2", "C1.2", "C2.2", "C3.2", "D1.2", "LED2.2"], "type": "ground"},
                {"name": "SIG", "members": ["U1.3", "R1.1"]},
                {"name": "SIG2", "members": ["U2.1", "R2.1", "D1.1"]},
                {"name": "EN", "members": ["U2.2", "Q1.1"]},
                {"name": "Q_OUT", "members": ["Q1.2", "LED2.1"]},
            ],
        }
        plan = stw.plan(sel)
        self.assertEqual(plan["unresolved"], [], plan["unresolved"])
        by_ref = {c["ref"]: c for c in plan["clusters"][0]["components"]}
        self.assertEqual(by_ref["C1"]["rotation"], 90)
        self.assertEqual(by_ref["C1"].get("kind"), "cap")
        self.assertEqual(by_ref["C2"]["rotation"], 270)
        self.assertEqual(by_ref["C3"]["rotation"], 270)
        self.assertEqual(by_ref["R2"]["rotation"], 0)
        self.assertEqual(by_ref["D1"]["rotation"], 0)
        self.assertEqual(by_ref["LED2"]["rotation"], 0)
        self.assertEqual(by_ref["U2"]["rotation"], 90)
        self.assertEqual(by_ref["Q1"]["rotation"], 180)
        self.assertIsNone(by_ref["U2"].get("kind"))  # "mcu" is not an orientation kind
        # world pin of the 90-rotated U2: pin1 (-20, 0) -> (0, -20); relative offsets unchanged
        u2 = by_ref["U2"]
        self.assertEqual((u2["pins"][0]["x"], u2["pins"][0]["y"]), (-20, 0))
        self.assertEqual(stw.absolute_pin_position(u2, u2["pins"][0]), (u2["x"], u2["y"] - 20))
        self.assertEqual(stw.absolute_pin_position(u2, u2["pins"][1]), (u2["x"], u2["y"] + 20))
        # 180-rotated Q1: pin1 (0,-15) -> (0, 15); pin2 (0,15) -> (0,-15)
        q1 = by_ref["Q1"]
        self.assertEqual(stw.absolute_pin_position(q1, q1["pins"][0]), (q1["x"], q1["y"] + 15))
        self.assertEqual(stw.absolute_pin_position(q1, q1["pins"][1]), (q1["x"], q1["y"] - 15))
        # 270-rotated C2: pin1 (-20,0) -> (0,20); pin2 (20,0) -> (0,-20)
        c2 = by_ref["C2"]
        self.assertEqual(stw.absolute_pin_position(c2, c2["pins"][0]), (c2["x"], c2["y"] + 20))
        self.assertEqual(stw.absolute_pin_position(c2, c2["pins"][1]), (c2["x"], c2["y"] - 20))
        # C3 was requested as 180 and normalised to rot270: pin 1 is on the upper side
        # (world y larger than pin 2), pin 2 below; both world pins share x.
        c3 = by_ref["C3"]
        c3p1 = stw.absolute_pin_position(c3, c3["pins"][0])
        c3p2 = stw.absolute_pin_position(c3, c3["pins"][1])
        self.assertEqual(c3p1[0], c3["x"])
        self.assertEqual(c3p2[0], c3["x"])
        self.assertGreater(c3p1[1], c3p2[1])
        # explicitly requesting the pin1-down vertical rotation is corrected + warned
        sel_bad = copy.deepcopy(sel)
        for comp in sel_bad["components"]:
            if comp["ref"] == "C2":
                comp["rotation"] = 90
        plan_bad = stw.plan(sel_bad)
        self.assertEqual(plan_bad["unresolved"], [], plan_bad["unresolved"])
        bad_c2 = next(c for c in plan_bad["clusters"][0]["components"] if c["ref"] == "C2")
        self.assertEqual(bad_c2["rotation"], 270)
        pol = [w for w in plan_bad["warnings"] if w.get("kind") == "cap_polarity_corrected"]
        self.assertEqual([(w["ref"], w["requested"], w["rotation"]) for w in pol], [("C2", 90, 270)])
        bp1 = stw.absolute_pin_position(bad_c2, bad_c2["pins"][0])
        bp2 = stw.absolute_pin_position(bad_c2, bad_c2["pins"][1])
        self.assertGreater(bp1[1], bp2[1])
        assert_clean_plan(self, plan_bad, sel_bad)
        assert_clean_plan(self, plan, sel)

    # ---- 20. T5 preflight accepts the ldo-led pipeline plan ----------------
    def test_20_t5_preflight_accepts_ldo_led_plan(self):
        gen_path = ROOT / "scripts" / "design" / "cluster_generator.py"
        sel_path = ROOT / "examples" / "pipeline" / "ldo-led" / "selection.json"
        if not (gen_path.exists() and sel_path.exists()):
            self.skipTest("T5 cluster_generator or examples/pipeline/ldo-led/selection.json not present")
        import cluster_generator as cg
        sel = json.loads(sel_path.read_text(encoding="utf-8"))
        plan = stw.plan(sel)
        self.assertEqual(plan["unresolved"], [])
        self.assertEqual(len(plan["clusters"]), 1)
        cl = plan["clusters"][0]
        by_ref = {c["ref"]: c for c in cl["components"]}
        # ldo-led selection uses the real library capacitor (pin1=(-20,0), pin2=(20,0)):
        # the upright vertical rotation is 270 (pin 1 at anchor.y+20, above pin 2).
        for ref in ("C1", "C2"):
            cap = by_ref[ref]
            self.assertEqual(cap["rotation"], 270, ref)
            p1 = stw.absolute_pin_position(cap, cap["pins"][0])
            p2 = stw.absolute_pin_position(cap, cap["pins"][1])
            self.assertEqual(p1[0], p2[0], f"{ref} world pins must share x (vertical)")
            self.assertEqual(p1[0], cap["x"])
            self.assertGreater(p1[1], p2[1], f"{ref}: pin 1 (non-ground side) must be above pin 2")
            self.assertGreater(p1[1], cap["y"])
            self.assertLess(p2[1], cap["y"])
        # pin 1 of C1 is on +5V, pin 1 of C2 is on +3V3 (both non-ground / upper side)
        pin_net = {m: n["name"] for n in cl["nets"] for m in n["members"]}
        self.assertEqual(pin_net["C1.1"], "+5V")
        self.assertEqual(pin_net["C1.2"], "GND")
        self.assertEqual(pin_net["C2.1"], "+3V3")
        self.assertEqual(pin_net["C2.2"], "GND")
        for f in cl["flags"]:
            # L-079 layout keeps C2 to the left of U1; its +3V3 flag may be rot180 when the
            # incoming segment is vertical. Both 0/180 are valid L-077 orientations and
            # normalize_and_validate below enforces the exact body/approach-side rule.
            self.assertIn(f["rot"], (0, 180), f)
        spec, errors, warnings = cg.normalize_and_validate(cl)
        self.assertEqual(errors, [], f"T5 preflight rejects the ldo-led cluster: {errors}")
        self.assertEqual(len(spec["components"]), 5)
        assert_clean_plan(self, plan, sel)

    # ---- 21. capacitor default polarity: pin 1 on the upper side (L-077) ----
    def _cap_plan(self, pins, rotation=None, ref="C1", role="decoupling-cap"):
        comp = _comp(ref, "C_100N", "C-100N", pins, [-10, -10, 10, 10], role)
        if rotation is not None:
            comp["rotation"] = rotation
        sel = {
            "schema": "lceda-selection-v1",
            "requirementsId": "req-cap",
            "components": [comp],
            "nets": [
                {"name": "+5V", "members": [f"{ref}.1"], "type": "power"},
                {"name": "GND", "members": [f"{ref}.2"], "type": "ground"},
            ],
        }
        return stw.plan(sel), sel

    def test_21_capacitor_default_rotation_keeps_pin1_up(self):
        lib_pins = [_pin(1, "1", -20, 0, "left"), _pin(2, "2", 20, 0, "right")]
        mirrored_pins = [_pin(1, "1", 20, 0, "right"), _pin(2, "2", -20, 0, "left")]
        # pure helpers: pin1 left -> 270, pin1 right -> 90; no x ordering -> None
        self.assertEqual(stw.pin1_upside_rotation(lib_pins), 270)
        self.assertEqual(stw.pin1_upside_rotation(mirrored_pins), 90)
        self.assertIsNone(stw.pin1_upside_rotation([_pin(1, "1", 0, -15), _pin(2, "2", 0, 15)]))
        self.assertIsNone(stw.pin1_upside_rotation([_pin(1, "1", -20, 0)]))
        # rotation math: R270(-20,0)=(0,+20) is up; R90(-20,0)=(0,-20) is down
        self.assertEqual(stw.rotate_offset(-20, 0, 270), (0, 20))
        self.assertEqual(stw.rotate_offset(-20, 0, 90), (0, -20))
        self.assertEqual(stw.rotate_offset(20, 0, 90), (0, 20))

        # default (no rotation key) on the library symbol -> rot270, pin1 up, pin2 down
        plan, sel = self._cap_plan(lib_pins)
        self.assertEqual(plan["unresolved"], [], plan["unresolved"])
        self.assertEqual(plan["warnings"], [])
        cl = plan["clusters"][0]
        c = cl["components"][0]
        self.assertEqual(c["rotation"], 270)
        p1 = stw.absolute_pin_position(c, c["pins"][0])
        p2 = stw.absolute_pin_position(c, c["pins"][1])
        self.assertGreater(p1[1], p2[1], "pin 1 must be above pin 2 (larger world y)")
        self.assertEqual(p1[1], c["y"] + 20)
        self.assertEqual(p2[1], c["y"] - 20)
        self.assertEqual(p1[0], p2[0])
        self.assertEqual(cl["nets"][0]["name"], "+5V")
        self.assertEqual(cl["nets"][0]["members"], ["C1.1"])
        assert_clean_plan(self, plan, sel)

        # mirrored symbol (pin1 on the right, +x) -> rot90, still pin1 up / pin2 down
        plan_m, sel_m = self._cap_plan(mirrored_pins, ref="C2")
        c_m = plan_m["clusters"][0]["components"][0]
        self.assertEqual(c_m["rotation"], 90)
        m1 = stw.absolute_pin_position(c_m, c_m["pins"][0])
        m2 = stw.absolute_pin_position(c_m, c_m["pins"][1])
        self.assertEqual(m1[0], m2[0])
        self.assertEqual(m1[1], c_m["y"] + 20)
        self.assertEqual(m2[1], c_m["y"] - 20)
        self.assertGreater(m1[1], m2[1])
        assert_clean_plan(self, plan_m, sel_m)

        # explicit 270 on the library symbol is already upright: kept, no correction warning
        plan270, _ = self._cap_plan(lib_pins, rotation=270)
        self.assertEqual(plan270["clusters"][0]["components"][0]["rotation"], 270)
        self.assertFalse(any(w.get("kind") == "cap_polarity_corrected" for w in plan270["warnings"]))
        # explicit 0 / 180 -> normalised to the upright vertical rotation 270 (no polarity warning)
        for req in (0, 180):
            with self.subTest(requested=req):
                pr, _ = self._cap_plan(lib_pins, rotation=req)
                cr = pr["clusters"][0]["components"][0]
                self.assertEqual(cr["rotation"], 270)
                self.assertFalse(any(w.get("kind") == "cap_polarity_corrected" for w in pr["warnings"]))
        # explicit reversed vertical request 90 on the library symbol -> corrected to 270 + warning
        plan90, sel90 = self._cap_plan(lib_pins, rotation=90)
        self.assertEqual(plan90["unresolved"], [])
        c90 = plan90["clusters"][0]["components"][0]
        self.assertEqual(c90["rotation"], 270)
        pol = [w for w in plan90["warnings"] if w.get("kind") == "cap_polarity_corrected"]
        self.assertEqual(len(pol), 1, plan90["warnings"])
        self.assertEqual((pol[0]["ref"], pol[0]["requested"], pol[0]["rotation"]), ("C1", 90, 270))
        q1 = stw.absolute_pin_position(c90, c90["pins"][0])
        q2 = stw.absolute_pin_position(c90, c90["pins"][1])
        self.assertGreater(q1[1], q2[1])
        assert_clean_plan(self, plan90, sel90)
        # mirrored symbol: explicit 270 is the reversed direction -> corrected to 90 + warning
        plan_m270, sel_m270 = self._cap_plan(mirrored_pins, rotation=270, ref="C2")
        self.assertEqual(plan_m270["clusters"][0]["components"][0]["rotation"], 90)
        pol2 = [w for w in plan_m270["warnings"] if w.get("kind") == "cap_polarity_corrected"]
        self.assertEqual([(w["ref"], w["requested"], w["rotation"]) for w in pol2], [("C2", 270, 90)])
        assert_clean_plan(self, plan_m270, sel_m270)
        # the legacy fallback is still explicit for symbols without left/right pin ordering
        legacy_pins = [_pin(1, "1", 0, -15, "top"), _pin(2, "2", 0, 15, "bottom")]
        for req, expected in ((None, 90), (270, 270), (90, 90), (180, 90)):
            pins = legacy_pins
            direct = stw.resolve_rotation("cap", 0 if req is None else req, pins)
            self.assertEqual(direct, expected, f"legacy cap requested={req}")

    # ---- 22. single-pin flag: straight stub + body opposite to the wire ----
    def _single_pin_flag_plan(self, pin_x, pin_y, side, net, net_type):
        sel = {
            "schema": "lceda-selection-v1",
            "requirementsId": "req-single-flag",
            "components": [
                _comp("J1", "J_TEST", "TEST-CONN", [_pin(1, "P1", pin_x, pin_y, side)], [-5, -5, 5, 5]),
            ],
            "nets": [{"name": net, "members": ["J1.1"], "type": net_type}],
        }
        return stw.plan(sel), sel

    def test_22_single_pin_flag_straight_stub_and_body_orientation(self):
        # (pin_x, pin_y, side, net, net_type, flag_type, expected_rot, orientation, sign)
        # side follows SIDE_DIR: left=(-x), right=(+x), top=(0,-1) (stub down in y), bottom=(0,+1) (stub up).
        # The pin sits on the matching edge of the body so the preferred outward stub is free.
        cases = [
            (-20, 0, "left", "GND", "ground", "Ground", 0, "H", -1),
            (-20, 0, "left", "+5V", "power", "Power", 0, "H", -1),
            (20, 0, "right", "GND", "ground", "Ground", 0, "H", 1),
            (20, 0, "right", "+5V", "power", "Power", 0, "H", 1),
            (0, -20, "top", "GND", "ground", "Ground", 0, "V", -1),
            (0, -20, "top", "+5V", "power", "Power", 180, "V", -1),
            (0, 20, "bottom", "GND", "ground", "Ground", 180, "V", 1),
            (0, 20, "bottom", "+5V", "power", "Power", 0, "V", 1),
        ]
        for pin_x, pin_y, side, net, net_type, ftype, exp_rot, orient, sign in cases:
            with self.subTest(side=side, net=net):
                plan, sel = self._single_pin_flag_plan(pin_x, pin_y, side, net, net_type)
                self.assertEqual(plan["unresolved"], [], plan["unresolved"])
                self.assertEqual(plan["warnings"], [])
                cl = plan["clusters"][0]
                pin_pt = absolute_pins(cl)[("J1", "1")]
                self.assertEqual(len(cl["flags"]), 1)
                self.assertEqual(len(cl["wires"]), 1)
                f = cl["flags"][0]
                self.assertEqual((f["type"], f["net"], f["rot"]), (ftype, net, exp_rot))
                self.assertIs(f["showName"], True)
                w = cl["wires"][0]
                segs = w["segments"]
                self.assertEqual(len(segs), 1,
                                 f"single pin + single flag must be one straight stub, got {segs}")
                sx1, sy1, sx2, sy2 = segs[0]
                self.assertTrue(sx1 == sx2 or sy1 == sy2, f"segment not orthogonal: {segs[0]}")
                self.assertEqual({(sx1, sy1), (sx2, sy2)}, {pin_pt, (f["x"], f["y"])})
                self.assertEqual(abs(sx2 - sx1) + abs(sy2 - sy1), 20, "default direct stub should be 20 units")
                if orient == "H":
                    self.assertEqual(pin_pt[1], f["y"])
                    self.assertEqual(f["x"] - pin_pt[0], sign * 20)
                else:
                    self.assertEqual(pin_pt[0], f["x"])
                    self.assertEqual(f["y"] - pin_pt[1], sign * 20)
                    # the flag body extends on the side away from the incoming wire (== stub outward sign)
                    wire_side = 1 if pin_pt[1] > f["y"] else -1
                    self.assertEqual(wire_side, -sign)
                    self.assertEqual(flag_body_sign(f["type"], f["rot"]), -wire_side)
                    self.assertEqual(flag_body_sign(f["type"], f["rot"]), sign)
                self.assertEqual(stw.validate_plan(plan, sel), [])
                assert_clean_plan(self, plan, sel)

    # ---- 23. validator catches reversed flag body, pin1-down caps, bent/too-short stubs ----
    def test_23_validator_rejects_polarity_orientation_and_dogleg_violations(self):
        # vertical single-pin Power flag pointing down: correct rot is 180; rot 0 overlaps the wire
        plan_p, sel_p = self._single_pin_flag_plan(0, -20, "top", "+5V", "power")
        good = copy.deepcopy(plan_p)
        self.assertEqual(good["clusters"][0]["flags"][0]["rot"], 180)
        self.assertEqual(stw.validate_plan(good, sel_p), [])
        bad = copy.deepcopy(good)
        bad["clusters"][0]["flags"][0]["rot"] = 0
        errs = stw.validate_plan(bad, sel_p)
        self.assertTrue(any("same side as the vertical incoming wire" in e for e in errs), errs)
        self.assertTrue(any("rot180" in e for e in errs), errs)

        # vertical single-pin Ground flag pointing down: correct rot 0; rot 180 overlaps the wire
        plan_g, sel_g = self._single_pin_flag_plan(0, -20, "top", "GND", "ground")
        self.assertEqual(plan_g["clusters"][0]["flags"][0]["rot"], 0)
        self.assertEqual(stw.validate_plan(plan_g, sel_g), [])
        bad = copy.deepcopy(plan_g)
        bad["clusters"][0]["flags"][0]["rot"] = 180
        errs = stw.validate_plan(bad, sel_g)
        self.assertTrue(any("same side as the vertical incoming wire" in e for e in errs), errs)

        # horizontal incoming wire requires the default upright rot 0
        plan_h, sel_h = self._single_pin_flag_plan(-20, 0, "left", "GND", "ground")
        self.assertEqual(plan_h["clusters"][0]["flags"][0]["rot"], 0)
        bad = copy.deepcopy(plan_h)
        bad["clusters"][0]["flags"][0]["rot"] = 180
        errs = stw.validate_plan(bad, sel_h)
        self.assertTrue(any("horizontal incoming wire" in e and "requires netflag rot 0" in e for e in errs), errs)

        # single-pin stub too short (10 < 20)
        cl = plan_h["clusters"][0]
        pin_pt = absolute_pins(cl)[("J1", "1")]
        f_ok = cl["flags"][0]
        bad = copy.deepcopy(plan_h)
        bcl = bad["clusters"][0]
        bcl["wires"][0]["segments"] = [[pin_pt[0], pin_pt[1], pin_pt[0] - 10, pin_pt[1]]]
        bcl["flags"][0]["x"] = pin_pt[0] - 10
        bcl["flags"][0]["y"] = pin_pt[1]
        bcl["flags"][0]["rot"] = 0
        errs = stw.validate_plan(bad, sel_h)
        self.assertTrue(any("single-pin flag net" in e and "too short" in e and "10 < 20" in e for e in errs), errs)

        # single-pin net bent into two segments (dog-leg) with a correctly oriented flag
        bad = copy.deepcopy(plan_h)
        bcl = bad["clusters"][0]
        bx, by = pin_pt[0] - 10, pin_pt[1]
        fx, fy = bx, by + 10
        bcl["wires"][0]["segments"] = [
            [pin_pt[0], pin_pt[1], bx, by],
            [bx, by, fx, fy],
        ]
        bcl["flags"][0].update({"x": fx, "y": fy, "rot": 180})
        errs = stw.validate_plan(bad, sel_h)
        self.assertTrue(any("must be a single straight segment" in e and "got 2 segments" in e for e in errs), errs)
        self.assertFalse(any("same side" in e for e in errs),
                         f"dog-leg test flag orientation itself should be valid: {errs}")

        # capacitor requested/flipped to the pin1-down rotation 90 on the library symbol
        lib_pins = [_pin(1, "1", -20, 0, "left"), _pin(2, "2", 20, 0, "right")]
        plan_cap, sel_cap = self._cap_plan(lib_pins)
        self.assertEqual(stw.validate_plan(plan_cap, sel_cap), [])
        bad = copy.deepcopy(plan_cap)
        bad["clusters"][0]["components"][0]["rotation"] = 90
        errs = stw.validate_plan(bad, sel_cap)
        self.assertTrue(
            any("capacitor rotation 90 puts pin 1 below pin 2" in e and "use rot270" in e for e in errs),
            errs,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
