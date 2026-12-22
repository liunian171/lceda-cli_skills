/**
 * uno-v10-apply-p1.js —— UNO R3 完善 v10 · P1「USB输入与串口」整改
 *
 * 依据（用户 2026-12-22 确认 + 数据手册见 design/uno-improve/selection-and-datasheets.md）：
 *  - USB VBUS: J1 VBUS → F1 SMD0805P050TF (500mA/6V PTC) → U5 LM66100DCKR (CE=VOUT, +5V) → +5V
 *  - USB ESD: D2 USBLC6-2SC6 保护 VBUS_IN / USB_DP (1,6) / USB_DN (3,4)
 *  - CH340C 手册建议 UD+/UD- 不串电阻：删除 R1/R2，USB_DP/DN 直连 U2.5/U2.6
 *  - TX/RX 绿灯 LED3/LED4 + R8/R9 1k（+5V→R→LED→D0/D1，低电平亮）
 *  - C10 100nF VBUS_IN 去耦；C11 100nF 与 C6 10uF 并接在 U2.16→+5V 轨
 *  - 顺带修复 C6 的 Name 属性 DRC 告警（={Value}, 可见）
 *
 * 用法（先 scratch 后 live）：
 *   lceda-pro invoke --session <sid> --code-file scripts/build/uno-v10-apply-p1.js
 *   --args '{"projectId":"<local-uuid>"}'（省略则用当前项目）
 * 本脚本可重入：检测到全部新件且 R1/R2 不存在时进入只读复核模式，不再写入。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PROJECT_DEFAULT = '06510fed4095edb453cb41b70b00c1d1f09f67e935ab59a5028c7c84fcdfd881';
const PAGE_UUID = '1ea7c759aced6d86';
const PAGE_NAME = 'USB输入与串口';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'uno-v10-apply-p1', steps: [], errors: [], warnings: [] };
const err = (code, detail) => out.errors.push({ code, detail: String(detail) });
const warn = (code, detail) => out.warnings.push({ code, detail: String(detail) });

const REMOVE_WIRES = [
  '227ed24f790a0fc7', 'd4e306bac9445dca', 'a9622e99db1ada18', '64f596777b08cff7',
  '6960a460ce0a4abc', 'ac905212f0a3f4fc',
  '1cc32c4080e5098e', '20962f833c4dd82e', 'e144784ece20a268',
];
const REMOVE_COMPS_BY_DES = ['R1', 'R2'];
const REMOVE_OLD_FLAGS = [
  { net: '+5V', x: 280, y: 430, rot: 0 },
  { net: '+5V', x: 165, y: 340, rot: 0 },
];
const KEEP_FLAG_VCC = { net: '+5V', x: 1040, y: 415, rot: 0 };

// expected new component library parts + anchor position + rotation
const NEW_COMPS = [
  { des: 'F1', lcsc: 'C438897', x: 200, y: 670, rot: 0, pins: { 1: [180, 670], 2: [220, 670] } },
  { des: 'U5', lcsc: 'C717054', x: 380, y: 660, rot: 0, pins: { 1: [340, 670], 2: [340, 660], 3: [340, 650], 4: [420, 650], 5: [420, 660], 6: [420, 670] } },
  { des: 'D2', lcsc: 'C2687116', x: 210, y: 550, rot: 0, pins: { 1: [165, 560], 2: [165, 550], 3: [165, 540], 4: [255, 540], 5: [255, 550], 6: [255, 560] } },
  { des: 'C10', lcsc: 'C1591', x: 80, y: 690, rot: 270, pins: { 1: [80, 710], 2: [80, 670] } },
  { des: 'LED3', lcsc: 'C12624', x: 880, y: 600, rot: 180, pins: { 1: [900, 600], 2: [860, 600] } },
  { des: 'LED4', lcsc: 'C12624', x: 880, y: 540, rot: 180, pins: { 1: [900, 540], 2: [860, 540] } },
  { des: 'R8', lcsc: 'C21190', x: 780, y: 600, rot: 0, pins: { 1: [760, 600], 2: [800, 600] } },
  { des: 'R9', lcsc: 'C21190', x: 780, y: 540, rot: 0, pins: { 1: [760, 540], 2: [800, 540] } },
  { des: 'C11', lcsc: 'C1591', x: 955, y: 395, rot: 270, pins: { 1: [955, 415], 2: [955, 375] } },
];

// wire groups: order of segments = connectivity order; first segment determines auto Name position
const WIRE_GROUPS = [
  { key: 'J1_VBUS_A4B9', net: 'VBUS_IN', segs: [[330, 430, 280, 430]], flag: { type: 'Power', net: 'VBUS_IN', x: 280, y: 430, rot: 0 }, nameVisible: false },
  {
    key: 'J1_VBUS_B4A9', net: 'VBUS_IN',
    segs: [[165, 340, 330, 340]], flag: { type: 'Power', net: 'VBUS_IN', x: 165, y: 340, rot: 0 }, nameVisible: false,
    flagNamePos: [165, 326],
    note: 'single straight horizontal pin-to-Power-flag (AGENTS 15); the Power Name text is moved below the anchor to y=326 to avoid the existing GND wire at y=350 (default y+10 overlapped it)',
  },
  { key: 'VBUS_IN_F1', net: 'VBUS_IN', segs: [[150, 670, 180, 670]], flag: { type: 'Power', net: 'VBUS_IN', x: 150, y: 670, rot: 0 }, nameVisible: false },
  { key: 'F1_TO_U5', net: 'VBUS_FUSED', segs: [[220, 670, 340, 670]], nameVisible: true },
  {
    key: 'U5_5V_CE_VOUT', net: '+5V',
    segs: [[340, 650, 320, 650], [320, 650, 320, 610], [320, 610, 485, 610], [485, 610, 485, 670], [485, 670, 510, 670], [485, 670, 420, 670]],
    flag: { type: 'Power', net: '+5V', x: 510, y: 670, rot: 0 }, nameVisible: false,
    note: '+5V tree: U5.3 CE tied to U5.6 VOUT/+5V (datasheet SLVSEZ8A 8.3.2 always-on RCB)',
  },
  {
    key: 'U5_GND_PIN2', net: 'GND',
    segs: [[260, 660, 340, 660]], flag: { type: 'Ground', net: 'GND', x: 260, y: 660, rot: 0 }, nameVisible: false,
  },
  {
    key: 'U5_GND_PINS45', net: 'GND',
    segs: [[420, 650, 455, 650], [420, 660, 455, 660], [455, 660, 455, 650]],
    flag: { type: 'Ground', net: 'GND', x: 455, y: 650, rot: 0 }, nameVisible: false,
  },
  {
    key: 'D2_DP_1_6', net: 'USB_DP',
    segs: [[125, 560, 165, 560], [165, 560, 165, 590], [165, 590, 255, 590], [255, 590, 255, 560]],
    nameVisible: true, namePos: [120, 560],
    note: 'flow-through loop: D2 I/O1 pins 1 & 6 both on USB_DP; label stub first segment midpoint (145,560)',
  },
  {
    key: 'D2_DN_3_4', net: 'USB_DN',
    segs: [[125, 540, 165, 540], [165, 540, 165, 510], [165, 510, 255, 510], [255, 510, 255, 540]],
    nameVisible: true, namePos: [120, 540],
    note: 'flow-through loop: D2 I/O2 pins 3 & 4 both on USB_DN; label stub first segment midpoint (145,540)',
  },
  { key: 'D2_GND', net: 'GND', segs: [[95, 550, 165, 550]], flag: { type: 'Ground', net: 'GND', x: 95, y: 550, rot: 0 }, nameVisible: false },
  { key: 'D2_VBUS_IN', net: 'VBUS_IN', segs: [[255, 550, 295, 550]], flag: { type: 'Power', net: 'VBUS_IN', x: 295, y: 550, rot: 0 }, nameVisible: false },
  { key: 'C10_VBUS_IN', net: 'VBUS_IN', segs: [[50, 710, 80, 710]], flag: { type: 'Power', net: 'VBUS_IN', x: 50, y: 710, rot: 0 }, nameVisible: false },
  { key: 'C10_GND', net: 'GND', segs: [[80, 670, 80, 640]], flag: { type: 'Ground', net: 'GND', x: 80, y: 640, rot: 0 }, nameVisible: false },
  { key: 'TX_LED_5V', net: '+5V', segs: [[700, 600, 760, 600]], flag: { type: 'Power', net: '+5V', x: 700, y: 600, rot: 0 }, nameVisible: false },
  { key: 'TX_LED_MID', net: 'TX_LED', segs: [[800, 600, 860, 600]], nameVisible: false },
  { key: 'TX_LED_OUT', net: 'D0', segs: [[900, 600, 950, 600]], nameVisible: true },
  { key: 'RX_LED_5V', net: '+5V', segs: [[700, 540, 760, 540]], flag: { type: 'Power', net: '+5V', x: 700, y: 540, rot: 0 }, nameVisible: false },
  { key: 'RX_LED_MID', net: 'RX_LED', segs: [[800, 540, 860, 540]], nameVisible: false },
  { key: 'RX_LED_OUT', net: 'D1', segs: [[900, 540, 950, 540]], nameVisible: true },
  {
    key: 'U2_VCC_5V_RAIL', net: '+5V',
    segs: [[905, 415, 955, 415], [955, 415, 1000, 415], [1000, 415, 1040, 415]], nameVisible: false,
  },
  { key: 'C11_GND', net: 'GND', segs: [[955, 375, 955, 355]], flag: { type: 'Ground', net: 'GND', x: 955, y: 355, rot: 0 }, nameVisible: false },
  { key: 'J1_A6_DP', net: 'USB_DP', segs: [[240, 390, 330, 390]], nameVisible: true },
  { key: 'J1_A7_DN', net: 'USB_DN', segs: [[240, 380, 330, 380]], nameVisible: true },
  { key: 'U2_5_DP', net: 'USB_DP', segs: [[755, 375, 815, 375]], nameVisible: true, namePos: [770, 375] },
  { key: 'U2_6_DN', net: 'USB_DN', segs: [[755, 365, 815, 365]], nameVisible: true, namePos: [770, 365] },
];

// explicit attribute positions for readability (applied before wiring; zero net effect)
const COMP_ATTR_POS = [
  { des: 'D2', key: 'Designator', x: 262, y: 580 },
  { des: 'D2', key: 'Name', x: 165, y: 486 },
  { des: 'LED3', key: 'Name', x: 880, y: 574 },
  { des: 'LED4', key: 'Name', x: 880, y: 514 },
];

const near = (a, b) => Math.abs(Number(a) - Number(b)) <= 0.01;
const ptKey = (x, y) => `${Number(x).toFixed(2)},${Number(y).toFixed(2)}`;
const canonSeg = (s) => {
  const [x1, y1, x2, y2] = s.map(Number);
  return (x1 > x2 || (x1 === x2 && y1 > y2)) ? [x2, y2, x1, y1] : [x1, y1, x2, y2];
};
const segKey = (s) => canonSeg(s).join(',');
const segsKey = (arr) => arr.map(segKey).sort().join('|');
const onGrid = (v) => Math.abs(Number(v) / 5 - Math.round(Number(v) / 5)) < 1e-6;
const pointOnSeg = (px, py, s) => {
  const [x1, y1, x2, y2] = s;
  if (near(x1, x2)) return near(px, x1) && py >= Math.min(y1, y2) - 0.01 && py <= Math.max(y1, y2) + 0.01;
  if (near(y1, y2)) return near(py, y1) && px >= Math.min(x1, x2) - 0.01 && px <= Math.max(x1, x2) + 0.01;
  return false;
};
const orderSegs = (segs) => {
  const rem = segs.map((s) => s.slice());
  const first = rem.shift();
  const ord = [first];
  const verts = new Set([ptKey(first[0], first[1]), ptKey(first[2], first[3])]);
  while (rem.length) {
    const idx = rem.findIndex((s) => verts.has(ptKey(s[0], s[1])) || verts.has(ptKey(s[2], s[3])));
    if (idx < 0) return null;
    const s = rem.splice(idx, 1)[0];
    ord.push(s);
    verts.add(ptKey(s[0], s[1])); verts.add(ptKey(s[2], s[3]));
  }
  return ord;
};
const parseSrc = (src) => {
  const recs = [];
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||'); if (p < 0) continue;
    try {
      const head = JSON.parse(ln.slice(0, p).trim());
      const bs = ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim();
      recs.push({ type: head.type, id: head.id, body: JSON.parse(bs) });
    } catch (e) {}
  }
  return recs;
};

async function readAll() {
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  let src = '';
  try { src = await eda.sys_FileManager.getDocumentSource('active'); } catch (e) { err('SOURCE_READ', e); }
  const srcGroups = {};
  for (const r of parseSrc(src)) {
    if (r.type === 'LINE' && r.body && r.body.lineGroup) {
      const g = String(r.body.lineGroup);
      (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).lines.push([Number(r.body.startX), -Number(r.body.startY), Number(r.body.endX), -Number(r.body.endY)]);
    }
    if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) {
      const g = String(r.body.parentId);
      (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).nets.push(String(r.body.value));
    }
  }
  const pins = {};
  for (const c of cs) {
    let ps = [];
    try { ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) || []; } catch (e) { ps = []; }
    pins[String(c.primitiveId)] = ps.map((p) => ({ n: String(p.pinNumber ?? p.number), x: Number(p.x), y: Number(p.y) }));
  }
  return { cs, ws, attrs, pins, srcGroups };
}
function desOf(c) {
  try { const d = c.getState_Designator(); if (d) return String(d); } catch (e) {}
  try { if (c.designator) return String(c.designator); } catch (e) {}
  return null;
}
function stateOf(c) {
  try { return { x: Number(c.getState_X()), y: Number(c.getState_Y()), rot: Number(c.getState_Rotation()) }; } catch (e) {}
  return { x: Number(c.x), y: Number(c.y), rot: Number(c.rotation || 0) };
}
const compsByDes = (st, des) => st.cs.filter((c) => desOf(c) === des);
const flagByNetXY = (st, net, x, y) => st.cs.find((c) => c.componentType === 'netflag' && String(c.net) === net && near(c.x, x) && near(c.y, y));

async function modifyAttr(id, patch) {
  let last = null;
  for (let k = 0; k < 2; k++) {
    try { last = await eda.sch_PrimitiveAttribute.modify(id, patch); } catch (e) { last = { ok: false, err: String(e).slice(0, 120) }; }
    await sleep(220);
    if (!(last && last.ok === false)) break;
  }
  return last;
}

try {
  const pi = await eda.dmt_Project.getCurrentProjectInfo().catch(() => null);
  const PROJECT = args.projectId || (pi && pi.uuid) || PROJECT_DEFAULT;
  out.projectId = String(PROJECT);
  const TAB = PAGE_UUID + '@' + PROJECT;
  await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch(() => null);
  let cur = null;
  for (let k = 0; k < 16; k++) {
    await eda.dmt_EditorControl.activateDocument(TAB).catch(() => null);
    await eda.dmt_EditorControl.waitForDocumentReady(TAB, 15000).catch(() => null);
    await sleep(900);
    cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
    if (cur && cur.uuid === PAGE_UUID) break;
    await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch(() => null);
  }
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE ' + JSON.stringify(cur && { uuid: cur.uuid, name: cur.name }));
  const st0 = await readAll();
  out.before = { comps: st0.cs.length, wires: st0.ws.length, attrs: st0.attrs.length };
  out.drcBefore = ((await eda.sch_Drc.check(true, false, true).catch(() => [])) || []).map((e) => ({ type: e.type, rule: e.rule }));

  // ---------- identify current mode ----------
  const presentDes = new Set(st0.cs.map(desOf).filter(Boolean));
  const allNewPresent = NEW_COMPS.every((n) => presentDes.has(n.des));
  const oldGone = !presentDes.has('R1') && !presentDes.has('R2');
  const already = allNewPresent && oldGone;
  const resumeAfterDelete = !!args.resumeAfterDelete;
  out.mode = already ? 'ALREADY_APPLIED_VERIFY_ONLY' : (resumeAfterDelete ? 'APPLY_RESUME_AFTER_DELETE' : 'APPLY');

  if (!already) {
    // ---------- preflight: old items ----------
    if (!resumeAfterDelete) {
      for (const des of REMOVE_COMPS_BY_DES) {
        const hits = compsByDes(st0, des);
        if (hits.length !== 1) err('OLD_COMP_MISSING', `${des} count=${hits.length}`);
      }
      for (const id of REMOVE_WIRES) {
        if (!st0.ws.some((w) => String(w.primitiveId) === id)) err('OLD_WIRE_MISSING', id);
      }
      for (const f of REMOVE_OLD_FLAGS) {
        const hits = st0.cs.filter((c) => c.componentType === 'netflag' && String(c.net) === f.net && near(c.x, f.x) && near(c.y, f.y));
        if (hits.length !== 1) err('OLD_FLAG_MISSING', `${f.net}@${f.x},${f.y} count=${hits.length}`);
      }
    } else {
      // recovery/resume: deletions already happened in a previous run; verify they are complete
      for (const des of REMOVE_COMPS_BY_DES) if (compsByDes(st0, des).length) err('RESUME_OLD_COMP_PRESENT', des);
      for (const id of REMOVE_WIRES) if (st0.ws.some((w) => String(w.primitiveId) === id)) err('RESUME_OLD_WIRE_PRESENT', id);
      for (const f of REMOVE_OLD_FLAGS) if (flagByNetXY(st0, f.net, f.x, f.y)) err('RESUME_OLD_FLAG_PRESENT', `${f.net}@${f.x},${f.y}`);
    }
    if (!flagByNetXY(st0, KEEP_FLAG_VCC.net, KEEP_FLAG_VCC.x, KEEP_FLAG_VCC.y)) err('KEEP_FLAG_MISSING', '+5V@1040,415');
    for (const n of NEW_COMPS) {
      if (presentDes.has(n.des)) err('NEW_DES_ALREADY_EXISTS', n.des);
      if (!onGrid(n.x) || !onGrid(n.y)) err('OFF_GRID_COMP', `${n.des} (${n.x},${n.y})`);
    }
    // ---------- preflight: new wire geometry ----------
    const allNewSegs = [];
    for (const g of WIRE_GROUPS) {
      if (!g.segs || !g.segs.length) { err('EMPTY_GROUP', g.key); continue; }
      if (orderSegs(g.segs) === null) err('GROUP_DISCONNECTED', g.key);
      const seen = new Set();
      for (const s of g.segs) {
        if (s.length !== 4 || s.some((v) => !Number.isFinite(Number(v)))) { err('SEG_FORMAT', g.key); continue; }
        const [x1, y1, x2, y2] = s.map(Number);
        if (!onGrid(x1) || !onGrid(y1) || !onGrid(x2) || !onGrid(y2)) err('SEG_OFF_GRID', `${g.key} ${s}`);
        if (x1 !== x2 && y1 !== y2) err('SEG_DIAGONAL', `${g.key} ${s}`);
        if (x1 === x2 && y1 === y2) err('SEG_ZERO', `${g.key} ${s}`);
        const k = segKey(s);
        if (seen.has(k)) err('SEG_DUP_IN_GROUP', `${g.key} ${k}`); seen.add(k);
        allNewSegs.push({ g: g.key, s });
      }
      if (g.flag) {
        const [fx, fy] = [g.flag.x, g.flag.y];
        if (!onGrid(fx) || !onGrid(fy)) err('FLAG_OFF_GRID', `${g.key} (${fx},${fy})`);
        if (![0, 90, 180, 270].includes(((g.flag.rot % 360) + 360) % 360)) err('FLAG_ROT', g.key);
        if (!g.segs.some((s) => (near(s[0], fx) && near(s[1], fy)) || (near(s[2], fx) && near(s[3], fy)))) err('FLAG_NOT_ENDPOINT', `${g.key} @${fx},${fy}`);
      }
    }
    // duplicate segs across groups
    const segOwner = new Map();
    for (const x of allNewSegs) { const k = segKey(x.s); if (segOwner.has(k)) err('SEG_DUP_ACROSS_GROUPS', `${segOwner.get(k)} vs ${x.g} ${k}`); else segOwner.set(k, x.g); }
    // conflicts against remaining existing wires (source LINE truth)
    const remIds = new Set(st0.ws.map((w) => String(w.primitiveId)).filter((id) => !REMOVE_WIRES.includes(id)));
    const existingSegs = [];
    for (const id of remIds) {
      const sg = st0.srcGroups[id]; if (!sg) continue;
      for (const s of sg.lines) existingSegs.push({ id, s });
    }
    for (const x of allNewSegs) {
      for (const ex of existingSegs) {
        const [ax1, ay1, ax2, ay2] = canonSeg(x.s); const [bx1, by1, bx2, by2] = canonSeg(ex.s);
        const aH = near(ay1, ay2), bH = near(by1, by2);
        if (aH && bH && near(ay1, by1) && Math.min(ax2, bx2) - Math.max(ax1, bx1) > 0.01) err('WIRE_OVERLAP_EXISTING', `${x.g} ${x.s} vs ${ex.id} ${ex.s}`);
        else if (!aH && !bH && near(ax1, bx1) && Math.min(ay2, by2) - Math.max(ay1, by1) > 0.01) err('WIRE_OVERLAP_EXISTING', `${x.g} ${x.s} vs ${ex.id} ${ex.s}`);
        else {
          let touch = false;
          for (const p of [[ax1, ay1], [ax2, ay2]]) if (pointOnSeg(p[0], p[1], ex.s)) touch = true;
          for (const p of [[bx1, by1], [bx2, by2]]) if (pointOnSeg(p[0], p[1], x.s)) touch = true;
          if (touch) err('WIRE_TOUCHES_EXISTING', `${x.g} ${x.s} vs ${ex.id} ${ex.s}`);
        }
      }
    }
    // existing flag anchor contacts allowed only for the KEEP +5V flag at (1040,415), endpoint of last rail segment
    out.preflight = { errors: out.errors.length, newSegs: allNewSegs.length, existingSegs: existingSegs.length };
    if (out.errors.length) { out.ok = false; out.aborted = 'PREFLIGHT_FAILED'; return out; }

    // ---------- delete old wires, old flags, R1/R2 ----------
    if (!resumeAfterDelete) {
      const oldFlagIds = [];
      for (const f of REMOVE_OLD_FLAGS) {
        const hit = st0.cs.find((c) => c.componentType === 'netflag' && String(c.net) === f.net && near(c.x, f.x) && near(c.y, f.y));
        if (hit) oldFlagIds.push(String(hit.primitiveId));
      }
      const rIds = [...compsByDes(st0, 'R1'), ...compsByDes(st0, 'R2')].map((c) => String(c.primitiveId));
      try { out.delWiresRet = await eda.sch_PrimitiveWire.delete(REMOVE_WIRES); } catch (e) { err('DEL_WIRES_THROW', e); }
      await sleep(1200);
      try { out.delCompsRet = await eda.sch_PrimitiveComponent.delete([...rIds, ...oldFlagIds]); } catch (e) { err('DEL_COMPS_THROW', e); }
      await sleep(1200);
      const st1 = await readAll();
      for (const id of REMOVE_WIRES) if (st1.ws.some((w) => String(w.primitiveId) === id)) err('OLD_WIRE_STILL_PRESENT', id);
      for (const des of REMOVE_COMPS_BY_DES) if (compsByDes(st1, des).length) err('OLD_COMP_STILL_PRESENT', des);
      for (const f of REMOVE_OLD_FLAGS) if (flagByNetXY(st1, f.net, f.x, f.y)) err('OLD_FLAG_STILL_PRESENT', `${f.net}@${f.x},${f.y}`);
      if (out.errors.length) { out.ok = false; out.aborted = 'DELETE_FAILED'; return out; }
    }

    // ---------- add new components ----------
    const createdComps = [];
    for (const n of NEW_COMPS) {
      let dev = null;
      try { dev = await eda.lib_Device.getByLcscIds(n.lcsc); } catch (e) { err('DEV_LOOKUP_THROW', `${n.des} ${e}`); continue; }
      if (!dev) { err('DEV_NOT_FOUND', `${n.des} ${n.lcsc}`); continue; }
      let r = null;
      try {
        r = await eda.sch_SourcePrimitiveComponent.add({
          projectId: String(PROJECT), schematicName: 'Schematic1', pageName: PAGE_NAME,
          libraryUuid: dev.libraryUuid, name: dev.name, x: n.x, y: n.y, designator: n.des, rotation: n.rot, mirror: false,
        });
      } catch (e) { err('COMP_ADD_THROW', `${n.des} ${String(e).slice(0, 160)}`); continue; }
      if (!r || !r.ok) { err('COMP_ADD_FAILED', `${n.des} ${JSON.stringify(r && r.error)}`); continue; }
      createdComps.push({ des: n.des, id: String(r.value.primitiveId), lcsc: n.lcsc });
      await sleep(300);
    }
    await sleep(1500);
    await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
    const st2 = await readAll();
    out.createdComponents = createdComps;
    for (const n of NEW_COMPS) {
      const c = st2.cs.find((z) => desOf(z) === n.des);
      if (!c) { err('NEW_COMP_MISSING', n.des); continue; }
      const s = stateOf(c);
      if (!near(s.x, n.x) || !near(s.y, n.y) || s.rot !== ((n.rot % 360) + 360) % 360) err('NEW_COMP_STATE', `${n.des} live=${JSON.stringify(s)} expected=${n.x},${n.y},${n.rot}`);
      const pins = st2.pins[String(c.primitiveId)] || [];
      const pinMap = {}; for (const p of pins) pinMap[p.n] = [p.x, p.y];
      for (const [pn, exp] of Object.entries(n.pins)) {
        if (!pinMap[pn] || !near(pinMap[pn][0], exp[0]) || !near(pinMap[pn][1], exp[1])) err('PIN_PREDICTION_MISMATCH', `${n.des}.${pn} expected ${exp} actual ${JSON.stringify(pinMap[pn])}`);
      }
      if (pins.length !== Object.keys(n.pins).length) err('PIN_COUNT_MISMATCH', `${n.des} live=${pins.length} expected=${Object.keys(n.pins).length}`);
    }
    if (out.errors.length) {
      out.aborted = 'COMPONENT_VERIFY_FAILED';
      try { await eda.sch_PrimitiveComponent.delete(createdComps.map((x) => x.id)); } catch (e) {}
      return out;
    }

    // ---------- attribute polish / DRC attr fixes ----------
    // helper to locate attr
    const attrOf = (st, compId, key) => st.attrs.find((a) => String(a.parentPrimitiveId) === String(compId) && a.key === key);
    const compIdByDes = (st, des) => { const c = st.cs.find((z) => desOf(z) === des); return c ? String(c.primitiveId) : null; };
    const attrOps = [];
    async function attrSet(des, key, patch, why) {
      const id = compIdByDes(st2, des);
      if (!id) { err('ATTR_PARENT_MISSING', `${des}.${key}`); return; }
      const a = attrOf(st2, id, key);
      if (!a) { err('ATTR_MISSING', `${des}.${key}`); return; }
      const ret = await modifyAttr(a.primitiveId, patch);
      attrOps.push({ des, key, attrId: a.primitiveId, patch, why, ret: ret && (ret.value !== undefined ? ret.value : ret) });
    }
    // NOTE: F1/U5 keep the library-default Name "={Manufacturer Part}" (static custom Name triggers
    // DRC ATTRMATCHCODE on parts without a Value attr, as observed in scratch-p1-result.json);
    // user-facing explanation goes to schematic text notes instead.
    // C6 existing: Name literal -> ={Value} and make value visible (DRC ATTRMATCHCODE fix)
    {
      const c6id = compIdByDes(st2, 'C6');
      const a = c6id ? attrOf(st2, c6id, 'Name') : null;
      if (!a) err('C6_NAME_ATTR_MISSING', 'C6.Name');
      else {
        const ret = await modifyAttr(a.primitiveId, { value: '={Value}', valueVisible: true, x: 1015, y: 375, fontSize: null });
        attrOps.push({ des: 'C6', key: 'Name', attrId: a.primitiveId, patch: { value: '={Value}', valueVisible: true, x: 1015, y: 375, fontSize: null }, why: 'E34 DRC ATTRMATCHCODE + show 10uF', ret: ret && (ret.value !== undefined ? ret.value : ret) });
      }
    }
    // Normalize new C10/C11/LED/R name+designator fontSize null where non-null
    for (const n of NEW_COMPS) {
      const id = compIdByDes(st2, n.des); if (!id) continue;
      for (const key of ['Designator', 'Name']) {
        const a = attrOf(st2, id, key);
        if (a && a.fontSize !== null && a.fontSize !== undefined) await attrSet(n.des, key, { fontSize: null }, 'default font (L-079)');
      }
    }
    for (const p of COMP_ATTR_POS) await attrSet(p.des, p.key, { x: p.x, y: p.y }, 'readability position');
    await sleep(800);
    out.attrOps = attrOps;

    // ---------- create wires + flags ----------
    const createdGroups = [];
    for (const g of WIRE_GROUPS) {
      const ord = orderSegs(g.segs);
      if (!ord) { err('ORDER_FAILED', g.key); continue; }
      const ids = [];
      let fail = false;
      for (let i = 0; i < ord.length; i++) {
        let r = null, e = null;
        try { r = i === 0 ? await eda.sch_PrimitiveWire.create([ord[i]], g.net) : await eda.sch_PrimitiveWire.create([ord[i]]); } catch (er) { e = String(er).slice(0, 180); }
        const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
        ids.push(id);
        if (e || !id) { err('CREATE_WIRE_FAILED', `${g.key}#${i} ${e || 'no id'} ${JSON.stringify(r).slice(0, 120)}`); fail = true; break; }
        await sleep(260);
      }
      if (fail) continue;
      const gid = ids[0];
      if (ids.some((id) => id && id !== gid)) err('SPLIT_WIRE_GROUP', `${g.key} ids=${JSON.stringify(ids)}`);
      createdGroups.push({ key: g.key, net: g.net, groupId: gid, segs: g.segs });
      if (g.flag) {
        let r = null, e = null;
        try { r = await eda.sch_PrimitiveComponent.createNetFlag(g.flag.type, g.flag.net, g.flag.x, g.flag.y, g.flag.rot, false); } catch (er) { e = String(er).slice(0, 180); }
        const fid = r && r.primitiveId ? String(r.primitiveId) : null;
        if (e || !fid) err('CREATE_FLAG_FAILED', `${g.key} ${e || JSON.stringify(r).slice(0, 140)}`);
        await sleep(260);
      }
    }
    await sleep(1500);
    out.createdGroupsCount = createdGroups.length;
    if (out.errors.length) { out.ok = false; out.aborted = 'WIRE_CREATE_ERRORS'; return out; }

    // ---------- hide/show wire Names, ensure flag Name visible ----------
    let st3 = await readAll();
    for (const g of WIRE_GROUPS) {
      const cg = createdGroups.find((x) => x.key === g.key); if (!cg) continue;
      const names = st3.attrs.filter((a) => String(a.parentPrimitiveId) === cg.groupId && a.key === 'Name');
      if (names.length !== 1) { err('NAME_ATTR_COUNT', `${g.key} group=${cg.groupId} count=${names.length}`); continue; }
      const a = names[0];
      const wantVis = !!g.nameVisible;
      if (!!a.valueVisible !== wantVis) {
        const ret = await modifyAttr(a.primitiveId, { valueVisible: wantVis });
        if (ret && ret.ok === false) err('NAME_VIS_FAILED', `${g.key} ${JSON.stringify(ret).slice(0, 120)}`);
      }
      if (g.namePos) {
        const ret2 = await modifyAttr(a.primitiveId, { x: g.namePos[0], y: g.namePos[1] });
        if (ret2 && ret2.ok === false) err('NAME_POS_FAILED', `${g.key} ${JSON.stringify(ret2).slice(0, 120)}`);
      }
    }
    // flags: Name visible; Global Net Name hidden; verify Global Net Name text = net
    for (const g of WIRE_GROUPS) {
      if (!g.flag) continue;
      const fc = flagByNetXY(st3, g.flag.net, g.flag.x, g.flag.y);
      if (!fc) { err('FLAG_READBACK_MISSING', `${g.key} ${g.flag.net}@${g.flag.x},${g.flag.y}`); continue; }
      const na = st3.attrs.find((a) => String(a.parentPrimitiveId) === String(fc.primitiveId) && a.key === 'Name');
      if (!na) { err('FLAG_NAME_ATTR_MISSING', `${g.key}`); continue; }
      if (String(na.value) !== g.flag.net) err('FLAG_NAME_VALUE', `${g.key} ${na.value} != ${g.flag.net}`);
      if (na.valueVisible !== true) {
        const ret = await modifyAttr(na.primitiveId, { valueVisible: true });
        if (ret && ret.ok === false) err('FLAG_NAME_VIS_FAILED', `${g.key} ${JSON.stringify(ret).slice(0, 120)}`);
      }
      if (g.flagNamePos) {
        const ret3 = await modifyAttr(na.primitiveId, { x: g.flagNamePos[0], y: g.flagNamePos[1] });
        if (ret3 && ret3.ok === false) err('FLAG_NAME_POS_FAILED', `${g.key} ${JSON.stringify(ret3).slice(0, 120)}`);
        // wire-audit checks the hidden Global Net Name attribute rect; move it with the visible Name so the
        // flag rect no longer intersects the existing GND wire at y=350 (net connectivity is unaffected; verified on scratch).
        const ga = st3.attrs.find((a) => String(a.parentPrimitiveId) === String(fc.primitiveId) && a.key === 'Global Net Name');
        if (ga) {
          const ret4 = await modifyAttr(ga.primitiveId, { x: g.flagNamePos[0], y: g.flagNamePos[1] });
          if (ret4 && ret4.ok === false) err('FLAG_GLOBAL_POS_FAILED', `${g.key} ${JSON.stringify(ret4).slice(0, 120)}`);
        }
      }
    }
    await sleep(1200);
  } else {
    out.modeNote = 'all new components present and R1/R2 gone; read-only verify';
  }

  // ---------- readback & verification ----------
  const st4 = await readAll();
  out.after = { comps: st4.cs.length, wires: st4.ws.length, attrs: st4.attrs.length };
  // map component ids/designators
  const idToDes = {};
  for (const c of st4.cs) { const d = desOf(c); if (d) idToDes[String(c.primitiveId)] = d; }
  // verify new comps pins/state
  for (const n of NEW_COMPS) {
    const c = st4.cs.find((z) => desOf(z) === n.des);
    if (!c) { err('VERIFY_COMP_MISSING', n.des); continue; }
    const s = stateOf(c);
    if (!near(s.x, n.x) || !near(s.y, n.y) || s.rot !== ((n.rot % 360) + 360) % 360) err('VERIFY_COMP_STATE', `${n.des} ${JSON.stringify(s)}`);
    const pins = st4.pins[String(c.primitiveId)] || [];
    for (const p of pins) {
      const exp = n.pins[p.n];
      if (!exp || !near(p.x, exp[0]) || !near(p.y, exp[1])) err('VERIFY_PIN', `${n.des}.${p.n} ${p.x},${p.y}`);
    }
  }
  // verify wires via source LINE + Name attributes
  for (const g of WIRE_GROUPS) {
    // find group by unique expected segsKey
    const want = segsKey(g.segs);
    const hit = Object.entries(st4.srcGroups).find(([, sg]) => sg.lines.length && segsKey(sg.lines) === want);
    if (!hit) { err('VERIFY_GROUP_MISSING', g.key); continue; }
    const [gid, sg] = hit;
    if (sg.nets.length !== 1 || sg.nets[0] !== g.net) err('VERIFY_GROUP_NET', `${g.key} gid=${gid} nets=${JSON.stringify(sg.nets)} want=${g.net}`);
    const names = st4.attrs.filter((a) => String(a.parentPrimitiveId) === gid && a.key === 'Name');
    if (names.length !== 1) err('VERIFY_NAME_COUNT', `${g.key} gid=${gid} count=${names.length}`);
    else {
      if (String(names[0].value) !== g.net) err('VERIFY_NAME_VALUE', `${g.key} ${names[0].value} != ${g.net}`);
      const wantVis = !!g.nameVisible;
      if (!!names[0].valueVisible !== wantVis) err('VERIFY_NAME_VIS', `${g.key} vis=${names[0].valueVisible} want=${wantVis}`);
    }
    if (g.flag) {
      const fc = flagByNetXY(st4, g.flag.net, g.flag.x, g.flag.y);
      if (!fc) { err('VERIFY_FLAG_MISSING', `${g.key} ${g.flag.net}@${g.flag.x},${g.flag.y}`); continue; }
      const s = stateOf(fc);
      if (!near(s.x, g.flag.x) || !near(s.y, g.flag.y) || s.rot !== ((g.flag.rot % 360) + 360) % 360) err('VERIFY_FLAG_STATE', `${g.key} ${JSON.stringify(s)}`);
      const na = st4.attrs.find((a) => String(a.parentPrimitiveId) === String(fc.primitiveId) && a.key === 'Name');
      if (!na || String(na.value) !== g.flag.net || na.valueVisible !== true) err('VERIFY_FLAG_NAME', `${g.key} ${JSON.stringify(na && { v: na.value, vis: na.valueVisible })}`);
    }
  }
  // verify C6 name attr
  {
    const c6 = st4.cs.find((z) => desOf(z) === 'C6');
    const na = c6 && st4.attrs.find((a) => String(a.parentPrimitiveId) === String(c6.primitiveId) && a.key === 'Name');
    out.c6Name = na ? { value: na.value, vis: na.valueVisible, x: na.x, y: na.y, fs: na.fontSize } : null;
    if (!na || String(na.value) !== '={Value}') err('VERIFY_C6_NAME', JSON.stringify(out.c6Name));
  }
  // verify flags still in place / new flags count
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => String(e));
  out.drc = Array.isArray(drc) ? drc.map((e) => ({ type: e.type, rule: e.rule, prims: (e.primitives || []).map((p) => p.name) })) : String(drc).slice(0, 200);
  out.drcN = Array.isArray(drc) ? drc.length : null;
  if (out.errors.length === 0 && !already) {
    const sv = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 160));
    out.save = sv;
    if (sv !== true) err('SAVE_FAILED', String(sv));
    await sleep(1000);
  } else if (already) {
    out.save = 'SKIP_READONLY';
  }
  out.ok = out.errors.length === 0;
} catch (e) {
  out.fatal = String((e && e.stack) || e).slice(0, 1200);
  out.ok = false;
}
return out;
