// GENERATED from uno-c4c5-apply-p2.src.js by scripts/lib/compose_code_file.py — do not edit directly.
// 修改生成逻辑请改 .src.js 或 scripts/lib/preflight.js，然后重新 compose。
/**
 * uno-c4c5-apply-p2.src.js — E30：P2 电源/复位指示页 c4/c5 整簇重画（本地 HALF_OFFLINE）
 *
 * 仅改 P2（0603b73e03590200）的 c4（SW1/R5/C5）与 c5（LED1/R6/R7/LED2）：
 *   - c4：C5 竖直（rot270，pin1 DTR 上/pin2 RESET 下）；R5 上移，RESET 走左侧树；
 *          +5V → Power 符号；SW1.3/4 就近共用一个 Ground；SW1.1/2 与 R5.1/C5.2 画 RESET 树；
 *          从 RESET 三岔点 (380,550) 向左引专用标签支线到 (350,550)，RESET Name 放支线末端 (350,550)，
 *          不再把 Name 压在 R5 到主干的那段竖线上；SW1.1 从 C5.2 下引、SW1.2 从 (420,480) 分支到 (460,480) 再下到 (460,460)。
 *   - c5：两路横向链：+5V→R6→LED1→Ground；D13→R7→D13_LED→LED2→Ground；
 *          LED1 旋 180 成 A 左 K 右；LED2 保持 rot0 移到右上行下方；Power/Ground 用符号。
 *   - c4/c5 旧 9 根线全删；保留 P2 c3 U3 簇的 5 根线；不改其他页。
 *
 * 运行前：需按半离线本地工程 PID（当前 06510fed…）和本地工程树的活动页 UUID。
 * 生成：python scripts/lib/compose_code_file.py scripts/build/uno-c4c5-apply-p2.src.js scripts/build/uno-c4c5-apply-p2.js
 */
/*
 * preflight.js — 生成期断言共享模块（AGENTS 硬约束 19）
 *
 * 用法（生成器源码）:
 *   // @@include ../lib/preflight.js
 *   const pf = __lcedaPreflight.createPreflight();
 *   pf.assertGridPoints(...); ...
 *   if (pf.errors.length) return { ok:false, errors:pf.errors };
 *
 * 也可在 Node 中 require() 做离线单测；本模块不访问 EDA API。
 */
(function initPreflight(root, factory) {
  const api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.__lcedaPreflight = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function makePreflightApi() {
  const EPS = 1e-6;
  const GRID = 5;
  const KEY = (x, y) => `${Number(x)},${Number(y)}`;
  const normRot = (r) => ((Number(r || 0) % 360) + 360) % 360;
  const onGrid = (n) => Math.abs(Number(n) / GRID - Math.round(Number(n) / GRID)) < EPS;
  const segPts = (s) => [{ x: Number(s[0]), y: Number(s[1]) }, { x: Number(s[2]), y: Number(s[3]) }];

  function pointOnSegment(p, s) {
    const x1 = Number(s[0]), y1 = Number(s[1]), x2 = Number(s[2]), y2 = Number(s[3]);
    const dx = x2 - x1, dy = y2 - y1;
    const cross = (p.x - x1) * dy - (p.y - y1) * dx;
    if (Math.abs(cross) > EPS) return false;
    return p.x >= Math.min(x1, x2) - EPS && p.x <= Math.max(x1, x2) + EPS
      && p.y >= Math.min(y1, y2) - EPS && p.y <= Math.max(y1, y2) + EPS;
  }

  function collinearOverlap(a, b) {
    const ax1 = Math.min(a[0], a[2]), ax2 = Math.max(a[0], a[2]);
    const ay1 = Math.min(a[1], a[3]), ay2 = Math.max(a[1], a[3]);
    const bx1 = Math.min(b[0], b[2]), bx2 = Math.max(b[0], b[2]);
    const by1 = Math.min(b[1], b[3]), by2 = Math.max(b[1], b[3]);
    const aH = Math.abs(Number(a[1]) - Number(a[3])) < EPS;
    const bH = Math.abs(Number(b[1]) - Number(b[3])) < EPS;
    if (aH && bH) return Math.abs(a[1] - b[1]) < EPS && Math.min(ax2, bx2) - Math.max(ax1, bx1) > EPS;
    const aV = Math.abs(Number(a[0]) - Number(a[2])) < EPS;
    const bV = Math.abs(Number(b[0]) - Number(b[2])) < EPS;
    if (aV && bV) return Math.abs(a[0] - b[0]) < EPS && Math.min(ay2, by2) - Math.max(ay1, by1) > EPS;
    return false;
  }

  function createPreflight() {
    const errors = [];
    const warnings = [];
    const err = (rule, msg, detail) => errors.push({ rule, msg, ...(detail === undefined ? {} : { detail }) });
    const warn = (rule, msg, detail) => warnings.push({ rule, msg, ...(detail === undefined ? {} : { detail }) });

    // ① 5 栅格：项目 {x,y,label?}；也接受直接坐标 [x,y]
    function assertGridPoints(points, scope = 'points') {
      points.forEach((raw, i) => {
        const p = Array.isArray(raw) ? { x: raw[0], y: raw[1] } : raw;
        if (!Number.isFinite(Number(p.x)) || !Number.isFinite(Number(p.y))) {
          err('GRID_NUMBER', `${scope}[${i}] coordinates not finite`, p);
        } else if (!onGrid(p.x) || !onGrid(p.y)) {
          err('OFF_GRID', `${scope}[${i}] ${p.label || ''} (${p.x},${p.y}) not on ${GRID} grid`);
        }
      });
    }

    // ②③ 段/组语义：正交、非零、无重复段；每组必须连通且无环（连通树）
    function assertWireGroups(groups) {
      const seen = new Map();
      for (const g of groups) {
        if (!g.key) err('GROUP_KEY', 'wire group missing key');
        if (!g.net) err('GROUP_NET', `group ${g.key || '?'} missing net`);
        const segs = Array.isArray(g.segs) ? g.segs : [];
        if (!segs.length) { err('GROUP_EMPTY', `group ${g.key || '?'} has no segments`); continue; }
        const vertices = new Set();
        const parent = new Map();
        const find = (k) => {
          if (!parent.has(k)) parent.set(k, k);
          let r = k;
          while (parent.get(r) !== r) r = parent.get(r);
          while (parent.get(k) !== r) { const n = parent.get(k); parent.set(k, r); k = n; }
          return r;
        };
        const union = (a, b) => {
          const ra = find(a), rb = find(b);
          if (ra === rb) return false;
          parent.set(ra, rb);
          return true;
        };
        for (let i = 0; i < segs.length; i++) {
          const s = segs[i];
          if (!Array.isArray(s) || s.length !== 4 || s.some((v) => !Number.isFinite(Number(v)))) {
            err('SEG_FORMAT', `group ${g.key} seg[${i}] must be [x1,y1,x2,y2]`, s);
            continue;
          }
          const [x1, y1, x2, y2] = s.map(Number);
          if (!onGrid(x1) || !onGrid(y1) || !onGrid(x2) || !onGrid(y2)) {
            err('SEG_OFF_GRID', `group ${g.key} seg[${i}] off ${GRID} grid`, s);
          }
          if (x1 !== x2 && y1 !== y2) err('SEG_DIAGONAL', `group ${g.key} seg[${i}] not orthogonal`, s);
          if (Math.abs(x1 - x2) < EPS && Math.abs(y1 - y2) < EPS) err('SEG_ZERO_LENGTH', `group ${g.key} seg[${i}] zero length`, s);
          const a = KEY(Math.min(x1, x2), Math.min(y1, y2));
          const b = KEY(Math.max(x1, x2), Math.max(y1, y2));
          const sk = `${a}|${b}`;
          if (seen.has(sk)) err('SEG_DUPLICATE', `segment ${sk} duplicated (${seen.get(sk)} vs ${g.key})`);
          else seen.set(sk, g.key);
          vertices.add(KEY(x1, y1)); vertices.add(KEY(x2, y2));
          if (!union(KEY(x1, y1), KEY(x2, y2))) err('GROUP_CYCLE', `group ${g.key} seg[${i}] creates a cycle`);
        }
        if (vertices.size > 1) {
          const roots = new Set([...vertices].map(find));
          if (roots.size !== 1) err('GROUP_DISCONNECTED', `group ${g.key} has ${roots.size} disconnected components`);
        }
      }
    }

    // ④ 冲突：新线段不得与未删除旧线重叠，也不得让任一端点落在旧线上（十字中段穿越不算电气接触）
    function assertWireConflicts(groups, existingSegs = []) {
      for (const g of groups) {
        for (let i = 0; i < (g.segs || []).length; i++) {
          const s = g.segs[i];
          for (const ex of existingSegs) {
            if (collinearOverlap(s, ex)) {
              err('WIRE_OVERLAP_EXISTING', `new group ${g.key} seg[${i}] overlaps existing wire`, { new: s, existing: ex });
              continue;
            }
            for (const p of segPts(s)) {
              if (pointOnSegment(p, ex)) {
                err('WIRE_TOUCHES_EXISTING', `new group ${g.key} seg[${i}] endpoint touches existing wire`, { point: p, existing: ex });
              }
            }
            for (const p of segPts(ex)) {
              if (pointOnSegment(p, s)) {
                err('WIRE_TOUCHES_EXISTING', `existing wire endpoint lies on new group ${g.key} seg[${i}]`, { point: p, existing: ex });
              }
            }
          }
        }
      }
    }

    // ⑤ 引脚/标签不得坐标重合；共行/共列允许
    function assertCoincidence(pins = [], labels = []) {
      for (const [kind, items] of [['PIN', pins], ['LABEL', labels]]) {
        const seen = new Map();
        items.forEach((raw, i) => {
          const x = Number(raw.x), y = Number(raw.y);
          if (!Number.isFinite(x) || !Number.isFinite(y)) return;
          const k = KEY(x, y);
          if (seen.has(k)) err(`${kind}_COINCIDENT`, `${kind} coincidence at (${x},${y})`, { a: seen.get(k), b: raw });
          else seen.set(k, raw.label || raw.name || raw.des || raw.text || `#${i}`);
        });
      }
    }

    // ⑥ 符号：类型/朝向；锚点必须落在某根新线端点；不得与器件引脚坐标重合
    function assertSymbols(flags = [], wireEndpoints = [], componentPins = []) {
      const allowed = new Set(['Power', 'Ground', 'AnalogGround', 'ProtectGround']);
      const pinKeys = new Set(componentPins.map((p) => KEY(p.x, p.y)));
      const endKeys = new Set(wireEndpoints.map((p) => KEY(p.x, p.y)));
      for (const f of flags) {
        if (!allowed.has(f.type)) err('FLAG_TYPE', `flag ${f.key || f.net} unsupported type ${f.type}`);
        if (![0, 90, 180, 270].includes(normRot(f.rot))) err('FLAG_ROTATION', `flag ${f.key || f.net} rotation ${f.rot}`);
        if (!onGrid(f.x) || !onGrid(f.y)) err('FLAG_OFF_GRID', `flag ${f.key || f.net} off grid`, { x: f.x, y: f.y });
        if (!endKeys.has(KEY(f.x, f.y))) err('FLAG_NOT_ON_WIRE_ENDPOINT', `flag ${f.key || f.net} @(${f.x},${f.y}) not a new-wire endpoint`);
        if (pinKeys.has(KEY(f.x, f.y))) err('FLAG_PIN_COINCIDES_COMPONENT_PIN', `flag ${f.key || f.net} pin coincides with component pin`, { x: f.x, y: f.y });
      }
    }

    // ⑦ 朝向：滤波/去耦电容须竖直；电阻/二极管横向
    function assertOrientations(comps = []) {
      for (const c of comps) {
        const r = normRot(c.rot);
        if (c.kind === 'cap' && r !== 90 && r !== 270) err('CAP_NOT_VERTICAL', `${c.des} rotation ${r} is not 90/270`);
        if (['resistor', 'diode', 'led'].includes(c.kind) && r !== 0 && r !== 180) err('RES_DIODE_NOT_HORIZONTAL', `${c.des} rotation ${r} is not 0/180`);
      }
    }

    // ⑧ 标签锚点落 5 栅格且标签之间不重合（列/行间距另由 plan 校验）
    function assertLabels(labels = []) {
      assertGridPoints(labels.map((l) => ({ x: l.x, y: l.y, label: l.text || l.net || 'label' })), 'labels');
      assertCoincidence([], labels);
    }
    function assertColumn(column = [], spacing = 10) {
      if (!column.length) return;
      const x = Number(column[0].x);
      const ys = column.map((p) => Number(p.y)).sort((a, b) => a - b);
      column.forEach((p) => { if (Number(p.x) !== x) err('LABEL_COLUMN_X', `column x mismatch: ${p.x} != ${x}`); });
      for (let i = 1; i < ys.length; i++) if (Math.abs(ys[i] - ys[i - 1] - spacing) > 0.01) err('LABEL_COLUMN_SPACING', `column spacing ${ys[i] - ys[i - 1]} != ${spacing}`, { x, y1: ys[i - 1], y2: ys[i] });
    }

    // ⑨ 点在所属框内并留 margin；线段/器件点由调用者展开传入
    function assertInsideBox(points = [], box, margin = 0, scope = 'box') {
      for (const p of points) {
        if (Number(p.x) < box.x1 + margin || Number(p.x) > box.x2 - margin
          || Number(p.y) < box.y1 + margin || Number(p.y) > box.y2 - margin) {
          err('OUTSIDE_BOX', `${scope} point ${p.label || ''} (${p.x},${p.y}) outside [${box.x1 + margin},${box.y1 + margin}..${box.x2 - margin},${box.y2 - margin}]`);
        }
      }
    }

    return {
      errors, warnings, err, warn, assertGridPoints, assertWireGroups, assertWireConflicts,
      assertCoincidence, assertSymbols, assertOrientations, assertLabels, assertColumn, assertInsideBox,
      summary: () => ({ ok: errors.length === 0, errors, warnings }),
    };
  }

  return { createPreflight, pointOnSegment, collinearOverlap, onGrid, normRot };
});
const PID = '06510fed4095edb453cb41b70b00c1d1f09f67e935ab59a5028c7c84fcdfd881';
const PAGE = '0603b73e03590200';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const t0 = Date.now();
const out = { kind: 'uno-c4c5-apply-p2', steps: [] };
const mark = (k, extra) => out.steps.push({ k, ms: Date.now() - t0, ...(extra || {}) });

const REMOVE_WIRES = [
  '8d2cc01fecb0c9ae', // c4 +5V
  '1d05ea79675dc29b', // c4 DTR
  'cee6097c1d6b4905', // c4 GND
  '8821b97cf447ff22', // c4 RESET
  '2e7d2574d3ae4c30', // c5 +5V
  'd0b6c2963b66643b', // c5 D13
  'd7c483ff4404ab53', // c5 D13_LED
  '1d544eda1bcfe946', // c5 GND
  '1888279be834d572', // c5 PWR_LED
];

const MOVES = [
  { des: 'R5', id: '3d574f503a8d2f9e', x: 420, y: 650, rot: 0, kind: 'resistor' },
  { des: 'C5', id: '322736b9f4959871', x: 420, y: 570, rot: 270, kind: 'cap' },
  { des: 'R6', id: 'fe1e6f85f1d6abb8', x: 710, y: 620, rot: 0, kind: 'resistor' },
  { des: 'LED1', id: '4b0c537525f53a42', x: 810, y: 620, rot: 180, kind: 'led' },
  { des: 'R7', id: 'db0308e21867f071', x: 950, y: 450, rot: 0, kind: 'resistor' },
  { des: 'LED2', id: '72dca07e82013723', x: 1040, y: 455, rot: 0, kind: 'led' },
];

// 预测的 rot 后引脚世界坐标（用于落盘前冲突/重合断言；写入后再用 API 实测核对）。
const EXPECTED_PINS = {
  R5: [{ n: '2', x: 440, y: 650 }, { n: '1', x: 400, y: 650 }],
  C5: [{ n: '1', x: 420, y: 590 }, { n: '2', x: 420, y: 550 }],
  R6: [{ n: '2', x: 730, y: 620 }, { n: '1', x: 690, y: 620 }],
  LED1: [{ n: '2', x: 790, y: 620 }, { n: '1', x: 830, y: 620 }],
  R7: [{ n: '2', x: 970, y: 450 }, { n: '1', x: 930, y: 450 }],
  LED2: [{ n: '2', x: 1060, y: 450 }, { n: '1', x: 1020, y: 450 }],
};

const FLAGS = [
  { key: 'C4_5V', type: 'Power', net: '+5V', x: 480, y: 650, rot: 0 },
  { key: 'C4_GND', type: 'Ground', net: 'GND', x: 440, y: 410, rot: 0 },
  { key: 'C5_5V', type: 'Power', net: '+5V', x: 650, y: 620, rot: 0 },
  { key: 'C5_GND1', type: 'Ground', net: 'GND', x: 870, y: 620, rot: 0 },
  { key: 'C5_GND2', type: 'Ground', net: 'GND', x: 1100, y: 450, rot: 0 },
];

// showName=false → 自动 Name 隐藏（Power/Ground 由符号显名）；showName=true → 留在线上显示。
const GROUPS = [
  { key: 'C4_5V', net: '+5V', cluster: 'c4', showName: false, segs: [[440, 650, 480, 650]] },
  { key: 'C4_DTR', net: 'DTR', cluster: 'c4', showName: true, labelAt: { x: 450, y: 590, rot: 0 }, segs: [[420, 590, 480, 590]] },
  {
    key: 'C4_RESET', net: 'RESET', cluster: 'c4', showName: true, labelAt: { x: 350, y: 550, rot: 0 },
    segs: [
      [380, 550, 350, 550], [380, 550, 380, 650], [380, 650, 400, 650], [380, 550, 420, 550],
      [420, 550, 420, 480], [420, 480, 460, 480], [460, 480, 460, 460], [420, 480, 420, 460],
    ],
  },
  {
    key: 'C4_GND', net: 'GND', cluster: 'c4', showName: false,
    segs: [[420, 430, 420, 410], [420, 410, 440, 410], [460, 430, 460, 410], [460, 410, 440, 410]],
  },
  { key: 'C5_5V', net: '+5V', cluster: 'c5', showName: false, segs: [[650, 620, 690, 620]] },
  { key: 'C5_PWR_LED', net: 'PWR_LED', cluster: 'c5', showName: true, labelAt: { x: 760, y: 620, rot: 0 }, segs: [[730, 620, 790, 620]] },
  { key: 'C5_GND1', net: 'GND', cluster: 'c5', showName: false, segs: [[830, 620, 870, 620]] },
  { key: 'C5_D13', net: 'D13', cluster: 'c5', showName: true, labelAt: { x: 900, y: 450, rot: 0 }, segs: [[870, 450, 930, 450]] },
  { key: 'C5_D13_LED', net: 'D13_LED', cluster: 'c5', showName: true, labelAt: { x: 995, y: 450, rot: 0 }, segs: [[970, 450, 1020, 450]] },
  { key: 'C5_GND2', net: 'GND', cluster: 'c5', showName: false, segs: [[1060, 450, 1100, 450]] },
];

const BOXES = {
  c4: { x1: 330, y1: 20, x2: 550, y2: 760 },
  c5: { x1: 580, y1: 20, x2: 1150, y2: 760 },
};
const MARGIN = 20;

const parseSrc = (src) => {
  const recs = [];
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||');
    if (p < 0) continue;
    try {
      const head = JSON.parse(ln.slice(0, p).trim());
      const bs = ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim();
      recs.push({ type: head.type, id: head.id, body: JSON.parse(bs) });
    } catch (e) { /* blank LINE shells etc. */ }
  }
  return recs;
};
const canon = (s) => {
  const x1 = Number(s[0]), y1 = Number(s[1]), x2 = Number(s[2]), y2 = Number(s[3]);
  const sw = (x1 > x2) || (x1 === x2 && y1 > y2);
  return sw ? [x2, y2, x1, y1] : [x1, y1, x2, y2];
};
const segKey = (s) => canon(s).join(',');
const segsKey = (arr) => arr.map(segKey).sort().join('|');
const near = (a, b) => Math.abs(Number(a) - Number(b)) < 0.01;

async function readState() {
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  const src = await eda.sys_FileManager.getDocumentSource('active');
  const srcGroups = {};
  for (const r of parseSrc(src)) {
    if (r.type === 'LINE' && r.body && r.body.lineGroup) {
      const g = String(r.body.lineGroup);
      (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).lines.push([
        Number(r.body.startX), -Number(r.body.startY), Number(r.body.endX), -Number(r.body.endY),
      ]);
    }
    if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) {
      const g = String(r.body.parentId);
      (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).nets.push(String(r.body.value));
    }
  }
  return { ws, cs, attrs, srcGroups };
}

const allWireEndpoints = () => GROUPS.flatMap((g) => g.segs.flatMap((s) => [{ x: s[0], y: s[1] }, { x: s[2], y: s[3] }]));
const allPlannedPoints = () => [
  ...MOVES.map((m) => ({ x: m.x, y: m.y, label: m.des })),
  ...Object.values(EXPECTED_PINS).flat().map((p) => ({ x: p.x, y: p.y, label: p.n })),
  { x: 440, y: 450, label: 'SW1' }, { x: 420, y: 460, label: 'SW1.1' }, { x: 460, y: 460, label: 'SW1.2' },
  { x: 420, y: 430, label: 'SW1.3' }, { x: 460, y: 430, label: 'SW1.4' },
  ...allWireEndpoints(),
  ...FLAGS.map((f) => ({ x: f.x, y: f.y, label: f.key })),
  ...GROUPS.filter((g) => g.labelAt).map((g) => ({ ...g.labelAt, label: g.net })),
];

try {
  const tab = PAGE + '@' + PID;
  await eda.dmt_EditorControl.openDocument(PAGE).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
  await sleep(900);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.current = cur ? { uuid: cur.uuid, name: cur.name } : null;
  if (!cur || cur.uuid !== PAGE) throw new Error('NOT_ACTIVE_PAGE ' + JSON.stringify(out.current));

  const st0 = await readState();
  out.before = { wires: st0.ws.length, comps: st0.cs.length };
  out.oldPresent = {
    wires: REMOVE_WIRES.filter((id) => st0.ws.some((w) => String(w.primitiveId) === id)),
    flags: [],
  };
  if (out.oldPresent.wires.length !== REMOVE_WIRES.length) throw new Error('REMOVE_WIRES_NOT_COMPLETE ' + JSON.stringify(out.oldPresent));

  // 生成期断言：全部通过才会发第一次写调用
  const pf = __lcedaPreflight.createPreflight();
  const oldSet = new Set(REMOVE_WIRES);
  const existingSegs = [];
  for (const [id, sg] of Object.entries(st0.srcGroups)) if (!oldSet.has(id)) existingSegs.push(...sg.lines);

  pf.assertGridPoints(allPlannedPoints(), 'planned');
  pf.assertWireGroups(GROUPS);
  pf.assertWireConflicts(GROUPS, existingSegs);
  pf.assertOrientations(MOVES);

  // 预测活动引脚：未动器件读实际；动过的 6 个用 EXPECTED_PINS 替换。
  const plannedPins = [];
  for (const c of st0.cs) {
    let des = null;
    try { des = c.getState_Designator(); } catch (e) {}
    if (!des) continue;
    if (EXPECTED_PINS[des]) {
      for (const p of EXPECTED_PINS[des]) plannedPins.push({ x: p.x, y: p.y, label: des + '.' + p.n });
    } else {
      const ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) || [];
      for (const p of ps) plannedPins.push({ x: p.x, y: p.y, label: des + '.' + String(p.pinNumber ?? p.number) });
    }
  }
  const plannedLabels = GROUPS.filter((g) => g.showName).map((g) => ({ x: g.labelAt.x, y: g.labelAt.y, text: g.net }));
  pf.assertCoincidence(plannedPins, plannedLabels);
  pf.assertLabels(plannedLabels);
  pf.assertSymbols(FLAGS, allWireEndpoints(), plannedPins);

  for (const cluster of ['c4', 'c5']) {
    pf.assertInsideBox(
      allPlannedPoints().filter((p) => {
        if (cluster === 'c4') return (p.x <= 550) && p.x >= 330 && !(p.label && /^(C5_|R6|R7|LED)/.test(p.label));
        return p.x >= 580;
      }),
      BOXES[cluster], MARGIN, cluster,
    );
  }
  out.preflight = pf.summary();
  mark('preflight', { errors: pf.errors.length });
  if (pf.errors.length) { out.aborted = true; out.totalMs = Date.now() - t0; return out; }

  // 1) 删旧线（只删列出的 9 根）
  out.delWires = await eda.sch_PrimitiveWire.delete(REMOVE_WIRES);
  await sleep(1200);
  mark('deletedOldWires');

  // 2) 移动/旋转器件
  out.moves = [];
  for (const m of MOVES) {
    let ret = null, err = null;
    try { ret = await eda.sch_PrimitiveComponent.modify(m.id, { x: m.x, y: m.y, rotation: m.rot }); }
    catch (e) { err = String(e).slice(0, 200); }
    out.moves.push({ des: m.des, ret, err });
    await sleep(500);
  }
  await sleep(900);

  // 读实际引脚并核对预测
  out.actualMovedPins = {};
  for (const m of MOVES) {
    const ps = ((await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(m.id)) || []).map((p) => ({ n: String(p.pinNumber ?? p.number), x: p.x, y: p.y, rot: p.rotation }));
    out.actualMovedPins[m.des] = ps;
    const exp = EXPECTED_PINS[m.des];
    for (const e of exp) {
      const hit = ps.find((p) => p.n === e.n && near(p.x, e.x) && near(p.y, e.y));
      if (!hit) pf.err('PIN_PREDICTION_MISMATCH', `${m.des}.${e.n} expected (${e.x},${e.y})`, { actual: ps });
    }
  }
  if (pf.errors.length) {
    out.abortedAfterMove = true;
    out.preflight = pf.summary();
    out.totalMs = Date.now() - t0;
    return out;
  }
  mark('moved');

  // 3) 建新线：每组一次 create(完整 segs, net)
  out.created = [];
  for (const g of GROUPS) {
    let r = null, err = null;
    try { r = await eda.sch_PrimitiveWire.create(g.segs, g.net); } catch (e) { err = String(e).slice(0, 200); }
    const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
    out.created.push({ key: g.key, net: g.net, id, err });
    await sleep(220);
  }
  await sleep(800);
  mark('createdWires');

  // 4) 建 netflag
  out.flagsCreated = [];
  for (const f of FLAGS) {
    let r = null, err = null;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, f.rot, false); } catch (e) { err = String(e).slice(0, 200); }
    const id = r && r.primitiveId ? String(r.primitiveId) : null;
    out.flagsCreated.push({ key: f.key, id, type: f.type, net: f.net, x: f.x, y: f.y, rot: f.rot, err });
    await sleep(220);
  }
  await sleep(900);
  mark('createdFlags');

  // 5) netflag 的 Name 必须显示（Power 自动可见；Ground 的 createNetFlag(..., false) 默认隐藏，需要显式打开）
  const stFlag = await readState();
  out.flagNameOps = [];
  for (const fc of out.flagsCreated) {
    if (!fc.id) continue;
    const fNames = stFlag.attrs.filter((a) => String(a.parentPrimitiveId) === fc.id && a.key === 'Name');
    for (const a of fNames) {
      if (a.valueVisible === false) {
        let r = null, err = null;
        try { r = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: true }); }
        catch (e) { err = String(e).slice(0, 160); }
        out.flagNameOps.push({ key: fc.key, attrId: a.primitiveId, value: String(a.value), r, err });
        await sleep(100);
      }
    }
  }
  await sleep(500);
  mark('flagNamesShown');

  // 6) 依据实测 wire id 读 Name；Power/Ground 组隐藏；信号组显示 + 固定锚点（RESET 从自动位挪到列）
  const st1 = await readState();
  const createdByKey = Object.fromEntries(out.created.map((x) => [x.key, x.id]));
  out.nameOps = [];
  for (const g of GROUPS) {
    const id = createdByKey[g.key];
    const names = st1.attrs.filter((a) => String(a.parentPrimitiveId) === id && a.key === 'Name');
    if (names.length !== 1) pf.err('NAME_COUNT', `${g.key} expected exactly 1 Name, got ${names.length}`, names.map((a) => a.primitiveId));
    for (const a of names) {
      const patch = g.showName
        ? { valueVisible: true, x: g.labelAt.x, y: g.labelAt.y, rotation: g.labelAt.rot || 0 }
        : { valueVisible: false };
      let r = null, err = null;
      try { r = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, patch); } catch (e) { err = String(e).slice(0, 160); }
      out.nameOps.push({ key: g.key, attrId: a.primitiveId, text: String(a.value), patch, r, err });
      await sleep(90);
    }
  }
  await sleep(900);
  mark('nameOps');

  // 6) 保存；回读实测；DRC
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 160));
  await sleep(1300);
  const st2 = await readState();
  out.after = { wires: st2.ws.length, comps: st2.cs.length };

  // 组几何按源 LINE 核对（不数 API 伪值）
  out.groupChecks = [];
  let okAll = true;
  for (const g of GROUPS) {
    const id = createdByKey[g.key];
    const sg = id ? st2.srcGroups[id] : null;
    const wireOk = !!sg && sg.lines.length === g.segs.length && segsKey(sg.lines) === segsKey(g.segs) && sg.nets.length === 1 && sg.nets[0] === g.net;
    if (!wireOk) { okAll = false; pf.err('GROUP_READBACK', `${g.key} readback mismatch`, sg); }
    const names = st2.attrs.filter((a) => String(a.parentPrimitiveId) === id && a.key === 'Name').map((a) => ({ id: a.primitiveId, value: String(a.value), vis: a.valueVisible, x: a.x, y: a.y, rot: a.rotation }));
    const namesOk = names.length === 1 && (g.showName ? (names[0].vis !== false && names[0].x === g.labelAt.x && names[0].y === g.labelAt.y) : names[0].vis === false);
    if (!namesOk) { okAll = false; pf.err('NAME_READBACK', `${g.key} Name readback mismatch`, names); }
    out.groupChecks.push({ key: g.key, net: g.net, id, segCount: sg ? sg.lines.length : 0, srcNets: sg ? sg.nets : null, wireOk, names });
  }
  out.okAllGroups = okAll;

  out.flagsFinal = [];
  for (const fc of out.flagsCreated) {
    const obj = fc.id ? st2.cs.find((c) => String(c.primitiveId) === fc.id) : null;
    const pin = obj ? ((await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(fc.id)) || [])[0] : null;
    const fn = fc.id ? st2.attrs.filter((a) => String(a.parentPrimitiveId) === fc.id && a.key === 'Name') : [];
    const flagOk = !!obj && obj.componentType === 'netflag' && String(obj.net) === fc.net && near(obj.x, fc.x) && near(obj.y, fc.y)
      && Number(obj.rotation || 0) === fc.rot && !!pin && near(pin.x, fc.x) && near(pin.y, fc.y);
    if (!flagOk) { okAll = false; pf.err('FLAG_READBACK', `${fc.key} flag readback mismatch`, { obj: obj && { id: obj.primitiveId, net: obj.net, x: obj.x, y: obj.y, rot: obj.rotation, ctype: obj.componentType }, pin }); }
    out.flagsFinal.push({ key: fc.key, id: fc.id, ok: flagOk, net: obj ? obj.net : null, x: obj ? obj.x : null, y: obj ? obj.y : null, rot: obj ? obj.rotation : null, pin: pin ? { x: pin.x, y: pin.y } : null, nameAttrs: fn.map((a) => ({ value: String(a.value), x: a.x, y: a.y, vis: a.valueVisible })) });
  }
  mark('readback');

  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 120));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 140);
  out.drc = Array.isArray(drc) ? drc.map((e) => ({ type: e.type, rule: e.rule, primitives: (e.raw && e.raw.primitives) || e.primitives || null })) : null;
  out.postflight = pf.summary();
  out.ok = out.okAllGroups && pf.errors.length === 0;
  mark('done');
} catch (e) {
  out.err = String((e && e.stack) || e).slice(0, 1200);
}
out.totalMs = Date.now() - t0;
return out;
