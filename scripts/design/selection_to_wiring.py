#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selection_to_wiring.py -- T3: selection -> per-cluster placement + orthogonal wiring plan.

This stage is purely offline: it never calls the EDA CLI and never writes an EDA project.
It turns a selection (``lceda-selection-v1``: components with anchor-relative pins and an
optional netlist) into a deterministic ``lceda-wiring-plan-v1`` whose clusters are valid
``lceda-cluster-spec-v1`` objects (see ``schemas/cluster-spec.schema.json``).

Input
-----
selection JSON::

    {
      "schema": "lceda-selection-v1",
      "components": [
        {"ref": "U1", "partKey": "U_TEST", "lcsc": "C000001", "name": "TEST-MCU",
         "role": "mcu",
         "pins": [{"n": "1", "name": "VCC", "x": -30, "y": 0, "side": "left"}, ...],
         "bbox": [-20, -10, 20, 15],      # optional, SAME anchor-relative frame as pins
         "cluster": "power"}              # optional (clusterId / cluster_id accepted too)
      ],
      "nets": [{"name": "+5V", "members": ["U1.1", "C1.1"]}],   # optional
      "clusters": [{"id": "power", "name": "Power", "page": 1, "pageName": "P1"}]  # optional
    }

* ``pins`` are relative to the component anchor; ``x``/``y`` must be on the 5-unit grid
  (otherwise the component is rejected into ``unresolved``).
* ``bbox`` is optional and anchor-relative; ``[x1,y1,x2,y2]``, ``{minX,minY,maxX,maxY}``,
  ``{x1,y1,x2,y2}`` and ``{x,y,w,h}`` are accepted.  When absent the footprint is derived
  from the pin extents (plus a small body pad).
* ``rotation`` (optional, 0/90/180/270) is normalised to AGENTS constraint 18 / T5
  preflight: capacitor-like parts (ref ``C*`` / partKey ``C_*``/``CAP*`` / role or name
  containing cap/capacitor) are placed **vertical (rotation 90/270) with pin 1 on the
  upper side**.  Larger world y is higher on screen in this EDA frame, so a library
  capacitor with ``pin1=(-20,0)`` and ``pin2=(+20,0)`` is placed **rot270**:
  ``R270(-20,0)=(0,+20)`` puts pin 1 at ``anchor.y+20`` (up) and pin 2 at
  ``anchor.y-20`` (down); the old default rot90 put pin 1 at ``(0,-20)`` (down).
  The upright rotation is derived from the unrotated symbol: pin 1 left of pin 2
  (``pin1.x < pin2.x``) -> 270, pin 1 right of pin 2 (``pin1.x > pin2.x``) -> 90.
  An explicit 90/270 request that would put pin 1 below pin 2 is corrected to the
  upright rotation and reported as a ``cap_polarity_corrected`` warning; 0/180 requests
  are normalised to the upright vertical rotation.  Symbols without a left/right pin
  ordering (missing pin 1/2 or ``pin1.x == pin2.x``, e.g. a synthetic symbol whose pins
  are already vertical) keep the legacy fallback (requested 90/270 kept, else 90).
  Resistor/diode/LED-like parts are placed horizontal (0/180); other parts honour the
  requested rotation (default 0).  Anything not in 0/90/180/270 is rejected into
  ``unresolved``.  The emitted ``pins[].x/y`` stay the UNROTATED symbol offsets; world
  pin = anchor + R_ccw(rotation)·(pin.x, pin.y) with R(90)(x,y)=(-y,x).
* ``--connections FILE`` (same ``{"nets": [...]}`` shape, a bare list of nets, or a
  ``{name: [members...]}`` mapping) replaces ``selection.nets`` when given.
* Net ``type`` (optional, e.g. ``"power"`` / ``"ground"``) overrides the name heuristic
  used to choose Power / Ground / AnalogGround / ProtectGround netflags.

Output
------
``lceda-wiring-plan-v1``::

    {"schema": "lceda-wiring-plan-v1",
     "clusters": [<lceda-cluster-spec-v1>, ...],
     "unresolved": [{"kind": ..., "reason": ..., ...}, ...],
     "warnings": [...],
     "summary": {...}}

Cluster coordinates are cluster-local (the box starts at ``--origin``, default ``(0,0)``).
Components sit on the 5-unit grid; **pin coordinates in the output stay relative to the
component anchor** (contract).  With ``rotation`` r: world pin = anchor + R_ccw(r)·pin
(``r=0`` reduces to ``component.x + pin.x, component.y + pin.y``).  Use
:func:`absolute_pin_position` / :func:`cluster_absolute_pins` to expand them.
Every cluster box keeps at least ``MIN_BOX_MARGIN = 20`` units of margin around component
anchors, world pins, wire endpoints, flags and labels (cluster-generator preflight uses
``margin = 20``); wires/flags/labels stay ``ROUTE_MARGIN = 20`` inside the box.

Wiring rules implemented here
-----------------------------
* shelf/row placement on the 5-grid using rotated bbox/pin extents; footprints never
  overlap; the box wraps all footprints with a routing ring (pad 50..60 = margin 20 +
  30..40 ring).
* one orthogonal WIRE group per net per cluster: a connected, acyclic tree on the 5-grid;
  segments are split at every branch point, corner and pin so no endpoint lies inside
  another segment and every member pin is a segment endpoint.
* a cell-based maze router (multi-source BFS, deterministic neighbour order) that keeps
  different nets on disjoint cells (no overlap, no crossing), never passes through an
  unrelated pin or a component body, and keeps every pin's escape cell free for its net.
* Power/Ground/AnalogGround/ProtectGround nets get exactly one netflag per net per
  cluster (``showName: true``) at a wire endpoint reached by a straight stub, and
  never a plain Name label.  The flag rotation is chosen from the last wire segment at
  the anchor so the symbol body is on the opposite side of the wire: ``Power`` rot0
  body +y (up) / rot180 body -y; ``Ground``/``AnalogGround``/``ProtectGround`` rot0
  body -y / rot180 body +y; a horizontal incoming wire keeps the default upright
  ``rot0``.  A single-pin flag net is always a single straight segment aligned with
  the pin (``segments.length == 1``, length >= 20, no dog-leg); multi-pin power/ground
  trees hang their flag from a straight stub off the tree (or, as a last resort, from
  an existing free wire leaf) with the same body-opposite-to-wire rule.
* signal nets get one Name label on their wire (grid-aligned, never on a pin / flag /
  other label); a stub is added when the tree has no free non-pin vertex.
* routing is two-tier: tier 1 keeps every net on disjoint cells (no crossings at all);
  only when tier 1 cannot fully route the cluster does tier 2 allow *perpendicular
  interior-to-interior crossings* (no junction, no shared endpoints, no collinear
  overlap - electrically still two separate nets, as accepted in the UNO baseline).
  Such crossings are listed in ``summary.crossings`` and flagged by a ``wire_crossings``
  warning; ``summary.crossings == 0`` means a fully disjoint plan.
* nets that cannot be routed cleanly are reported in ``unresolved`` and omitted from the
  cluster (no partial/invalid wires are emitted).  Components with an unsupported
  rotation, off-grid relative pins, duplicate refs/pins are likewise reported in
  ``unresolved``.
* large unclustered selections are best-effort: the attempt budget shrinks with the
  routing-grid area; use ``cluster`` / ``clusterId`` on components (or split the
  selection per cluster) for best results.

CLI
---
    python scripts/design/selection_to_wiring.py --selection examples/wiring/simple.selection.json \
        --out examples/wiring/simple.wiring-plan.json

    python scripts/design/selection_to_wiring.py --selection s.json --connections c.json --strict

The built-in :func:`validate_plan` always runs before writing; ``--no-validate`` skips it.
``--strict`` exits 1 when ``unresolved`` is non-empty (default exit 0: unresolved is a
reported planning outcome, not a crash).
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import re
import sys
from collections import deque
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

SCHEMA_SELECTION = "lceda-selection-v1"
SCHEMA_CLUSTER = "lceda-cluster-spec-v1"
SCHEMA_PLAN = "lceda-wiring-plan-v1"

GRID = 5
FOOT_PAD = 5          # clearance around bbox/pin extents that forms the component footprint
ROUTE_MARGIN = 20     # wires/labels/flags stay at least this far inside the box
MIN_BOX_MARGIN = 20   # cluster-generator preflight asserts margin 20 around all geometry
FLAG_TYPES = ("Power", "Ground", "AnalogGround", "ProtectGround")
DEFAULT_CLUSTER_ID = "c1"
GUARD_PENALTY = 4.0     # soft cost for entering another pin's approach zone
MAX_CONGESTION_ITERS = 6  # negotiated-congestion iterations per net order
CROSS_COST = 2.0        # tier-2 cost of crossing another net's straight segment
MAX_TIER1_ATTEMPTS = 24  # total disjoint-routing attempts per cluster
MAX_TIER2_ATTEMPTS = 8   # total crossing-allowed attempts per cluster

# BFS neighbour order (right, left, down, up) is part of the deterministic tie-break.
DIRS: Tuple[Tuple[int, int], ...] = ((1, 0), (-1, 0), (0, 1), (0, -1))
SIDE_DIR: Dict[str, Tuple[int, int]] = {
    "left": (-1, 0), "right": (1, 0), "top": (0, -1), "bottom": (0, 1),
}

Cell = Tuple[int, int]
Edge = Tuple[Cell, Cell]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def rotate_offset(dx: float, dy: float, rotation: int) -> Tuple[float, float]:
    """Rotate an anchor-relative offset counter-clockwise: R(90)(x,y)=(-y,x).

    Matches ``scripts/design/cluster_generator.py::_rotate_ccw`` and the T1 contract:
    pins[].x/y are the UNROTATED symbol offsets; the world pin is
    ``anchor + rotate_offset(pin.x, pin.y, rotation)``.
    """
    r = int(rotation) % 360
    if r == 90:
        return -dy, dx
    if r == 180:
        return -dx, -dy
    if r == 270:
        return dy, -dx
    return dx, dy


_CAP_ROLE_RE = re.compile(r"(?:^|[_\-\s])caps?(?:$|[_\-\s])|capacitor", re.I)
_RES_ROLE_RE = re.compile(r"(?:^|[_\-\s])res(?:istor)?s?(?:$|[_\-\s])", re.I)


def infer_component_kind(
    ref: str, part_key: str = "", role: str = "", name: str = "", explicit: Any = None
) -> Optional[str]:
    """Orientation kind used by AGENTS constraint 18 / T5 preflight.

    Mirrors ``cluster_generator._infer_kind`` (ref prefix, partKey first token) and also
    recognises role/name hints such as ``decoupling-cap`` / ``capacitor``.
    Returns ``cap`` / ``resistor`` / ``diode`` / ``led`` or None.
    """
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip().lower()
    m = re.match(r"^([A-Za-z]+)", str(ref or ""))
    prefix = m.group(1).upper() if m else ""
    if prefix == "LED":
        return "led"
    if prefix == "C":
        return "cap"
    if prefix == "R":
        return "resistor"
    if prefix == "D":
        return "diode"
    pk = str(part_key or "").upper()
    first = re.split(r"[_\-]", pk)[0] if pk else ""
    if first == "LED":
        return "led"
    if first in ("C", "CAP", "CAPACITOR"):
        return "cap"
    if first in ("R", "RES", "RESISTOR"):
        return "resistor"
    if first in ("D", "DIODE"):
        return "diode"
    role_s = str(role or "").lower()
    name_s = str(name or "").lower()
    if _CAP_ROLE_RE.search(role_s) or "capacitor" in name_s or _CAP_ROLE_RE.search(name_s):
        return "cap"
    if "resistor" in role_s or _RES_ROLE_RE.search(role_s):
        return "resistor"
    if "led" in role_s:
        return "led"
    if "diode" in role_s:
        return "diode"
    return None


def _symbol_pin_xy(pin: Any) -> Tuple[float, float]:
    if isinstance(pin, dict):
        return float(pin.get("x", 0)), float(pin.get("y", 0))
    return float(getattr(pin, "x")), float(getattr(pin, "y"))


def pin1_upside_rotation(pins: Optional[Sequence[Any]]) -> Optional[int]:
    """Vertical rotation (90 or 270) that puts pin 1 above pin 2, or ``None``.

    "Above" means a larger world y (screen top in this EDA's y-up frame):
    ``world = anchor + R_ccw(rotation)·pin``.

    * ``pin1.x < pin2.x`` (pin 1 on the left, -x; e.g. the library capacitor
      ``pin1=(-20,0)``, ``pin2=(+20,0)``): **rot270** -> ``R270(-20,0)=(0,+20)``,
      pin 1 sits at ``anchor.y+20`` (up) and pin 2 at ``anchor.y-20`` (down).
    * ``pin1.x > pin2.x`` (pin 1 on the right, +x): **rot90** ->
      ``R90(+20,0)=(0,+20)``, pin 1 up, pin 2 down.

    Returns ``None`` when pins 1/2 are missing, have equal x (no left/right ordering,
    e.g. a synthetic symbol whose pins are already vertical), or when neither
    vertical rotation puts pin 1 higher.
    """
    if not pins:
        return None
    by_n: Dict[str, Any] = {}
    for p in pins:
        n = p.get("n") if isinstance(p, dict) else getattr(p, "n", None)
        if n is not None:
            by_n.setdefault(str(n), p)
    if "1" not in by_n or "2" not in by_n:
        return None
    x1, y1 = _symbol_pin_xy(by_n["1"])
    x2, y2 = _symbol_pin_xy(by_n["2"])
    if x1 < x2:
        order: Tuple[int, ...] = (270, 90)
    elif x1 > x2:
        order = (90, 270)
    else:
        return None
    for rot in order:
        _, wy1 = rotate_offset(x1, y1, rot)
        _, wy2 = rotate_offset(x2, y2, rot)
        if wy1 > wy2:
            return rot
    return None


def resolve_rotation(
    kind: Optional[str], requested: Any, pins: Optional[Sequence[Any]] = None
) -> int:
    """Normalise the placement rotation to AGENTS 18 (caps upright vertical, R/D/LED horizontal).

    * cap: vertical 90/270 with **pin 1 on the upper side** (larger world y; larger y
      is higher on screen in this EDA's frame).  The upright rotation comes from the
      unrotated symbol pins via :func:`pin1_upside_rotation`: pin 1 left of pin 2
      (``pin1.x < pin2.x``) -> 270, pin 1 right of pin 2 -> 90.  For the usual library
      capacitor ``pin1=(-20,0)``/``pin2=(+20,0)`` this is **rot270** (``pin1`` at
      ``anchor.y+20``, ``pin2`` at ``anchor.y-20``) -- rot90 would put pin 1 below
      pin 2.  Default (0/180/omitted) and explicit requests are normalised to that
      upright rotation; an explicit request for the reversed vertical direction
      (e.g. 90 for the library symbol) is corrected to the upright one, and the
      caller records a ``cap_polarity_corrected`` warning.  Symbols without a
      left/right pin ordering (``pins`` is None/empty, pin 1 or 2 missing, or
      ``pin1.x == pin2.x``) keep the legacy fallback: honour an explicit 90/270,
      otherwise 90.
    * resistor / diode / led: 0 unless the input already asks for 0/180;
    * anything else: honour 0/90/180/270 as given (default 0).
    """
    r = int(round(float(requested))) % 360
    if kind == "cap":
        upright = pin1_upside_rotation(pins)
        if upright is None:
            return r if r in (90, 270) else 90
        return upright
    if kind in ("resistor", "diode", "led"):
        return r if r in (0, 180) else 0
    return r


def flag_body_direction(flag_type: str, rot: int) -> Optional[int]:
    """Symbol-body side along y for a netflag rotation: +1 up (+y), -1 down (-y), None if horizontal.

    Measured EDA geometry (L-062/L-077): ``Power`` rot0 body +y (up, pin below) and
    rot180 body -y; ``Ground``/``AnalogGround``/``ProtectGround`` rot0 body -y (down,
    pin above) and rot180 body +y.  Other rotations (90/270) have no vertical body
    side and return ``None`` (they need a render check).
    """
    r = int(rot) % 360
    positive = flag_type == "Power"
    if r == 0:
        return 1 if positive else -1
    if r == 180:
        return -1 if positive else 1
    return None


def flag_rotation_for_incoming(flag_type: str, outward_y: int) -> int:
    """Rotation that keeps the netflag body on the opposite side of the last wire segment.

    ``outward_y`` is the signed y direction pointing from the flag anchor *away from
    the wire* (the direction the symbol body should extend): for a straight stub use
    the stub direction's y component; for a flag placed directly on an existing wire
    leaf use ``anchor.y - neighbour.y``.  Use 0 for a horizontal incoming wire, which
    keeps the default upright rotation 0 (Power body up / Ground body down; the body
    is perpendicular to the wire and the anchor stays the outermost connection point).
    """
    if outward_y == 0:
        return 0
    body_positive = outward_y > 0
    if flag_type == "Power":
        return 0 if body_positive else 180
    return 180 if body_positive else 0


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _grid_int(v: Any, grid: int) -> Optional[int]:
    """Return v as int when it is a number on the ``grid`` lattice, else None."""
    if not _is_num(v):
        return None
    f = float(v)
    if abs(f - round(f)) > 1e-9:
        return None
    i = int(round(f))
    if i % grid != 0:
        return None
    return i


def _edge(a: Cell, b: Cell) -> Edge:
    return (a, b) if a <= b else (b, a)


def _tree_adj(edges: Iterable[Edge]) -> Dict[Cell, List[Cell]]:
    adj: Dict[Cell, List[Cell]] = {}
    for a, b in edges:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    for c in adj:
        adj[c].sort()
    return adj


def _collinear(a: Cell, b: Cell, c: Cell) -> bool:
    return (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1])


def _seg_len(s: Sequence[float]) -> float:
    return abs(s[2] - s[0]) + abs(s[3] - s[1])


def _parse_bbox(bbox: Any) -> Optional[List[float]]:
    """Normalise an anchor-relative bbox to [minX, minY, maxX, maxY] (or None)."""
    if bbox is None:
        return None
    vals: Optional[List[float]] = None
    if isinstance(bbox, (list, tuple)) and len(bbox) == 4 and all(_is_num(v) for v in bbox):
        vals = [float(v) for v in bbox]
    elif isinstance(bbox, dict):
        if all(k in bbox for k in ("minX", "minY", "maxX", "maxY")) and all(
            _is_num(bbox[k]) for k in ("minX", "minY", "maxX", "maxY")
        ):
            vals = [float(bbox["minX"]), float(bbox["minY"]), float(bbox["maxX"]), float(bbox["maxY"])]
        elif all(k in bbox for k in ("x1", "y1", "x2", "y2")) and all(
            _is_num(bbox[k]) for k in ("x1", "y1", "x2", "y2")
        ):
            vals = [float(bbox["x1"]), float(bbox["y1"]), float(bbox["x2"]), float(bbox["y2"])]
        elif all(k in bbox for k in ("x", "y", "w", "h")) and all(
            _is_num(bbox[k]) for k in ("x", "y", "w", "h")
        ):
            x, y, w, h = (float(bbox[k]) for k in ("x", "y", "w", "h"))
            vals = [x, y, x + w, y + h]
        elif all(k in bbox for k in ("w", "h")) and all(_is_num(bbox[k]) for k in ("w", "h")):
            w, h = float(bbox["w"]), float(bbox["h"])
            vals = [0.0, 0.0, w, h]
    if vals is None:
        return None
    x1, y1, x2, y2 = vals
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    return [x1, y1, x2, y2]


# ---------------------------------------------------------------------------
# Net classification (Power / Ground / AnalogGround / ProtectGround vs signal)
# ---------------------------------------------------------------------------

_AGND_RE = re.compile(
    r"^(?:AGND|GNDA|AVSS|VSSA|ANALOG[_-]?GND)(?:[_-]?[A-Z0-9]+)*$|^[A-Z0-9]+[_-](?:AGND|AVSS)$",
    re.I,
)
_PGND_RE = re.compile(
    r"^(?:PGND|PROTECT[_-]?GND)(?:[_-]?[A-Z0-9]+)*$"
    r"|^(?:PE|EARTH|CHASSIS|FG)(?:[_-][A-Z0-9]+)*$"
    r"|^[A-Z0-9]+[_-](?:PGND|PE)$",
    re.I,
)
_GROUND_RE = re.compile(r"^(?:(?:A|D|P)?GND|(?:A|D)?VSS|0V)(?:[_-]?[A-Z0-9]+)*$", re.I)
_GROUND_SUFFIX_RE = re.compile(r"^[A-Z0-9]+[_-](?:GND|VSS)$", re.I)
_POWER_VOLT_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?V\d*$", re.I)
_POWER_PREFIX_RE = re.compile(
    r"^(?:(?:A|D)?VCC|(?:A|D)?VDD|VIO|VPP|VEE|VBUS|VBAT|VREF)(?:[_-]?[A-Z0-9]+)?$", re.I
)
_VIN_RE = re.compile(r"^VIN(?:[_-]?[A-Z0-9]+)?$", re.I)
_PWR_RAIL_RE = re.compile(r"^PWR[_-]?\d+(?:\.\d+)?V\d*$", re.I)

_MISSING = object()


def _explicit_net_type(net: Optional[dict]) -> Any:
    if not isinstance(net, dict):
        return _MISSING
    for k in ("type", "flagType", "flag_type", "kind", "class"):
        v = net.get(k)
        if not isinstance(v, str):
            continue
        key = re.sub(r"[^a-z]", "", v.lower())
        if key in ("power", "vcc", "vdd", "rail", "supply"):
            return "Power"
        if key in ("ground", "gnd", "earth"):
            return "Ground"
        if key in ("analogground", "agnd", "analoggnd"):
            return "AnalogGround"
        if key in ("protectground", "pgnd", "protectgnd", "chassis", "shield"):
            return "ProtectGround"
        if key in ("signal", "normal", "none", "net", "wire", "bus", "name", "label"):
            return None
    return _MISSING


def classify_net(name: str, net_dict: Optional[dict] = None) -> Optional[str]:
    """Classify a net as Power / Ground / AnalogGround / ProtectGround, or None (signal).

    An explicit ``type`` on the net object wins; otherwise the net name is matched
    against conservative power/ground patterns (``+5V``, ``3V3``, ``VCC``, ``VDD33``,
    ``VIN``, ``GND``, ``GND_U3``, ``USB_GND``, ``AGND``, ``PGND``, ``PE`` ...).
    """
    explicit = _explicit_net_type(net_dict)
    if explicit is not _MISSING:
        return explicit
    s = str(name).strip()
    if _AGND_RE.match(s):
        return "AnalogGround"
    if _PGND_RE.match(s):
        return "ProtectGround"
    if _GROUND_RE.match(s) or _GROUND_SUFFIX_RE.match(s):
        return "Ground"
    if (
        _POWER_VOLT_RE.match(s)
        or _POWER_PREFIX_RE.match(s)
        or _VIN_RE.match(s)
        or _PWR_RAIL_RE.match(s)
    ):
        return "Power"
    return None


# ---------------------------------------------------------------------------
# Normalised input model
# ---------------------------------------------------------------------------

@dataclass
class Pin:
    n: str
    name: Optional[str]
    x: int
    y: int
    side: Optional[str]


@dataclass
class Component:
    ref: str
    part_key: str
    lcsc: Optional[str]
    name: str
    role: str
    cluster: Optional[str]
    pins: List[Pin]
    bbox: Optional[List[float]]
    kind: Optional[str]
    rotation: int
    order: int


@dataclass
class Net:
    name: str
    members: List[str]
    flag_type: Optional[str]
    order: int


@dataclass(frozen=True)
class LayoutParams:
    cols: int
    gap_x: int = 40
    gap_y: int = 40
    pad: int = 40


# ---------------------------------------------------------------------------
# Input normalisation
# ---------------------------------------------------------------------------

def _parse_member(m: Any) -> Optional[Tuple[str, str, str]]:
    """Parse a net member into (ref, pin, canonical "REF.PIN")."""
    if isinstance(m, str):
        s = m.strip()
        if "." not in s:
            return None
        ref, pin = s.rsplit(".", 1)
        ref, pin = ref.strip(), pin.strip()
        if not ref or not pin:
            return None
        return ref, pin, f"{ref}.{pin}"
    if isinstance(m, dict):
        ref = m.get("ref")
        pin = m.get("pin", m.get("n", m.get("number")))
        if ref is None or pin is None:
            return None
        ref, pin = str(ref).strip(), str(pin).strip()
        if not ref or not pin:
            return None
        return ref, pin, f"{ref}.{pin}"
    return None


def _coerce_nets(source: Any) -> List[Any]:
    """Accept {nets:[...]}, {connections:[...]}, a bare list, or a {name: members} mapping."""
    if source is None:
        return []
    if isinstance(source, list):
        return source
    if isinstance(source, dict):
        for key in ("nets", "connections"):
            if key in source:
                val = source[key]
                if not isinstance(val, list):
                    raise ValueError(f"connections[{key!r}] must be a list")
                return val
        # {name: ["U1.1", ...]} mapping convenience
        if source and all(isinstance(v, list) for v in source.values()):
            return [{"name": k, "members": v} for k, v in source.items()]
        raise ValueError("connections object must contain a 'nets' list")
    raise ValueError("connections must be a JSON list or an object with a 'nets' list")


def _normalize(
    selection: dict, connections: Any, grid: int
) -> Tuple[List[Component], List[Net], List[dict], List[dict]]:
    unresolved: List[dict] = []
    warnings: List[dict] = []

    raw_comps = selection.get("components")
    if not isinstance(raw_comps, list):
        raise ValueError("selection.components must be a list")

    comps: List[Component] = []
    seen_refs: Set[str] = set()
    all_refs: Set[str] = set()
    for idx, rc in enumerate(raw_comps):
        if not isinstance(rc, dict):
            unresolved.append({"kind": "invalid_component", "reason": f"components[{idx}] is not an object"})
            continue
        ref_raw = rc.get("ref")
        ref = str(ref_raw).strip() if ref_raw is not None else ""
        if not ref:
            unresolved.append({"kind": "invalid_component", "reason": f"components[{idx}] has no ref"})
            continue
        all_refs.add(ref)
        if ref in seen_refs:
            unresolved.append(
                {"kind": "duplicate_ref", "reason": f"duplicate component ref {ref!r}", "ref": ref}
            )
            continue
        seen_refs.add(ref)

        # rotation: 0/90/180/270 are supported; AGENTS 18 orientation is enforced:
        # caps vertical (90/270) with pin 1 on the upper side, resistor/diode/led horizontal.
        rotation_raw = rc.get("rotation", 0)
        rot_ok = _is_num(rotation_raw) and abs(float(rotation_raw) - round(float(rotation_raw))) < 1e-9
        rotation_req = int(round(float(rotation_raw))) % 360 if rot_ok else None
        if rotation_req not in (0, 90, 180, 270):
            unresolved.append(
                {
                    "kind": "unsupported_rotation",
                    "reason": f"component {ref}: rotation {rotation_raw!r} is not supported (need 0/90/180/270)",
                    "ref": ref,
                    "rotation": rotation_raw,
                }
            )
            continue
        kind = infer_component_kind(
            ref,
            str(rc.get("partKey") or ""),
            str(rc.get("role") or ""),
            str(rc.get("name") or ""),
            rc.get("kind"),
        )

        raw_pins = rc.get("pins")
        if not isinstance(raw_pins, list):
            unresolved.append(
                {"kind": "invalid_component", "reason": f"component {ref}: pins must be a list", "ref": ref}
            )
            continue
        pins: List[Pin] = []
        seen_n: Set[str] = set()
        seen_xy: Set[Tuple[int, int]] = set()
        bad: Optional[str] = None
        for pi, rp in enumerate(raw_pins):
            if not isinstance(rp, dict):
                bad = f"pins[{pi}] is not an object"
                break
            n_raw = rp.get("n")
            n = str(n_raw).strip() if n_raw is not None else ""
            if not n:
                bad = f"pins[{pi}] has no n"
                break
            if n in seen_n:
                bad = f"duplicate pin number {n!r}"
                break
            x = _grid_int(rp.get("x"), grid)
            y = _grid_int(rp.get("y"), grid)
            if x is None or y is None:
                bad = (
                    f"pin {n}: coordinates ({rp.get('x')!r},{rp.get('y')!r}) are not on the "
                    f"{grid}-unit grid (relative to anchor)"
                )
                break
            if (x, y) in seen_xy:
                bad = f"pin {n}: duplicate pin position ({x},{y})"
                break
            seen_n.add(n)
            seen_xy.add((x, y))
            name_raw = rp.get("name")
            side_raw = rp.get("side")
            pins.append(
                Pin(
                    n=n,
                    name=None if name_raw is None else str(name_raw),
                    x=x,
                    y=y,
                    side=side_raw if side_raw in SIDE_DIR else None,
                )
            )
        if bad is not None:
            unresolved.append({"kind": "invalid_pins", "reason": f"component {ref}: {bad}", "ref": ref})
            continue

        # AGENTS 18: caps are vertical AND pin 1 is on the upper side (larger world y).
        # The upright rotation depends on the symbol pin layout, so it is resolved here,
        # after the pins are known: pin 1 left of pin 2 -> 270, pin 1 right of pin 2 -> 90.
        rotation = resolve_rotation(kind, rotation_req, pins if kind == "cap" else None)
        if kind == "cap":
            upright = pin1_upside_rotation(pins)
            if upright is not None and rotation_req in (90, 270) and rotation_req != upright:
                warnings.append(
                    {
                        "kind": "cap_polarity_corrected",
                        "reason": (
                            f"component {ref}: requested rotation {rotation_req} would put pin 1 below "
                            f"pin 2 (pin-1-down); corrected to {rotation} to keep pin 1 on the upper side "
                            f"(pin1.x relative to pin2.x selects 270/90)"
                        ),
                        "ref": ref,
                        "requested": rotation_req,
                        "rotation": rotation,
                    }
                )

        bbox = _parse_bbox(rc.get("bbox"))
        if rc.get("bbox") is not None and bbox is None:
            warnings.append(
                {
                    "kind": "bbox_ignored",
                    "reason": f"component {ref}: unrecognised bbox {rc.get('bbox')!r}; using pin extents",
                    "ref": ref,
                }
            )
        if not pins and bbox is None:
            unresolved.append(
                {
                    "kind": "invalid_component",
                    "reason": f"component {ref}: no pins and no bbox, cannot place",
                    "ref": ref,
                }
            )
            continue

        cluster_raw = rc.get("cluster", rc.get("clusterId", rc.get("cluster_id")))
        cluster = str(cluster_raw).strip() if cluster_raw not in (None, "") else None
        lcsc_raw = rc.get("lcsc")
        comps.append(
            Component(
                ref=ref,
                part_key=str(rc.get("partKey") or ref),
                lcsc=lcsc_raw if isinstance(lcsc_raw, str) and lcsc_raw else None,
                name=str(rc.get("name") or ref),
                role=str(rc.get("role") or ""),
                cluster=cluster,
                pins=pins,
                bbox=bbox,
                kind=kind,
                rotation=rotation,
                order=idx,
            )
        )

    # --- nets -------------------------------------------------------------
    source = connections if connections is not None else selection.get("nets")
    raw_nets = _coerce_nets(source)
    nets: List[Net] = []
    by_name: Dict[str, Net] = {}
    for i, rn in enumerate(raw_nets):
        if not isinstance(rn, dict):
            unresolved.append({"kind": "invalid_net", "reason": f"nets[{i}] is not an object"})
            continue
        name_raw = rn.get("name")
        name = str(name_raw).strip() if name_raw is not None else ""
        if not name:
            unresolved.append({"kind": "invalid_net", "reason": f"nets[{i}] has no name"})
            continue
        raw_members = rn.get("members")
        if not isinstance(raw_members, list):
            unresolved.append(
                {"kind": "invalid_net", "reason": f"net {name!r}: members must be a list", "net": name}
            )
            continue
        members: List[str] = []
        bad_member: Any = None
        for m in raw_members:
            parsed = _parse_member(m)
            if parsed is None:
                bad_member = m
                break
            canon = parsed[2]
            if canon not in members:
                members.append(canon)
        if bad_member is not None:
            unresolved.append(
                {
                    "kind": "invalid_member",
                    "reason": f"net {name!r}: bad member {bad_member!r} (expected 'REF.PIN')",
                    "net": name,
                }
            )
            continue
        if not members:
            unresolved.append({"kind": "empty_net", "reason": f"net {name!r} has no members", "net": name})
            continue
        ftype = classify_net(name, rn)
        if name in by_name:
            existing = by_name[name]
            for m in members:
                if m not in existing.members:
                    existing.members.append(m)
            if existing.flag_type is None and ftype is not None:
                existing.flag_type = ftype
            continue
        net = Net(name=name, members=members, flag_type=ftype, order=i)
        by_name[name] = net
        nets.append(net)

    # --- member validation ------------------------------------------------
    comp_by_ref = {c.ref: c for c in comps}
    pin_sets = {c.ref: {p.n for p in c.pins} for c in comps}
    pin_to_nets: Dict[str, List[str]] = {}
    valid_nets: List[Net] = []
    for net in nets:
        bad = False
        for m in net.members:
            ref, pin = m.rsplit(".", 1)
            if ref not in comp_by_ref:
                kind = "excluded_component_member" if ref in all_refs else "unknown_member"
                unresolved.append(
                    {
                        "kind": kind,
                        "reason": (
                            f"net {net.name!r}: member {m!r} refers to {ref!r}, which is not a placed component"
                        ),
                        "net": net.name,
                        "member": m,
                    }
                )
                bad = True
            elif pin not in pin_sets[ref]:
                unresolved.append(
                    {
                        "kind": "unknown_pin",
                        "reason": f"net {net.name!r}: member {m!r} refers to unknown pin {pin!r} on {ref}",
                        "net": net.name,
                        "member": m,
                    }
                )
                bad = True
        if bad:
            continue
        for m in net.members:
            pin_to_nets.setdefault(m, []).append(net.name)
        valid_nets.append(net)

    conflicts = {m: ns for m, ns in pin_to_nets.items() if len(ns) > 1}
    if conflicts:
        conflicted_nets: Set[str] = set()
        for m in sorted(conflicts):
            ns = conflicts[m]
            conflicted_nets.update(ns)
            unresolved.append(
                {
                    "kind": "pin_in_multiple_nets",
                    "reason": f"pin {m} is assigned to multiple nets: {', '.join(ns)} (would short)",
                    "member": m,
                    "nets": list(ns),
                }
            )
        valid_nets = [n for n in valid_nets if n.name not in conflicted_nets]

    return comps, valid_nets, unresolved, warnings


def _cluster_metas(selection: dict) -> List[dict]:
    raw = selection.get("clusters")
    out: List[dict] = []
    if isinstance(raw, list):
        for m in raw:
            if isinstance(m, dict):
                out.append(m)
    elif isinstance(raw, dict):
        for cid, m in raw.items():
            if isinstance(m, dict):
                mm = dict(m)
                mm.setdefault("id", cid)
                out.append(mm)
    return out


# ---------------------------------------------------------------------------
# Placement
# ---------------------------------------------------------------------------

def footprint_rel(comp: Component, grid: int = GRID, pad: int = FOOT_PAD) -> List[int]:
    """Anchor-relative footprint [minX,minY,maxX,maxY] AFTER rotation: union(bbox, pins)+pad."""
    rot = int(comp.rotation) % 360
    xs: List[float] = []
    ys: List[float] = []
    for p in comp.pins:
        rx, ry = rotate_offset(p.x, p.y, rot)
        xs.append(rx)
        ys.append(ry)
    if comp.bbox is not None:
        x1, y1, x2, y2 = comp.bbox
        for bx, by in ((x1, y1), (x1, y2), (x2, y1), (x2, y2)):
            rx, ry = rotate_offset(bx, by, rot)
            xs.append(rx)
            ys.append(ry)
    if not xs:
        xs = [-2 * grid, 2 * grid]
        ys = [-2 * grid, 2 * grid]
    minx = math.floor((min(xs) - pad) / grid) * grid
    maxx = math.ceil((max(xs) + pad) / grid) * grid
    miny = math.floor((min(ys) - pad) / grid) * grid
    maxy = math.ceil((max(ys) + pad) / grid) * grid
    return [int(minx), int(miny), int(maxx), int(maxy)]


def layout_components(
    comps: Sequence[Component],
    grid: int,
    params: LayoutParams,
    origin: Tuple[int, int] = (0, 0),
) -> Tuple[Dict[str, Tuple[int, int]], List[int]]:
    """Deterministic shelf/row placement.  Returns (positions, box)."""
    n = len(comps)
    if n == 0:
        return {}, [origin[0], origin[1], origin[0] + grid, origin[1] + grid]
    cols = max(1, min(params.cols, n))
    fps = [footprint_rel(c, grid) for c in comps]
    rows = [list(range(i, min(i + cols, n))) for i in range(0, n, cols)]
    # L-079: within a shelf row place decoupling/filter caps ahead of the IC so a cap
    # tied to a left-side power pin lands on the IC's left instead of behind it.
    rows = [
        sorted(row, key=lambda j: (0 if (comps[j].kind or "").lower() in ("cap", "capacitor") else 1, j))
        for row in rows
    ]
    x0, y0 = origin

    row_tops: List[int] = []
    y = y0 + params.pad
    for row in rows:
        row_tops.append(y)
        rh = max(fps[i][3] - fps[i][1] for i in row)
        y += rh + params.gap_y
    box_h = (y - params.gap_y) + params.pad - y0

    row_widths = [
        sum(fps[i][2] - fps[i][0] for i in row) + params.gap_x * (len(row) - 1) for row in rows
    ]
    box_w = max(row_widths) + 2 * params.pad

    positions: Dict[str, Tuple[int, int]] = {}
    for r, row in enumerate(rows):
        cx = x0 + params.pad
        for i in row:
            fp = fps[i]
            ax = cx - fp[0]
            ay = row_tops[r] - fp[1]
            positions[comps[i].ref] = (int(ax), int(ay))
            cx += (fp[2] - fp[0]) + params.gap_x
    box = [int(x0), int(y0), int(x0 + box_w), int(y0 + box_h)]
    return positions, box


def _layout_variants(n: int) -> List[LayoutParams]:
    """Deterministic placement attempts, from most natural to roomier fallbacks."""
    if n <= 0:
        return []
    root = max(1, int(math.ceil(math.sqrt(n))))
    # pad = MIN_BOX_MARGIN (20) + routing ring (30..40): wires/flags/labels always sit
    # >= 20 units inside the box (cluster-generator preflight margin is 20).
    raw = [
        LayoutParams(cols=(n if n <= 4 else root), gap_x=40, gap_y=40, pad=50),
        LayoutParams(cols=root, gap_x=40, gap_y=40, pad=50),
        LayoutParams(cols=(n if n <= 6 else root), gap_x=50, gap_y=50, pad=55),
        LayoutParams(cols=root, gap_x=60, gap_y=60, pad=60),
        LayoutParams(cols=1, gap_x=40, gap_y=40, pad=50),
    ]
    out: List[LayoutParams] = []
    seen: Set[LayoutParams] = set()
    for p in raw:
        q = LayoutParams(cols=max(1, min(p.cols, n)), gap_x=p.gap_x, gap_y=p.gap_y, pad=p.pad)
        if q not in seen:
            seen.add(q)
            out.append(q)
    return out


# ---------------------------------------------------------------------------
# Grid router
# ---------------------------------------------------------------------------

def segments_from_tree(
    tree_cells: Set[Cell],
    tree_edges: Set[Edge],
    pin_cells: Set[Cell],
    grid: int = GRID,
) -> List[List[int]]:
    """Split a tree of unit grid edges into maximal straight segments.

    Break points are branch points (degree != 2), corners and pin cells, so every
    junction/pin is a shared endpoint and no segment endpoint lies inside another.
    """
    adj = _tree_adj(tree_edges)
    breaks: Set[Cell] = set()
    for c in tree_cells:
        nbs = adj.get(c, [])
        if len(nbs) != 2 or c in pin_cells:
            breaks.add(c)
        elif not _collinear(nbs[0], c, nbs[1]):
            breaks.add(c)

    visited: Set[Edge] = set()
    segments: List[List[int]] = []
    for start in sorted(breaks):
        for nb in adj.get(start, []):
            e = _edge(start, nb)
            if e in visited:
                continue
            visited.add(e)
            prev, cur = start, nb
            while cur not in breaks:
                nxts = [x for x in adj.get(cur, []) if x != prev]
                if len(nxts) != 1:  # defensive: should not happen in a tree
                    break
                nxt = nxts[0]
                ne = _edge(cur, nxt)
                if ne in visited:
                    break
                visited.add(ne)
                prev, cur = cur, nxt
            x1, y1 = start[0] * grid, start[1] * grid
            x2, y2 = cur[0] * grid, cur[1] * grid
            if x1 == x2:
                if y2 < y1:
                    y1, y2 = y2, y1
            elif y2 < y1 or (y1 == y2 and x2 < x1):
                x1, y1, x2, y2 = x2, y2, x1, y1
            if x1 == x2 and y1 == y2:
                continue
            segments.append([int(x1), int(y1), int(x2), int(y2)])
    segments.sort(key=lambda s: (s[1], s[0], s[3], s[2]))
    return segments


class _ClusterRouter:
    """Cell-based deterministic router for one cluster placement."""

    def __init__(
        self,
        cid: str,
        comps: Sequence[Component],
        positions: Dict[str, Tuple[int, int]],
        box: Sequence[int],
        grid: int,
        member_net: Dict[str, str],
    ) -> None:
        self.cid = cid
        self.comps = list(comps)
        self.positions = positions
        self.box = list(box)
        self.grid = grid
        self.fp_rel = {c.ref: footprint_rel(c, grid) for c in comps}

        self.interior: Set[Cell] = set()
        self.pin_cell: Dict[str, Cell] = {}
        self.pin_dir: Dict[Cell, Optional[Tuple[int, int]]] = {}
        self.all_pin_cells: Set[Cell] = set()

        for c in comps:
            ax, ay = positions[c.ref]
            fp = self.fp_rel[c.ref]
            x1, y1, x2, y2 = ax + fp[0], ay + fp[1], ax + fp[2], ay + fp[3]
            for cx in range(x1 // grid + 1, x2 // grid):
                for cy in range(y1 // grid + 1, y2 // grid):
                    self.interior.add((cx, cy))
            for p in c.pins:
                rx, ry = rotate_offset(p.x, p.y, c.rotation)
                cell = ((ax + int(rx)) // grid, (ay + int(ry)) // grid)
                self.pin_cell[f"{c.ref}.{p.n}"] = cell
                if p.side in SIDE_DIR:
                    sdx, sdy = SIDE_DIR[p.side]
                    rdx, rdy = rotate_offset(sdx, sdy, c.rotation)
                    self.pin_dir[cell] = (int(rdx), int(rdy))
                else:
                    self.pin_dir[cell] = None
                self.all_pin_cells.add(cell)
        self.interior -= self.all_pin_cells

        # Escape cells: the first free step outward from every pin is reserved for the
        # net that owns the pin, so no other wire parks in front of a pin and walls it in.
        self.escape_owner: Dict[Cell, Set[str]] = {}
        # Soft guard: cells within Manhattan distance 2 of a pin (its fan-out lane).
        # Other nets pay GUARD_PENALTY to enter them, so early nets prefer the middle
        # of a channel instead of hugging a component edge.
        self.guard_owner: Dict[Cell, Set[str]] = {}
        for c in comps:
            ax, ay = positions[c.ref]
            for p in c.pins:
                cell = self.pin_cell[f"{c.ref}.{p.n}"]
                owner = member_net.get(f"{c.ref}.{p.n}", "")
                nbs: List[Cell] = []
                if p.side in SIDE_DIR:
                    sdx, sdy = SIDE_DIR[p.side]
                    rdx, rdy = rotate_offset(sdx, sdy, c.rotation)
                    dx, dy = int(rdx), int(rdy)
                    nb = (cell[0] + dx, cell[1] + dy)
                    if nb not in self.interior and nb not in self.all_pin_cells:
                        nbs.append(nb)
                if not nbs:
                    for dx, dy in DIRS:
                        nb = (cell[0] + dx, cell[1] + dy)
                        if nb not in self.interior and nb not in self.all_pin_cells:
                            nbs.append(nb)
                for nb in nbs:
                    self.escape_owner.setdefault(nb, set()).add(owner)
                for dx in range(-2, 3):
                    for dy in range(-2, 3):
                        dist = abs(dx) + abs(dy)
                        if dist == 0 or dist > 2:
                            continue
                        g = (cell[0] + dx, cell[1] + dy)
                        if g in self.interior or g in self.all_pin_cells:
                            continue
                        self.guard_owner.setdefault(g, set()).add(owner)

        self.min_cx = (box[0] + ROUTE_MARGIN) // grid
        self.max_cx = (box[2] - ROUTE_MARGIN) // grid
        self.min_cy = (box[1] + ROUTE_MARGIN) // grid
        self.max_cy = (box[3] - ROUTE_MARGIN) // grid

    # -- grid predicates ---------------------------------------------------
    def _in_bounds(self, cell: Cell) -> bool:
        return self.min_cx <= cell[0] <= self.max_cx and self.min_cy <= cell[1] <= self.max_cy

    def _allowed(self, cell: Cell, net_name: str, net_pin_cells: Set[Cell], used: Set[Cell]) -> bool:
        if not self._in_bounds(cell):
            return False
        if cell in used:
            return False
        if cell in self.all_pin_cells:
            if cell not in net_pin_cells:
                return False
        elif cell in self.interior:
            return False
        owners = self.escape_owner.get(cell)
        if owners and (owners - {net_name}):
            return False
        return True

    def _cell_cost(self, cell: Cell, net_name: str, history: Optional[Dict[Cell, float]]) -> float:
        cost = 1.0
        if history:
            cost += history.get(cell, 0.0)
        owners = self.guard_owner.get(cell)
        if owners and (owners - {net_name}):
            cost += GUARD_PENALTY
        return cost

    # -- attachment helpers ------------------------------------------------
    def _stub_candidates(
        self,
        tree_cells: Set[Cell],
        tree_edges: Set[Edge],
        terminals: Sequence[Cell],
        crossing_cells: Optional[Set[Cell]] = None,
    ) -> List[Tuple[Cell, Tuple[int, int]]]:
        cands: List[Tuple[Cell, Tuple[int, int]]] = []
        seen: Set[Tuple[Cell, Tuple[int, int]]] = set()
        crossing_cells = crossing_cells or set()

        def add(start: Cell, d: Tuple[int, int]) -> None:
            key = (start, d)
            if key in seen:
                return
            seen.add(key)
            cands.append(key)

        # 1) pins first, preferred direction = outward side
        for c in terminals:
            d0 = self.pin_dir.get(c)
            if d0 is not None:
                add(c, d0)
                for d in DIRS:
                    if d != d0:
                        add(c, d)
            else:
                for d in DIRS:
                    add(c, d)
        # 2) existing wire leaves (non-pin), extending away from their neighbour
        adj = _tree_adj(tree_edges)
        for c in sorted(tree_cells):
            if c in self.all_pin_cells or c in crossing_cells:
                continue
            nbs = adj.get(c, [])
            if len(nbs) == 1:
                add(c, (c[0] - nbs[0][0], c[1] - nbs[0][1]))
        # 3) any non-pin tree cell, any direction
        for c in sorted(tree_cells):
            if c in self.all_pin_cells or c in crossing_cells:
                continue
            for d in DIRS:
                add(c, d)
        return cands

    def _stub_cells(
        self,
        start: Cell,
        d: Tuple[int, int],
        length: int,
        net_name: str,
        tree_cells: Set[Cell],
        blocked: Set[Cell],
        existing_points: Set[Cell],
    ) -> Optional[List[Cell]]:
        cells: List[Cell] = []
        c = start
        for _ in range(max(1, length // self.grid)):
            c = (c[0] + d[0], c[1] + d[1])
            if not self._in_bounds(c):
                return None
            if c in blocked or c in tree_cells:
                return None
            if c in self.all_pin_cells or c in self.interior:
                return None
            owners = self.escape_owner.get(c)
            if owners and (owners - {net_name}):
                return None
            if c in existing_points:
                return None
            cells.append(c)
        return cells

    def _make_stub(
        self,
        start: Cell,
        cells: List[Cell],
    ) -> Set[Edge]:
        edges: Set[Edge] = set()
        prev = start
        for c in cells:
            edges.add(_edge(prev, c))
            prev = c
        return edges

    def _place_flag(
        self,
        tree_cells: Set[Cell],
        tree_edges: Set[Edge],
        terminals: Sequence[Cell],
        net_name: str,
        flag_type: str,
        blocked: Set[Cell],
        existing_points: Set[Cell],
        crossing_cells: Optional[Set[Cell]] = None,
        lengths: Sequence[int] = (20, 15, 10, 5),
    ) -> Optional[Tuple[Cell, Set[Cell], Set[Edge], int]]:
        """Attach the netflag to the routed tree and pick its rotation.

        The flag is placed at the end of a straight single-segment stub whenever one
        fits (preferred: outward from a pin / wire end / tree vertex).  Its rotation is
        derived from the direction of that stub so the symbol body extends away from
        the wire.  A single-pin flag net is stricter: only straight stubs of length
        >= 20 are accepted (no 5..15-unit stubs, no fallback onto a bent path), which
        guarantees the single pin -> single flag WIRE group is one straight segment.
        Multi-pin trees may fall back to an existing non-pin wire leaf, again with the
        rotation chosen opposite to that leaf's incoming segment.
        """
        crossing_cells = crossing_cells or set()
        single_pin = len(terminals) == 1
        if single_pin:
            lengths = (20, 25, 30, 35, 40, 45, 50, 55, 60)
        for start, d in self._stub_candidates(tree_cells, tree_edges, terminals, crossing_cells):
            for length in lengths:
                cells = self._stub_cells(start, d, length, net_name, tree_cells, blocked, existing_points)
                if cells is None:
                    continue
                rot = flag_rotation_for_incoming(flag_type, d[1])
                return cells[-1], set(cells), self._make_stub(start, cells), rot
        # fallback: a wire leaf that is not a pin is already a wire endpoint
        adj = _tree_adj(tree_edges)
        for c in sorted(tree_cells):
            if c in self.all_pin_cells or c in existing_points or c in crossing_cells:
                continue
            nbs = adj.get(c, [])
            if len(nbs) == 1:
                out_y = c[1] - nbs[0][1]
                return c, set(), set(), flag_rotation_for_incoming(flag_type, out_y)
        return None

    def _label_clear(self, cell: Cell, net_name: str) -> bool:
        """L-079 approximate label bbox must not cover any pin or a component pin hull+4.
        Mirrors preflight.assertLabelClearance for horizontal labels (rot 0, default font)."""
        grid = self.grid
        x0, y0 = float(cell[0] * grid), float(cell[1] * grid)
        x1, y1 = x0 + max(1, len(str(net_name))) * 4.6, y0 + 10.0
        eps = 1e-6
        for comp in self.comps:
            pcs = []
            for p in comp.pins:
                key = f"{comp.ref}.{p.n}"
                if key in self.pin_cell:
                    pcs.append(self.pin_cell[key])
            if not pcs:
                continue
            for pc in pcs:
                px, py = float(pc[0] * grid), float(pc[1] * grid)
                if x0 - eps <= px <= x1 + eps and y0 - eps <= py <= y1 + eps:
                    return False
            xs = [float(pc[0] * grid) for pc in pcs]
            ys = [float(pc[1] * grid) for pc in pcs]
            body = (min(xs) - 4.0, min(ys) - 4.0, max(xs) + 4.0, max(ys) + 4.0)
            if min(x1, body[2]) - max(x0, body[0]) > eps and min(y1, body[3]) - max(y0, body[1]) > eps:
                return False
        return True

    def _place_label(
        self,
        tree_cells: Set[Cell],
        tree_edges: Set[Edge],
        terminals: Sequence[Cell],
        net_name: str,
        blocked: Set[Cell],
        existing_points: Set[Cell],
        crossing_cells: Optional[Set[Cell]] = None,
        lengths: Sequence[int] = (20, 15, 10, 5),
    ) -> Optional[Tuple[Cell, Set[Cell], Set[Edge]]]:
        crossing_cells = crossing_cells or set()
        adj = _tree_adj(tree_edges)
        best: Optional[Tuple[Tuple[int, int, int], Cell]] = None
        best_clear: Optional[Tuple[Tuple[int, int, int], Cell]] = None
        for c in sorted(tree_cells):
            if c in self.all_pin_cells or c in existing_points or c in crossing_cells:
                continue
            nbs = adj.get(c, [])
            if len(nbs) == 1:
                score = 0  # wire endpoint
            elif len(nbs) == 2 and not _collinear(nbs[0], c, nbs[1]):
                score = 1  # corner
            else:
                score = 2  # straight run / branch
            key = (score, c[1], c[0])
            if best is None or key < best[0]:
                best = (key, c)
            if self._label_clear(c, net_name) and (best_clear is None or key < best_clear[0]):
                best_clear = (key, c)
        if best_clear is not None:
            return best_clear[1], set(), set()
        if best is not None:
            return best[1], set(), set()
        # no non-pin vertex on the tree: hang the label on a short stub
        for start, d in self._stub_candidates(tree_cells, tree_edges, terminals, crossing_cells):
            for length in lengths:
                cells = self._stub_cells(start, d, length, net_name, tree_cells, blocked, existing_points)
                if cells is None:
                    continue
                return cells[-1], set(cells), self._make_stub(start, cells)
        return None

    # -- route one net -----------------------------------------------------
    def route_one(
        self,
        net: Net,
        members: Sequence[str],
        used: Set[Cell],
        existing_points: Set[Cell],
        history: Optional[Dict[Cell, float]] = None,
    ) -> dict:
        net_name = net.name
        terminals: List[Cell] = []
        for m in members:
            cell = self.pin_cell[m]
            if cell not in terminals:
                terminals.append(cell)
        net_pin_cells = set(terminals)

        tree_cells: Set[Cell] = {terminals[0]}
        tree_edges: Set[Edge] = set()
        unconnected = [c for c in terminals[1:] if c not in tree_cells]

        while unconnected:
            parent: Dict[Cell, Optional[Cell]] = {}
            dist: Dict[Cell, float] = {}
            heap: List[Tuple[float, int, int]] = []
            for c in sorted(tree_cells):
                parent[c] = None
                dist[c] = 0.0
                heapq.heappush(heap, (0.0, c[1], c[0]))
            targets = set(unconnected)
            found: Optional[Cell] = None
            while heap:
                d, cy, cx = heapq.heappop(heap)
                cur = (cx, cy)
                if d > dist.get(cur, float("inf")) + 1e-12:
                    continue
                if cur in targets:
                    found = cur
                    break
                for dx, dy in DIRS:
                    nb = (cur[0] + dx, cur[1] + dy)
                    if nb in tree_cells:
                        continue
                    if not self._allowed(nb, net_name, net_pin_cells, used):
                        continue
                    nd = d + self._cell_cost(nb, net_name, history)
                    if nd < dist.get(nb, float("inf")) - 1e-12:
                        dist[nb] = nd
                        parent[nb] = cur
                        heapq.heappush(heap, (nd, nb[1], nb[0]))
            if found is None:
                return {
                    "ok": False,
                    "unresolved": [
                        {
                            "kind": "unroutable_net",
                            "reason": (
                                f"net {net_name!r} in cluster {self.cid!r}: no clean orthogonal path "
                                f"to {len(unconnected)} remaining pin(s)"
                            ),
                            "cluster": self.cid,
                            "net": net_name,
                            "members": list(members),
                        }
                    ],
                }
            path: List[Cell] = []
            c: Optional[Cell] = found
            while c is not None:
                path.append(c)
                c = parent[c]
            path.reverse()
            for a, b in zip(path, path[1:]):
                tree_edges.add(_edge(a, b))
                tree_cells.add(b)
            unconnected = [c for c in unconnected if c not in tree_cells]

        flags: List[dict] = []
        labels: List[dict] = []
        warnings: List[dict] = []
        new_cells: Set[Cell] = set()

        if net.flag_type is not None:
            res = self._place_flag(
                tree_cells, tree_edges, terminals, net_name, net.flag_type, used, existing_points, set()
            )
            if res is None:
                return {
                    "ok": False,
                    "unresolved": [
                        {
                            "kind": "flag_placement_failed",
                            "reason": (
                                f"net {net_name!r} in cluster {self.cid!r}: routed, but no free wire "
                                f"endpoint for the {net.flag_type} netflag could be found"
                            ),
                            "cluster": self.cid,
                            "net": net_name,
                            "members": list(members),
                        }
                    ],
                }
            end, cells, edges, flag_rot = res
            tree_cells |= cells
            tree_edges |= edges
            new_cells |= cells
            flags.append(
                {
                    "key": f"flag-{self.cid}-{net_name}",
                    "type": net.flag_type,
                    "net": net_name,
                    "x": int(end[0] * self.grid),
                    "y": int(end[1] * self.grid),
                    "rot": int(flag_rot),
                    "showName": True,
                }
            )
        else:
            res = self._place_label(
                tree_cells, tree_edges, terminals, net_name, used, existing_points, set()
            )
            if res is None:
                if len(terminals) >= 2:
                    warnings.append(
                        {
                            "kind": "label_skipped",
                            "reason": f"net {net_name!r} in cluster {self.cid!r}: no free spot for a Name label",
                            "cluster": self.cid,
                            "net": net_name,
                        }
                    )
                else:
                    return {
                        "ok": False,
                        "unresolved": [
                            {
                                "kind": "label_placement_failed",
                                "reason": (
                                    f"net {net_name!r} in cluster {self.cid!r}: single-pin net, no free "
                                    f"stub for a Name label"
                                ),
                                "cluster": self.cid,
                                "net": net_name,
                                "members": list(members),
                            }
                        ],
                    }
            else:
                end, cells, edges = res
                tree_cells |= cells
                tree_edges |= edges
                new_cells |= cells
                labels.append(
                    {"net": net_name, "x": int(end[0] * self.grid), "y": int(end[1] * self.grid), "rot": 0}
                )

        segments = segments_from_tree(tree_cells, tree_edges, net_pin_cells, self.grid)
        return {
            "ok": True,
            "segments": segments,
            "tree_cells": tree_cells,
            "new_cells": new_cells,
            "flags": flags,
            "labels": labels,
            "warnings": warnings,
        }

    # -- tier 2: crossings allowed (interior-to-interior, perpendicular) ----
    def route_one_crossing(
        self,
        net: Net,
        members: Sequence[str],
        exclusive: Dict[Cell, str],
        through: Dict[Cell, Dict[str, str]],
        existing_points: Set[Cell],
    ) -> dict:
        """Route one net allowing perpendicular straight-through crossings.

        A cell may be shared by two nets only when both pass straight through it in
        perpendicular orientations (an interior-to-interior crossing with no junction).
        Endpoints, corners and branches are exclusive to their net, so a crossing can
        never short two nets; ``exclusive``/``through`` describe the committed nets.
        """
        net_name = net.name
        terminals: List[Cell] = []
        for m in members:
            cell = self.pin_cell[m]
            if cell not in terminals:
                terminals.append(cell)
        net_pin_cells = set(terminals)

        tree_cells: Set[Cell] = {terminals[0]}
        tree_edges: Set[Edge] = set()
        unconnected = [c for c in terminals[1:] if c not in tree_cells]

        while unconnected:
            crossing_now = {
                c for c in tree_cells if any(n != net_name for n in through.get(c, {}))
            }
            dist: Dict[Tuple[int, int, int, int], float] = {}
            parent: Dict[Tuple[int, int, int, int], Optional[Tuple[int, int, int, int]]] = {}
            heap: List[Tuple[float, int, int, int, int]] = []
            for c in sorted(tree_cells):
                if c in crossing_now:
                    continue  # a crossing cell may not become a branch point
                st0 = (c[0], c[1], 0, 0)
                dist[st0] = 0.0
                parent[st0] = None
                heapq.heappush(heap, (0.0, c[1], c[0], 0, 0))
            targets = set(unconnected)
            found: Optional[Tuple[int, int, int, int]] = None
            while heap:
                d, cy, cx, dx, dy = heapq.heappop(heap)
                st = (cx, cy, dx, dy)
                if d > dist.get(st, float("inf")) + 1e-12:
                    continue
                cur = (cx, cy)
                if cur in targets:
                    found = st
                    break
                if dx != 0 or dy != 0:
                    crossed = any(n != net_name for n in through.get(cur, {}))
                    out_dirs: Sequence[Tuple[int, int]] = ((dx, dy),) if crossed else DIRS
                else:
                    out_dirs = DIRS
                for odx, ody in out_dirs:
                    if (dx != 0 or dy != 0) and (odx, ody) == (-dx, -dy):
                        continue
                    nb = (cx + odx, cy + ody)
                    if nb in tree_cells:
                        continue
                    if not (
                        self.min_cx <= nb[0] <= self.max_cx
                        and self.min_cy <= nb[1] <= self.max_cy
                    ):
                        continue
                    if nb in exclusive:
                        continue
                    if nb in self.all_pin_cells and nb not in net_pin_cells:
                        continue
                    if nb in self.interior and nb not in net_pin_cells:
                        continue
                    owners = self.escape_owner.get(nb)
                    if owners and (owners - {net_name}):
                        continue
                    orient = "H" if ody == 0 else "V"
                    ent = through.get(nb)
                    crossing = False
                    if ent:
                        if len(ent) >= 2:
                            continue
                        other_orient = next(iter(ent.values()))
                        if other_orient == orient:
                            continue  # collinear overlap with another net
                        crossing = True
                    nd = d + 1.0 + (CROSS_COST if crossing else 0.0)
                    nst = (nb[0], nb[1], odx, ody)
                    if nd < dist.get(nst, float("inf")) - 1e-12:
                        dist[nst] = nd
                        parent[nst] = st
                        heapq.heappush(heap, (nd, nb[1], nb[0], odx, ody))
            if found is None:
                return {
                    "ok": False,
                    "unresolved": [
                        {
                            "kind": "unroutable_net",
                            "reason": (
                                f"net {net_name!r} in cluster {self.cid!r}: no clean orthogonal path "
                                f"(even allowing crossings) to {len(unconnected)} remaining pin(s)"
                            ),
                            "cluster": self.cid,
                            "net": net_name,
                            "members": list(members),
                        }
                    ],
                }
            path: List[Tuple[int, int, int, int]] = []
            st: Optional[Tuple[int, int, int, int]] = found
            while st is not None:
                path.append(st)
                st = parent[st]
            path.reverse()
            for a, b in zip(path, path[1:]):
                ca, cb = (a[0], a[1]), (b[0], b[1])
                tree_edges.add(_edge(ca, cb))
                tree_cells.add(cb)
            unconnected = [c for c in unconnected if c not in tree_cells]

        crossing_cells = {
            c for c in tree_cells if any(n != net_name for n in through.get(c, {}))
        }
        blocked: Set[Cell] = set(exclusive) | set(through)
        flags: List[dict] = []
        labels: List[dict] = []
        warnings: List[dict] = []

        if net.flag_type is not None:
            res = self._place_flag(
                tree_cells, tree_edges, terminals, net_name, net.flag_type, blocked, existing_points,
                crossing_cells
            )
            if res is None:
                return {
                    "ok": False,
                    "unresolved": [
                        {
                            "kind": "flag_placement_failed",
                            "reason": (
                                f"net {net_name!r} in cluster {self.cid!r}: routed, but no free wire "
                                f"endpoint for the {net.flag_type} netflag could be found"
                            ),
                            "cluster": self.cid,
                            "net": net_name,
                            "members": list(members),
                        }
                    ],
                }
            end, cells, edges, flag_rot = res
            tree_cells |= cells
            tree_edges |= edges
            flags.append(
                {
                    "key": f"flag-{self.cid}-{net_name}",
                    "type": net.flag_type,
                    "net": net_name,
                    "x": int(end[0] * self.grid),
                    "y": int(end[1] * self.grid),
                    "rot": int(flag_rot),
                    "showName": True,
                }
            )
        else:
            res = self._place_label(
                tree_cells, tree_edges, terminals, net_name, blocked, existing_points, crossing_cells
            )
            if res is None:
                if len(terminals) >= 2:
                    warnings.append(
                        {
                            "kind": "label_skipped",
                            "reason": f"net {net_name!r} in cluster {self.cid!r}: no free spot for a Name label",
                            "cluster": self.cid,
                            "net": net_name,
                        }
                    )
                else:
                    return {
                        "ok": False,
                        "unresolved": [
                            {
                                "kind": "label_placement_failed",
                                "reason": (
                                    f"net {net_name!r} in cluster {self.cid!r}: single-pin net, no free "
                                    f"stub for a Name label"
                                ),
                                "cluster": self.cid,
                                "net": net_name,
                                "members": list(members),
                            }
                        ],
                    }
            else:
                end, cells, edges = res
                tree_cells |= cells
                tree_edges |= edges
                labels.append(
                    {"net": net_name, "x": int(end[0] * self.grid), "y": int(end[1] * self.grid), "rot": 0}
                )

        segments = segments_from_tree(tree_cells, tree_edges, net_pin_cells, self.grid)
        adj = _tree_adj(tree_edges)
        new_exclusive: Dict[Cell, str] = {}
        new_through: Dict[Cell, str] = {}
        for c in tree_cells:
            nbs = adj.get(c, [])
            straight = (
                len(nbs) == 2
                and nbs[0][0] + nbs[1][0] == 2 * c[0]
                and nbs[0][1] + nbs[1][1] == 2 * c[1]
            )
            if straight:
                new_through[c] = "H" if nbs[0][1] == c[1] else "V"
            else:
                new_exclusive[c] = net_name
        return {
            "ok": True,
            "segments": segments,
            "tree_cells": tree_cells,
            "new_exclusive": new_exclusive,
            "new_through": new_through,
            "flags": flags,
            "labels": labels,
            "warnings": warnings,
        }


def _order_local_nets(
    local: Sequence[Tuple[Net, List[str]]], router: _ClusterRouter, strategy: str
) -> List[Tuple[Net, List[str]]]:
    info = []
    for i, (net, members) in enumerate(local):
        cells = [router.pin_cell[m] for m in members]
        xs = [c[0] for c in cells]
        ys = [c[1] for c in cells]
        span = (max(xs) - min(xs)) + (max(ys) - min(ys))
        info.append((i, net, members, span, net.flag_type is not None))
    if strategy == "hard_first":
        key = lambda t: (-len(t[2]), 0 if t[4] else 1, -t[3], t[0])
    elif strategy == "special_first":
        key = lambda t: (0 if t[4] else 1, -len(t[2]), -t[3], t[0])
    elif strategy == "short_first":
        key = lambda t: (len(t[2]), t[3], t[0])
    else:  # input_order
        key = lambda t: (t[0],)
    info.sort(key=key)
    return [(net, members) for _, net, members, _, _ in info]


# ---------------------------------------------------------------------------
# Cluster planning
# ---------------------------------------------------------------------------

def _component_spec(comp: Component, pos: Tuple[int, int]) -> dict:
    pins = []
    for p in comp.pins:
        # pins stay the UNROTATED symbol offsets; rotation is applied to world coords
        pins.append({"n": p.n, "name": p.name, "x": int(p.x), "y": int(p.y), "side": p.side})
    spec: dict = {
        "ref": comp.ref,
        "partKey": comp.part_key,
        "lcsc": comp.lcsc,
        "name": comp.name,
        "x": int(pos[0]),
        "y": int(pos[1]),
        "rotation": int(comp.rotation),
        "pins": pins,
    }
    if comp.kind:
        spec["kind"] = comp.kind
    if comp.role:
        spec["role"] = comp.role
    return spec


def _route_sequence(
    router: _ClusterRouter,
    ordered: Sequence[Tuple[Net, List[str]]],
    grid: int,
    history: Optional[Dict[Cell, float]] = None,
) -> dict:
    """Route all nets once in the given order (hard vertex-disjoint, history costs)."""
    used: Set[Cell] = set()
    existing_points: Set[Cell] = set()
    wires: List[dict] = []
    flags: List[dict] = []
    labels: List[dict] = []
    unresolved: List[dict] = []
    warnings: List[dict] = []
    failed: List[Tuple[Net, List[str]]] = []
    total_len = 0.0

    for net, members in ordered:
        res = router.route_one(net, members, used, existing_points, history=history)
        if not res["ok"]:
            unresolved.extend(res["unresolved"])
            failed.append((net, members))
            continue
        used |= res["tree_cells"]
        for f in res["flags"]:
            existing_points.add((f["x"] // grid, f["y"] // grid))
        for lb in res["labels"]:
            existing_points.add((lb["x"] // grid, lb["y"] // grid))
        wires.append(
            {
                "key": f"wire-{router.cid}-{net.name}",
                "net": net.name,
                "segments": res["segments"],
            }
        )
        flags.extend(res["flags"])
        labels.extend(res["labels"])
        warnings.extend(res["warnings"])
        total_len += sum(_seg_len(s) for s in res["segments"])

    return {
        "wires": wires,
        "flags": flags,
        "labels": labels,
        "unresolved": unresolved,
        "warnings": warnings,
        "failed": failed,
        "used": used,
        "crossings": [],
        "total_len": total_len,
    }


def _route_sequence_crossing(
    router: _ClusterRouter,
    ordered: Sequence[Tuple[Net, List[str]]],
    grid: int,
) -> dict:
    """Route all nets once; perpendicular interior crossings are allowed (tier 2)."""
    exclusive: Dict[Cell, str] = {}
    through: Dict[Cell, Dict[str, str]] = {}
    existing_points: Set[Cell] = set()
    wires: List[dict] = []
    flags: List[dict] = []
    labels: List[dict] = []
    unresolved: List[dict] = []
    warnings: List[dict] = []
    failed: List[Tuple[Net, List[str]]] = []
    total_len = 0.0

    for net, members in ordered:
        res = router.route_one_crossing(net, members, exclusive, through, existing_points)
        if not res["ok"]:
            unresolved.extend(res["unresolved"])
            failed.append((net, members))
            continue
        exclusive.update(res["new_exclusive"])
        for c, orient in res["new_through"].items():
            through.setdefault(c, {})[net.name] = orient
        for f in res["flags"]:
            existing_points.add((f["x"] // grid, f["y"] // grid))
        for lb in res["labels"]:
            existing_points.add((lb["x"] // grid, lb["y"] // grid))
        wires.append(
            {
                "key": f"wire-{router.cid}-{net.name}",
                "net": net.name,
                "segments": res["segments"],
            }
        )
        flags.extend(res["flags"])
        labels.extend(res["labels"])
        warnings.extend(res["warnings"])
        total_len += sum(_seg_len(s) for s in res["segments"])

    crossing_points = sorted(c for c, ent in through.items() if len(ent) >= 2)
    return {
        "wires": wires,
        "flags": flags,
        "labels": labels,
        "unresolved": unresolved,
        "warnings": warnings,
        "failed": failed,
        "used": set(exclusive) | set(through),
        "crossings": [(c[0] * grid, c[1] * grid) for c in crossing_points],
        "total_len": total_len,
    }


def _rotate_order(
    order: Sequence[Tuple[Net, List[str]]], k: int, reverse: bool = False
) -> List[Tuple[Net, List[str]]]:
    seq = list(order)
    if reverse:
        seq = list(reversed(seq))
    if not seq:
        return seq
    k = k % len(seq)
    return seq[k:] + seq[:k]


def _plan_cluster(
    cid: str,
    meta: dict,
    comps: Sequence[Component],
    nets: Sequence[Net],
    grid: int,
    origin: Tuple[int, int] = (0, 0),
) -> Tuple[Optional[dict], List[dict], List[dict], List[List[int]]]:
    """Place + route one cluster.

    Tier 1 (preferred): vertex-disjoint orthogonal trees.  Deterministic search over
    every layout variant, every net order strategy and up to MAX_CONGESTION_ITERS
    negotiated-congestion rounds (history penalty on used cells and on the fan-out
    lanes of failed pins, rotating the order each round).

    Tier 2 (fallback, only when tier 1 leaves something unresolved): perpendicular
    interior-to-interior crossings are allowed (no shared endpoints, no collinear
    overlap, no T-junctions - electrically still two separate nets).  Crossing points
    are reported back to the caller.

    The first fully routed attempt wins; otherwise the attempt with the fewest
    unresolved nets (then shortest wire length) is kept.
    """
    comp_refs = {c.ref for c in comps}
    local: List[Tuple[Net, List[str]]] = []
    for net in nets:
        members = [m for m in net.members if m.rsplit(".", 1)[0] in comp_refs]
        if members:
            local.append((net, members))

    variants = _layout_variants(len(comps))
    strategies = ("hard_first", "special_first", "input_order", "short_first")
    best: Optional[Tuple[dict, List[dict], List[dict], List[List[int]]]] = None
    best_score: Optional[Tuple[int, float]] = None
    local_index = {net.name: i for i, (net, _) in enumerate(local)}
    n_nets = len(local)

    def consider(result: dict, positions: Dict[str, Tuple[int, int]], box: Sequence[int]) -> None:
        nonlocal best, best_score
        score = (len(result["unresolved"]), result["total_len"])
        if best_score is not None and score >= best_score:
            return
        wires = sorted(result["wires"], key=lambda w: local_index.get(w["net"], 0))
        flags = sorted(result["flags"], key=lambda f: local_index.get(f["net"], 0))
        labels = sorted(result["labels"], key=lambda lb: local_index.get(lb["net"], 0))
        routed_names = {w["net"] for w in wires}
        cluster_nets = [
            {"name": net.name, "members": list(members)}
            for net, members in local
            if net.name in routed_names
        ]
        spec = {
            "schema": SCHEMA_CLUSTER,
            "id": cid,
            "name": meta["name"],
            "page": meta["page"],
            "pageName": meta["pageName"],
            "box": [int(v) for v in box],
            "components": [_component_spec(c, positions[c.ref]) for c in comps],
            "nets": cluster_nets,
            "wires": wires,
            "flags": flags,
            "labels": labels,
        }
        crossings = [list(p) for p in result.get("crossings", [])]
        best = (spec, result["unresolved"], result["warnings"], crossings)
        best_score = score

    # prepare every layout variant once (router + base net orders)
    prepared = []
    for params in variants:
        positions, box = layout_components(comps, grid, params, origin)
        member_net: Dict[str, str] = {}
        for net, members in local:
            for m in members:
                member_net[m] = net.name
        router = _ClusterRouter(cid, comps, positions, box, grid, member_net)
        base_orders = [_order_local_nets(local, router, strat) for strat in strategies]
        prepared.append((positions, box, router, base_orders))

    # Attempt budgets shrink with the routing-grid area so a huge single-cluster
    # selection (e.g. 30 components / 150 pins without cluster fields) stays bounded.
    # Small and medium clusters keep the full MAX_TIER1_ATTEMPTS / MAX_TIER2_ATTEMPTS.
    if prepared:
        r0 = prepared[0][2]
        grid_area = max(1, (r0.max_cx - r0.min_cx + 1) * (r0.max_cy - r0.min_cy + 1))
    else:
        grid_area = 1
    tier1_budget = max(2, min(MAX_TIER1_ATTEMPTS, int(180000 // grid_area)))
    tier2_budget = max(2 if n_nets > 1 else 1, min(MAX_TIER2_ATTEMPTS, int(60000 // grid_area)))

    # ---- tier 1: fully disjoint (no shared cells, no crossings) -----------
    # Breadth first: iteration 0 for every layout/order, then congestion rounds.
    histories: Dict[Tuple[int, int], Dict[Cell, float]] = {
        (vi, si): {} for vi in range(len(prepared)) for si in range(len(strategies))
    }
    tier1_attempts = 0
    solved = False
    for it in range(MAX_CONGESTION_ITERS if n_nets > 1 else 1):
        for vi, (positions, box, router, base_orders) in enumerate(prepared):
            for si, base in enumerate(base_orders):
                if tier1_attempts >= tier1_budget:
                    break
                tier1_attempts += 1
                history = histories[(vi, si)]
                ordered = _rotate_order(base, it, reverse=(it % 2 == 1))
                result = _route_sequence(router, ordered, grid, history)
                consider(result, positions, box)
                if not result["unresolved"]:
                    solved = True
                    break
                # --- negotiated congestion update ---------------------------
                for c in result["used"]:
                    history[c] = history.get(c, 0.0) + 1.0
                for _net, members in result["failed"]:
                    for m in members:
                        tc = router.pin_cell[m]
                        for dx in range(-2, 3):
                            for dy in range(-2, 3):
                                if abs(dx) + abs(dy) > 2 or (dx == 0 and dy == 0):
                                    continue
                                c = (tc[0] + dx, tc[1] + dy)
                                if c in router.interior or c in router.all_pin_cells:
                                    continue
                                if not router._in_bounds(c):
                                    continue
                                history[c] = history.get(c, 0.0) + 1.0
            if solved or tier1_attempts >= tier1_budget:
                break
        if solved or tier1_attempts >= tier1_budget:
            break

    # ---- tier 2: perpendicular interior crossings allowed ------------------
    if not solved:
        # For the crossing-allowed fallback, short 2-pin nets first tends to work best
        # (their straight runs stay crossable for the big power/ground trunks).
        strategy_index = {s: i for i, s in enumerate(strategies)}
        tier2_order = [strategy_index[s] for s in ("short_first", "hard_first", "input_order", "special_first")]
        tier2_attempts = 0
        for it in range(4 if n_nets > 1 else 1):
            for positions, box, router, base_orders in prepared:
                for si in tier2_order:
                    base = base_orders[si]
                    if tier2_attempts >= tier2_budget:
                        break
                    tier2_attempts += 1
                    ordered = _rotate_order(base, it, reverse=(it % 2 == 1))
                    result = _route_sequence_crossing(router, ordered, grid)
                    consider(result, positions, box)
                    if not result["unresolved"]:
                        solved = True
                        break
                if solved or tier2_attempts >= tier2_budget:
                    break
            if solved or tier2_attempts >= tier2_budget:
                break

    if best is None:
        return None, [], [], []
    return best


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def absolute_pin_position(component: dict, pin: dict) -> Tuple[float, float]:
    """Absolute pin endpoint: anchor + R_ccw(rotation) . (pin.x, pin.y).

    ``component["rotation"]`` is 0/90/180/270 (default 0); with rotation 0 this is simply
    ``(component.x + pin.x, component.y + pin.y)``.
    """
    rot = int(component.get("rotation", 0) or 0)
    rx, ry = rotate_offset(pin["x"], pin["y"], rot)
    return (component["x"] + rx, component["y"] + ry)


def cluster_absolute_pins(cluster: dict) -> List[dict]:
    """Flatten a cluster's relative pins into absolute endpoints ``[{ref, n, x, y}]``."""
    out: List[dict] = []
    for comp in cluster.get("components", []):
        for pin in comp.get("pins", []):
            x, y = absolute_pin_position(comp, pin)
            out.append({"ref": comp["ref"], "n": pin["n"], "x": x, "y": y})
    return out


# ---------------------------------------------------------------------------
# Plan entry point
# ---------------------------------------------------------------------------

def plan(
    selection: dict,
    connections: Any = None,
    *,
    grid: int = GRID,
    origin: Tuple[int, int] = (0, 0),
) -> dict:
    """Turn a selection (+ optional explicit connections) into a wiring plan."""
    if not isinstance(selection, dict):
        raise ValueError("selection must be a JSON object")
    if "schema" in selection and selection["schema"] != SCHEMA_SELECTION:
        raise ValueError(
            f"selection.schema must be {SCHEMA_SELECTION!r}, got {selection.get('schema')!r}"
        )
    if not isinstance(grid, int) or isinstance(grid, bool) or grid <= 0:
        raise ValueError("grid must be a positive integer")
    if not (isinstance(origin, (list, tuple)) and len(origin) == 2 and all(_grid_int(v, grid) is not None for v in origin)):
        raise ValueError(f"origin must be two {grid}-grid integers")

    comps, nets, unresolved, warnings = _normalize(selection, connections, grid)
    metas = _cluster_metas(selection)
    meta_by_id: Dict[str, dict] = {}
    for m in metas:
        mid = m.get("id", m.get("cluster", m.get("clusterId")))
        if mid is not None:
            meta_by_id[str(mid)] = m

    any_cluster_field = any(c.cluster is not None for c in comps)
    groups: List[Tuple[str, List[Component]]] = []
    if not any_cluster_field:
        if len(metas) == 1:
            cid = str(metas[0].get("id", metas[0].get("cluster", DEFAULT_CLUSTER_ID)))
        else:
            cid = DEFAULT_CLUSTER_ID
        if comps:
            groups.append((cid, list(comps)))
    else:
        index: Dict[str, int] = {}
        for c in comps:
            cid = c.cluster or DEFAULT_CLUSTER_ID
            if cid not in index:
                index[cid] = len(groups)
                groups.append((cid, []))
            groups[index[cid]][1].append(c)

    clusters_out: List[dict] = []
    cluster_stats: List[dict] = []
    all_crossings: List[List[int]] = []
    for cid, comps_in in groups:
        m = meta_by_id.get(cid, {})
        default_name = "Cluster 1" if cid == DEFAULT_CLUSTER_ID else cid
        name = str(m.get("name") or default_name)
        page_raw = m.get("page", 1)
        page: Any = page_raw if isinstance(page_raw, (int, str)) and not isinstance(page_raw, bool) else 1
        page_name = str(m.get("pageName") or m.get("page_name") or name)
        meta = {"name": name, "page": page, "pageName": page_name}

        spec, unres, warns, crossings = _plan_cluster(cid, meta, comps_in, nets, grid, origin)
        if spec is None:
            unresolved.append(
                {
                    "kind": "empty_cluster",
                    "reason": f"cluster {cid!r} has no placeable components",
                    "cluster": cid,
                }
            )
            continue
        clusters_out.append(spec)
        unresolved.extend(unres)
        warnings.extend(warns)
        all_crossings.extend(crossings)
        if crossings:
            warnings.append(
                {
                    "kind": "wire_crossings",
                    "reason": (
                        f"cluster {cid!r}: fully disjoint routing was not found; "
                        f"{len(crossings)} perpendicular interior wire crossing(s) "
                        f"(no junction, different nets stay separate)"
                    ),
                    "cluster": cid,
                    "count": len(crossings),
                    "points": crossings,
                }
            )
        cluster_stats.append(
            {
                "id": cid,
                "name": name,
                "page": page,
                "pageName": page_name,
                "box": spec["box"],
                "components": len(spec["components"]),
                "nets": len(spec["nets"]),
                "wires": len(spec["wires"]),
                "segments": sum(len(w["segments"]) for w in spec["wires"]),
                "flags": len(spec["flags"]),
                "labels": len(spec["labels"]),
                "crossings": len(crossings),
                "unresolved": len(unres),
            }
        )

    net_types = {n.name: (n.flag_type or "Signal") for n in nets}
    summary = {
        "grid": grid,
        "clusters": len(clusters_out),
        "components": sum(len(c["components"]) for c in clusters_out),
        "nets": len(nets),
        "wired_nets": sum(len(c["nets"]) for c in clusters_out),
        "wires": sum(len(c["wires"]) for c in clusters_out),
        "segments": sum(len(w["segments"]) for c in clusters_out for w in c["wires"]),
        "flags": sum(len(c["flags"]) for c in clusters_out),
        "labels": sum(len(c["labels"]) for c in clusters_out),
        "crossings": len(all_crossings),
        "wire_length": sum(
            _seg_len(s) for c in clusters_out for w in c["wires"] for s in w["segments"]
        ),
        "unresolved": len(unresolved),
        "warnings": len(warnings),
        "net_types": net_types,
        "cluster_stats": cluster_stats,
    }
    return {
        "schema": SCHEMA_PLAN,
        "clusters": clusters_out,
        "unresolved": unresolved,
        "warnings": warnings,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# Validator (independent re-check of the emitted plan)
# ---------------------------------------------------------------------------

def validate_plan(
    plan_obj: Any,
    selection: Optional[dict] = None,
    grid: Optional[int] = None,
) -> List[str]:
    """Return a list of human-readable errors ([] == valid).

    Re-checks the contract from the emitted JSON alone (plus the selection, when given,
    for relative-pin equality and bbox overlap):
      * grid / orthogonality / non-zero / no duplicate segments / no collinear overlap
      * one connected acyclic WIRE tree per net, all member pins on it, pins are endpoints
      * different nets never overlap/short; the only shared cells allowed are perpendicular
        interior-to-interior crossings (no junction; reported in ``summary.crossings``)
      * no wire passes through an unrelated pin; no coincident absolute pins
      * components on grid, no overlap (rotated footprints), rotation 0/90/180/270 with
        AGENTS 18 orientation (caps 90/270 with pin 1 up when the pins have a left/right
        ordering, R/D/LED 0/180), relative pins unchanged,
        world pin = anchor + R_ccw(rotation)·pin
      * flags: allowed type, one per special net, on a wire endpoint, not on a pin,
        rotation chosen so the symbol body is on the opposite side of every vertical
        incoming wire at the anchor (horizontal incoming wire -> rot 0), a single-pin
        net with one flag is one straight orthogonal segment of length >= 20 between the
        pin and the flag, no plain labels on special nets; labels on grid, on their
        wire, unique, not on pins
      * everything inside the box with a margin
    """
    errors: List[str] = []
    if not isinstance(plan_obj, dict):
        return ["plan must be a JSON object"]
    if plan_obj.get("schema") != SCHEMA_PLAN:
        errors.append(f"plan.schema: expected {SCHEMA_PLAN!r}, got {plan_obj.get('schema')!r}")
    grid = int(grid or GRID)
    clusters = plan_obj.get("clusters")
    if not isinstance(clusters, list) or not clusters:
        errors.append("plan.clusters: must be a non-empty list")
        clusters = clusters if isinstance(clusters, list) else []
    unresolved = plan_obj.get("unresolved")
    if not isinstance(unresolved, list):
        errors.append("plan.unresolved: must be a list")
        unresolved = []
    for ui, u in enumerate(unresolved):
        if isinstance(u, str):
            if not u:
                errors.append(f"unresolved[{ui}]: empty string")
        elif isinstance(u, dict):
            if not u:
                errors.append(f"unresolved[{ui}]: empty object")
        else:
            errors.append(f"unresolved[{ui}]: must be a string or object")

    summary = plan_obj.get("summary") if isinstance(plan_obj.get("summary"), dict) else {}
    net_types = summary.get("net_types") if isinstance(summary.get("net_types"), dict) else {}

    sel_by_ref: Dict[str, dict] = {}
    if isinstance(selection, dict) and isinstance(selection.get("components"), list):
        for c in selection["components"]:
            if isinstance(c, dict) and isinstance(c.get("ref"), str):
                sel_by_ref.setdefault(c["ref"], c)

    def on_grid(v: Any) -> bool:
        return _is_num(v) and abs(float(v) - round(float(v))) < 1e-9 and int(round(float(v))) % grid == 0

    def net_kind(name: str) -> Optional[str]:
        if name in net_types:
            t = net_types[name]
            return t if t in FLAG_TYPES else None
        return classify_net(name)

    seen_cluster_ids: Set[Any] = set()
    seen_refs: Set[str] = set()

    for ci, cl in enumerate(clusters):
        where = f"clusters[{ci}]"
        if not isinstance(cl, dict):
            errors.append(f"{where}: must be an object")
            continue
        if cl.get("schema") != SCHEMA_CLUSTER:
            errors.append(f"{where}.schema: expected {SCHEMA_CLUSTER!r}, got {cl.get('schema')!r}")
        cid = cl.get("id")
        if isinstance(cid, bool) or not isinstance(cid, (str, int)) or (isinstance(cid, str) and not cid):
            errors.append(f"{where}.id: must be a non-empty string or integer")
        else:
            if cid in seen_cluster_ids:
                errors.append(f"{where}.id: duplicate cluster id {cid!r}")
            seen_cluster_ids.add(cid)
        for key in ("name", "pageName"):
            if not isinstance(cl.get(key), str) or not cl.get(key):
                errors.append(f"{where}.{key}: must be a non-empty string")
        if "page" not in cl or not (
            (isinstance(cl.get("page"), int) and not isinstance(cl.get("page"), bool) and cl.get("page") >= 1)
            or (isinstance(cl.get("page"), str) and cl.get("page"))
        ):
            errors.append(f"{where}.page: must be an integer >= 1 or a non-empty string")
        box = cl.get("box")
        box_ok = (
            isinstance(box, (list, tuple))
            and len(box) == 4
            and all(_is_num(v) for v in box)
            and box[2] > box[0]
            and box[3] > box[1]
        )
        if not box_ok:
            errors.append(f"{where}.box: must be [x1,y1,x2,y2] with x2>x1 and y2>y1")
            box = None
        margin = MIN_BOX_MARGIN

        def inside_box(x: Any, y: Any) -> bool:
            if box is None:
                return True
            return box[0] + margin <= x <= box[2] - margin and box[1] + margin <= y <= box[3] - margin

        # ---- components --------------------------------------------------
        comps = cl.get("components")
        if not isinstance(comps, list) or not comps:
            errors.append(f"{where}.components: must be a non-empty list")
            comps = []
        pin_abs: Dict[Tuple[str, str], Tuple[float, float]] = {}
        pin_cells: Dict[Tuple[int, int], Tuple[str, str]] = {}
        comp_rects: Dict[str, Tuple[float, float, float, float]] = {}
        comp_by_ref: Dict[str, dict] = {}
        for cj, comp in enumerate(comps):
            cw = f"{where}.components[{cj}]"
            if not isinstance(comp, dict):
                errors.append(f"{cw}: must be an object")
                continue
            ref = comp.get("ref")
            if not isinstance(ref, str) or not ref:
                errors.append(f"{cw}.ref: must be a non-empty string")
                continue
            if ref in seen_refs:
                errors.append(f"{cw}.ref: duplicate component ref {ref!r} across the plan")
            seen_refs.add(ref)
            comp_by_ref[ref] = comp
            for key in ("partKey", "name"):
                if not isinstance(comp.get(key), str) or not comp.get(key):
                    errors.append(f"{cw}.{key}: must be a non-empty string")
            x, y = comp.get("x"), comp.get("y")
            if not on_grid(x) or not on_grid(y):
                errors.append(f"{cw}: anchor ({x!r},{y!r}) must be on the {grid}-unit grid")
                x = x if _is_num(x) else 0
                y = y if _is_num(y) else 0
            rot_raw = comp.get("rotation", 0)
            if isinstance(rot_raw, bool) or rot_raw not in (0, 90, 180, 270):
                errors.append(f"{cw}.rotation: must be 0/90/180/270, got {rot_raw!r}")
                rot = 0
            else:
                rot = int(rot_raw)
            kind = comp.get("kind")
            if not isinstance(kind, str) or not kind:
                kind = infer_component_kind(
                    ref,
                    str(comp.get("partKey") or ""),
                    str(comp.get("role") or ""),
                    str(comp.get("name") or ""),
                )
            if kind == "cap" and rot not in (90, 270):
                errors.append(f"{cw} ({ref}): capacitor rotation {rot} must be 90/270 (AGENTS 18)")
            if kind in ("resistor", "diode", "led") and rot not in (0, 180):
                errors.append(f"{cw} ({ref}): {kind} rotation {rot} must be 0/180 (AGENTS 18)")
            pins = comp.get("pins")
            if not isinstance(pins, list):
                errors.append(f"{cw}.pins: must be a list")
                pins = []
            rel: Dict[str, Tuple[float, float]] = {}
            xs: List[float] = []
            ys: List[float] = []
            for pk, pin in enumerate(pins):
                pw = f"{cw}.pins[{pk}]"
                if not isinstance(pin, dict):
                    errors.append(f"{pw}: must be an object")
                    continue
                n = pin.get("n")
                if not isinstance(n, str) or not n:
                    errors.append(f"{pw}.n: must be a non-empty string")
                    continue
                if n in rel:
                    errors.append(f"{pw}.n: duplicate pin number {n!r}")
                    continue
                px, py = pin.get("x"), pin.get("y")
                if not _is_num(px) or not _is_num(py):
                    errors.append(f"{pw}: x/y must be numbers")
                    continue
                rel[n] = (px, py)
                rx, ry = rotate_offset(px, py, rot)
                ax, ay = x + rx, y + ry
                if not on_grid(ax) or not on_grid(ay):
                    errors.append(f"{pw} ({ref}.{n}): absolute pin ({ax},{ay}) off the {grid}-unit grid")
                cell = (int(round(ax)) // grid, int(round(ay)) // grid)
                if cell in pin_cells:
                    errors.append(
                        f"{pw} ({ref}.{n}): absolute pin ({ax},{ay}) coincides with {pin_cells[cell]}"
                    )
                else:
                    pin_cells[cell] = (ref, n)
                pin_abs[(ref, n)] = (ax, ay)
                if not inside_box(ax, ay):
                    errors.append(f"{pw} ({ref}.{n}): absolute pin ({ax},{ay}) outside box margin")
                xs.append(rx)
                ys.append(ry)

            if kind == "cap" and rot in (90, 270) and isinstance(pins, list):
                upright = pin1_upside_rotation(pins)
                if upright is not None and rot != upright:
                    y1 = pin_abs.get((ref, "1"), (None, None))[1]
                    y2 = pin_abs.get((ref, "2"), (None, None))[1]
                    errors.append(
                        f"{cw} ({ref}): capacitor rotation {rot} puts pin 1 below pin 2 "
                        f"(pin1 world y {y1} <= pin2 world y {y2}); use rot{upright} so pin 1 is on "
                        f"the upper side (AGENTS 18)"
                    )

            if ref in sel_by_ref:
                sel_rel: Dict[str, Tuple[Any, Any]] = {}
                for sp in sel_by_ref[ref].get("pins") or []:
                    if isinstance(sp, dict) and "n" in sp:
                        sel_rel[str(sp["n"])] = (sp.get("x"), sp.get("y"))
                if set(sel_rel) != set(rel):
                    errors.append(f"{cw} ({ref}): pin set differs from selection: {sorted(set(sel_rel) ^ set(rel))}")
                else:
                    for n, (sx, sy) in sel_rel.items():
                        px, py = rel[n]
                        if float(sx) != float(px) or float(sy) != float(py):
                            errors.append(f"{cw} ({ref}.{n}): relative pin ({px},{py}) != selection ({sx},{sy})")

            bbox = _parse_bbox(sel_by_ref.get(ref, {}).get("bbox")) if ref in sel_by_ref else None
            if bbox is not None:
                for bx, by in ((bbox[0], bbox[1]), (bbox[0], bbox[3]), (bbox[2], bbox[1]), (bbox[2], bbox[3])):
                    rx, ry = rotate_offset(bx, by, rot)
                    xs.append(rx)
                    ys.append(ry)
            if xs:
                mnx, mxx, mny, mxy = min(xs), max(xs), min(ys), max(ys)
            else:
                mnx = mny = -2 * grid
                mxx = mxy = 2 * grid
            rect = (x + mnx, y + mny, x + mxx, y + mxy)
            comp_rects[ref] = rect
            if box is not None and (rect[0] < box[0] or rect[1] < box[1] or rect[2] > box[2] or rect[3] > box[3]):
                errors.append(f"{cw} ({ref}): footprint {list(rect)} outside box {box}")

        ref_list = list(comp_rects)
        for i in range(len(ref_list)):
            for j in range(i + 1, len(ref_list)):
                a, b = comp_rects[ref_list[i]], comp_rects[ref_list[j]]
                if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                    errors.append(
                        f"{where}: component footprints overlap: {ref_list[i]} {list(a)} vs {ref_list[j]} {list(b)}"
                    )

        # ---- nets ----------------------------------------------------------
        nets = cl.get("nets")
        if not isinstance(nets, list):
            errors.append(f"{where}.nets: must be a list")
            nets = []
        net_members: Dict[str, List[Tuple[str, str]]] = {}
        pin_net: Dict[Tuple[str, str], str] = {}
        for ni, net in enumerate(nets):
            nw = f"{where}.nets[{ni}]"
            if not isinstance(net, dict):
                errors.append(f"{nw}: must be an object")
                continue
            name = net.get("name")
            if not isinstance(name, str) or not name:
                errors.append(f"{nw}.name: must be a non-empty string")
                continue
            if name in net_members:
                errors.append(f"{nw}: duplicate net name {name!r}")
                continue
            mem = net.get("members")
            if not isinstance(mem, list) or not mem:
                errors.append(f"{nw}.members: must be a non-empty list")
                net_members[name] = []
                continue
            lst: List[Tuple[str, str]] = []
            for m in mem:
                if not isinstance(m, str) or "." not in m:
                    errors.append(f"{nw}: bad member {m!r}")
                    continue
                ref, pn = m.rsplit(".", 1)
                if (ref, pn) not in pin_abs:
                    errors.append(f"{nw}: member {m!r} not in cluster components/pins")
                    continue
                if (ref, pn) in pin_net:
                    errors.append(f"{nw}: pin {m} already in net {pin_net[(ref, pn)]!r}")
                    continue
                pin_net[(ref, pn)] = name
                lst.append((ref, pn))
            net_members[name] = lst

        # ---- wires ---------------------------------------------------------
        wires = cl.get("wires")
        if not isinstance(wires, list):
            errors.append(f"{where}.wires: must be a list")
            wires = []
        wire_by_net: Dict[str, dict] = {}
        wire_cells: Dict[str, Set[Cell]] = {}
        wire_endpoints: Dict[str, Dict[Cell, int]] = {}
        wire_through: Dict[str, Dict[Cell, str]] = {}
        wire_keys: Set[str] = set()
        seg_infos: List[Tuple[Tuple[str, int, int, int], str, str]] = []  # (norm, net, where)
        seg_norm_seen: Dict[Tuple[str, int, int, int], str] = {}

        for wi, w in enumerate(wires):
            ww = f"{where}.wires[{wi}]"
            if not isinstance(w, dict):
                errors.append(f"{ww}: must be an object")
                continue
            key = w.get("key")
            if not isinstance(key, str) or not key:
                errors.append(f"{ww}.key: non-empty string required")
            elif key in wire_keys:
                errors.append(f"{ww}.key: duplicate key {key!r}")
            else:
                wire_keys.add(key)
            net = w.get("net")
            if not isinstance(net, str) or net not in net_members:
                errors.append(f"{ww}.net: {net!r} is not a net of this cluster")
                continue
            if net in wire_by_net:
                errors.append(f"{ww}: net {net!r} has more than one wire (one WIRE group per net per cluster)")
                continue
            wire_by_net[net] = w
            segs = w.get("segments")
            if not isinstance(segs, list) or not segs:
                errors.append(f"{ww}.segments: must be a non-empty list")
                continue
            cells: Set[Cell] = set()
            ends: Dict[Cell, int] = {}
            through_orient: Dict[Cell, str] = {}
            for si, s in enumerate(segs):
                sw = f"{ww}.segments[{si}]"
                if not isinstance(s, (list, tuple)) or len(s) != 4 or not all(_is_num(v) for v in s):
                    errors.append(f"{sw}: must be [x1,y1,x2,y2]")
                    continue
                x1, y1, x2, y2 = (float(v) for v in s)
                if not all(on_grid(v) for v in (x1, y1, x2, y2)):
                    errors.append(f"{sw}: endpoints off the {grid}-unit grid: {list(s)}")
                if x1 == x2 and y1 == y2:
                    errors.append(f"{sw}: zero-length segment")
                    continue
                if x1 != x2 and y1 != y2:
                    errors.append(f"{sw}: diagonal segment {list(s)}")
                    continue
                if x1 == x2:
                    ylo, yhi = sorted((y1, y2))
                    for yy in range(int(ylo), int(yhi) + 1, grid):
                        cells.add((int(x1) // grid, yy // grid))
                    for yy in range(int(ylo) + grid, int(yhi), grid):
                        through_orient[(int(x1) // grid, yy // grid)] = "V"
                    norm = ("V", int(x1), int(ylo), int(yhi))
                    ep_pts = [(int(x1), int(ylo)), (int(x1), int(yhi))]
                else:
                    xlo, xhi = sorted((x1, x2))
                    for xx in range(int(xlo), int(xhi) + 1, grid):
                        cells.add((xx // grid, int(y1) // grid))
                    for xx in range(int(xlo) + grid, int(xhi), grid):
                        through_orient[(xx // grid, int(y1) // grid)] = "H"
                    norm = ("H", int(y1), int(xlo), int(xhi))
                    ep_pts = [(int(xlo), int(y1)), (int(xhi), int(y1))]
                for ep in ep_pts:
                    c = (ep[0] // grid, ep[1] // grid)
                    ends[c] = ends.get(c, 0) + 1
                    if not inside_box(ep[0], ep[1]):
                        errors.append(f"{sw}: endpoint {ep} outside box margin")
                if norm in seg_norm_seen:
                    errors.append(f"{sw}: duplicate segment {list(norm)} (also {seg_norm_seen[norm]})")
                else:
                    seg_norm_seen[norm] = sw
                seg_infos.append((norm, net, sw))

            wire_cells[net] = cells
            wire_endpoints[net] = ends
            wire_through[net] = {c: o for c, o in through_orient.items() if c not in ends}

            expected = {
                (int(round(pin_abs[(ref, pn)][0])) // grid, int(round(pin_abs[(ref, pn)][1])) // grid)
                for ref, pn in net_members.get(net, [])
            }
            missing = expected - cells
            if missing:
                errors.append(
                    f"{ww} (net {net}): wire does not reach member pins "
                    f"{sorted((c[0] * grid, c[1] * grid) for c in missing)}"
                )
            # every member pin must be a segment endpoint (chain through pins)
            for c in sorted(expected):
                if ends.get(c, 0) == 0:
                    errors.append(
                        f"{ww} (net {net}): member pin at ({c[0] * grid},{c[1] * grid}) is not a segment endpoint"
                    )
            if cells:
                start = next(iter(cells))
                seen = {start}
                dq = deque([start])
                while dq:
                    c = dq.popleft()
                    for dx, dy in DIRS:
                        nb = (c[0] + dx, c[1] + dy)
                        if nb in cells and nb not in seen:
                            seen.add(nb)
                            dq.append(nb)
                if len(seen) != len(cells):
                    errors.append(
                        f"{ww} (net {net}): wire is not connected ({len(seen)}/{len(cells)} cells reachable)"
                    )
                unit_edges = 0
                for s in segs:
                    if isinstance(s, (list, tuple)) and len(s) == 4 and all(_is_num(v) for v in s):
                        unit_edges += int(abs(s[2] - s[0]) + abs(s[3] - s[1])) // grid
                if len(seen) == len(cells) and unit_edges != len(cells) - 1:
                    errors.append(
                        f"{ww} (net {net}): wire is not an acyclic tree "
                        f"(vertices {len(cells)}, unit edges {unit_edges})"
                    )

        # segment-pair geometry across the whole cluster
        for i in range(len(seg_infos)):
            n1, net1, sw1 = seg_infos[i]
            o1, a1, b1, c1 = n1
            for j in range(i + 1, len(seg_infos)):
                n2, net2, sw2 = seg_infos[j]
                if n1 == n2:
                    continue
                o2, a2, b2, c2 = n2
                if o1 == o2:
                    if a1 == a2 and max(b1, b2) < min(c1, c2):
                        errors.append(
                            f"{where}: collinear overlap between {sw1} (net {net1}) and {sw2} (net {net2})"
                        )
                else:
                    if o1 == "H":
                        hx1, hx2, hy = b1, c1, a1
                        vx, vy1, vy2 = a2, b2, c2
                        hw, vw = sw1, sw2
                    else:
                        hx1, hx2, hy = b2, c2, a2
                        vx, vy1, vy2 = a1, b1, c1
                        hw, vw = sw2, sw1
                    # An endpoint of one segment landing on the interior of the other is
                    # a T-junction (short if different nets).  Interior-to-interior
                    # crossings are legal and checked separately (perpendicular only).
                    if vy1 < hy < vy2 and (vx == hx1 or vx == hx2):
                        errors.append(
                            f"{where}: T-junction at ({vx},{hy}): endpoint of {hw} lies strictly inside {vw}"
                        )
                    if hx1 < vx < hx2 and (hy == vy1 or hy == vy2):
                        errors.append(
                            f"{where}: T-junction at ({vx},{hy}): endpoint of {vw} lies strictly inside {hw}"
                        )

        for name in net_members:
            if name not in wire_by_net:
                errors.append(f"{where}: net {name!r} has no wire (one WIRE group per net per cluster)")

        net_names = list(wire_cells)
        for i in range(len(net_names)):
            for j in range(i + 1, len(net_names)):
                inter = wire_cells[net_names[i]] & wire_cells[net_names[j]]
                if not inter:
                    continue
                a, b = net_names[i], net_names[j]
                bad: List[Cell] = []
                for c in sorted(inter):
                    oa = wire_through[a].get(c)
                    ob = wire_through[b].get(c)
                    # legal crossing: interior of a straight run of each net, perpendicular
                    if oa is not None and ob is not None and oa != ob:
                        continue
                    bad.append(c)
                if bad:
                    sample = [(c[0] * grid, c[1] * grid) for c in bad[:4]]
                    errors.append(
                        f"{where}: wires of nets {a!r} and {b!r} overlap/short at {sample} "
                        f"(only perpendicular interior-to-interior crossings are allowed)"
                    )

        cell_nets: Dict[Cell, List[str]] = {}
        for net, cells in wire_cells.items():
            for c in cells:
                cell_nets.setdefault(c, []).append(net)
        for c, ns in cell_nets.items():
            if len(ns) > 2:
                errors.append(
                    f"{where}: cell ({c[0] * grid},{c[1] * grid}) is shared by {len(ns)} nets {sorted(ns)}"
                )

        for net, cells in wire_cells.items():
            for cell, (ref, pn) in pin_cells.items():
                if cell in cells and pin_net.get((ref, pn)) != net:
                    errors.append(
                        f"{where}: wire of net {net!r} passes through unrelated pin {ref}.{pn} "
                        f"at ({cell[0] * grid},{cell[1] * grid})"
                    )

        # ---- flags -----------------------------------------------------------
        flags = cl.get("flags")
        if not isinstance(flags, list):
            errors.append(f"{where}.flags: must be a list")
            flags = []
        flag_keys: Set[str] = set()
        flag_count: Dict[str, int] = {}
        flag_points: Set[Tuple[float, float]] = set()
        flag_anchors: Dict[str, List[Tuple[float, float]]] = {}
        for fi, f in enumerate(flags):
            fw = f"{where}.flags[{fi}]"
            if not isinstance(f, dict):
                errors.append(f"{fw}: must be an object")
                continue
            for req in ("key", "type", "net", "x", "y", "rot", "showName"):
                if req not in f:
                    errors.append(f"{fw}.{req}: required")
            key = f.get("key")
            if key in flag_keys:
                errors.append(f"{fw}.key: duplicate key {key!r}")
            flag_keys.add(key)
            typ = f.get("type")
            if typ not in FLAG_TYPES:
                errors.append(f"{fw}.type: must be one of {FLAG_TYPES}, got {typ!r}")
            net = f.get("net")
            if net not in net_members:
                errors.append(f"{fw}.net: {net!r} not in cluster nets")
                continue
            x, y = f.get("x"), f.get("y")
            if not on_grid(x) or not on_grid(y):
                errors.append(f"{fw}: anchor ({x!r},{y!r}) off the {grid}-unit grid")
                continue
            if f.get("rot") not in (0, 90, 180, 270) or isinstance(f.get("rot"), bool):
                errors.append(f"{fw}.rot: must be 0/90/180/270")
            if f.get("showName") is not True:
                errors.append(f"{fw}.showName: must be true")
            if not inside_box(x, y):
                errors.append(f"{fw}: anchor ({x},{y}) outside box margin")
            cell = (int(x) // grid, int(y) // grid)
            ends = wire_endpoints.get(net, {})
            if cell not in ends:
                errors.append(f"{fw}: flag anchor ({x},{y}) is not an endpoint of a wire of net {net!r}")
            else:
                strictly_inside = False
                for s in wire_by_net.get(net, {}).get("segments", []):
                    if not (isinstance(s, (list, tuple)) and len(s) == 4 and all(_is_num(v) for v in s)):
                        continue
                    x1, y1, x2, y2 = s
                    if x1 == x2 == x and min(y1, y2) < y < max(y1, y2):
                        strictly_inside = True
                    if y1 == y2 == y and min(x1, x2) < x < max(x1, x2):
                        strictly_inside = True
                if strictly_inside:
                    errors.append(f"{fw}: flag anchor ({x},{y}) lies strictly inside a segment, not at an endpoint")
            if cell in pin_cells:
                errors.append(f"{fw}: flag anchor ({x},{y}) coincides with component pin {pin_cells[cell]}")
            # L-077: the symbol body must sit on the opposite side of every vertical
            # incoming wire at the anchor (body: Power rot0 +y / rot180 -y; ground family
            # rot0 -y / rot180 +y).  A horizontal incoming wire keeps the default rot 0.
            rot_val = f.get("rot")
            if (
                isinstance(rot_val, int)
                and not isinstance(rot_val, bool)
                and rot_val in (0, 90, 180, 270)
                and typ in FLAG_TYPES
            ):
                body = flag_body_direction(typ, rot_val)
                ax, ay = float(x), float(y)
                for s in wire_by_net.get(net, {}).get("segments", []):
                    if not (isinstance(s, (list, tuple)) and len(s) == 4 and all(_is_num(v) for v in s)):
                        continue
                    x1, y1, x2, y2 = (float(v) for v in s)
                    if x1 == ax and y1 == ay:
                        px, py = x2, y2
                    elif x2 == ax and y2 == ay:
                        px, py = x1, y1
                    else:
                        continue
                    if px == ax and py != ay:
                        wire_side = 1 if py > ay else -1
                        if body is not None and body == wire_side:
                            errors.append(
                                f"{fw}: netflag {typ} rot {rot_val} at ({x},{y}) has its body on the same "
                                f"side as the vertical incoming wire from ({int(px)},{int(py)}) "
                                f"(AGENTS 15/19-10); flip to rot{180 - rot_val} so the body faces away "
                                f"from the wire"
                            )
                    elif py == ay and px != ax:
                        if rot_val != 0:
                            errors.append(
                                f"{fw}: horizontal incoming wire at ({x},{y}) requires netflag rot 0 "
                                f"(upright body perpendicular to the wire, AGENTS 15), got rot {rot_val}"
                            )
            flag_count[net] = flag_count.get(net, 0) + 1
            flag_points.add((x, y))
            flag_anchors.setdefault(net, []).append((x, y))
            expected_type = net_kind(net)
            if expected_type in FLAG_TYPES:
                if typ != expected_type:
                    errors.append(f"{fw}.type: {typ!r} != expected {expected_type!r} for net {net!r}")
            else:
                errors.append(f"{fw}: net {net!r} is not a power/ground net (use a Name label instead)")

        # ---- labels ----------------------------------------------------------
        labels = cl.get("labels")
        if not isinstance(labels, list):
            errors.append(f"{where}.labels: must be a list")
            labels = []
        label_points: Set[Tuple[float, float]] = set()
        for li, lb in enumerate(labels):
            lw = f"{where}.labels[{li}]"
            if not isinstance(lb, dict):
                errors.append(f"{lw}: must be an object")
                continue
            for req in ("net", "x", "y", "rot"):
                if req not in lb:
                    errors.append(f"{lw}.{req}: required")
            net = lb.get("net")
            if net not in net_members:
                errors.append(f"{lw}.net: {net!r} not in cluster nets")
                continue
            x, y = lb.get("x"), lb.get("y")
            if not on_grid(x) or not on_grid(y):
                errors.append(f"{lw}: ({x!r},{y!r}) off the {grid}-unit grid")
                continue
            if lb.get("rot") not in (0, 90, 180, 270) or isinstance(lb.get("rot"), bool):
                errors.append(f"{lw}.rot: must be 0/90/180/270")
            if not inside_box(x, y):
                errors.append(f"{lw}: ({x},{y}) outside box margin")
            if (x, y) in label_points:
                errors.append(f"{lw}: two labels share coordinates ({x},{y})")
            label_points.add((x, y))
            if (int(x) // grid, int(y) // grid) in pin_cells:
                errors.append(f"{lw}: label coincides with component pin {pin_cells[(int(x) // grid, int(y) // grid)]}")
            if (x, y) in flag_points:
                errors.append(f"{lw}: label coincides with a netflag anchor ({x},{y})")
            if net_kind(net) in FLAG_TYPES:
                errors.append(f"{lw}: special net {net!r} must use a netflag, not a plain Name label")
            on_wire = False
            for s in wire_by_net.get(net, {}).get("segments", []):
                if not (isinstance(s, (list, tuple)) and len(s) == 4 and all(_is_num(v) for v in s)):
                    continue
                x1, y1, x2, y2 = s
                if y1 == y2 == y and min(x1, x2) <= x <= max(x1, x2):
                    on_wire = True
                if x1 == x2 == x and min(y1, y2) <= y <= max(y1, y2):
                    on_wire = True
            if not on_wire:
                errors.append(f"{lw}: label ({x},{y}) does not lie on a wire of net {net!r}")

        for name in net_members:
            expected_type = net_kind(name)
            cnt = flag_count.get(name, 0)
            if expected_type in FLAG_TYPES:
                if cnt != 1:
                    errors.append(f"{where}: special net {name!r} needs exactly one netflag, found {cnt}")
            elif cnt != 0:
                errors.append(f"{where}: signal net {name!r} must not have a netflag")

        # L-077: a WIRE group with exactly one component pin and one netflag must be a
        # single straight, orthogonal segment of length >= 20 between pin and flag.
        for net, anchors in flag_anchors.items():
            members = net_members.get(net, [])
            if len(members) != 1 or len(anchors) != 1:
                continue
            ref, pn = members[0]
            px, py = pin_abs[(ref, pn)]
            fx, fy = anchors[0]
            w = wire_by_net.get(net)
            if not isinstance(w, dict):
                continue
            segs = w.get("segments") or []
            if len(segs) != 1:
                errors.append(
                    f"{where}: single-pin net {net!r} with one netflag at ({fx},{fy}) must be a single "
                    f"straight segment (AGENTS 15/19-11), got {len(segs)} segments"
                )
                continue
            s = segs[0]
            if not (isinstance(s, (list, tuple)) and len(s) == 4 and all(_is_num(v) for v in s)):
                continue
            sx1, sy1, sx2, sy2 = (float(v) for v in s)
            if not (sx1 == sx2 or sy1 == sy2):
                errors.append(
                    f"{where}: single-pin net {net!r} with one netflag is not an orthogonal straight "
                    f"segment: {list(s)} (AGENTS 15/19-11)"
                )
                continue
            ends_set = {(sx1, sy1), (sx2, sy2)}
            pin_pt = (float(px), float(py))
            flag_pt = (float(fx), float(fy))
            if ends_set != {pin_pt, flag_pt}:
                errors.append(
                    f"{where}: single-pin net {net!r} with one netflag must run exactly from pin "
                    f"{ref}.{pn} {pin_pt} to flag {flag_pt} (AGENTS 15/19-11), got endpoints "
                    f"{sorted(ends_set)}"
                )
            if not (px == fx or py == fy):
                errors.append(
                    f"{where}: single-pin flag net {net!r} wire must be aligned with its pin "
                    f"(same x or same y): pin {ref}.{pn} ({px},{py}) vs flag ({fx},{fy})"
                )
            length = abs(sx2 - sx1) + abs(sy2 - sy1)
            if length < 20:
                errors.append(
                    f"{where}: single-pin flag net {net!r} stub is too short ({length:g} < 20) "
                    f"(AGENTS 15/19-11)"
                )

    return errors


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _load_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def plan_from_files(
    selection_path: str,
    connections_path: Optional[str] = None,
    *,
    grid: int = GRID,
    origin: Tuple[int, int] = (0, 0),
) -> dict:
    selection = _load_json(selection_path)
    connections = _load_json(connections_path) if connections_path else None
    return plan(selection, connections, grid=grid, origin=origin)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "T3 selection -> wiring plan: place selection components per cluster on a 5-unit "
            "grid and route orthogonal WIRE trees with netflags/labels. Offline only."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--selection", required=True, help="lceda-selection-v1 JSON file")
    parser.add_argument(
        "--connections",
        default=None,
        help="optional nets file ({nets:[{name,members}]}, bare list, or {name:[members]}); replaces selection.nets",
    )
    parser.add_argument("--out", default=None, help="output wiring-plan JSON path (default: stdout)")
    parser.add_argument("--grid", type=int, default=GRID, help=f"grid unit (default {GRID})")
    parser.add_argument(
        "--origin",
        default="0,0",
        help="cluster-local origin x,y for every cluster box (default 0,0)",
    )
    parser.add_argument("--indent", type=int, default=2, help="JSON indent (default 2)")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit with code 1 when unresolved[] is non-empty",
    )
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="skip the built-in plan validation (not recommended)",
    )
    args = parser.parse_args(argv)

    try:
        ox, oy = (int(v.strip()) for v in str(args.origin).split(","))
        origin = (ox, oy)
    except Exception:
        print(f"error: --origin must be 'x,y' integers, got {args.origin!r}", file=sys.stderr)
        return 2

    try:
        result = plan_from_files(args.selection, args.connections, grid=args.grid, origin=origin)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not args.no_validate:
        try:
            selection = _load_json(args.selection)
        except Exception:
            selection = None
        errors = validate_plan(result, selection=selection, grid=args.grid)
        if errors:
            print(f"internal validation failed ({len(errors)} error(s)):", file=sys.stderr)
            for e in errors:
                print(f"  - {e}", file=sys.stderr)
            return 1

    text = json.dumps(result, ensure_ascii=False, indent=args.indent) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)

    summary = result.get("summary", {})
    unresolved_n = len(result.get("unresolved", []))
    print(
        f"selection_to_wiring: clusters={summary.get('clusters', 0)} "
        f"components={summary.get('components', 0)} wired_nets={summary.get('wired_nets', 0)} "
        f"wires={summary.get('wires', 0)} segments={summary.get('segments', 0)} "
        f"flags={summary.get('flags', 0)} labels={summary.get('labels', 0)} "
        f"unresolved={unresolved_n}",
        file=sys.stderr,
    )
    if args.strict and unresolved_n:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
