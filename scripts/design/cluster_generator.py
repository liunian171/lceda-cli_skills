#!/usr/bin/env python3
"""lceda-cluster-spec-v1 簇规格 -> 可 review 的单簇 EDA apply JS（T5，2026-12-20）。

用法:
  python scripts/design/cluster_generator.py \\
      --spec examples/generator/simple-cluster.json \\
      --out examples/generator/simple-cluster.src.js \\
      [--compose examples/generator/simple-cluster.js] \\
      [--compose-script scripts/lib/compose_code_file.py] \\
      [--template scripts/templates/cluster-apply.src.js]

本工具只做离线生成：不调用 EDA API、不连接 lceda-pro、不修改任何 EDA 工程。
产物是写操作脚本（CREATE 路径会 add 器件 / create 导线 / createNetFlag / Attribute.modify / save），
运行前必须人工 review 并 snapshot；目标页已有本簇 ref 时脚本自动进入 KEEP 只读校验，不重复创建。

生成流程:
  1. 读 spec JSON -> 规范化 + 静态校验（与 scripts/templates/cluster-apply.src.js 里的
     __lcedaPreflight 运行时断言同一套规则；errors 非空则不写任何输出文件、退出码 1）。
  2. 取 scripts/templates/cluster-apply.src.js，把 preflight 的 `// @@include` 路径改写成
     相对输出文件可解析的路径（compose_code_file.py 相对 .src.js 所在目录解析 include）。
  3. 把 `const SPEC = /*__CLUSTER_SPEC__*/null;` 的占位符替换为规范化 SPEC JSON，
     前面加生成头（簇 id/name、源 spec、sha256、计数、运行/验收提示）。
  4. 可选 --compose：调用 scripts/lib/compose_code_file.py 把 preflight 内联成单文件 .js。

输入（lceda-cluster-spec-v1，见 schemas/cluster-spec.schema.json）:
  schema/id/name/page/pageName/box/components/nets/wires/flags/labels；
  可选 projectId/pageUuid/schematicName/title/notes/margin。
  - components[].pins 是【未旋转的符号库偏移】（与 selection.pins / probeD 相同；schema 定义），
    世界引脚 = 器件锚点 (x,y) + R_ccw(rotation)·(pin.x,pin.y)；生成器换算为 worldPins 写入 SPEC，
    运行时用 worldPins 做 preflight 与回读核对（运行时不再旋转）。
  - nets[] 为 {name, members:["REF.pin",...]}；生成器校验成员存在且同一引脚不属两网。
  - wires[] 每项是一条连通无环树；生成器校验 5 栅格/正交/非零/无重复段/组内 T 接必须拆段/
    组间不重叠不接触。运行时每组只调用一次 sch_PrimitiveWire.create(完整 segments, net)。
   - flags[].showName 显式布尔；缺省时 Power 默认 true、其余默认 false 并给出 warning。
   - labels[] 指定导线组 Name 的最终锚点；wire 组可选 labelAt/showName（schema 可选字段）也支持。
   - 框内留白默认 margin=20（可用 spec.margin 覆盖）；越框是 error。
   - lcsc 为 null/缺失时生成失败（MISSING_LCSC）：第一版 CREATE 只走 lib_Device.getByLcscIds(lcsc)。
  - L-077 扩展（全部可选，缺省与旧版行为兼容）：
    - ncPins: ["REF.pin", ...] 显式 NC 引脚；规范化 SPEC 保留 ncPins，并派生 netMembers
      ({net: [REF.pin,...]}) 供模板的静态 preflight 使用；NC 脚不得入网/落在导线端点/线段上。
    - components[].internalConnectedPins: [["1","2"],["3","4"]] 内部短接组；每组至多一个脚入网，
      其余脚必须列入 ncPins；同一导线组不得接触同组两个脚。
    - wires[].note: 多段导线组的理由/拓扑证据；单脚—单 flag 组若有折线或长度 <20 直接报错
      （FLAG_UNNECESSARY_DOGLEG / FLAG_STUB_TOO_SHORT）；其他多段树缺 note 只给 warning。
    - 新增静态断言（与 scripts/lib/preflight.js 同名规则）：FLAG_BODY_OVERLAPS_WIRE、
      SAME_COMPONENT_PIN_SHORT、CAP_NOT_VERTICAL / CAP_POLARITY_REVERSED、
      NC_PIN_IN_NET / NC_PIN_ON_WIRE / NC_UNKNOWN_PIN / NC_PIN_DUPLICATE / NC_PIN_FORMAT、
      INTERNAL_SHORT_MULTIPLE_CONNECTED / INTERNAL_SHORT_PIN_NOT_NC /
      INTERNAL_SHORT_SAME_WIRE_GROUP / INTERNAL_SHORT_UNKNOWN_PIN / INTERNAL_SHORT_BAD_META。
      （NC 重复码在 JS/Python 统一为 NC_PIN_DUPLICATE。）
    - 模板 CREATE 在 add 器件 + 引脚回读校验后逐个调用 eda.sch_SourcePin.setNoConnect
      （primitiveId=器件 id，pinId=引脚 primitiveId，实测已是 "<compId>-<pinSuffix>" 全串），
      等待后回读 noConnected；KEEP 只读核对；NC 脚不建线、不计入 nets。

退出码: 0 = 生成成功（含 --compose 成功）；1 = 规格/模板/compose 失败；2 = CLI 用法错误。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

SCHEMA = "lceda-cluster-spec-v1"
FLAG_TYPES = ("Power", "Ground", "AnalogGround", "ProtectGround")
GRID = 5
EPS = 1e-6
DEFAULT_MARGIN = 20
PLACEHOLDER = "/*__CLUSTER_SPEC__*/null"
INCLUDE_RE = re.compile(r"^\s*//\s*@@include\s+(.+?)\s*$")

SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
DEFAULT_TEMPLATE = REPO_ROOT / "scripts" / "templates" / "cluster-apply.src.js"
DEFAULT_COMPOSE = REPO_ROOT / "scripts" / "lib" / "compose_code_file.py"
PREFLIGHT_PATH = REPO_ROOT / "scripts" / "lib" / "preflight.js"


# --------------------------------------------------------------------------- #
# 数值 / 几何小工具（与 scripts/lib/preflight.js 同口径）
# --------------------------------------------------------------------------- #
def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _clean_num(v):
    """JSON 输出整洁：整数值的 float 收敛成 int（不改数值）。"""
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def _on_grid(v, grid: int = GRID) -> bool:
    return abs(float(v) / grid - round(float(v) / grid)) < EPS


def _norm_rot(v, default=0):
    """返回 0/90/180/270；非法返回 None。"""
    if v is None:
        return default
    if not _is_num(v):
        return None
    iv = int(round(float(v)))
    if abs(float(v) - iv) > EPS:
        return None
    r = iv % 360
    return r if r in (0, 90, 180, 270) else None


def _point_on_segment(px, py, seg) -> bool:
    x1, y1, x2, y2 = (float(v) for v in seg)
    px, py = float(px), float(py)
    dx, dy = x2 - x1, y2 - y1
    cross = (px - x1) * dy - (py - y1) * dx
    if abs(cross) > EPS:
        return False
    return (min(x1, x2) - EPS <= px <= max(x1, x2) + EPS
            and min(y1, y2) - EPS <= py <= max(y1, y2) + EPS)


def _strictly_inside(px, py, seg) -> bool:
    if not _point_on_segment(px, py, seg):
        return False
    x1, y1, x2, y2 = (float(v) for v in seg)
    return not ((abs(float(px) - x1) < EPS and abs(float(py) - y1) < EPS)
                or (abs(float(px) - x2) < EPS and abs(float(py) - y2) < EPS))


def _collinear_overlap(a, b) -> bool:
    ax1, ax2 = sorted((float(a[0]), float(a[2])))
    ay1, ay2 = sorted((float(a[1]), float(a[3])))
    bx1, bx2 = sorted((float(b[0]), float(b[2])))
    by1, by2 = sorted((float(b[1]), float(b[3])))
    a_h = abs(float(a[1]) - float(a[3])) < EPS
    b_h = abs(float(b[1]) - float(b[3])) < EPS
    if a_h and b_h:
        return abs(float(a[1]) - float(b[1])) < EPS and min(ax2, bx2) - max(ax1, bx1) > EPS
    a_v = abs(float(a[0]) - float(a[2])) < EPS
    b_v = abs(float(b[0]) - float(b[2])) < EPS
    if a_v and b_v:
        return abs(float(a[0]) - float(b[0])) < EPS and min(ay2, by2) - max(ay1, by1) > EPS
    return False


def _infer_kind(ref: str, part_key: str, raw_kind=None):
    """朝向规则（AGENTS 18）用：cap 竖直、resistor/diode/led 横向。"""
    if isinstance(raw_kind, str) and raw_kind.strip():
        return raw_kind.strip().lower()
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
    if first in ("C", "CAP"):
        return "cap"
    if first in ("R", "RES", "RESISTOR"):
        return "resistor"
    if first in ("D", "DIODE"):
        return "diode"
    return None


def _rotate_ccw(dx, dy, rotation):
    """符号库未旋转偏移 -> 放置后的世界偏移（R(90)(x,y)=(-y,x)，R(180)=(-x,-y)，R(270)=(y,-x)）。"""
    r = int(rotation) % 360
    if r == 90:
        return -dy, dx
    if r == 180:
        return -dx, -dy
    if r == 270:
        return dy, -dx
    return dx, dy


def _flag_body_dir(flag_type, rotation):
    """L-077 本体半平面方向：Power rot0 +y；Ground 类 rot0 -y；按 R_ccw(rotation) 旋转。"""
    bx, by = (0.0, 1.0) if flag_type == "Power" else (0.0, -1.0)
    r = int(rotation or 0) % 360
    if r == 90:
        return -by, bx
    if r == 180:
        return -bx, -by
    if r == 270:
        return by, -bx
    return bx, by


def _is_ground_net(name, explicit_ground=None):
    """GND/地类网络判定：显式 ground 类型/地类 flag 网络，或名字含 GND/VSS/GROUND/EARTH。"""
    s = str(name or "").upper()
    if explicit_ground and name in explicit_ground:
        return True
    return any(tok in s for tok in ("GND", "VSS", "GROUND", "EARTH"))


# --------------------------------------------------------------------------- #
# 规范化 + 静态校验
# --------------------------------------------------------------------------- #
def normalize_and_validate(raw):
    """返回 (normalized_spec, errors, warnings)。errors 非空时 normalized_spec 仍尽量返回。"""
    errors: list[dict] = []
    warnings: list[dict] = []

    def err(rule, msg, detail=None):
        item = {"rule": rule, "msg": msg}
        if detail is not None:
            item["detail"] = detail
        errors.append(item)

    def warn(rule, msg, detail=None):
        item = {"rule": rule, "msg": msg}
        if detail is not None:
            item["detail"] = detail
        warnings.append(item)

    if not isinstance(raw, dict):
        err("BAD_SPEC", "cluster spec must be a JSON object")
        return None, errors, warnings

    # ---- schema / id / name ----
    if raw.get("schema") != SCHEMA:
        err("BAD_SCHEMA", f"spec.schema must be '{SCHEMA}', got {raw.get('schema')!r}")

    cid = raw.get("id")
    if isinstance(cid, bool) or not isinstance(cid, (str, int)):
        err("MISSING_FIELD", "spec.id must be a non-empty string or integer >= 1")
        cid = "" if cid is None else str(cid)
    elif isinstance(cid, str) and not cid.strip():
        err("MISSING_FIELD", "spec.id must be a non-empty string or integer >= 1")
    elif isinstance(cid, int) and cid < 1:
        err("BAD_FIELD", "spec.id integer must be >= 1")

    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        err("MISSING_FIELD", "spec.name must be a non-empty string")
        name = "" if name is None else str(name)
    else:
        name = name.strip()

    # ---- page / pageName / projectId / pageUuid / schematicName ----
    page = raw.get("page")
    page_valid = (isinstance(page, int) and not isinstance(page, bool) and page >= 1) or (
        isinstance(page, str) and bool(page.strip()))
    if not page_valid:
        err("MISSING_FIELD", "spec.page must be a 1-based page number (e.g. 1) or page label (e.g. 'P1')")
        page_out = page if isinstance(page, (str, int)) and not isinstance(page, bool) else None
    else:
        page_out = page.strip() if isinstance(page, str) else page

    page_name_raw = raw.get("pageName")
    if page_name_raw is None:
        if isinstance(page, int) and not isinstance(page, bool) and page >= 1:
            page_name = f"P{page}"
            warn("PAGE_NAME_DERIVED", f"spec.pageName missing; derived '{page_name}' from page={page}")
        elif isinstance(page, str) and page.strip():
            page_name = page.strip()
            warn("PAGE_NAME_DERIVED", f"spec.pageName missing; derived '{page_name}' from page")
        else:
            page_name = None
            err("MISSING_FIELD", "spec.pageName must be a non-empty string")
    elif not isinstance(page_name_raw, str) or not page_name_raw.strip():
        err("BAD_FIELD", "spec.pageName must be a non-empty string")
        page_name = None
    else:
        page_name = page_name_raw.strip()

    project_id = raw.get("projectId")
    if project_id is not None:
        if not isinstance(project_id, str) or not project_id.strip():
            err("BAD_FIELD", "spec.projectId must be a non-empty string or null")
            project_id = None
        else:
            project_id = project_id.strip()

    page_uuid = raw.get("pageUuid")
    if page_uuid is not None:
        if not isinstance(page_uuid, str) or not page_uuid.strip():
            err("BAD_FIELD", "spec.pageUuid must be a non-empty string or null")
            page_uuid = None
        else:
            page_uuid = page_uuid.strip()

    schematic_name = raw.get("schematicName")
    if schematic_name is None:
        schematic_name = "Schematic1"
    elif not isinstance(schematic_name, str) or not schematic_name.strip():
        err("BAD_FIELD", "spec.schematicName must be a non-empty string or null")
        schematic_name = "Schematic1"
    else:
        schematic_name = schematic_name.strip()

    # ---- box / margin ----
    box_raw = raw.get("box")
    box = None
    if isinstance(box_raw, (list, tuple)) and len(box_raw) == 4 and all(_is_num(v) for v in box_raw):
        box = {"x1": _clean_num(box_raw[0]), "y1": _clean_num(box_raw[1]),
               "x2": _clean_num(box_raw[2]), "y2": _clean_num(box_raw[3])}
    elif isinstance(box_raw, dict) and all(_is_num(box_raw.get(k)) for k in ("x1", "y1", "x2", "y2")):
        box = {k: _clean_num(box_raw[k]) for k in ("x1", "y1", "x2", "y2")}
    else:
        err("MISSING_FIELD", "spec.box must be [x1,y1,x2,y2] or {x1,y1,x2,y2} with finite numbers")
    if box is not None and (box["x2"] <= box["x1"] or box["y2"] <= box["y1"]):
        err("BAD_BOX", f"spec.box requires x2>x1 and y2>y1, got {box}")
        box = None

    margin_raw = raw.get("margin")
    if margin_raw is None and isinstance(box_raw, dict):
        margin_raw = box_raw.get("margin")
    if margin_raw is None:
        margin = DEFAULT_MARGIN
    elif not _is_num(margin_raw) or margin_raw < 0:
        err("BAD_FIELD", "spec.margin must be a non-negative number")
        margin = DEFAULT_MARGIN
    else:
        margin = _clean_num(margin_raw)

    # ---- components ----
    components: list[dict] = []
    comp_by_ref: dict[str, dict] = {}
    seen_refs: set[str] = set()

    def norm_pins(raw_pins, ref):
        pins: list[dict] = []
        if raw_pins is None:
            err("MISSING_FIELD", f"component {ref}: pins array is required")
            return pins
        items: list[dict] = []
        if isinstance(raw_pins, dict):
            for k, v in raw_pins.items():
                if isinstance(v, dict):
                    items.append({"n": v.get("n", v.get("pin", k)), "x": v.get("x"), "y": v.get("y")})
                elif isinstance(v, (list, tuple)) and len(v) == 2:
                    items.append({"n": k, "x": v[0], "y": v[1]})
                else:
                    err("BAD_FIELD", f"component {ref}: pin {k} must be {{n,x,y}} or [x,y]")
        elif isinstance(raw_pins, list):
            for j, p in enumerate(raw_pins):
                if isinstance(p, dict):
                    items.append({"n": p.get("n", p.get("pin", p.get("pinNumber", p.get("number")))),
                                  "x": p.get("x"), "y": p.get("y")})
                elif isinstance(p, (list, tuple)) and len(p) == 3:
                    items.append({"n": p[0], "x": p[1], "y": p[2]})
                else:
                    err("BAD_FIELD", f"component {ref}: pins[{j}] must be {{n,x,y}}")
        else:
            err("BAD_FIELD", f"component {ref}: pins must be an array or object")
            return pins
        seen_n: set[str] = set()
        for p in items:
            n, px, py = p.get("n"), p.get("x"), p.get("y")
            if n is None or not str(n).strip():
                err("BAD_FIELD", f"component {ref}: pin missing n")
                continue
            if not _is_num(px) or not _is_num(py):
                err("BAD_FIELD", f"component {ref}: pin {n} x,y must be finite numbers")
                continue
            n = str(n).strip()
            if n in seen_n:
                err("DUPLICATE_PIN_NUMBER", f"component {ref}: duplicate pin number {n}")
                continue
            seen_n.add(n)
            pins.append({"n": n, "x": _clean_num(px), "y": _clean_num(py)})
        return pins

    raw_comps = raw.get("components")
    if not isinstance(raw_comps, list) or not raw_comps:
        err("MISSING_FIELD", "spec.components must be a non-empty array")
        raw_comps = []
    for i, rc in enumerate(raw_comps):
        if not isinstance(rc, dict):
            err("BAD_FIELD", f"components[{i}] must be an object")
            continue
        ref_raw = rc.get("ref")
        if not isinstance(ref_raw, str) or not ref_raw.strip():
            err("MISSING_FIELD", f"components[{i}].ref must be a non-empty string")
            ref = f"#{i}"
        else:
            ref = ref_raw.strip()
            if ref in seen_refs:
                err("DUPLICATE_COMPONENT_REF", f"duplicate component ref {ref}")
        seen_refs.add(ref)

        part_key = rc.get("partKey")
        if part_key is None:
            part_key = ""
        elif not isinstance(part_key, str):
            err("BAD_FIELD", f"component {ref}: partKey must be a string")
            part_key = str(part_key)

        cname = rc.get("name")
        if cname is None:
            cname = ""
        elif not isinstance(cname, str):
            err("BAD_FIELD", f"component {ref}: name must be a string")
            cname = str(cname)

        lcsc = rc.get("lcsc")
        if lcsc is not None and not isinstance(lcsc, str):
            err("BAD_FIELD", f"component {ref}: lcsc must be a string or null")
            lcsc = None
        if isinstance(lcsc, str):
            lcsc = lcsc.strip() or None
        if not lcsc:
            err("MISSING_LCSC", f"component {ref}: lcsc is required for CREATE via lib_Device.getByLcscIds (schema allows null, generator cannot create without LCSC)")
        elif lcsc.upper().startswith("C000000"):
            warn("PLACEHOLDER_LCSC", f"component {ref}: lcsc {lcsc} looks like a placeholder; lib_Device.getByLcscIds will likely return null at runtime (DEVICE_NOT_FOUND aborts before create)")

        x, y = rc.get("x"), rc.get("y")
        if not _is_num(x) or not _is_num(y):
            err("BAD_NUMBER", f"component {ref}: x,y must be finite numbers")
            x = 0 if not _is_num(x) else x
            y = 0 if not _is_num(y) else y
        else:
            if not _on_grid(x) or not _on_grid(y):
                err("OFF_GRID", f"component {ref} anchor ({x},{y}) not on {GRID} grid")
            if abs(float(x) / 10 - round(float(x) / 10)) > EPS or abs(float(y) / 10 - round(float(y) / 10)) > EPS:
                warn("COMPONENT_CENTER_NOT_10_GRID", f"component {ref} anchor ({x},{y}) not on 10 grid (P58 recommends 10-grid centers)")

        rotation_raw = rc.get("rotation", 0)
        rotation = _norm_rot(rotation_raw, default=None)
        if rotation is None:
            err("INVALID_ROTATION", f"component {ref}: rotation {rotation_raw!r} not in 0/90/180/270")
            rotation = 0

        kind = _infer_kind(ref, part_key, rc.get("kind"))
        pins = norm_pins(rc.get("pins"), ref)
        # L-077: optional internal-short metadata (e.g. 4-pin tact switch: [["1","2"],["3","4"]]).
        raw_icp = rc.get("internalConnectedPins")
        internal_groups: list[list[str]] = []
        if raw_icp is None:
            internal_groups = []
        elif not isinstance(raw_icp, (list, tuple)):
            err("INTERNAL_SHORT_BAD_META", f"component {ref}: internalConnectedPins must be an array of pin groups")
        else:
            known_pin_names = {p["n"] for p in pins}
            seen_icp: set[str] = set()
            for gi, raw_group in enumerate(raw_icp):
                if not isinstance(raw_group, (list, tuple)) or len(raw_group) < 2:
                    err("INTERNAL_SHORT_BAD_META", f"component {ref}: internalConnectedPins[{gi}] must be an array of at least 2 pin numbers", raw_group)
                    continue
                grp: list[str] = []
                bad = False
                for raw_p in raw_group:
                    if raw_p is None or isinstance(raw_p, bool) or not str(raw_p).strip():
                        err("INTERNAL_SHORT_BAD_META", f"component {ref}: internalConnectedPins[{gi}] has an empty/invalid pin number")
                        bad = True
                        continue
                    pn = str(raw_p).strip()
                    if pn in grp or pn in seen_icp:
                        err("INTERNAL_SHORT_BAD_META", f"component {ref}: pin {pn} appears more than once in internalConnectedPins", {"pin": pn})
                        bad = True
                        continue
                    if pn not in known_pin_names:
                        err("INTERNAL_SHORT_UNKNOWN_PIN", f"component {ref}: internalConnectedPins references unknown pin {pn}", {"ref": ref, "pin": pn})
                        bad = True
                        continue
                    grp.append(pn)
                if bad or len(grp) < 2:
                    if not bad:
                        err("INTERNAL_SHORT_BAD_META", f"component {ref}: internalConnectedPins[{gi}] must list at least 2 distinct known pins")
                    continue
                for pn in grp:
                    seen_icp.add(pn)
                internal_groups.append(grp)
        world_pins = []
        for p in pins:
            rdx, rdy = _rotate_ccw(float(p["x"]), float(p["y"]), rotation)
            world_pins.append({"n": p["n"], "x": _clean_num(float(x) + rdx), "y": _clean_num(float(y) + rdy)})
        for wp in world_pins:
            if not _on_grid(wp["x"]) or not _on_grid(wp["y"]):
                err("OFF_GRID", f"component {ref} pin {wp['n']} world ({wp['x']},{wp['y']}) not on {GRID} grid")

        comp = {
            "ref": ref,
            "partKey": part_key,
            "lcsc": lcsc,
            "name": cname,
            "x": _clean_num(x),
            "y": _clean_num(y),
            "rotation": rotation,
            "kind": kind,
            "pins": pins,
            "worldPins": world_pins,
            "internalConnectedPins": internal_groups,
        }
        components.append(comp)
        if ref not in comp_by_ref:
            comp_by_ref[ref] = comp

    # ---- nets ----
    net_names: list[str] = []
    net_members: dict[str, list] = {}
    net_type_by_name: dict[str, str] = {}
    raw_nets = raw.get("nets")
    nets_declared = raw_nets is not None
    if raw_nets is None:
        warn("NETS_DERIVED", "spec.nets missing; deriving net list from wires/flags/labels")
    elif not isinstance(raw_nets, list):
        err("BAD_FIELD", "spec.nets must be an array of {name, members}")
    else:
        for i, rn in enumerate(raw_nets):
            if isinstance(rn, str):
                nm = rn
            elif isinstance(rn, dict) and isinstance(rn.get("name"), str):
                nm = rn["name"]
                members = rn.get("members")
                if members is not None and not isinstance(members, list):
                    err("BAD_FIELD", f"nets[{i}].members must be an array of 'REF.pin'")
                    members = []
                net_members[nm.strip()] = list(members or [])
                if isinstance(rn.get("type"), str):
                    net_type_by_name[nm.strip()] = rn["type"]
            else:
                err("BAD_FIELD", f"nets[{i}] must be {{name, members}} or a string")
                continue
            nm = nm.strip()
            if not nm:
                err("BAD_FIELD", f"nets[{i}].name must be non-empty")
                continue
            if nm not in net_names:
                net_names.append(nm)

    # 成员校验：必须指向本簇 component.pin，同一引脚只能属于一个 net
    pin_owner: dict[tuple[str, str], str] = {}
    for nm, members in net_members.items():
        for m in members:
            if not isinstance(m, str) or "." not in m:
                err("BAD_NET_MEMBER", f"net {nm}: member {m!r} must be 'REF.pin'")
                continue
            ref, pin = m.split(".", 1)
            comp = comp_by_ref.get(ref)
            if comp is None:
                err("BAD_NET_MEMBER", f"net {nm}: member {m} references unknown component {ref}")
                continue
            if not any(p["n"] == pin for p in comp["pins"]):
                err("BAD_NET_MEMBER", f"net {nm}: member {m} references unknown pin {pin} on {ref}")
                continue
            owner = pin_owner.get((ref, pin))
            if owner is not None and owner != nm:
                err("NET_MEMBER_CONFLICT", f"pin {m} is in both net {owner} and net {nm}")
            else:
                pin_owner[(ref, pin)] = nm

    # ---- ncPins（L-077：显式 No-Connect 引脚，REF.pin）----
    nc_pins: list[str] = []
    raw_nc = raw.get("ncPins")
    if raw_nc is None:
        nc_pins = []
    elif not isinstance(raw_nc, list):
        err("BAD_FIELD", "spec.ncPins must be an array of 'REF.pin' strings")
    else:
        seen_nc: set[str] = set()
        for i, item in enumerate(raw_nc):
            if not isinstance(item, str) or item.count(".") != 1 or not all(part.strip() for part in item.split(".", 1)):
                err("NC_PIN_FORMAT", f"ncPins[{i}] {item!r} must be 'REF.pin'")
                continue
            ref, pin = (part.strip() for part in item.split(".", 1))
            key = f"{ref}.{pin}"
            if key in seen_nc:
                err("NC_PIN_DUPLICATE", f"ncPins lists {key} more than once")
                continue
            seen_nc.add(key)
            comp = comp_by_ref.get(ref)
            if comp is None or not any(p["n"] == pin for p in comp["pins"]):
                err("NC_UNKNOWN_PIN", f"ncPins entry {key} references unknown component pin")
                continue
            if (ref, pin) in pin_owner:
                err("NC_PIN_IN_NET", f"ncPins entry {key} is also a member of net {pin_owner[(ref, pin)]}")
            nc_pins.append(key)

    # ---- wires ----
    wires: list[dict] = []
    wire_raw_by_key: dict[str, dict] = {}
    raw_wires = raw.get("wires")
    if not isinstance(raw_wires, list):
        err("MISSING_FIELD", "spec.wires must be an array")
        raw_wires = []
    seen_wire_keys: set[str] = set()
    seen_segments: dict[tuple, str] = {}
    for i, rw in enumerate(raw_wires):
        if not isinstance(rw, dict):
            err("BAD_FIELD", f"wires[{i}] must be an object")
            continue
        key = rw.get("key")
        if not isinstance(key, str) or not key.strip():
            key = f"wire#{i}"
            warn("WIRE_KEY_DERIVED", f"wires[{i}] missing key; using '{key}'")
        else:
            key = key.strip()
        if key in seen_wire_keys:
            err("DUPLICATE_WIRE_KEY", f"duplicate wire key {key}")
        seen_wire_keys.add(key)
        wire_raw_by_key[key] = rw

        net = rw.get("net")
        if not isinstance(net, str) or not net.strip():
            err("GROUP_NET", f"wire group {key} missing net")
            net = ""
        else:
            net = net.strip()

        segs_raw = rw.get("segments")
        segs: list[list] = []
        if not isinstance(segs_raw, list) or not segs_raw:
            err("GROUP_EMPTY", f"wire group {key} has no segments")
            segs_raw = []
        for j, rs in enumerate(segs_raw):
            if isinstance(rs, dict):
                vals = [rs.get(k) for k in ("x1", "y1", "x2", "y2")]
            elif isinstance(rs, (list, tuple)) and len(rs) == 4:
                vals = list(rs)
            else:
                err("SEG_FORMAT", f"group {key} seg[{j}] must be [x1,y1,x2,y2]", rs)
                continue
            if not all(_is_num(v) for v in vals):
                err("SEG_FORMAT", f"group {key} seg[{j}] coordinates not finite", vals)
                continue
            x1, y1, x2, y2 = (_clean_num(v) for v in vals)
            if not all(_on_grid(v) for v in (x1, y1, x2, y2)):
                err("SEG_OFF_GRID", f"group {key} seg[{j}] off {GRID} grid", [x1, y1, x2, y2])
            if x1 != x2 and y1 != y2:
                err("SEG_DIAGONAL", f"group {key} seg[{j}] not orthogonal", [x1, y1, x2, y2])
            if abs(x1 - x2) < EPS and abs(y1 - y2) < EPS:
                err("SEG_ZERO_LENGTH", f"group {key} seg[{j}] zero length", [x1, y1, x2, y2])
            sk = ((min(x1, x2), min(y1, y2)), (max(x1, x2), max(y1, y2)))
            if sk in seen_segments:
                err("SEG_DUPLICATE", f"segment {list(sk)} duplicated ({seen_segments[sk]} vs {key})")
            else:
                seen_segments[sk] = key
            segs.append([x1, y1, x2, y2])
        note_raw = rw.get("note")
        note = ""
        if note_raw is not None:
            if isinstance(note_raw, str):
                note = note_raw.strip()
            else:
                err("BAD_FIELD", f"wire group {key} note must be a string")
        wire_out = {"key": key, "net": net, "segments": segs}
        if note:
            wire_out["note"] = note
        wires.append(wire_out)

    wire_by_key = {g["key"]: g for g in wires}

    # 组内树 / T 接必须拆段 / 组内重叠
    for g in wires:
        key, segs = g["key"], g["segments"]
        if not segs:
            continue
        parent: dict[tuple, tuple] = {}

        def find(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra == rb:
                return False
            parent[ra] = rb
            return True

        verts: set[tuple] = set()
        for si, s in enumerate(segs):
            a, b = (s[0], s[1]), (s[2], s[3])
            verts.add(a)
            verts.add(b)
            if not union(a, b):
                err("GROUP_CYCLE", f"group {key} seg[{si}] creates a cycle", s)
        roots = {find(v) for v in verts}
        if len(roots) > 1:
            err("GROUP_DISCONNECTED", f"group {key} has {len(roots)} disconnected components")
        for i, s in enumerate(segs):
            for j, t in enumerate(segs):
                if i == j:
                    continue
                if i < j and _collinear_overlap(s, t):
                    err("SEG_OVERLAP_IN_GROUP", f"group {key} seg[{i}] overlaps seg[{j}]", [s, t])
                for p in ((t[0], t[1]), (t[2], t[3])):
                    if _strictly_inside(p[0], p[1], s):
                        err("T_JUNCTION_NOT_SPLIT", f"group {key}: vertex ({p[0]},{p[1]}) lies inside seg[{i}] {s}; split the segment at branch points")

    # 组间冲突：新线之间不得重叠 / 端点接触（十字中段穿越不算接触）
    for i, ga in enumerate(wires):
        for j, gb in enumerate(wires):
            if i == j:
                continue
            for si, s in enumerate(ga["segments"]):
                for ti, t in enumerate(gb["segments"]):
                    if i < j and _collinear_overlap(s, t):
                        err("WIRE_OVERLAP_PLANNED", f"group {ga['key']} seg[{si}] overlaps group {gb['key']} seg[{ti}]", [s, t])
                    for p in ((s[0], s[1]), (s[2], s[3])):
                        if _point_on_segment(p[0], p[1], t):
                            err("WIRE_TOUCHES_PLANNED", f"group {ga['key']} endpoint ({p[0]},{p[1]}) touches group {gb['key']} seg[{ti}]")

    # ---- flags ----
    flags: list[dict] = []
    raw_flags = raw.get("flags")
    if raw_flags is None:
        raw_flags = []
    elif not isinstance(raw_flags, list):
        err("BAD_FIELD", "spec.flags must be an array")
        raw_flags = []
    seen_flag_keys: set[str] = set()
    for i, rf in enumerate(raw_flags):
        if not isinstance(rf, dict):
            err("BAD_FIELD", f"flags[{i}] must be an object")
            continue
        key = rf.get("key")
        if not isinstance(key, str) or not key.strip():
            key = f"flag#{i}"
            warn("FLAG_KEY_DERIVED", f"flags[{i}] missing key; using '{key}'")
        else:
            key = key.strip()
        if key in seen_flag_keys:
            err("DUPLICATE_FLAG_KEY", f"duplicate flag key {key}")
        seen_flag_keys.add(key)

        ftype = rf.get("type")
        if ftype not in FLAG_TYPES:
            err("FLAG_TYPE", f"flag {key}: unsupported type {ftype!r} (allowed: {', '.join(FLAG_TYPES)})")
            ftype = str(ftype) if ftype is not None else ""
        net = rf.get("net")
        if not isinstance(net, str) or not net.strip():
            err("FLAG_NET", f"flag {key} missing net")
            net = ""
        else:
            net = net.strip()
        x, y = rf.get("x"), rf.get("y")
        if not _is_num(x) or not _is_num(y):
            err("FLAG_OFF_GRID", f"flag {key}: x,y must be finite numbers")
            x = y = 0
        elif not _on_grid(x) or not _on_grid(y):
            err("FLAG_OFF_GRID", f"flag {key} off {GRID} grid", {"x": x, "y": y})
        rot = _norm_rot(rf.get("rot"), default=None)
        if rot is None:
            err("FLAG_ROTATION", f"flag {key} rotation {rf.get('rot')!r} not in 0/90/180/270")
            rot = 0
        show_raw = rf.get("showName")
        if show_raw is None:
            show = ftype == "Power"
            warn("FLAG_SHOWNAME_DEFAULTED", f"flag {key}: showName missing; defaulted to {show} for type {ftype}")
        elif isinstance(show_raw, bool):
            show = show_raw
        else:
            err("BAD_FIELD", f"flag {key}: showName must be a boolean")
            show = ftype == "Power"
        flags.append({"key": key, "type": ftype, "net": net, "x": _clean_num(x), "y": _clean_num(y), "rot": rot, "showName": show})

    # ---- labels（顶层 + wire.labelAt 提示） ----
    labels: list[dict] = []
    label_groups: dict[str, int] = {}
    groups_by_net: dict[str, list[str]] = {}
    for g in wires:
        groups_by_net.setdefault(g["net"], []).append(g["key"])

    raw_labels = raw.get("labels")
    if raw_labels is None:
        raw_labels = []
    elif not isinstance(raw_labels, list):
        err("BAD_FIELD", "spec.labels must be an array")
        raw_labels = []
    for i, rl in enumerate(raw_labels):
        if not isinstance(rl, dict):
            err("BAD_FIELD", f"labels[{i}] must be an object")
            continue
        net = rl.get("net", rl.get("text"))
        if not isinstance(net, str) or not net.strip():
            err("LABEL_NET", f"labels[{i}] missing net")
            net = ""
        else:
            net = net.strip()
        x, y = rl.get("x"), rl.get("y")
        if not _is_num(x) or not _is_num(y):
            err("LABEL_COORD", f"label {net or i}: x,y must be finite numbers")
            x = y = 0
        elif not _on_grid(x) or not _on_grid(y):
            err("LABEL_OFF_GRID", f"label {net} ({x},{y}) not on {GRID} grid")
        rot = _norm_rot(rl.get("rot", 0), default=0)
        if rot is None:
            err("INVALID_ROTATION", f"label {net} ({x},{y}) rot {rl.get('rot')!r} not in 0/90/180/270")
            rot = 0
        target = rl.get("wire", rl.get("group", rl.get("key")))
        wire_key = None
        if target is not None:
            target = str(target)
            if target not in wire_by_key:
                err("LABEL_UNKNOWN_WIRE", f"label {net} references unknown wire group {target}")
            elif wire_by_key[target]["net"] != net:
                err("LABEL_NET_MISMATCH", f"label {net} targets wire group {target} whose net is {wire_by_key[target]['net']}")
            else:
                wire_key = target
        else:
            cands = groups_by_net.get(net, [])
            if len(cands) == 0:
                err("LABEL_NO_GROUP", f"label {net} @({x},{y}) has no wire group with that net")
            elif len(cands) == 1:
                wire_key = cands[0]
            else:
                # 同网多组时优先按“标签点落在哪一组的线段上”消歧；仍不唯一才报错
                on = [k for k in cands if any(_point_on_segment(x, y, s) for s in wire_by_key[k]["segments"])]
                if len(on) == 1:
                    wire_key = on[0]
                else:
                    err("LABEL_AMBIGUOUS_GROUP", f"label {net} @({x},{y}) matches {len(cands)} wire groups ({cands}) and {len(on)} of them contain the label point; add \"wire\": \"<group key>\"")
        if wire_key:
            if wire_key in label_groups:
                err("LABEL_DUPLICATE_FOR_GROUP", f"wire group {wire_key} already has a label at labels[{label_groups[wire_key]}]")
            else:
                label_groups[wire_key] = i
            if not any(_point_on_segment(x, y, s) for s in wire_by_key[wire_key]["segments"]):
                warn("LABEL_OFF_WIRE", f"label {net} @({x},{y}) is not on any segment of wire group {wire_key}")
        labels.append({"net": net, "x": _clean_num(x), "y": _clean_num(y), "rot": rot, "wire": wire_key})

    # wire.showName / wire.labelAt 可选字段
    for g in wires:
        rw = wire_raw_by_key.get(g["key"], {})
        show = rw.get("showName")
        g["showName"] = show if isinstance(show, bool) else False
        la = rw.get("labelAt")
        if la is None or g["key"] in label_groups:
            continue
        if not isinstance(la, dict) or not _is_num(la.get("x")) or not _is_num(la.get("y")):
            err("BAD_FIELD", f"wire group {g['key']} labelAt must be {{x,y,rot?}}")
            continue
        lx, ly = _clean_num(la["x"]), _clean_num(la["y"])
        lrot = _norm_rot(la.get("rot", 0), default=0)
        if lrot is None:
            err("INVALID_ROTATION", f"wire group {g['key']} labelAt.rot {la.get('rot')!r} not in 0/90/180/270")
            lrot = 0
        if not _on_grid(lx) or not _on_grid(ly):
            err("LABEL_OFF_GRID", f"wire group {g['key']} labelAt ({lx},{ly}) not on {GRID} grid")
        if not any(_point_on_segment(lx, ly, s) for s in g["segments"]):
            warn("LABEL_OFF_WIRE", f"wire group {g['key']} labelAt ({lx},{ly}) is not on any of its segments")
        labels.append({"net": g["net"], "x": lx, "y": ly, "rot": lrot, "wire": g["key"]})
        label_groups[g["key"]] = len(labels) - 1

    # 网络声明校验 / 派生
    if nets_declared:
        declared = set(net_names)
        for g in wires:
            if g["net"] and g["net"] not in declared:
                err("NET_NOT_DECLARED", f"wire group {g['key']} net {g['net']!r} not declared in nets[]")
        for f in flags:
            if f["net"] and f["net"] not in declared:
                err("NET_NOT_DECLARED", f"flag {f['key']} net {f['net']!r} not declared in nets[]")
        for l in labels:
            if l["net"] and l["net"] not in declared:
                err("NET_NOT_DECLARED", f"label {l['net']!r} not declared in nets[]")
    else:
        derived: list[str] = []
        for seq in ([g["net"] for g in wires] + [f["net"] for f in flags] + [l["net"] for l in labels]):
            if seq and seq not in derived:
                derived.append(seq)
        net_names = derived

    # ---- 引脚/标签/符号 重合与锚点 ----
    pin_seen: dict[tuple, str] = {}
    for c in components:
        for p in c["worldPins"]:
            k = (p["x"], p["y"])
            label = f"{c['ref']}.{p['n']}"
            if k in pin_seen:
                err("PIN_COINCIDENT", f"PIN coincidence at ({k[0]},{k[1]})", {"a": pin_seen[k], "b": label})
            else:
                pin_seen[k] = label

    pos_seen: dict[tuple, str] = {}
    for c in components:
        k = (c["x"], c["y"])
        if k in pos_seen:
            err("COMPONENT_POSITION_COINCIDENT", f"components {pos_seen[k]} and {c['ref']} share anchor ({k[0]},{k[1]})")
        else:
            pos_seen[k] = c["ref"]

    endpoint_nets: dict[tuple, set] = {}
    for g in wires:
        for s in g["segments"]:
            for p in ((s[0], s[1]), (s[2], s[3])):
                endpoint_nets.setdefault(p, set()).add(g["net"])

    flag_seen: dict[tuple, str] = {}
    for f in flags:
        k = (f["x"], f["y"])
        if k in flag_seen:
            err("FLAG_COINCIDENT", f"flags {flag_seen[k]} and {f['key']} share anchor ({k[0]},{k[1]})")
        else:
            flag_seen[k] = f["key"]
        if k in pin_seen:
            err("FLAG_PIN_COINCIDES_COMPONENT_PIN", f"flag {f['key']} pin coincides with component pin {pin_seen[k]}", {"x": f["x"], "y": f["y"]})
        nets_here = endpoint_nets.get(k)
        if not nets_here:
            err("FLAG_NOT_ON_WIRE_ENDPOINT", f"flag {f['key']} @({k[0]},{k[1]}) not a new-wire endpoint")
        elif f["net"] not in nets_here:
            err("FLAG_NET_ENDPOINT_MISMATCH", f"flag {f['key']} net {f['net']!r} @({k[0]},{k[1]}) sits on wire endpoint(s) of net(s) {sorted(nets_here)}")

    lab_seen: dict[tuple, str] = {}
    for l in labels:
        k = (l["x"], l["y"])
        if k in lab_seen:
            err("LABEL_COINCIDENT", f"LABEL coincidence at ({k[0]},{k[1]})", {"a": lab_seen[k], "b": l["net"]})
        else:
            lab_seen[k] = l["net"]
        if k in pin_seen:
            err("LABEL_PIN_COINCIDENT", f"label {l['net']} @({k[0]},{k[1]}) coincides with pin {pin_seen[k]}")
        if k in flag_seen:
            err("LABEL_PIN_COINCIDENT", f"label {l['net']} @({k[0]},{k[1]}) coincides with netflag pin {flag_seen[k]}")

    # ---- L-077 新静态断言（与 scripts/lib/preflight.js 同名规则；errors 非空即不生成输出） ----
    world_pos_by_pin: dict[tuple[str, str], tuple] = {}
    pin_label_by_coord: dict[tuple, str] = {}
    for c in components:
        for p in c["worldPins"]:
            world_pos_by_pin[(c["ref"], p["n"])] = (p["x"], p["y"])
            pin_label_by_coord.setdefault((p["x"], p["y"]), f"{c['ref']}.{p['n']}")

    # (b) 同一器件两引脚不得由同一段导线直接相连（EDA 会丢弃这种段）
    for g in wires:
        for si, s in enumerate(g["segments"]):
            la = pin_label_by_coord.get((s[0], s[1]))
            lb = pin_label_by_coord.get((s[2], s[3]))
            if la and lb and la.split(".", 1)[0] == lb.split(".", 1)[0] and la != lb:
                err("SAME_COMPONENT_PIN_SHORT",
                    f"wire group {g['key']} seg[{si}] directly connects {la} to {lb} on the same component (EDA discards this segment)",
                    {"group": g["key"], "seg": si, "pins": [la, lb]})

    # (d) NC 引脚不得被任何导线触碰（端点或线段中段）；内部短接 canonical + 余脚必须显式 NC
    nc_set = set(nc_pins)
    for key in nc_pins:
        ref, pin = key.split(".", 1)
        pos = world_pos_by_pin.get((ref, pin))
        if pos is None:
            continue
        for g in wires:
            if any(_point_on_segment(pos[0], pos[1], s) for s in g["segments"]):
                err("NC_PIN_ON_WIRE", f"NC pin {key} @({pos[0]},{pos[1]}) is touched by wire group {g['key']}",
                    {"pin": key, "wire": g["key"]})
    for c in components:
        for grp in c.get("internalConnectedPins", []):
            ref = c["ref"]
            connected = [p for p in grp if (ref, p) in pin_owner]
            if len(connected) > 1:
                err("INTERNAL_SHORT_MULTIPLE_CONNECTED",
                    f"component {ref}: internal-short group {grp} has {len(connected)} pins in nets ({', '.join(connected)}); wire ONE representative pin and mark the others NC",
                    {"ref": ref, "group": grp, "connected": [f"{ref}.{p}" for p in connected]})
            for p in grp:
                if p not in connected and f"{ref}.{p}" not in nc_set:
                    err("INTERNAL_SHORT_PIN_NOT_NC",
                        f"component {ref}: internal-short pin {p} is neither connected nor explicitly NC (add {ref}.{p} to ncPins)",
                        {"ref": ref, "group": grp, "pin": f"{ref}.{p}"})
            for g in wires:
                hits = []
                for p in grp:
                    wp = world_pos_by_pin.get((ref, p))
                    if wp is not None and any(_point_on_segment(wp[0], wp[1], s) for s in g["segments"]):
                        hits.append(p)
                if len(hits) > 1:
                    err("INTERNAL_SHORT_SAME_WIRE_GROUP",
                        f"wire group {g['key']} touches {len(hits)} pins ({', '.join(hits)}) of internal-short group {grp} on {ref}",
                        {"ref": ref, "group": grp, "pins": hits, "wire": g["key"]})

    # (a) netflag 本体不得与锚点处同组来线同侧（压线/同侧违例：sign(Py-ay) == sign(bodyDir.y)）
    for f in flags:
        bx, by = _flag_body_dir(f["type"], f["rot"])
        ax, ay = float(f["x"]), float(f["y"])
        for g in wires:
            if f["net"] and g["net"] and f["net"] != g["net"]:
                continue
            for si, s in enumerate(g["segments"]):
                x1, y1, x2, y2 = (float(v) for v in s)
                if abs(x1 - ax) < EPS and abs(y1 - ay) < EPS:
                    px, py = x2, y2
                elif abs(x2 - ax) < EPS and abs(y2 - ay) < EPS:
                    px, py = x1, y1
                else:
                    continue
                dx, dy = px - ax, py - ay
                if abs(dx) < EPS and abs(dy) < EPS:
                    continue
                overlaps = False
                if abs(dx) < EPS:
                    if abs(by) > EPS and abs(dy) > EPS and (dy > 0) == (by > 0):
                        overlaps = True
                elif abs(dy) < EPS:
                    if abs(bx) > EPS and abs(dx) > EPS and (dx > 0) == (bx > 0):
                        overlaps = True
                if overlaps:
                    err("FLAG_BODY_OVERLAPS_WIRE",
                        f"flag {f['key']} ({f['type']} rot{f['rot']}) body overlaps incoming wire of group {g['key']} seg[{si}] at ({f['x']},{f['y']})",
                        {"flag": f["key"], "type": f["type"], "rot": f["rot"], "anchor": {"x": f["x"], "y": f["y"]},
                         "bodyDir": {"x": bx, "y": by}, "wire": g["key"], "seg": si,
                         "incomingFrom": {"x": px, "y": py}})

    # (c) 电容极性：按 worldPins + nets 判，非地端须在 GND 端上方且同 x（不只看 rot）
    explicit_ground = {nm for nm, t in net_type_by_name.items()
                       if str(t).lower() in ("ground", "gnd", "earth", "power_ground")}
    explicit_ground |= {f["net"] for f in flags if f["type"] in ("Ground", "AnalogGround", "ProtectGround")}
    for c in components:
        if c["kind"] != "cap":
            continue
        wp = c["worldPins"]
        for gp in wp:
            gnet = pin_owner.get((c["ref"], gp["n"]))
            if not gnet or not _is_ground_net(gnet, explicit_ground):
                continue
            for np in wp:
                if np["n"] == gp["n"]:
                    continue
                nnet = pin_owner.get((c["ref"], np["n"]))
                if not nnet or _is_ground_net(nnet, explicit_ground):
                    continue
                if abs(float(np["x"]) - float(gp["x"])) > EPS:
                    err("CAP_NOT_VERTICAL",
                        f"cap {c['ref']}: non-ground pin {np['n']} ({nnet}) and ground pin {gp['n']} ({gnet}) do not share the same x",
                        {"ref": c["ref"],
                         "nonGroundPin": {"n": np["n"], "x": np["x"], "y": np["y"], "net": nnet},
                         "groundPin": {"n": gp["n"], "x": gp["x"], "y": gp["y"], "net": gnet}})
                if float(np["y"]) <= float(gp["y"]) + EPS:
                    err("CAP_POLARITY_REVERSED",
                        f"cap {c['ref']}: non-ground pin {np['n']} ({nnet}) y={np['y']} must be ABOVE ground pin {gp['n']} ({gnet}) y={gp['y']}",
                        {"ref": c["ref"],
                         "nonGroundPin": {"n": np["n"], "x": np["x"], "y": np["y"], "net": nnet},
                         "groundPin": {"n": gp["n"], "x": gp["x"], "y": gp["y"], "net": gnet}})

    # (e) 单脚—单 flag 直连 / 折线理由
    allowed_note_re = re.compile(r"(避障|障碍|多脚|汇树|分支|合流|母线|共用|拓扑|绕行|avoid|obstacle|branch|tree|bus|topology)", re.I)
    banned_note_re = re.compile(r"(对齐|美观|躲字|好看|align|aesthetic)", re.I)
    for g in wires:
        segs = g["segments"]
        if not segs:
            continue
        ep = set()
        for s in segs:
            ep.add((s[0], s[1]))
            ep.add((s[2], s[3]))
        pins_at: list[str] = []
        for pt in ep:
            lbl = pin_label_by_coord.get(pt)
            if lbl and lbl not in pins_at:
                pins_at.append(lbl)
        flags_at = [f for f in flags if (f["x"], f["y"]) in ep
                    and (not f["net"] or not g["net"] or f["net"] == g["net"])]
        single_pin = len(pins_at) == 1
        single_flag = len(flags_at) == 1
        if len(segs) > 1:
            if single_pin and single_flag:
                err("FLAG_UNNECESSARY_DOGLEG",
                    f"wire group {g['key']} connects single pin {pins_at[0]} to single flag {flags_at[0]['key']} with {len(segs)} segments; use ONE straight segment (rule 15)",
                    {"group": g["key"], "pin": pins_at[0], "flag": flags_at[0]["key"], "segments": len(segs)})
            else:
                note = str(g.get("note", "")).strip()
                if not note:
                    warn("DOGLEG_NOTE_MISSING",
                         f"wire group {g['key']} has {len(segs)} segments; document the allowed reason (rule 15 ①~④) in wires[].note",
                         {"group": g["key"]})
                elif banned_note_re.search(note) and not allowed_note_re.search(note):
                    warn("DOGLEG_NOTE_WEAK",
                         f"wire group {g['key']} note {note!r} is only cosmetic; cite a topology/obstacle reason (rule 15 ①~④)",
                         {"group": g["key"], "note": note})
        elif single_pin and single_flag:
            s = segs[0]
            length = abs(float(s[2]) - float(s[0])) + abs(float(s[3]) - float(s[1]))
            if length < 20 - EPS:
                err("FLAG_STUB_TOO_SHORT",
                    f"wire group {g['key']}: single pin {pins_at[0]} -> flag {flags_at[0]['key']} length {_clean_num(length)} < 20",
                    {"group": g["key"], "pin": pins_at[0], "length": _clean_num(length)})

    # ---- L-079 静态断言（与 scripts/lib/preflight.js ⑯~⑲/㉑ 同规则；字体 ⑳ 由真实属性回读） ----
    _cap_kinds = ("cap", "capacitor", "decoupling_cap")
    _is_cap = lambda c: str(c.get("kind") or "").lower() in _cap_kinds
    _pin_net = {(r, n): net for (r, n), net in pin_owner.items()}
    _coord = {(c["ref"], p["n"]): (float(p["x"]), float(p["y"]))
              for c in components for p in c.get("worldPins", [])
              if p.get("x") is not None and p.get("y") is not None}
    _by_net = {}
    for (r, n), net in _pin_net.items():
        _by_net.setdefault(net, []).append((r, n))

    # ⑯ 标签文字近似包围盒（rot90/270 留目检）
    def _label_box(l):
        if int(l.get("rot", 0)) in (90, 270):
            return None
        txt = str(l.get("text", l.get("net", "")) or "")
        return (float(l["x"]), float(l["y"]), float(l["x"]) + max(1, len(txt)) * 4.6, float(l["y"]) + 10.0)

    def _rect_overlap(a, b):
        return min(a[2], b[2]) - max(a[0], b[0]) > EPS and min(a[3], b[3]) - max(a[1], b[1]) > EPS

    _boxes = [(l, b, str(l.get("text", l.get("net", "#%d" % i))))
              for i, l in enumerate(labels) for b in [_label_box(l)] if b]
    for i in range(len(_boxes)):
        for j in range(i + 1, len(_boxes)):
            la, ba, na = _boxes[i]
            lb, bb, nb = _boxes[j]
            if _rect_overlap(ba, bb):
                err("LABEL_TEXT_OVERLAPS_LABEL",
                    'label "%s" @(%s,%s) text box overlaps label "%s" @(%s,%s)' % (na, la["x"], la["y"], nb, lb["x"], lb["y"]),
                    {"a": na, "b": nb, "boxA": list(ba), "boxB": list(bb)})
    for l, b, name in _boxes:
        for c in components:
            pins = [p for p in c.get("worldPins", []) if p.get("x") is not None and p.get("y") is not None]
            if not pins:
                continue
            hit = next((p for p in pins if float(p["x"]) >= b[0] - EPS and float(p["x"]) <= b[2] + EPS
                        and float(p["y"]) >= b[1] - EPS and float(p["y"]) <= b[3] + EPS), None)
            if hit is not None:
                err("LABEL_TEXT_OVERLAPS_PIN",
                    'label "%s" @(%s,%s) text box [%s..%s, %s..%s] covers pin %s.%s @(%s,%s); move the label to the far end / a free stub instead of the wire midpoint'
                    % (name, l["x"], l["y"], b[0], b[2], b[1], b[3], c["ref"], hit["n"], hit["x"], hit["y"]),
                    {"label": name, "labelAt": [l["x"], l["y"]], "box": list(b), "pin": "%s.%s" % (c["ref"], hit["n"])})
            xs = [float(p["x"]) for p in pins]
            ys = [float(p["y"]) for p in pins]
            body = (min(xs) - 4.0, min(ys) - 4.0, max(xs) + 4.0, max(ys) + 4.0)
            if _rect_overlap(b, body):
                err("LABEL_TEXT_OVERLAPS_COMPONENT",
                    'label "%s" @(%s,%s) text box [%s..%s, %s..%s] overlaps component %s pin hull [%s..%s, %s..%s] +4 pad'
                    % (name, l["x"], l["y"], b[0], b[2], b[1], b[3], c["ref"], min(xs), max(xs), min(ys), max(ys)),
                    {"label": name, "labelAt": [l["x"], l["y"]], "box": list(b), "component": c["ref"],
                     "pinHull": {"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys)}})

    # ⑰ 同排电容共地：Ground flag 位于水平中点、导线组不得离排折线
    _pin_at = {}
    for c in components:
        for p in c.get("worldPins", []):
            if p.get("x") is not None and p.get("y") is not None:
                _pin_at[(p["x"], p["y"])] = {"ref": c["ref"], "n": str(p["n"]), "kind": str(c.get("kind") or "").lower()}
    for g in wires:
        segs = g["segments"]
        if not segs:
            continue
        ep = {(s[0], s[1]) for s in segs} | {(s[2], s[3]) for s in segs}
        touched = [(pt, _pin_at[pt]) for pt in ep if pt in _pin_at]
        if len(touched) < 2 or not all(t["kind"] in _cap_kinds for _, t in touched):
            continue
        gf = [f for f in flags if f.get("type") and f.get("type") != "Power" and (f["x"], f["y"]) in ep
              and (not f["net"] or not g["net"] or f["net"] == g["net"])]
        if not gf:
            continue
        ys = [float(pt[1]) for pt, _ in touched]
        if max(ys) - min(ys) > EPS:
            continue
        y = ys[0]
        xs = sorted(float(pt[0]) for pt, _ in touched)
        mid = (xs[0] + xs[-1]) / 2.0
        off = [s for s in segs if abs(float(s[1]) - y) > EPS or abs(float(s[3]) - y) > EPS]
        if off:
            err("CAP_GND_NODE_DOGLEG",
                "wire group %s joins %d capacitor GND pins on y=%s but has %d off-row segment(s); keep the node row horizontal and drop the GND flag at the midpoint" % (g["key"], len(touched), _clean_num(y), len(off)),
                {"group": g["key"], "net": g["net"], "y": _clean_num(y), "segments": segs})
        if not any(abs(float(f["x"]) - mid) <= EPS and abs(float(f["y"]) - y) <= EPS for f in gf):
            _gf_txt = " ".join("(%s,%s)" % (f["x"], f["y"]) for f in gf)
            _row = "+".join(t["ref"] for _, t in touched)
            err("CAP_GND_FLAG_NOT_CENTERED",
                "GND flag for shared row %s must sit at the horizontal midpoint (%s,%s); found %s; center it between the caps instead of beside them" % (_row, _clean_num(mid), _clean_num(y), _gf_txt),
                {"group": g["key"], "net": g["net"], "expected": {"x": _clean_num(mid), "y": _clean_num(y)},
                 "flags": [{"key": f["key"], "x": f["x"], "y": f["y"]} for f in gf],
                 "caps": ["%s.%s@%s" % (t["ref"], t["n"], pt) for pt, t in touched]})

    # ⑱ 去耦电容须位于所连电源引脚的芯片同侧
    _power_nets = {f["net"] for f in flags if f.get("type") == "Power" and f.get("net")}
    if _power_nets:
        for c in components:
            if not _is_cap(c):
                continue
            pins = [p for p in c.get("worldPins", []) if p.get("x") is not None and p.get("y") is not None]
            if len(pins) < 2:
                continue
            ref = c["ref"]
            for p in pins:
                net = _pin_net.get((ref, p["n"]))
                if not net or net not in _power_nets:
                    continue
                for chip in components:
                    if chip is c:
                        continue
                    cp = [q for q in chip.get("worldPins", []) if q.get("x") is not None and q.get("y") is not None]
                    if len(cp) < 4:
                        continue
                    chip_ref = chip["ref"]
                    same = [q for q in cp if _pin_net.get((chip_ref, q["n"])) == net]
                    if not same:
                        continue
                    xs = [float(q["x"]) for q in cp]
                    ys = [float(q["y"]) for q in cp]
                    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
                    sides = set()
                    for q in same:
                        if abs(float(q["x"]) - minx) <= EPS: sides.add("left")
                        if abs(float(q["x"]) - maxx) <= EPS: sides.add("right")
                        if abs(float(q["y"]) - miny) <= EPS: sides.add("bottom")
                        if abs(float(q["y"]) - maxy) <= EPS: sides.add("top")
                    if not sides:
                        continue
                    cx, cy = float(c["x"]), float(c["y"])
                    pos = set()
                    if cx < minx - EPS: pos.add("left")
                    if cx > maxx + EPS: pos.add("right")
                    if cy < miny - EPS: pos.add("bottom")
                    if cy > maxy + EPS: pos.add("top")
                    if not (sides & pos):
                        err("DECOUPLING_CAP_WRONG_SIDE",
                            "decoupling cap %s (%s) at (%s,%s) is inside/on the wrong side of %s; the %s pin(s) of %s are on the %s side -> put the cap(s) on that side of the IC (same rail row preferred), not under/around it" % (ref, net, _clean_num(cx), _clean_num(cy), chip_ref, net, chip_ref, "/".join(sorted(sides))),
                            {"ref": ref, "net": net, "component": chip_ref, "requiredSides": sorted(sides), "actualSides": sorted(pos),
                             "chipPinHull": {"minX": _clean_num(minx), "maxX": _clean_num(maxx), "minY": _clean_num(miny), "maxY": _clean_num(maxy)},
                             "capAnchor": {"x": _clean_num(cx), "y": _clean_num(cy)}})

    # ⑲ 内部短接代表脚按同网其余成员质心最近
    for c in components:
        ref = c["ref"]
        for grp in (c.get("internalConnectedPins") or []):
            if not isinstance(grp, (list, tuple)) or len(grp) < 2:
                continue
            gs = [str(x) for x in grp]
            conn = [n for n in gs if _pin_net.get((ref, n))]
            if len(conn) != 1:
                continue
            cp = conn[0]
            net = _pin_net[(ref, cp)]
            members = [(r, n) for r, n in _by_net.get(net, []) if r != ref and (r, n) in _coord]
            if not members or (ref, cp) not in _coord:
                continue
            ccx = sum(_coord[m][0] for m in members) / len(members)
            ccy = sum(_coord[m][1] for m in members) / len(members)
            cpc = _coord[(ref, cp)]
            dc = abs(cpc[0] - ccx) + abs(cpc[1] - ccy)
            for alt in gs:
                if alt == cp or (ref, alt) not in _coord:
                    continue
                pa = _coord[(ref, alt)]
                da = abs(pa[0] - ccx) + abs(pa[1] - ccy)
                if da < dc - EPS:
                    err("INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST",
                        "internal-short group [%s] on %s (net %s): connected pin %s is %s from the rest-of-net centroid (%s,%s), but NC pin %s is only %s; pick the nearer pin as representative and mark %s.%s NC instead" % (",".join(gs), ref, net, cp, _clean_num(dc), _clean_num(ccx), _clean_num(ccy), alt, _clean_num(da), ref, cp),
                        {"ref": ref, "group": gs, "net": net, "connected": "%s.%s" % (ref, cp), "nearestNC": "%s.%s" % (ref, alt),
                         "distConnected": _clean_num(dc), "distNC": _clean_num(da), "centroid": {"x": _clean_num(ccx), "y": _clean_num(ccy)}})
                    break

    # ㉑ 同类开关网络布线风格一致（出线朝余网质心侧、开关脚离开侧别一致、标签相对最近三岔节点侧别一致）
    _sw_pins = {}
    _sw_refs = set()
    for c in components:
        ref = c["ref"]
        is_sw = bool(c.get("internalConnectedPins"))
        for p in c.get("worldPins", []):
            if p.get("x") is None or p.get("y") is None:
                continue
            if is_sw:
                _sw_pins[(p["x"], p["y"])] = {"ref": ref, "n": str(p["n"]), "x": float(p["x"]), "y": float(p["y"])}
                _sw_refs.add(ref)
    if _sw_refs:
        def _side(dx, dy):
            if abs(dx) < EPS and abs(dy) < EPS:
                return None
            if abs(dx) >= abs(dy):
                return "right" if dx > 0 else "left"
            return "up" if dy > 0 else "down"

        _entries = []
        for g in wires:
            segs = g["segments"]
            if not segs:
                continue
            lab = next((l for l in labels if l.get("wire") == g["key"]), None) \
                or next((l for l in labels if not l.get("wire") and l.get("net") == g["net"]), None) \
                or next((l for l in labels if l.get("net") == g["net"]), None)
            if not lab:
                continue
            deg, adj = {}, {}
            for s in segs:
                a, b = (s[0], s[1]), (s[2], s[3])
                deg[a] = deg.get(a, 0) + 1
                deg[b] = deg.get(b, 0) + 1
                adj.setdefault(a, []).append((float(s[2]), float(s[3])))
                adj.setdefault(b, []).append((float(s[0]), float(s[1])))
            for pt, sp in _sw_pins.items():
                if pt not in deg or _pin_net.get((sp["ref"], sp["n"])) != g["net"]:
                    continue
                others = [(r, n) for r, n in _by_net.get(g["net"], []) if r != sp["ref"] and (r, n) in _coord]
                if not others:
                    continue
                ccx = sum(_coord[m][0] for m in others) / len(others)
                ccy = sum(_coord[m][1] for m in others) / len(others)
                expected = _side(ccx - sp["x"], ccy - sp["y"])
                approach = [_side(qx - sp["x"], qy - sp["y"]) for qx, qy in adj.get(pt, [])]
                approach = [a for a in approach if a]
                if expected and approach and expected not in approach:
                    err("SWITCH_NET_APPROACH_AGAINST_NET",
                        "switch net %s leaves %s.%s @(%s,%s) toward %s, but the rest of the net lies to the %s; route out of the switch pin on the side facing the other net members" % (g["net"], sp["ref"], sp["n"], _clean_num(sp["x"]), _clean_num(sp["y"]), "/".join(approach), expected),
                        {"group": g["key"], "net": g["net"], "pin": "%s.%s" % (sp["ref"], sp["n"]), "expectedSide": expected,
                         "approachSides": approach, "centroid": {"x": _clean_num(ccx), "y": _clean_num(ccy)}})
                branches = [pt2 for pt2, d in deg.items() if d >= 3]
                label_side, nearest = None, None
                if branches:
                    best = None
                    for bx, by in branches:
                        d = abs(float(lab["x"]) - bx) + abs(float(lab["y"]) - by)
                        if best is None or d < best:
                            best, nearest = d, (bx, by)
                    if nearest:
                        label_side = _side(float(lab["x"]) - nearest[0], float(lab["y"]) - nearest[1])
                _entries.append({"key": g["key"], "net": g["net"], "pin": "%s.%s" % (sp["ref"], sp["n"]),
                                 "approachSide": approach[0] if approach else None, "labelSide": label_side,
                                 "nearestBranch": {"x": nearest[0], "y": nearest[1]} if nearest else None,
                                 "label": {"x": lab["x"], "y": lab["y"]}})
                break
        if len(_entries) >= 2:
            _a_sides = sorted({e["approachSide"] for e in _entries if e["approachSide"]})
            if len(_a_sides) > 1:
                _a_txt = ", ".join("%s:%s" % (e["net"], e["approachSide"] or "?") for e in _entries)
                err("SWITCH_NET_APPROACH_SIDE_INCONSISTENT",
                    "sibling switch nets leave their switch pins on different sides (%s); copy the same routing template from the switch pin outward" % _a_txt,
                    {"entries": _entries})
            _l_sides = sorted({e["labelSide"] for e in _entries if e["labelSide"]})
            if len(_l_sides) > 1:
                def _entry_desc(e):
                    nb = e["nearestBranch"]
                    return "%s:%s@%s" % (e["net"], e["labelSide"] or "?", "(%s,%s)" % (nb["x"], nb["y"]) if nb else "?")
                _l_txt = ", ".join(_entry_desc(e) for e in _entries)
                err("SWITCH_NET_LABEL_SIDE_INCONSISTENT",
                    "sibling switch nets place their labels on different sides of the nearest branch junction (%s); put all sibling labels on the same side (e.g. right of the branch junction)" % _l_txt,
                    {"entries": _entries})

    # ---- 朝向（AGENTS 18；与 preflight.assertOrientations 同规则） ----
    for c in components:
        r, kind = c["rotation"], c["kind"]
        if kind == "cap" and r not in (90, 270):
            err("CAP_NOT_VERTICAL", f"{c['ref']} rotation {r} is not 90/270")
        if kind in ("resistor", "diode", "led") and r not in (0, 180):
            err("RES_DIODE_NOT_HORIZONTAL", f"{c['ref']} rotation {r} is not 0/180")

    # ---- 框内留白（与 preflight.assertInsideBox 同规则；越框为 error） ----
    if box is not None:
        def inside(x, y, label):
            if (x < box["x1"] + margin - EPS or x > box["x2"] - margin + EPS
                    or y < box["y1"] + margin - EPS or y > box["y2"] - margin + EPS):
                err("OUTSIDE_BOX", f"{label} ({x},{y}) outside [{box['x1'] + margin},{box['y1'] + margin}..{box['x2'] - margin},{box['y2'] - margin}]")

        for c in components:
            inside(c["x"], c["y"], f"component {c['ref']}")
            for p in c["worldPins"]:
                inside(p["x"], p["y"], f"pin {c['ref']}.{p['n']}")
        for g in wires:
            for s in g["segments"]:
                inside(s[0], s[1], f"wire {g['key']} endpoint")
                inside(s[2], s[3], f"wire {g['key']} endpoint")
        for f in flags:
            inside(f["x"], f["y"], f"flag {f['key']}")
        for l in labels:
            inside(l["x"], l["y"], f"label {l['net']}")

    spec = {
        "schema": SCHEMA,
        "id": cid,
        "name": name,
        "page": page_out,
        "pageName": page_name,
        "pageUuid": page_uuid,
        "projectId": project_id,
        "schematicName": schematic_name,
        "box": box,
        "margin": margin,
        "nets": net_names,
        "netMembers": {nm: list(net_members.get(nm, [])) for nm in net_names if nm in net_members},
        "netTypes": {nm: net_type_by_name[nm] for nm in net_names if nm in net_type_by_name},
        "ncPins": nc_pins,
        "components": components,
        "wires": wires,
        "flags": flags,
        "labels": labels,
    }
    return spec, errors, warnings


# --------------------------------------------------------------------------- #
# 模板渲染 / compose / CLI
# --------------------------------------------------------------------------- #
def _include_target(out_src: Path) -> str:
    """相对 out_src 所在目录指向 scripts/lib/preflight.js 的 include 路径（POSIX 分隔符）。"""
    try:
        rel = os.path.relpath(PREFLIGHT_PATH, out_src.resolve().parent)
    except ValueError:  # Windows 不同盘符：用绝对路径（compose 的 path.parent / abs 会取 abs）
        return PREFLIGHT_PATH.as_posix()
    return Path(rel).as_posix()


def render_src(spec: dict, template_text: str, out_src: Path, spec_name: str = "<memory>") -> str:
    """把规范化 SPEC 嵌入模板，并改写 preflight include 路径。"""
    if template_text.count(PLACEHOLDER) != 1:
        raise ValueError(f"template must contain the placeholder {PLACEHOLDER} exactly once (found {template_text.count(PLACEHOLDER)})")

    include_target = _include_target(out_src)
    include_line = f"// @@include {include_target}"
    lines = template_text.splitlines()
    replaced = 0
    for idx, line in enumerate(lines):
        m = INCLUDE_RE.match(line)
        if m:
            lines[idx] = include_line
            replaced += 1
    if replaced != 1:
        raise ValueError(f"template must contain exactly one preflight include line ('// @@include ...'), found {replaced}")
    body = "\n".join(lines)

    spec_json = json.dumps(spec, ensure_ascii=False, indent=2)
    spec_json = spec_json.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    body = body.replace(PLACEHOLDER, spec_json, 1)

    digest = hashlib.sha256(
        json.dumps(spec, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    counts = {
        "components": len(spec["components"]),
        "wireGroups": len(spec["wires"]),
        "segments": sum(len(g["segments"]) for g in spec["wires"]),
        "flags": len(spec["flags"]),
        "labels": len(spec["labels"]),
    }
    header_lines = [
        "/**",
        " * GENERATED by scripts/design/cluster_generator.py — DO NOT EDIT THIS FILE DIRECTLY.",
        " * 修改生成逻辑请改 scripts/templates/cluster-apply.src.js / scripts/design/cluster_generator.py 后重新生成。",
        " *",
        f" * cluster: {spec['id']} — {spec['name']}",
        f" * source spec: {spec_name}",
        f" * normalized spec sha256: {digest}",
        f" * target: page={spec.get('page')!r} pageName={spec.get('pageName')!r} pageUuid={spec.get('pageUuid')!r} projectId={spec.get('projectId')!r}",
        f" * counts: components={counts['components']} wireGroups={counts['wireGroups']} segments={counts['segments']} flags={counts['flags']} labels={counts['labels']}",
        " *",
        " * 这是写操作脚本（CREATE 路径会 add 器件 / create 导线 / createNetFlag / Attribute.modify / save）。",
        " * 运行前：人工 review 本文件的 SPEC；先 snapshot.js 存基线；确认目标页与 projectId/pageUuid。",
        " * 幂等：目标页已存在本簇全部 ref → 自动 KEEP 只读校验（不写、不 save、不重复创建）；",
        " *       只存在部分 ref → PARTIAL_EXISTING_REFS 报错退出，不写。",
        " * 任何 preflight / 回读错误都不会 save；errors[] 非空即未通过。",
        " *",
        " * compose 后运行：",
        " *   python scripts/lib/compose_code_file.py <this.src.js> <out.js>",
        " *   lceda-pro invoke --session <sid> --code-file <out.js> --timeout 300000",
        " * 落盘后外部验收：snapshot 前后 netMap 逐键 0 diff（新增簇按预期迁移）、wire-audit / graph /",
        " *   coincide 全 0、round-accept PASS、renderRegion 目检（本脚本回读 source LINE/Name/flag/DRC）。",
        " */",
    ]
    return "\n".join(header_lines) + "\n" + body + "\n"


def run_compose(compose_script: Path, src: Path, out: Path):
    """调用 scripts/lib/compose_code_file.py；返回 (ok, stdout, stderr, error_dict|None)。"""
    cmd = [sys.executable, str(compose_script), str(src), str(out)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as e:
        return False, "", "", {"rule": "COMPOSE_EXEC_FAILED", "msg": f"cannot run compose script: {e}"}
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or "").strip() or f"exit code {proc.returncode}"
        return False, (proc.stdout or "").strip(), (proc.stderr or "").strip(), {"rule": "COMPOSE_FAILED", "msg": msg[:2000]}
    return True, (proc.stdout or "").strip(), (proc.stderr or "").strip(), None


def generate(spec_path: Path, out_src: Path, compose_out: Path | None = None,
             compose_script: Path | None = None, template: Path | None = None) -> dict:
    """生成 .src.js（+ 可选 compose）；返回结构化摘要（ok/errors/warnings/counts/...）。"""
    spec_path = Path(spec_path)
    out_src = Path(out_src)
    template_path = Path(template) if template else DEFAULT_TEMPLATE
    compose_path = Path(compose_script) if compose_script else DEFAULT_COMPOSE

    summary: dict = {
        "ok": False,
        "spec": str(spec_path),
        "out": str(out_src),
        "composeOut": str(compose_out) if compose_out else None,
        "template": str(template_path),
        "composeScript": str(compose_path) if compose_out else None,
        "errors": [],
        "warnings": [],
    }

    try:
        raw_text = spec_path.read_text(encoding="utf-8-sig")
    except OSError as e:
        summary["errors"].append({"rule": "SPEC_READ_FAILED", "msg": str(e)})
        return summary
    try:
        raw = json.loads(raw_text)
    except json.JSONDecodeError as e:
        summary["errors"].append({"rule": "BAD_JSON", "msg": f"{spec_path}: {e}"})
        return summary

    spec, errors, warnings = normalize_and_validate(raw)
    summary["warnings"] = warnings
    if errors:
        summary["errors"] = errors
        return summary

    try:
        template_text = template_path.read_text(encoding="utf-8-sig")
    except OSError as e:
        summary["errors"].append({"rule": "TEMPLATE_READ_FAILED", "msg": str(e)})
        return summary

    try:
        src_text = render_src(spec, template_text, out_src, spec_name=spec_path.name)
    except ValueError as e:
        summary["errors"].append({"rule": "TEMPLATE_INVALID", "msg": str(e)})
        return summary

    try:
        out_src.parent.mkdir(parents=True, exist_ok=True)
        out_src.write_text(src_text, encoding="utf-8", newline="\n")
    except OSError as e:
        summary["errors"].append({"rule": "OUT_WRITE_FAILED", "msg": str(e)})
        return summary

    counts = {
        "components": len(spec["components"]),
        "wireGroups": len(spec["wires"]),
        "segments": sum(len(g["segments"]) for g in spec["wires"]),
        "flags": len(spec["flags"]),
        "labels": len(spec["labels"]),
    }
    summary.update({
        "ok": True,
        "cluster": {"id": spec["id"], "name": spec["name"]},
        "counts": counts,
        "include": _include_target(out_src),
        "specSha256": hashlib.sha256(
            json.dumps(spec, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest(),
        "srcBytes": len(src_text.encode("utf-8")),
    })

    if compose_out is not None:
        compose_out = Path(compose_out)
        ok, c_out, c_err, c_err_obj = run_compose(compose_path, out_src, compose_out)
        summary["compose"] = {"stdout": c_out, "stderr": c_err, "ok": ok}
        if not ok:
            summary["ok"] = False
            summary["errors"].append(c_err_obj or {"rule": "COMPOSE_FAILED", "msg": "compose failed"})
            return summary
        summary["composedOut"] = str(compose_out)
        summary["composedBytes"] = compose_out.stat().st_size if compose_out.exists() else None
    return summary


def main(argv=None) -> int:
    # 机器可读 stdout：Windows 管道默认走 locale 编码（GBK），这里统一成 UTF-8，便于测试/下游解析。
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = argparse.ArgumentParser(
        description="Generate a reviewable single-cluster EDA apply script from a lceda-cluster-spec-v1 JSON (offline; never calls EDA APIs).",
    )
    parser.add_argument("--spec", required=True, help="input lceda-cluster-spec-v1 JSON")
    parser.add_argument("--out", required=True, help="output apply .src.js (preflight include kept for compose)")
    parser.add_argument("--compose", help="optional: compose the .src.js into a single-file .js via compose_code_file.py")
    parser.add_argument("--compose-script", default=str(DEFAULT_COMPOSE), help="path to compose_code_file.py (default: scripts/lib/compose_code_file.py)")
    parser.add_argument("--template", default=str(DEFAULT_TEMPLATE), help="path to cluster-apply.src.js template")
    args = parser.parse_args(argv)

    result = generate(
        Path(args.spec),
        Path(args.out),
        compose_out=Path(args.compose) if args.compose else None,
        compose_script=Path(args.compose_script) if args.compose_script else None,
        template=Path(args.template) if args.template else None,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
