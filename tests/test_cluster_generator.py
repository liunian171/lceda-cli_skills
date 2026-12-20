#!/usr/bin/env python3
"""tests/test_cluster_generator.py — T5 簇级通用 EDA 生成器离线测试（2026-12-20）。

只做离线生成 / 静态校验 / Node 语法检查 / mock-EDA 运行时演练：
  - 不调用 lceda-pro、不调用任何 EDA 写接口、不修改任何 EDA 工程；
  - 生成的 apply JS 只在测试内置的 Node mock `eda` 上执行（纯内存假状态）。

运行:
  python tests/test_cluster_generator.py
  python -m unittest discover -s tests -p 'test_cluster_generator.py' -v
"""
from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "scripts" / "design" / "cluster_generator.py"
TEMPLATE = ROOT / "scripts" / "templates" / "cluster-apply.src.js"
COMPOSE = ROOT / "scripts" / "lib" / "compose_code_file.py"
EXAMPLE_DIR = ROOT / "examples" / "generator"
EXAMPLE_SPEC = EXAMPLE_DIR / "simple-cluster.json"
EXAMPLE_SRC = EXAMPLE_DIR / "simple-cluster.src.js"
EXAMPLE_JS = EXAMPLE_DIR / "simple-cluster.js"

sys.path.insert(0, str(ROOT / "scripts" / "design"))
import cluster_generator as cg  # noqa: E402

NODE = shutil.which("node")


# --------------------------------------------------------------------------- #
# 内置 Node mock-EDA harness：在内存里模拟生成的 apply JS 用到的 EDA API。
# 不是真实 EDA：只用于证明 CREATE / KEEP / 中止路径的调用次序与写入次数。
# --------------------------------------------------------------------------- #
MOCK_HARNESS_JS = r'''
// Mock EDA harness for exercising generated cluster-apply JS (in-memory only; no real EDA access).
const fs = require('fs');

const composedPath = process.argv[2];
const scenario = process.argv[3] || 'create';
const code = fs.readFileSync(composedPath, 'utf8');

const PINS_BY_LCSC = {
  C21190: [{ n: '1', x: -20, y: 0 }, { n: '2', x: 20, y: 0 }],
  C12624: [{ n: '1', x: -20, y: 0 }, { n: '2', x: 20, y: 0 }],
  C318884: [{ n: '1', x: -20, y: 20 }, { n: '2', x: 20, y: 20 }, { n: '3', x: -20, y: -20 }, { n: '4', x: 20, y: -20 }],
};
const DEV_NAMES = { C21190: '0603WAF1001T5E', C12624: 'KT-0603G', C318884: 'TS-1187A-B-A-B' };

function rot(dx, dy, r) {
  r = ((Number(r) % 360) + 360) % 360;
  if (r === 0) return [dx, dy];
  if (r === 90) return [-dy, dx];
  if (r === 180) return [-dx, -dy];
  return [dy, -dx];
}

function makeMock(opts = {}) {
  const state = { comps: [], wires: [], attrs: [], nextId: 1, saveCount: 0, drcItems: (opts.drcBefore || []).slice() };
  const calls = { componentAdd: [], wireCreate: [], netFlagCreate: [], attrModify: [], ncSet: [], save: 0, drc: 0 };
  const nextId = (p) => p + (state.nextId++);
  let srcSeq = 1;

  function addComp(args) {
    calls.componentAdd.push(JSON.parse(JSON.stringify(args)));
    if (opts.failAddFor === args.designator) return { ok: false, error: { code: 'ADD_FAILED', message: 'mock add failure' } };
    const id = nextId('c');
    const lcsc = String(args.libraryUuid || '').replace(/^lib-/, '');
    const basePins = (opts.pinsByLcsc && opts.pinsByLcsc[lcsc]) || PINS_BY_LCSC[lcsc] || [];
    const pins = basePins.map((p, pi) => {
      const [rx, ry] = rot(p.x, p.y, args.rotation || 0);
      return { pinNumber: p.n, x: args.x + rx, y: args.y + ry, primitiveId: id + '-e' + (pi + 1), noConnected: false };
    });
    state.comps.push({ primitiveId: id, componentType: 'component', designator: args.designator, x: args.x, y: args.y, rotation: args.rotation || 0, pins, lcsc });
    state.attrs.push({ primitiveId: nextId('a'), parentPrimitiveId: id, key: 'Supplier Part', value: lcsc, valueVisible: true, x: args.x, y: args.y, rotation: 0 });
    return { ok: true, value: { primitiveId: id } };
  }

  function seedComponent(ref, x, y, rotation, lcsc) {
    addComp({ designator: ref, x, y, rotation, libraryUuid: 'lib-' + lcsc, name: DEV_NAMES[lcsc] });
    calls.componentAdd.pop(); // seeding is not a generated-script call
  }

  const eda = {
    dmt_Project: {
      getCurrentProjectInfo: async () => ({ uuid: opts.projectId || 'mock-project-uuid', name: 'MockProject' }),
    },
    dmt_EditorControl: {
      openDocument: async (uuid) => 'tab-' + uuid,
      waitForDocumentReady: async () => true,
      activateDocument: async () => true,
    },
    dmt_Schematic: {
      getCurrentSchematicPageInfo: async () => ({ uuid: opts.pageUuid || 'mock-page-uuid', name: opts.pageName || 'P1' }),
    },
    sys_FileManager: {
      getDocumentSource: async () => {
        const lines = [];
        for (const w of state.wires) {
          for (const s of w.segs) {
            lines.push(JSON.stringify({ type: 'LINE', id: 'src-' + (srcSeq++) }) + '||' + JSON.stringify({ lineGroup: w.primitiveId, startX: s[0], startY: -s[1], endX: s[2], endY: -s[3] }));
          }
          lines.push(JSON.stringify({ type: 'ATTR', id: 'src-' + (srcSeq++) }) + '||' + JSON.stringify({ key: 'NET', parentId: w.primitiveId, value: w.net }));
        }
        return lines.join('\n');
      },
    },
    sch_Document: {
      waitForAllDocsConsistent: async () => ({ timeout: false }),
      save: async () => { calls.save++; state.saveCount++; return true; },
    },
    lib_Device: {
      getByLcscIds: async (lcsc) => {
        if (opts.nullLcscs && opts.nullLcscs.includes(lcsc)) return null;
        if (!DEV_NAMES[lcsc]) return null;
        return { name: DEV_NAMES[lcsc], libraryUuid: 'lib-' + lcsc, symbolUuid: 'sym-' + lcsc };
      },
    },
    sch_SourcePrimitiveComponent: { add: async (args) => addComp(args) },
    sch_PrimitiveComponent: {
      getAll: async () => state.comps.map((c) => ({
        primitiveId: c.primitiveId, componentType: c.componentType, designator: c.designator,
        x: c.x, y: c.y, rotation: c.rotation, net: c.net,
        getState_PrimitiveId() { return this.primitiveId; },
        getState_Designator() { return this.designator; },
        getState_ComponentType() { return this.componentType; },
        getState_X() { return this.x; },
        getState_Y() { return this.y; },
        getState_Rotation() { return this.rotation; },
        getState_Net() { return this.net; },
      })),
      getAllPinsByPrimitiveId: async (id) => {
        const c = state.comps.find((x) => x.primitiveId === id);
        return c ? c.pins.map((p) => ({
          pinNumber: p.pinNumber, x: p.x, y: p.y,
          primitiveId: p.primitiveId, noConnected: p.noConnected === true,
        })) : [];
      },
      createNetFlag: async (type, net, x, y, r, visible) => {
        calls.netFlagCreate.push({ type, net, x, y, rot: r, visible });
        const id = nextId('f');
        state.comps.push({ primitiveId: id, componentType: 'netflag', net, x, y, rotation: r, pins: [{ pinNumber: '1', x, y }] });
        state.attrs.push({ primitiveId: nextId('a'), parentPrimitiveId: id, key: 'Name', value: net, valueVisible: type === 'Power', x, y, rotation: 0 });
        return { primitiveId: id };
      },
    },
    sch_SourcePin: {
      setNoConnect: async (args) => {
        calls.ncSet.push(JSON.parse(JSON.stringify(args)));
        const comp = state.comps.find((c) => c.primitiveId === args.primitiveId);
        if (opts.failNcThrowFor && comp && comp.pins.some((p) => p.primitiveId === args.pinId && opts.failNcThrowFor.includes(comp.designator + '.' + p.pinNumber))) {
          throw new Error('mock setNoConnect throw');
        }
        const pin = comp && comp.pins.find((p) => p.primitiveId === args.pinId);
        if (!comp || !pin) return { ok: false, error: { code: 'PIN_NOT_FOUND', message: 'mock pin not found for ' + args.pinId } };
        const refPin = comp.designator + '.' + pin.pinNumber;
        if (opts.failNcFor && opts.failNcFor.includes(refPin)) {
          return { ok: false, error: { code: 'SET_NC_FAILED', message: 'mock nc failure for ' + refPin } };
        }
        if (!(opts.ncNoOpFor && opts.ncNoOpFor.includes(refPin))) pin.noConnected = args.noConnect !== false;
        return { ok: true, value: { primitiveId: args.primitiveId, pinId: args.pinId, noConnect: pin.noConnected } };
      },
      getGeometry: async (args) => {
        const comp = state.comps.find((c) => c.primitiveId === args.primitiveId);
        if (!comp) return { ok: false, value: [] };
        return { ok: true, value: comp.pins.map((p) => ({ pinNumber: p.pinNumber, pinId: p.primitiveId })) };
      },
    },
    sch_PrimitiveWire: {
      getAll: async () => state.wires.map((w) => ({ primitiveId: w.primitiveId, net: w.net, getState_PrimitiveId() { return this.primitiveId; }, getState_Net() { return this.net; } })),
      create: async (segs, net) => {
        calls.wireCreate.push({ segs: JSON.parse(JSON.stringify(segs)), net });
        if (opts.failWireAt !== undefined && calls.wireCreate.length - 1 === opts.failWireAt) return null;
        const id = nextId('w');
        state.wires.push({ primitiveId: id, net, segs: segs.map((s) => s.slice()) });
        const s0 = segs[0];
        state.attrs.push({ primitiveId: nextId('a'), parentPrimitiveId: id, key: 'Name', value: net, valueVisible: true, x: (s0[0] + s0[2]) / 2, y: (s0[1] + s0[3]) / 2, rotation: 0 });
        return { primitiveId: id };
      },
    },
    sch_PrimitiveAttribute: {
      getAll: async () => state.attrs.map((a) => ({
        primitiveId: a.primitiveId, parentPrimitiveId: a.parentPrimitiveId, key: a.key, value: a.value,
        valueVisible: a.valueVisible, x: a.x, y: a.y, rotation: a.rotation,
        getState_PrimitiveId() { return this.primitiveId; },
        getState_ParentPrimitiveId() { return this.parentPrimitiveId; },
        getState_Key() { return this.key; },
        getState_Value() { return this.value; },
        getState_ValueVisible() { return this.valueVisible; },
        getState_X() { return this.x; },
        getState_Y() { return this.y; },
        getState_Rotation() { return this.rotation; },
      })),
      modify: async (id, patch) => {
        calls.attrModify.push({ id, patch: JSON.parse(JSON.stringify(patch)) });
        const a = state.attrs.find((x) => x.primitiveId === id);
        if (!a) return false;
        Object.assign(a, patch);
        return true;
      },
    },
    sch_Drc: {
      check: async () => {
        calls.drc++;
        if (opts.drcAfter && state.saveCount > 0) return opts.drcAfter.concat(state.drcItems);
        return state.drcItems.slice();
      },
    },
  };

  if (scenario === 'preflight_existing_wire') {
    state.wires.push({ primitiveId: 'w-old', net: 'OTHER', segs: [[110, 180, 150, 180]] });
    state.attrs.push({ primitiveId: 'a-old', parentPrimitiveId: 'w-old', key: 'Name', value: 'OTHER', valueVisible: false, x: 130, y: 180, rotation: 0 });
  } else if (scenario === 'partial_existing') {
    seedComponent('R1', 180, 180, 0, 'C21190');
  }

  return { eda, state, calls };
}

const runner = new Function('eda', 'return (async () => {\n' + code + '\n})();');
const out = { scenario };

(async () => {
  const mock = makeMock(
    scenario === 'dev_null' ? { nullLcscs: ['C12624'] }
      : scenario === 'pin_mismatch' ? { pinsByLcsc: { C12624: [{ n: '1', x: -10, y: 0 }, { n: '2', x: 10, y: 0 }] } }
        : scenario === 'drc_new' ? { drcAfter: [{ type: 'warn', rule: 'NEW_RULE', net: 'LED_A', primitives: ['x'] }] }
          : scenario === 'page_mismatch' ? { pageName: 'P9' }
            : scenario === 'wire_fail' ? { failWireAt: 1 }
              : scenario === 'nc_fail' ? { failNcFor: ['SW1.2'] }
                : scenario === 'nc_throw' ? { failNcThrowFor: ['SW1.4'] }
                  : scenario === 'nc_readback_false' ? { ncNoOpFor: ['SW1.2'] }
              : {},
  );
  try {
    out.first = await runner(mock.eda);
  } catch (e) {
    out.firstThrow = String((e && e.stack) || e);
  }
  out.callsAfterFirst = JSON.parse(JSON.stringify(mock.calls));
  out.stateAfterFirst = {
    comps: mock.state.comps.length, wires: mock.state.wires.length, attrs: mock.state.attrs.length, saves: mock.state.saveCount,
  };

  if (scenario === 'keep' || scenario === 'keep_tampered' || scenario === 'keep_nc' || scenario === 'keep_nc_tampered') {
    if (scenario === 'keep_tampered') {
      const led = mock.state.comps.find((c) => c.designator === 'LED1');
      led.x += 20;
      const lab = mock.state.attrs.find((a) => a.key === 'Name' && a.value === 'LED_A');
      lab.x += 10;
    }
    if (scenario === 'keep_nc_tampered') {
      const sw = mock.state.comps.find((c) => c.designator === 'SW1');
      sw.pins.find((p) => p.pinNumber === '2').noConnected = false;
    }
    try {
      out.second = await runner(mock.eda);
    } catch (e) {
      out.secondThrow = String((e && e.stack) || e);
    }
    out.callsAfterSecond = JSON.parse(JSON.stringify(mock.calls));
  }
  out.finalState = {
    comps: mock.state.comps.map((c) => ({ id: c.primitiveId, type: c.componentType, des: c.designator || null, net: c.net || null, x: c.x, y: c.y, rot: c.rotation, pins: (c.pins || []).map((p) => ({ n: p.pinNumber, id: p.primitiveId || null, nc: p.noConnected === true })) })),
    wires: mock.state.wires.map((w) => ({ id: w.primitiveId, net: w.net, segs: w.segs })),
    attrs: mock.state.attrs.map((a) => ({ id: a.primitiveId, parent: a.parentPrimitiveId, key: a.key, value: a.value, vis: a.valueVisible, x: a.x, y: a.y, rot: a.rotation })),
    saves: mock.state.saveCount,
  };
  process.stdout.write(JSON.stringify(out));
})();
'''


def run_cli(*args, cwd=None):
    return subprocess.run(
        [sys.executable, str(GEN), *[str(a) for a in args]],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=str(cwd or ROOT),
    )


def load_example_raw():
    return json.loads(EXAMPLE_SPEC.read_text(encoding="utf-8"))


def load_nc_raw():
    """4-pin tact switch with internal shorts [["1","2"],["3","4"]]: representative pins wired, the others explicit NC."""
    return {
        "schema": "lceda-cluster-spec-v1",
        "id": "sw_nc",
        "name": "内部短接按键 + 显式 NC 簇",
        "page": 1,
        "pageName": "P1",
        "schematicName": "Schematic1",
        "box": [80, 80, 300, 220],
        "components": [
            {
                "ref": "SW1",
                "partKey": "SW_TACT_4P",
                "lcsc": "C318884",
                "name": "TS-1187A-B-A-B",
                "x": 200,
                "y": 150,
                "rotation": 0,
                "role": "trigger switch",
                "internalConnectedPins": [["1", "2"], ["3", "4"]],
                "pins": [
                    {"n": "1", "x": -20, "y": 20},
                    {"n": "2", "x": 20, "y": 20},
                    {"n": "3", "x": -20, "y": -20},
                    {"n": "4", "x": 20, "y": -20},
                ],
            }
        ],
        "nets": [
            {"name": "+5V", "members": ["SW1.1"], "type": "power"},
            {"name": "GND", "members": ["SW1.3"], "type": "ground"},
        ],
        "wires": [
            {"key": "w_sw1", "net": "+5V", "segments": [[140, 170, 180, 170]]},
            {"key": "w_sw3", "net": "GND", "segments": [[140, 130, 180, 130]]},
        ],
        "flags": [
            {"key": "f_5v", "type": "Power", "net": "+5V", "x": 140, "y": 170, "rot": 0, "showName": True},
            {"key": "f_gnd", "type": "Ground", "net": "GND", "x": 140, "y": 130, "rot": 0, "showName": True},
        ],
        "labels": [],
        "ncPins": ["SW1.2", "SW1.4"],
    }


def load_cap_raw():
    """Vertical decoupling cap rot270: pin1 (160,160) +5V above pin2 (160,120) GND; two straight flag stubs."""
    return {
        "schema": "lceda-cluster-spec-v1",
        "id": "cap_pol",
        "name": "去耦电容极性",
        "page": 1,
        "pageName": "P1",
        "box": [60, 60, 260, 220],
        "components": [
            {
                "ref": "C1",
                "partKey": "C_100N",
                "lcsc": "C1591",
                "name": "100nF",
                "x": 160,
                "y": 140,
                "rotation": 270,
                "kind": "cap",
                "pins": [
                    {"n": "1", "x": -20, "y": 0},
                    {"n": "2", "x": 20, "y": 0},
                ],
            }
        ],
        "nets": [
            {"name": "+5V", "members": ["C1.1"], "type": "power"},
            {"name": "GND", "members": ["C1.2"], "type": "ground"},
        ],
        "wires": [
            {"key": "w_c1_5v", "net": "+5V", "segments": [[160, 160, 160, 200]]},
            {"key": "w_c1_gnd", "net": "GND", "segments": [[160, 120, 160, 80]]},
        ],
        "flags": [
            {"key": "f_5v", "type": "Power", "net": "+5V", "x": 160, "y": 200, "rot": 0, "showName": True},
            {"key": "f_gnd", "type": "Ground", "net": "GND", "x": 160, "y": 80, "rot": 0, "showName": True},
        ],
        "labels": [],
    }


def embedded_spec(src_text: str):
    m = re.search(r"const SPEC = (\{.*?\n\});\n", src_text, re.S)
    if not m:
        raise AssertionError("embedded `const SPEC = {...};` not found in generated src")
    return json.loads(m.group(1))


def normalize_include(text: str) -> str:
    return re.sub(r"(?m)^// @@include .*$", "// @@include <PREFLIGHT>", text)


class TestSpecNormalization(unittest.TestCase):
    def test_example_is_valid_and_normalized(self):
        spec, errors, warnings = cg.normalize_and_validate(load_example_raw())
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(spec["schema"], "lceda-cluster-spec-v1")
        self.assertEqual(spec["id"], "led_indicator")
        self.assertEqual(spec["pageName"], "P1")
        self.assertEqual(spec["box"], {"x1": 80, "y1": 120, "x2": 400, "y2": 240})
        self.assertEqual(spec["margin"], 20)
        self.assertEqual(spec["nets"], ["+5V", "LED_A", "GND"])

        comps = {c["ref"]: c for c in spec["components"]}
        # pins[] stays in the UNROTATED symbol frame (schema contract) ...
        self.assertEqual(comps["LED1"]["rotation"], 180)
        self.assertEqual([(p["n"], p["x"], p["y"]) for p in comps["LED1"]["pins"]],
                         [("1", -20, 0), ("2", 20, 0)])
        # ... while worldPins apply R_ccw(rotation) and are what preflight/readback use.
        self.assertEqual([(p["n"], p["x"], p["y"]) for p in comps["R1"]["worldPins"]],
                         [("1", 160, 180), ("2", 200, 180)])
        self.assertEqual([(p["n"], p["x"], p["y"]) for p in comps["LED1"]["worldPins"]],
                         [("1", 300, 180), ("2", 260, 180)])
        self.assertEqual(comps["R1"]["kind"], "resistor")
        self.assertEqual(comps["LED1"]["kind"], "led")

        self.assertEqual([g["key"] for g in spec["wires"]], ["w_5v", "w_led_a", "w_gnd"])
        self.assertTrue(all(g["showName"] is False for g in spec["wires"]))
        self.assertEqual([(f["key"], f["type"], f["showName"]) for f in spec["flags"]],
                         [("f_5v", "Power", True), ("f_gnd", "Ground", True)])
        self.assertEqual(spec["labels"], [{"net": "LED_A", "x": 230, "y": 180, "rot": 0, "wire": "w_led_a"}])
        # L-077 optional fields are always present in normalized output (empty by default = backward compatible)
        self.assertEqual(spec["ncPins"], [])
        self.assertEqual(spec["netMembers"], {"+5V": ["R1.1"], "LED_A": ["R1.2", "LED1.2"], "GND": ["LED1.1"]})
        self.assertEqual([c["internalConnectedPins"] for c in spec["components"]], [[], []])

    def test_nc_and_internal_metadata_are_preserved(self):
        raw = load_nc_raw()
        spec, errors, warnings = cg.normalize_and_validate(raw)
        self.assertEqual(errors, [], errors)
        self.assertEqual(warnings, [])
        self.assertEqual(spec["ncPins"], ["SW1.2", "SW1.4"])
        self.assertEqual(spec["netMembers"], {"+5V": ["SW1.1"], "GND": ["SW1.3"]})
        sw = spec["components"][0]
        self.assertEqual(sw["internalConnectedPins"], [["1", "2"], ["3", "4"]])
        # pins stay in the unrotated symbol frame; worldPins are what the checks/runtime use
        self.assertEqual([(p["n"], p["x"], p["y"]) for p in sw["worldPins"]],
                         [("1", 180, 170), ("2", 220, 170), ("3", 180, 130), ("4", 220, 130)])
        # NC pins are not members of any net in the normalized output
        members = {m for ms in spec["netMembers"].values() for m in ms}
        self.assertEqual(members, {"SW1.1", "SW1.3"})
        self.assertFalse(any(nc in members for nc in spec["ncPins"]))

    def test_valid_cap_polarity_and_note_survive_normalization(self):
        spec, errors, warnings = cg.normalize_and_validate(load_cap_raw())
        self.assertEqual(errors, [], errors)
        self.assertEqual(warnings, [])
        c1 = spec["components"][0]
        self.assertEqual(c1["kind"], "cap")
        self.assertEqual([(p["n"], p["x"], p["y"]) for p in c1["worldPins"]], [("1", 160, 160), ("2", 160, 120)])
        # wires[].note is preserved for multi-segment justification / review
        raw = load_nc_raw()
        raw["wires"][0]["note"] = "rule15-①: multi-pin same-net tree"
        spec, errors, _warnings = cg.normalize_and_validate(raw)
        self.assertEqual(errors, [], errors)
        self.assertEqual(spec["wires"][0]["note"], "rule15-①: multi-pin same-net tree")
        self.assertNotIn("note", spec["wires"][1])

    def test_rotation_math(self):
        self.assertEqual(cg._rotate_ccw(20, 0, 0), (20, 0))
        self.assertEqual(cg._rotate_ccw(20, 0, 90), (0, 20))
        self.assertEqual(cg._rotate_ccw(20, 0, 180), (-20, 0))
        self.assertEqual(cg._rotate_ccw(20, 0, 270), (0, -20))
        # C5-style vertical cap: anchor (420,570) rot270, pin1 (-20,0) -> (420,590)
        dx, dy = cg._rotate_ccw(-20, 0, 270)
        self.assertEqual((420 + dx, 570 + dy), (420, 590))

    def test_showname_defaults_and_labelat_hint(self):
        raw = load_example_raw()
        raw["flags"][0].pop("showName")  # Power -> default true
        raw["flags"][1].pop("showName")  # Ground -> default false
        raw["wires"][1].pop("showName", None)
        raw["wires"][1]["labelAt"] = {"x": 220, "y": 180, "rot": 0}
        raw["labels"] = []
        spec, errors, warnings = cg.normalize_and_validate(raw)
        self.assertEqual(errors, [])
        self.assertEqual({f["key"]: f["showName"] for f in spec["flags"]}, {"f_5v": True, "f_gnd": False})
        self.assertIn("FLAG_SHOWNAME_DEFAULTED", [w["rule"] for w in warnings])
        self.assertEqual(spec["labels"], [{"net": "LED_A", "x": 220, "y": 180, "rot": 0, "wire": "w_led_a"}])

    def test_wire_showname_without_label(self):
        raw = load_example_raw()
        raw["labels"] = []
        raw["wires"][1]["showName"] = True
        spec, errors, _warnings = cg.normalize_and_validate(raw)
        self.assertEqual(errors, [])
        self.assertEqual({g["key"]: g["showName"] for g in spec["wires"]},
                         {"w_5v": False, "w_led_a": True, "w_gnd": False})

    def test_negative_rules(self):
        def mut(fn):
            raw = load_example_raw()
            fn(raw)
            return cg.normalize_and_validate(raw)

        cases = []

        def add(name, rule, fn):
            cases.append((name, rule, fn))

        add("bad schema", "BAD_SCHEMA", lambda r: r.__setitem__("schema", "lceda-cluster-spec-v0"))
        add("duplicate ref", "DUPLICATE_COMPONENT_REF", lambda r: r["components"][1].__setitem__("ref", "R1"))
        add("missing lcsc", "MISSING_LCSC", lambda r: r["components"][0].__setitem__("lcsc", None))
        add("off-grid anchor", "OFF_GRID", lambda r: r["components"][0].__setitem__("x", 181))
        add("off-grid segment", "SEG_OFF_GRID", lambda r: r["wires"][0].__setitem__("segments", [[121, 180, 160, 180]]))
        add("diagonal", "SEG_DIAGONAL", lambda r: r["wires"][0].__setitem__("segments", [[120, 180, 160, 190]]))
        add("zero length", "SEG_ZERO_LENGTH", lambda r: r["wires"][0].__setitem__("segments", [[120, 180, 120, 180]]))
        add("disconnected", "GROUP_DISCONNECTED", lambda r: r["wires"][0].__setitem__("segments", [[120, 180, 160, 180], [200, 180, 220, 180]]))
        add("cycle", "GROUP_CYCLE", lambda r: r["wires"][0].__setitem__("segments", [[120, 180, 160, 180], [160, 180, 160, 200], [160, 200, 120, 200], [120, 200, 120, 180]]))
        add("T not split", "T_JUNCTION_NOT_SPLIT", lambda r: r["wires"][0].__setitem__("segments", [[120, 180, 160, 180], [140, 180, 140, 160]]))
        add("duplicate segment", "SEG_DUPLICATE", lambda r: r["wires"][2].__setitem__("segments", [[120, 180, 160, 180]]))
        add("flag not on endpoint", "FLAG_NOT_ON_WIRE_ENDPOINT", lambda r: r["flags"][0].__setitem__("x", 125))
        add("flag on pin", "FLAG_PIN_COINCIDES_COMPONENT_PIN", lambda r: r["flags"][0].update({"x": 160, "y": 180}))
        add("flag wrong net endpoint", "FLAG_NET_ENDPOINT_MISMATCH", lambda r: r["flags"][0].__setitem__("net", "GND"))
        add("label on pin", "LABEL_PIN_COINCIDENT", lambda r: r["labels"][0].update({"x": 200, "y": 180}))
        add("label no group", "LABEL_NO_GROUP", lambda r: r["labels"][0].__setitem__("net", "GHOST"))
        add("label ambiguous", "LABEL_AMBIGUOUS_GROUP", lambda r: r["wires"].append({"key": "w_led_a2", "net": "LED_A", "segments": [[220, 180, 240, 180]]}))
        add("outside box", "OUTSIDE_BOX", lambda r: r.__setitem__("box", [80, 120, 300, 240]))
        add("bad box", "BAD_BOX", lambda r: r.__setitem__("box", [400, 240, 80, 120]))
        add("undeclared net", "NET_NOT_DECLARED", lambda r: r["wires"][1].__setitem__("net", "NOPE"))
        add("bad net member", "BAD_NET_MEMBER", lambda r: r["nets"][0].__setitem__("members", ["R1.9"]))
        add("net member conflict", "NET_MEMBER_CONFLICT", lambda r: r["nets"][0].__setitem__("members", ["R1.1", "LED1.1"]))
        add("orientation", "RES_DIODE_NOT_HORIZONTAL", lambda r: r["components"][0].__setitem__("rotation", 90))
        add("missing page", "MISSING_FIELD", lambda r: r.pop("page"))
        add("bad pageName", "BAD_FIELD", lambda r: r.__setitem__("pageName", ""))

        for name, expected_rule, fn in cases:
            with self.subTest(case=name):
                _spec, errors, _warnings = mut(fn)
                rules = {e["rule"] for e in errors}
                self.assertIn(expected_rule, rules, f"{name}: expected {expected_rule}, got {sorted(rules)}")

    def test_l077_new_negative_rules(self):
        cases = []

        def add(name, rule, base, fn):
            cases.append((name, rule, base, fn))

        def nc(fn):
            raw = load_nc_raw()
            fn(raw)
            return raw

        def ex(fn):
            raw = load_example_raw()
            fn(raw)
            return raw

        def cap(fn):
            raw = load_cap_raw()
            fn(raw)
            return raw

        add("nc pin also in net", "NC_PIN_IN_NET", nc, lambda r: r["nets"][1]["members"].append("SW1.4"))
        add("nc unknown pin", "NC_UNKNOWN_PIN", nc, lambda r: r["ncPins"].append("SW1.9"))
        add("nc duplicate", "NC_PIN_DUPLICATE", nc, lambda r: r["ncPins"].append("SW1.2"))
        add("nc bad format", "NC_PIN_FORMAT", nc, lambda r: r["ncPins"].append("SW1"))
        add("nc touched by wire", "NC_PIN_ON_WIRE", nc, lambda r: r["wires"].append({"key": "w_nc", "net": "GND", "segments": [[220, 170, 220, 150]]}))
        add("internal short two pins in nets", "INTERNAL_SHORT_MULTIPLE_CONNECTED", nc,
            lambda r: (r["nets"][0].__setitem__("members", ["SW1.1", "SW1.2"]), r.__setitem__("ncPins", ["SW1.4"])))
        add("internal short leftover pin not NC", "INTERNAL_SHORT_PIN_NOT_NC", nc, lambda r: r.__setitem__("ncPins", ["SW1.2"]))
        add("internal short two pins in one wire group", "INTERNAL_SHORT_SAME_WIRE_GROUP", nc,
            lambda r: r["wires"][0].__setitem__("segments", [[140, 170, 180, 170], [180, 170, 180, 190], [180, 190, 220, 190], [220, 190, 220, 170]]))
        add("internal short unknown pin", "INTERNAL_SHORT_UNKNOWN_PIN", nc,
            lambda r: r["components"][0].__setitem__("internalConnectedPins", [["1", "9"], ["3", "4"]]))
        add("internal short bad meta", "INTERNAL_SHORT_BAD_META", nc,
            lambda r: r["components"][0].__setitem__("internalConnectedPins", [["1"], ["3", "4"]]))
        add("same component pin direct segment", "SAME_COMPONENT_PIN_SHORT", ex,
            lambda r: r["wires"][2].__setitem__("segments", [[300, 180, 260, 180]]))
        add("cap polarity reversed (rot90 world pins)", "CAP_POLARITY_REVERSED", cap,
            lambda r: r["components"][0].__setitem__("rotation", 90))
        add("cap horizontal world pins", "CAP_NOT_VERTICAL", cap,
            lambda r: r["components"][0].__setitem__("rotation", 0))
        add("flag body overlaps incoming vertical wire", "FLAG_BODY_OVERLAPS_WIRE", nc,
            lambda r: r["wires"][0].__setitem__("segments", [[140, 190, 140, 170]]))
        add("single pin single flag dogleg", "FLAG_UNNECESSARY_DOGLEG", nc,
            lambda r: r["wires"][0].__setitem__("segments", [[180, 170, 160, 170], [160, 170, 160, 150], [160, 150, 140, 150], [140, 150, 140, 170]]))
        add("single pin single flag stub shorter than 20", "FLAG_STUB_TOO_SHORT", nc,
            lambda r: (r["flags"][0].__setitem__("x", 170), r["wires"][0].__setitem__("segments", [[170, 170, 180, 170]])))

        for name, expected_rule, base, fn in cases:
            with self.subTest(case=name):
                _spec, errors, _warnings = cg.normalize_and_validate(base(fn))
                rules = {e["rule"] for e in errors}
                self.assertIn(expected_rule, rules, f"{name}: expected {expected_rule}, got {sorted(rules)}")

    def test_note_only_cosmetic_dogleg_warns_for_multi_pin_tree(self):
        # Two pins + one flag tree with 3 segments: missing note is a warning (not an error), cosmetic note is weak.
        raw = load_cap_raw()
        raw["components"].append({
            "ref": "R1", "partKey": "R_1K", "lcsc": "C21190", "name": "1k", "x": 160, "y": 180, "rotation": 0,
            "kind": "resistor", "pins": [{"n": "1", "x": -20, "y": 0}, {"n": "2", "x": 20, "y": 0}],
        })
        # R1 rot0 world pins: 1=(140,180), 2=(180,180). Wire +5V tree: R1.2(180,180)+C1.1(160,160) -> flag(160,200)
        raw["nets"][0]["members"] = ["C1.1", "R1.2"]
        raw["wires"][0] = {"key": "w_c1_5v", "net": "+5V", "segments": [[160, 160, 160, 180], [160, 180, 180, 180], [160, 180, 160, 200]]}
        spec, errors, warnings = cg.normalize_and_validate(raw)
        self.assertEqual(errors, [], errors)
        self.assertIn("DOGLEG_NOTE_MISSING", [w["rule"] for w in warnings])
        raw["wires"][0]["note"] = "对齐"
        _spec, errors, warnings = cg.normalize_and_validate(raw)
        self.assertEqual(errors, [], errors)
        self.assertIn("DOGLEG_NOTE_WEAK", [w["rule"] for w in warnings])
        raw["wires"][0]["note"] = "rule15-①: multi-pin same-net tree (C1.1 + R1.2 shared +5V)"
        spec, errors, warnings = cg.normalize_and_validate(raw)
        self.assertEqual(errors, [], errors)
        self.assertNotIn("DOGLEG_NOTE_MISSING", [w["rule"] for w in warnings])
        self.assertNotIn("DOGLEG_NOTE_WEAK", [w["rule"] for w in warnings])
        self.assertEqual(spec["wires"][0]["note"], "rule15-①: multi-pin same-net tree (C1.1 + R1.2 shared +5V)")

    def test_label_off_wire_is_warning_not_error(self):
        raw = load_example_raw()
        raw["labels"][0].update({"x": 210, "y": 170})
        _spec, errors, warnings = cg.normalize_and_validate(raw)
        self.assertEqual(errors, [])
        self.assertIn("LABEL_OFF_WIRE", [w["rule"] for w in warnings])

    def test_label_disambiguated_by_on_wire_position(self):
        raw = load_example_raw()
        raw["wires"].append({"key": "w_led_a_stub", "net": "LED_A", "segments": [[320, 200, 340, 200]]})
        spec, errors, _warnings = cg.normalize_and_validate(raw)
        self.assertEqual(errors, [])
        self.assertEqual(spec["labels"], [{"net": "LED_A", "x": 230, "y": 180, "rot": 0, "wire": "w_led_a"}])

    def test_placeholder_lcsc_warns(self):
        raw = load_example_raw()
        raw["components"][0]["lcsc"] = "C000000"
        _spec, errors, warnings = cg.normalize_and_validate(raw)
        self.assertEqual(errors, [])
        self.assertIn("PLACEHOLDER_LCSC", [w["rule"] for w in warnings])

    def test_net_members_may_be_omitted_in_loose_spec(self):
        raw = load_example_raw()
        for n in raw["nets"]:
            n.pop("members", None)
        spec, errors, _warnings = cg.normalize_and_validate(raw)
        self.assertEqual(errors, [])
        self.assertEqual(spec["nets"], ["+5V", "LED_A", "GND"])


class TestGenerateAndCompose(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cluster_generator_test_"))
        cls.tmp_src = cls.tmp / "simple-cluster.src.js"
        cls.tmp_js = cls.tmp / "simple-cluster.js"
        cls.proc = run_cli("--spec", EXAMPLE_SPEC, "--out", cls.tmp_src, "--compose", cls.tmp_js)
        cls.summary = json.loads(cls.proc.stdout) if cls.proc.stdout.strip() else {}
        cls.src_text = cls.tmp_src.read_text(encoding="utf-8") if cls.tmp_src.exists() else ""
        cls.js_text = cls.tmp_js.read_text(encoding="utf-8") if cls.tmp_js.exists() else ""

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_cli_generates_src_and_composes(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr)
        self.assertTrue(self.summary.get("ok"), self.summary)
        self.assertEqual(self.summary["errors"], [])
        self.assertEqual(self.summary["counts"],
                         {"components": 2, "wireGroups": 3, "segments": 3, "flags": 2, "labels": 1})
        self.assertTrue(self.tmp_src.exists())
        self.assertTrue(self.tmp_js.exists())
        self.assertGreater(self.tmp_js.stat().st_size, self.tmp_src.stat().st_size)
        self.assertTrue(self.summary["compose"]["ok"])

    def test_src_has_include_and_single_call_sites(self):
        src = self.src_text
        include_lines = re.findall(r"(?m)^\s*//\s*@@include\s+(.+?)\s*$", src)
        self.assertEqual(len(include_lines), 1)
        self.assertTrue(include_lines[0].endswith("scripts/lib/preflight.js"), include_lines)
        # one call site in a loop => one create() per wire group / per flag at runtime
        self.assertEqual(src.count("await eda.sch_PrimitiveWire.create(g.segments, g.net)"), 1)
        self.assertEqual(src.count("await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, normRot(f.rot), false)"), 1)
        for needle in [
            "const SPEC = {",
            '"schema": "lceda-cluster-spec-v1"',
            '"worldPins"',
            "eda.lib_Device.getByLcscIds(c.lcsc)",
            "eda.sch_SourcePrimitiveComponent.add({",
            "eda.sch_PrimitiveWire.create(g.segments, g.net)",
            "eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, normRot(f.rot), false)",
            "eda.sch_PrimitiveAttribute.modify(attrId(a), patch)",
            "eda.sch_Document.save()",
            "eda.sch_Drc.check(true, false, true)",
            "eda.sys_FileManager.getDocumentSource('active')",
            "eda.dmt_EditorControl.waitForDocumentReady(tab, 20000)",
            "eda.dmt_EditorControl.activateDocument(tab)",
            "eda.dmt_Schematic.getCurrentSchematicPageInfo()",
            "out.mode = 'KEEP'",
            "out.mode = 'CREATE'",
            "PARTIAL_EXISTING_REFS",
            "DEVICE_NOT_FOUND",
            "PIN_PREDICTION_MISMATCH",
            "pf.assertWireConflicts(pfGroups, existingSegs)",
            "GROUP_READBACK",
            "FLAG_READBACK",
            "DRC_NEW",
            "out.saved = saveOk",
            # L-077 new static preflight + NC write/readback hooks
            "pf.assertSymbols(SPEC.flags, wireEndpoints, plannedPins, pfGroups)",
            "pf.assertSameComponentPinSegments(pfGroups, SPEC.components)",
            "pf.assertCapPolarity(SPEC.components, netsDetailed, groundNets)",
            "pf.assertNcPins(SPEC.components, netsDetailed, ncList, pfGroups)",
            "pf.assertInternalShortPins(SPEC.components, netsDetailed, ncList, pfGroups)",
            "pf.assertFlagStubs(SPEC.flags, pfGroups, SPEC.components)",
            "eda.sch_SourcePin.setNoConnect({",
            "NC_SET_FAILED",
            "NC_READBACK_MISMATCH",
            "NC_READBACK_UNAVAILABLE",
            "KEEP_NC_MISMATCH",
            "out.ncOps.push(",
        ]:
            self.assertIn(needle, src, f"missing in generated src: {needle}")

    def test_embedded_spec_round_trips_to_normalized_spec(self):
        spec, errors, _warnings = cg.normalize_and_validate(load_example_raw())
        self.assertEqual(errors, [])
        self.assertEqual(embedded_spec(self.src_text), spec)

    def test_composed_js_is_self_contained_and_valid_syntax(self):
        js = self.js_text
        self.assertEqual(re.findall(r"(?m)^\s*//\s*@@include\s+", js), [])
        self.assertNotIn("__CLUSTER_SPEC__", js)
        self.assertIn("__lcedaPreflight", js)
        self.assertIn("function createPreflight", js)
        self.assertIn("WIRE_OVERLAP_EXISTING", js)  # inlined preflight rule
        self.assertIn("const SPEC = {", js)
        if not NODE:
            self.skipTest("node not available; syntax check skipped")
        wrapped = self.tmp / "_syntax_check.mjs"
        wrapped.write_text("(async () => {\n" + js + "\n})();\n", encoding="utf-8")
        chk = subprocess.run([NODE, "--check", str(wrapped)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(chk.returncode, 0, chk.stderr)

    def test_checked_in_example_artifacts_are_current(self):
        self.assertTrue(EXAMPLE_SRC.exists(), f"missing {EXAMPLE_SRC}")
        self.assertTrue(EXAMPLE_JS.exists(), f"missing {EXAMPLE_JS}")
        self.assertEqual(normalize_include(self.src_text), normalize_include(EXAMPLE_SRC.read_text(encoding="utf-8")))
        self.assertEqual(self.js_text, EXAMPLE_JS.read_text(encoding="utf-8"))

    def test_include_target_for_scripts_build_output(self):
        self.assertEqual(cg._include_target(ROOT / "scripts" / "build" / "x.src.js"), "../lib/preflight.js")
        self.assertEqual(cg._include_target(ROOT / "examples" / "generator" / "x.src.js"), "../../scripts/lib/preflight.js")

    def test_cli_rejects_invalid_spec_and_writes_nothing(self):
        raw = load_example_raw()
        raw["components"][0]["x"] = 181
        bad = self.tmp / "bad-cluster.json"
        bad.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        out = self.tmp / "bad.src.js"
        proc = run_cli("--spec", bad, "--out", out)
        self.assertEqual(proc.returncode, 1)
        self.assertFalse(out.exists(), "invalid spec must not write an output file")
        res = json.loads(proc.stdout)
        self.assertFalse(res["ok"])
        self.assertIn("OFF_GRID", {e["rule"] for e in res["errors"]})

    def test_cli_rejects_bad_json(self):
        bad = self.tmp / "broken.json"
        bad.write_text("{not json", encoding="utf-8")
        out = self.tmp / "broken.src.js"
        proc = run_cli("--spec", bad, "--out", out)
        self.assertEqual(proc.returncode, 1)
        self.assertFalse(out.exists())
        res = json.loads(proc.stdout)
        self.assertIn("BAD_JSON", {e["rule"] for e in res["errors"]})

    def test_example_passes_t1_schema_validator(self):
        validator = ROOT / "scripts" / "design" / "schema_validate.py"
        if not validator.exists():
            self.skipTest("T1 schema validator not present")
        proc = subprocess.run(
            [sys.executable, str(validator), str(EXAMPLE_SPEC)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(proc.returncode, 0, (proc.stdout or "") + (proc.stderr or ""))


@unittest.skipUnless(NODE, "node not available; mock-EDA runtime tests need node")
class TestMockRuntime(unittest.TestCase):
    """在内存 mock `eda` 上执行 compose 后的 apply JS；不接触真实 EDA。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cluster_generator_mock_"))
        cls.src = cls.tmp / "simple-cluster.src.js"
        cls.js = cls.tmp / "simple-cluster.js"
        proc = run_cli("--spec", EXAMPLE_SPEC, "--out", cls.src, "--compose", cls.js)
        if proc.returncode != 0:
            raise RuntimeError(f"generation failed: {proc.stdout}\n{proc.stderr}")
        cls.harness = cls.tmp / "mock_harness.cjs"
        cls.harness.write_text(MOCK_HARNESS_JS, encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_scenario(self, scenario, composed=None):
        proc = subprocess.run(
            [NODE, str(self.harness), str(composed or self.js), scenario],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(proc.returncode, 0, f"harness failed for {scenario}: {proc.stderr[:2000]}")
        data = json.loads(proc.stdout)
        self.assertNotIn("firstThrow", data, data.get("firstThrow"))
        self.assertNotIn("secondThrow", data, data.get("secondThrow"))
        return data

    @staticmethod
    def call_counts(calls):
        return {k: (len(v) if isinstance(v, list) else v) for k, v in calls.items()}

    def test_create_flow(self):
        d = self.run_scenario("create")
        r = d["first"]
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(r["mode"], "CREATE")
        self.assertTrue(r["saved"])
        self.assertFalse(r["aborted"])
        self.assertEqual(r["errors"], [])
        self.assertEqual([c["ref"] for c in r["created"]["components"]], ["R1", "LED1"])
        self.assertEqual([c["key"] for c in r["created"]["wires"]], ["w_5v", "w_led_a", "w_gnd"])
        self.assertEqual([c["key"] for c in r["created"]["flags"]], ["f_5v", "f_gnd"])
        # exactly one create() call per wire group, each with the FULL segments array + net
        calls = self.call_counts(d["callsAfterFirst"])
        self.assertEqual(calls["componentAdd"], 2)
        self.assertEqual(calls["wireCreate"], 3)
        self.assertEqual(calls["netFlagCreate"], 2)
        self.assertEqual(calls["save"], 1)
        self.assertEqual(d["callsAfterFirst"]["wireCreate"], [
            {"segs": [[120, 180, 160, 180]], "net": "+5V"},
            {"segs": [[200, 180, 260, 180]], "net": "LED_A"},
            {"segs": [[300, 180, 340, 180]], "net": "GND"},
        ])
        # components were added via lib_Device + SourcePrimitiveComponent.add with page/project context
        add0 = d["callsAfterFirst"]["componentAdd"][0]
        self.assertEqual(add0["designator"], "R1")
        self.assertEqual(add0["libraryUuid"], "lib-C21190")
        self.assertEqual(add0["projectId"], "mock-project-uuid")
        self.assertEqual(add0["pageName"], "P1")
        self.assertFalse(add0["mirror"])
        # readback: source LINE + NET, Name visibility/position, flags, components, DRC
        self.assertTrue(all(g["wireOk"] and g["nameOk"] for g in r["readback"]["groups"]))
        self.assertTrue(all(f["ok"] for f in r["readback"]["flags"]))
        self.assertTrue(all(c["ok"] for c in r["readback"]["components"]))
        names = {g["key"]: g["names"][0] for g in r["readback"]["groups"]}
        self.assertFalse(names["w_5v"]["vis"])   # no label -> hidden
        self.assertTrue(names["w_led_a"]["vis"])  # label -> visible @(230,180)
        self.assertEqual((names["w_led_a"]["x"], names["w_led_a"]["y"]), (230, 180))
        self.assertFalse(names["w_gnd"]["vis"])
        flag_names = {f["key"]: f["names"] for f in r["readback"]["flags"]}
        self.assertTrue(flag_names["f_5v"][0]["vis"])
        self.assertTrue(flag_names["f_gnd"][0]["vis"])
        self.assertEqual(r["readback"]["labels"], [{"net": "LED_A", "wire": "w_led_a", "x": 230, "y": 180, "rot": 0, "ok": True}])
        self.assertEqual(r["drc"], {"before": 0, "after": 0, "items": [], "newItems": []})
        # final mock state: 2 components + 2 netflags, 3 wires, one save
        self.assertEqual(d["stateAfterFirst"], {"comps": 4, "wires": 3, "attrs": 7, "saves": 1})
        fs = d["finalState"]
        self.assertEqual(sorted(c["des"] for c in fs["comps"] if c["des"]), ["LED1", "R1"])
        self.assertEqual(sorted(w["net"] for w in fs["wires"]), ["+5V", "GND", "LED_A"])
        self.assertEqual(fs["saves"], 1)

    def test_keep_is_idempotent_and_writes_nothing(self):
        d = self.run_scenario("keep")
        first, second = d["first"], d["second"]
        self.assertTrue(first["ok"])
        self.assertEqual(first["mode"], "CREATE")
        self.assertTrue(second["ok"], second["errors"])
        self.assertEqual(second["mode"], "KEEP")
        self.assertFalse(second["saved"])
        self.assertTrue(second["keepVerified"])
        self.assertEqual(second["created"], {"components": [], "wires": [], "flags": []})
        first_calls = {k: v for k, v in self.call_counts(d["callsAfterFirst"]).items() if k != "drc"}
        second_calls = {k: v for k, v in self.call_counts(d["callsAfterSecond"]).items() if k != "drc"}
        self.assertEqual(first_calls, second_calls)  # no new write calls
        self.assertEqual(d["callsAfterSecond"]["drc"], d["callsAfterFirst"]["drc"] + 1)  # read-only DRC only
        self.assertEqual(d["callsAfterSecond"]["save"], 1)  # no second save
        self.assertEqual(d["finalState"]["saves"], 1)
        self.assertEqual(d["stateAfterFirst"], {"comps": 4, "wires": 3, "attrs": 7, "saves": 1})
        self.assertEqual(len(second["keep"]["components"]), 2)
        self.assertTrue(all(w["ok"] and w["nameOk"] for w in second["keep"]["wires"]))
        self.assertTrue(all(f["ok"] and f["nameOk"] for f in second["keep"]["flags"]))
        self.assertTrue(all(l["ok"] for l in second["keep"]["labels"]))

    def test_dev_null_aborts_before_any_create(self):
        d = self.run_scenario("dev_null")
        r = d["first"]
        self.assertFalse(r["ok"])
        self.assertIn("DEVICE_NOT_FOUND", {e["rule"] for e in r["errors"]})
        calls = self.call_counts(d["callsAfterFirst"])
        self.assertEqual(calls["componentAdd"], 0)
        self.assertEqual(calls["wireCreate"], 0)
        self.assertEqual(calls["netFlagCreate"], 0)
        self.assertEqual(calls["attrModify"], 0)
        self.assertEqual(calls["save"], 0)
        self.assertEqual(d["stateAfterFirst"]["comps"], 0)

    def test_pin_mismatch_aborts_before_wires_and_save(self):
        d = self.run_scenario("pin_mismatch")
        r = d["first"]
        self.assertFalse(r["ok"])
        self.assertTrue(r["aborted"])
        self.assertFalse(r["saved"])
        self.assertIn("PIN_PREDICTION_MISMATCH", {e["rule"] for e in r["errors"]})
        calls = self.call_counts(d["callsAfterFirst"])
        self.assertEqual(calls["componentAdd"], 2)
        self.assertEqual(calls["wireCreate"], 0)
        self.assertEqual(calls["netFlagCreate"], 0)
        self.assertEqual(calls["save"], 0)

    def test_existing_wire_conflict_blocks_all_writes(self):
        d = self.run_scenario("preflight_existing_wire")
        r = d["first"]
        self.assertFalse(r["ok"])
        self.assertEqual(r["mode"], "PREFLIGHT_FAILED")
        self.assertIn("WIRE_OVERLAP_EXISTING", {e["rule"] for e in r["errors"]})
        calls = self.call_counts(d["callsAfterFirst"])
        for key in ("componentAdd", "wireCreate", "netFlagCreate", "attrModify", "save"):
            self.assertEqual(calls[key], 0, f"{key} must not be called on preflight failure")
        self.assertEqual(d["stateAfterFirst"]["wires"], 1)  # only the pre-existing wire

    def test_partial_existing_refs_refuses_to_duplicate(self):
        d = self.run_scenario("partial_existing")
        r = d["first"]
        self.assertFalse(r["ok"])
        self.assertEqual(r["mode"], "KEEP")
        self.assertIn("PARTIAL_EXISTING_REFS", {e["rule"] for e in r["errors"]})
        calls = self.call_counts(d["callsAfterFirst"])
        for key in ("componentAdd", "wireCreate", "netFlagCreate", "attrModify", "save"):
            self.assertEqual(calls[key], 0, f"{key} must not be called when refs already exist")
        self.assertEqual(d["stateAfterFirst"]["comps"], 1)

    def test_keep_detects_tampering_without_writing(self):
        d = self.run_scenario("keep_tampered")
        first, second = d["first"], d["second"]
        self.assertTrue(first["ok"])
        self.assertFalse(second["ok"])
        self.assertEqual(second["mode"], "KEEP")
        self.assertFalse(second["keepVerified"])
        rules = {e["rule"] for e in second["errors"]}
        self.assertIn("EXISTING_COMPONENT_MISMATCH", rules)
        self.assertIn("KEEP_NAME_MISMATCH", rules)
        self.assertIn("KEEP_LABEL_MISMATCH", rules)
        first_calls = {k: v for k, v in self.call_counts(d["callsAfterFirst"]).items() if k != "drc"}
        second_calls = {k: v for k, v in self.call_counts(d["callsAfterSecond"]).items() if k != "drc"}
        self.assertEqual(first_calls, second_calls)  # no new write calls
        self.assertEqual(d["callsAfterSecond"]["drc"], d["callsAfterFirst"]["drc"] + 1)  # read-only DRC only

    def test_new_drc_is_reported_after_save(self):
        d = self.run_scenario("drc_new")
        r = d["first"]
        self.assertTrue(r["saved"])
        self.assertFalse(r["ok"])
        self.assertIn("DRC_NEW", {e["rule"] for e in r["errors"]})
        self.assertEqual(len(r["drc"]["newItems"]), 1)
        self.assertEqual(r["drc"]["newItems"][0]["rule"], "NEW_RULE")

    def test_page_mismatch_blocks_everything(self):
        d = self.run_scenario("page_mismatch")
        r = d["first"]
        self.assertFalse(r["ok"])
        self.assertEqual(r["mode"], "PREFLIGHT_FAILED")
        self.assertIn("NOT_ACTIVE_PAGE", {e["rule"] for e in r["errors"]})
        calls = self.call_counts(d["callsAfterFirst"])
        for key in ("componentAdd", "wireCreate", "netFlagCreate", "attrModify", "save"):
            self.assertEqual(calls[key], 0)

    def test_wire_create_failure_aborts_without_flags_or_save(self):
        d = self.run_scenario("wire_fail")
        r = d["first"]
        self.assertFalse(r["ok"])
        self.assertTrue(r["aborted"])
        self.assertFalse(r["saved"])
        self.assertIn("WIRE_CREATE_FAILED", {e["rule"] for e in r["errors"]})
        calls = self.call_counts(d["callsAfterFirst"])
        self.assertEqual(calls["componentAdd"], 2)
        self.assertEqual(calls["wireCreate"], 2)  # second call failed; loop stops
        self.assertEqual(calls["netFlagCreate"], 0)
        self.assertEqual(calls["save"], 0)

    def test_showname_defaults_and_wire_showname_runtime(self):
        raw = load_example_raw()
        raw["labels"] = []
        raw["wires"][1]["showName"] = True   # LED_A keeps auto Name visible at midpoint
        raw["flags"][0].pop("showName")      # Power -> default true
        raw["flags"][1].pop("showName")      # Ground -> default false (hidden)
        spec_path = self.tmp / "defaults.json"
        spec_path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        src = self.tmp / "defaults.src.js"
        js = self.tmp / "defaults.js"
        proc = run_cli("--spec", spec_path, "--out", src, "--compose", js)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        summary = json.loads(proc.stdout)
        self.assertIn("FLAG_SHOWNAME_DEFAULTED", {w["rule"] for w in summary["warnings"]})
        d = self.run_scenario("create", composed=js)
        r = d["first"]
        self.assertTrue(r["ok"], r["errors"])
        groups = {g["key"]: g for g in r["readback"]["groups"]}
        self.assertTrue(groups["w_led_a"]["nameOk"])
        n = groups["w_led_a"]["names"][0]
        self.assertTrue(n["vis"])
        self.assertEqual((n["x"], n["y"]), (230, 180))  # auto midpoint, no label move
        self.assertFalse(groups["w_5v"]["names"][0]["vis"])
        self.assertFalse(groups["w_gnd"]["names"][0]["vis"])
        flags = {f["key"]: f for f in r["readback"]["flags"]}
        self.assertTrue(flags["f_5v"]["names"][0]["vis"])
        self.assertFalse(flags["f_gnd"]["names"][0]["vis"])

    # ------------------------------------------------------------------ #
    # L-077: explicit NC pins + internal-short metadata at runtime (mock EDA only)
    # ------------------------------------------------------------------ #
    def generate_composed(self, name, raw):
        spec_path = self.tmp / f"{name}.json"
        spec_path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        src = self.tmp / f"{name}.src.js"
        js = self.tmp / f"{name}.js"
        proc = run_cli("--spec", spec_path, "--out", src, "--compose", js)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        summary = json.loads(proc.stdout)
        self.assertTrue(summary["ok"], summary)
        return src, js, summary

    def test_create_sets_nc_pins_after_pin_verify_and_reads_back(self):
        src, js, _summary = self.generate_composed("sw-nc", load_nc_raw())
        d = self.run_scenario("create", composed=js)
        r = d["first"]
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(r["mode"], "CREATE")
        self.assertTrue(r["saved"])
        self.assertFalse(r["aborted"])
        self.assertEqual(r["errors"], [])
        self.assertEqual([c["ref"] for c in r["created"]["components"]], ["SW1"])
        comp_id = r["created"]["components"][0]["id"]
        self.assertEqual([o["pin"] for o in r["ncOps"]], ["SW1.2", "SW1.4"])
        self.assertTrue(all(o["ok"] for o in r["ncOps"]))
        self.assertTrue(all(o["componentId"] == comp_id for o in r["ncOps"]))
        # pin.primitiveId is already "<compId>-eN" in the mock (same full format as real EDA / set-nc.js pinId)
        self.assertEqual([o["pinId"] for o in r["ncOps"]], [comp_id + "-e2", comp_id + "-e4"])
        calls = d["callsAfterFirst"]
        self.assertEqual(len(calls["ncSet"]), 2)
        for call, op in zip(calls["ncSet"], r["ncOps"]):
            self.assertEqual(call["projectId"], "mock-project-uuid")
            self.assertEqual(call["schematicName"], "Schematic1")
            self.assertEqual(call["pageName"], "P1")
            self.assertEqual(call["primitiveId"], comp_id)
            self.assertEqual(call["pinId"], op["pinId"])
            self.assertIs(call["noConnect"], True)
        # NC pins never get wires or nets: only the two representative-pin flag stubs are created
        self.assertEqual([w["net"] for w in calls["wireCreate"]], ["+5V", "GND"])
        self.assertEqual([w["segs"] for w in calls["wireCreate"]], [[[140, 170, 180, 170]], [[140, 130, 180, 130]]])
        self.assertEqual([f["net"] for f in calls["netFlagCreate"]], ["+5V", "GND"])
        self.assertEqual(calls["save"], 1)
        self.assertTrue(r["okAllNc"])
        self.assertEqual([(x["pin"], x["noConnected"], x["ok"]) for x in r["readback"]["ncPins"]],
                         [("SW1.2", True, True), ("SW1.4", True, True)])
        self.assertEqual(r["drc"], {"before": 0, "after": 0, "items": [], "newItems": []})
        fs = d["finalState"]
        sw = [c for c in fs["comps"] if c["des"] == "SW1"][0]
        self.assertEqual({p["n"]: p["nc"] for p in sw["pins"]}, {"1": False, "2": True, "3": False, "4": True})
        # The generated SPEC carries ncPins / internalConnectedPins / netMembers (NC pins not in netMembers)
        emb = embedded_spec(src.read_text(encoding="utf-8"))
        norm, errors, _warnings = cg.normalize_and_validate(load_nc_raw())
        self.assertEqual(errors, [])
        self.assertEqual(emb, norm)
        self.assertEqual(emb["ncPins"], ["SW1.2", "SW1.4"])
        self.assertEqual(emb["components"][0]["internalConnectedPins"], [["1", "2"], ["3", "4"]])
        self.assertEqual(emb["netMembers"], {"+5V": ["SW1.1"], "GND": ["SW1.3"]})

    def test_keep_verifies_nc_readonly_and_detects_tampering(self):
        _src, js, _summary = self.generate_composed("sw-nc", load_nc_raw())
        d = self.run_scenario("keep_nc", composed=js)
        first, second = d["first"], d["second"]
        self.assertTrue(first["ok"], first["errors"])
        self.assertTrue(second["ok"], second["errors"])
        self.assertEqual(second["mode"], "KEEP")
        self.assertTrue(second["keepVerified"])
        self.assertFalse(second["saved"])
        self.assertEqual([(n["pin"], n["noConnected"], n["ok"]) for n in second["keep"]["ncPins"]],
                         [("SW1.2", True, True), ("SW1.4", True, True)])
        self.assertEqual(len(d["callsAfterSecond"]["ncSet"]), 2)  # KEEP never re-writes NC
        self.assertEqual(d["callsAfterSecond"]["save"], 1)
        self.assertEqual(d["callsAfterSecond"]["wireCreate"], d["callsAfterFirst"]["wireCreate"])
        self.assertEqual(d["callsAfterSecond"]["componentAdd"], d["callsAfterFirst"]["componentAdd"])

        d2 = self.run_scenario("keep_nc_tampered", composed=js)
        self.assertTrue(d2["first"]["ok"], d2["first"]["errors"])
        second2 = d2["second"]
        self.assertFalse(second2["ok"])
        self.assertEqual(second2["mode"], "KEEP")
        self.assertFalse(second2["keepVerified"])
        self.assertIn("KEEP_NC_MISMATCH", {e["rule"] for e in second2["errors"]})
        self.assertEqual(len(d2["callsAfterSecond"]["ncSet"]), 2)
        self.assertEqual(d2["callsAfterSecond"]["save"], 1)

    def test_nc_failures_abort_before_wires_and_save(self):
        _src, js, _summary = self.generate_composed("sw-nc", load_nc_raw())
        for scenario, rule, expected_nc_calls in [
            ("nc_fail", "NC_SET_FAILED", 1),
            ("nc_throw", "NC_SET_FAILED", 2),
            ("nc_readback_false", "NC_READBACK_MISMATCH", 2),
        ]:
            with self.subTest(scenario=scenario):
                d = self.run_scenario(scenario, composed=js)
                r = d["first"]
                self.assertFalse(r["ok"])
                self.assertTrue(r["aborted"])
                self.assertFalse(r["saved"])
                self.assertIn(rule, {e["rule"] for e in r["errors"]})
                calls = self.call_counts(d["callsAfterFirst"])
                self.assertEqual(calls["componentAdd"], 1)
                self.assertEqual(calls["ncSet"], expected_nc_calls)
                self.assertEqual(calls["wireCreate"], 0)
                self.assertEqual(calls["netFlagCreate"], 0)
                self.assertEqual(calls["save"], 0)
                self.assertEqual(d["stateAfterFirst"]["wires"], 0)

    def test_l079_readability_rules_mirror_on_c3_clusters(self):
        """L-079 静态镜像：对 C3 旧簇规格逐簇断言新规则命中的错误码（与 preflight.js 同口径）。"""
        expected = {
            "c11-usbc.json": [],
            "c12-ldo.json": ["CAP_GND_FLAG_NOT_CENTERED", "CAP_GND_FLAG_NOT_CENTERED", "CAP_GND_NODE_DOGLEG"],
            "c13-pwr-led.json": [],
            "c21-mcu.json": ["CAP_GND_FLAG_NOT_CENTERED", "DECOUPLING_CAP_WRONG_SIDE", "DECOUPLING_CAP_WRONG_SIDE"],
            "c22-rst-boot.json": [
                "INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST",
                "INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST",
                "INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST",
                "INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST",
                "SWITCH_NET_APPROACH_AGAINST_NET",
                "SWITCH_NET_APPROACH_AGAINST_NET",
                "SWITCH_NET_LABEL_SIDE_INCONSISTENT",
            ],
            "c23-usb-series.json": [],
            "c31-j2.json": [],
            "c32-j3.json": [],
            "c33-user-led.json": ["LABEL_TEXT_OVERLAPS_COMPONENT", "LABEL_TEXT_OVERLAPS_PIN"],
        }
        rule_names = {
            "LABEL_TEXT_OVERLAPS_PIN", "LABEL_TEXT_OVERLAPS_COMPONENT", "LABEL_TEXT_OVERLAPS_LABEL",
            "CAP_GND_FLAG_NOT_CENTERED", "CAP_GND_NODE_DOGLEG", "DECOUPLING_CAP_WRONG_SIDE",
            "INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST", "SWITCH_NET_APPROACH_AGAINST_NET",
            "SWITCH_NET_APPROACH_SIDE_INCONSISTENT", "SWITCH_NET_LABEL_SIDE_INCONSISTENT",
        }
        clusters_dir = ROOT / "design" / "esp32c3-minimal" / "clusters"
        total = 0
        for name, exp in expected.items():
            raw = json.loads((clusters_dir / name).read_text(encoding="utf-8"))
            _spec, errors, _warnings = cg.normalize_and_validate(raw)
            got = sorted(e["rule"] for e in errors)
            self.assertEqual(got, sorted(exp), f"{name}: errors={got}")
            new = [e for e in errors if e.get("rule") in rule_names]
            self.assertEqual(sorted(e["rule"] for e in new), sorted(exp), name)
            total += len(new)
        self.assertEqual(total, 15)


if __name__ == "__main__":
    unittest.main(verbosity=2)
