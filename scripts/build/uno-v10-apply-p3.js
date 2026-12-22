/**
 * uno-v10-apply-p3.js —— UNO R3 完善 v10 · P3「主控晶振排针」整改
 *
 * 改动（用户 2026-12-22 确认）：
 *  - C8/C9/C2 去耦整理：竖直 rot270（非地端在上）；C8.1 直连 U1.4 (+5V, y645)，C9.1 直连 U1.18 (AVCC, y535)，
 *    C2.1 直连 U1.20 (AREF, y555)；各自 GND 就近 Ground flag；删除旧横向 C2/C8/C9 及其 9 条旧线。
 *  - 接口形式（用户要求）：J2/J3/J4/J5 由排针替换为 2.54mm 直插排母（SHOU HAN PM2.54-1x?PZZ-H8.5 / JXTCONN 1x10），
 *    脚位同坐标；J6 ICSP 保留公头排针；新增 J7 4P 排母给 I2C OLED（1 GND, 2 +5V, 3 SCL=A5, 4 SDA=A4）。
 *  - I2C 上拉：R10/R11 4.7k (0603WAF4701T5E) 从 A4/A5 上拉到 +5V（共用 1 个 +5V Power flag）。
 *  - 测试点 TP1..TP6（Keystone 5019 SMD）：+5V / RESET / +3V3 / D0(TX) / GND / D1(RX)，6 个。
 *  - 文本：更新标题为排母/排针说明；加测试点、ICSP 引脚、J7 OLED 的注释文字。
 *
 * 用法：lceda-pro invoke --session <sid> --code-file scripts/build/uno-v10-apply-p3.js [--args '{"projectId":"..."}']
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PROJECT_DEFAULT = '06510fed4095edb453cb41b70b00c1d1f09f67e935ab59a5028c7c84fcdfd881';
const PAGE_UUID = '602cb164be67eaef';
const PAGE_NAME = '主控晶振排针';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'uno-v10-apply-p3', steps: [], errors: [], warnings: [] };
const err = (code, detail) => out.errors.push({ code, detail: String(detail) });
const warn = (code, detail) => out.warnings.push({ code, detail: String(detail) });

const REMOVE_WIRES = [
  'c7d95396e5b6a2e7', '5024fbcdfbd00e30', 'e0d92b00e81486ac', 'd16ccf4d5011a282',
  'e0bc1b206745a8dc', '856a9b17887c7fff', 'bc2af5a23c88c594', '3c0555581b0e21be', 'b829dde4981b7c85',
];
const OLD_HEADERS = ['J2', 'J3', 'J4', 'J5'];

const MOVES = [
  { des: 'C8', x: 440, y: 625, rot: 270, pins: { 1: [440, 645], 2: [440, 605] }, attrPos: { Designator: [402, 632], Name: [398, 614] } },
  { des: 'C9', x: 1000, y: 515, rot: 270, pins: { 1: [1000, 535], 2: [1000, 495] }, attrPos: { Designator: [1016, 512], Name: [1016, 490] } },
  { des: 'C2', x: 1050, y: 535, rot: 270, pins: { 1: [1050, 555], 2: [1050, 515] }, attrPos: { Designator: [1065, 538], Name: [1065, 516] } },
];

const NEW_COMPS = [
  { des: 'J2', lcsc: 'C54876730', x: 450, y: 230, rot: 0, pins: { 1: [430, 265], 2: [430, 255], 3: [430, 245], 4: [430, 235], 5: [430, 225], 6: [430, 215], 7: [430, 205], 8: [430, 195] }, attrPos: { Designator: [440, 275], Name: [440, 175] } },
  { des: 'J4', lcsc: 'C54876730', x: 680, y: 230, rot: 0, pins: { 1: [660, 265], 2: [660, 255], 3: [660, 245], 4: [660, 235], 5: [660, 225], 6: [660, 215], 7: [660, 205], 8: [660, 195] }, attrPos: { Designator: [670, 275], Name: [670, 175] } },
  { des: 'J3', lcsc: 'C54876728', x: 560, y: 230, rot: 0, pins: { 1: [540, 255], 2: [540, 245], 3: [540, 235], 4: [540, 225], 5: [540, 215], 6: [540, 205] }, attrPos: { Designator: [550, 265], Name: [550, 185] } },
  { des: 'J5', lcsc: 'C42431852', x: 790, y: 230, rot: 0, pins: { 1: [770, 275], 2: [770, 265], 3: [770, 255], 4: [770, 245], 5: [770, 235], 6: [770, 225], 7: [770, 215], 8: [770, 205], 9: [770, 195], 10: [770, 185] }, attrPos: { Designator: [780, 285], Name: [780, 165] } },
  { des: 'J7', lcsc: 'C54876726', x: 1020, y: 230, rot: 0, pins: { 1: [1000, 245], 2: [1000, 235], 3: [1000, 225], 4: [1000, 215] }, attrPos: { Designator: [1010, 255], Name: [1010, 180] } },
  { des: 'R10', lcsc: 'C23162', x: 880, y: 120, rot: 0, pins: { 1: [860, 120], 2: [900, 120] } },
  { des: 'R11', lcsc: 'C23162', x: 880, y: 80, rot: 0, pins: { 1: [860, 80], 2: [900, 80] } },
  { des: 'TP1', lcsc: 'C238131', x: 65, y: 280, rot: 180, pins: { 1: [75, 280] }, attrPos: { Designator: [45, 295] }, hideName: true },
  { des: 'TP2', lcsc: 'C238131', x: 205, y: 280, rot: 180, pins: { 1: [215, 280] }, attrPos: { Designator: [185, 295] }, hideName: true },
  { des: 'TP3', lcsc: 'C238131', x: 65, y: 180, rot: 180, pins: { 1: [75, 180] }, attrPos: { Designator: [45, 195] }, hideName: true },
  { des: 'TP4', lcsc: 'C238131', x: 205, y: 180, rot: 180, pins: { 1: [215, 180] }, attrPos: { Designator: [185, 195] }, hideName: true },
  { des: 'TP5', lcsc: 'C238131', x: 65, y: 80, rot: 180, pins: { 1: [75, 80] }, attrPos: { Designator: [45, 95] }, hideName: true },
  { des: 'TP6', lcsc: 'C238131', x: 205, y: 80, rot: 180, pins: { 1: [215, 80] }, attrPos: { Designator: [185, 95] }, hideName: true },
];

const WIRE_GROUPS = [
  { key: 'C8_TO_U1_4', net: '+5V', segs: [[440, 645, 560, 645]], nameVisible: true },
  { key: 'C8_GND', net: 'GND', segs: [[440, 605, 440, 575]], flag: { type: 'Ground', net: 'GND', x: 440, y: 575, rot: 0 }, nameVisible: false },
  { key: 'C9_TO_U1_18', net: '+5V', segs: [[900, 535, 1000, 535]], nameVisible: true },
  { key: 'C9_GND', net: 'GND', segs: [[1000, 495, 1000, 465]], flag: { type: 'Ground', net: 'GND', x: 1000, y: 465, rot: 0 }, nameVisible: false },
  { key: 'C2_TO_U1_20', net: 'AREF', segs: [[900, 555, 1050, 555]], nameVisible: true },
  { key: 'C2_GND', net: 'GND', segs: [[1050, 515, 1050, 485]], flag: { type: 'Ground', net: 'GND', x: 1050, y: 485, rot: 0 }, nameVisible: false },
  {
    key: 'J7_GND', net: 'GND', segs: [[970, 245, 1000, 245], [970, 245, 970, 290]],
    flag: { type: 'Ground', net: 'GND', x: 970, y: 290, rot: 180 }, nameVisible: false,
    note: 'AGENTS 15 exception ② obstacle avoidance: J7 power pins 1/2 are adjacent; direct left flags would overlap each other/pin3-4 wires; GND lifted to (970,290) rot180, incoming vertical from below, body above',
  },
  {
    key: 'J7_5V', net: '+5V', segs: [[935, 235, 1000, 235], [935, 235, 935, 290]],
    flag: { type: 'Power', net: '+5V', x: 935, y: 290, rot: 0 }, nameVisible: false,
    note: 'AGENTS 15 exception ② obstacle avoidance: J7.2 +5V lifted at x935 to open area (935,290), avoiding J7.1 GND flag at (970,290) and pin3/4 stubs',
  },
  { key: 'J7_SCL', net: 'A5', segs: [[960, 225, 1000, 225]], nameVisible: true, namePos: [970, 225] },
  { key: 'J7_SDA', net: 'A4', segs: [[960, 215, 1000, 215]], nameVisible: true, namePos: [970, 215] },
  { key: 'R10_A4', net: 'A4', segs: [[830, 120, 860, 120]], nameVisible: true },
  { key: 'R11_A5', net: 'A5', segs: [[830, 80, 860, 80]], nameVisible: true },
  {
    key: 'R10_R11_5V', net: '+5V', segs: [[900, 120, 940, 120], [900, 80, 940, 80], [940, 80, 940, 120]],
    flag: { type: 'Power', net: '+5V', x: 940, y: 120, rot: 0 }, nameVisible: false,
  },
  { key: 'TP1_5V', net: '+5V', segs: [[75, 280, 115, 280]], flag: { type: 'Power', net: '+5V', x: 115, y: 280, rot: 0 }, nameVisible: false },
  { key: 'TP3_3V3', net: '+3V3', segs: [[75, 180, 115, 180]], flag: { type: 'Power', net: '+3V3', x: 115, y: 180, rot: 0 }, nameVisible: false },
  { key: 'TP5_GND', net: 'GND', segs: [[75, 80, 115, 80]], flag: { type: 'Ground', net: 'GND', x: 115, y: 80, rot: 0 }, nameVisible: false },
  { key: 'TP2_RESET', net: 'RESET', segs: [[215, 280, 255, 280]], nameVisible: true },
  { key: 'TP4_D0', net: 'D0', segs: [[215, 180, 255, 180]], nameVisible: true },
  { key: 'TP6_D1', net: 'D1', segs: [[215, 80, 255, 80]], nameVisible: true },
];

const NEW_TEXTS = [
  { key: 'tp-note', x: 50, y: 320, content: '测试点：TP1 +5V · TP2 RESET · TP3 +3V3 · TP4 D0/TX · TP5 GND · TP6 D1/RX', size: 11 },
  { key: 'icsp-note', x: 430, y: 44, content: 'J6 ICSP 编程口（2×3 排针）：1 D12/MISO · 2 +5V · 3 D13/SCK · 4 D11/MOSI · 5 RESET · 6 GND', size: 11 },
  { key: 'oled-note', x: 300, y: 140, content: 'J7 I2C OLED 排母：1 GND / 2 +5V / 3 SCL=A5 / 4 SDA=A4（VCC=5V）', size: 11 },
];
const NEW_TITLE = '8  UNO R3 接口 · J2-J5/J7 排母 · J6 ICSP 排针';

const near = (a, b) => Math.abs(Number(a) - Number(b)) <= 0.01;
const ptKey = (x, y) => `${Number(x).toFixed(2)},${Number(y).toFixed(2)}`;
const canonSeg = (s) => { const [x1, y1, x2, y2] = s.map(Number); return (x1 > x2 || (x1 === x2 && y1 > y2)) ? [x2, y2, x1, y1] : [x1, y1, x2, y2]; };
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
  const rem = segs.map((s) => s.slice()); const first = rem.shift(); const ord = [first];
  const verts = new Set([ptKey(first[0], first[1]), ptKey(first[2], first[3])]);
  while (rem.length) {
    const idx = rem.findIndex((s) => verts.has(ptKey(s[0], s[1])) || verts.has(ptKey(s[2], s[3])));
    if (idx < 0) return null;
    const s = rem.splice(idx, 1)[0]; ord.push(s);
    verts.add(ptKey(s[0], s[1])); verts.add(ptKey(s[2], s[3]));
  }
  return ord;
};
const parseSrc = (src) => {
  const recs = [];
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||'); if (p < 0) continue;
    try { const head = JSON.parse(ln.slice(0, p).trim()); const bs = ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim(); recs.push({ type: head.type, id: head.id, body: JSON.parse(bs) }); } catch (e) {}
  }
  return recs;
};
async function readAll() {
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const texts = (await eda.sch_PrimitiveText.getAll()) || [];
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
    pins[String(c.primitiveId)] = ps.map((p) => ({ n: String(p.pinNumber ?? p.number), x: Number(p.x), y: Number(p.y), noConnected: !!p.noConnected, pinId: String(p.primitiveId || '') }));
  }
  return { cs, ws, attrs, pins, srcGroups, texts };
}
function desOf(c) { try { const d = c.getState_Designator(); if (d) return String(d); } catch (e) {} try { if (c.designator) return String(c.designator); } catch (e) {} return null; }
function stateOf(c) { try { return { x: Number(c.getState_X()), y: Number(c.getState_Y()), rot: Number(c.getState_Rotation()) }; } catch (e) {} return { x: Number(c.x), y: Number(c.y), rot: Number(c.rotation || 0) }; }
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
  out.before = { comps: st0.cs.length, wires: st0.ws.length, attrs: st0.attrs.length, texts: st0.texts.length };
  out.drcBefore = ((await eda.sch_Drc.check(true, false, true).catch(() => [])) || []).map((e) => ({ type: e.type, rule: e.rule }));

  const presentDes = new Set(st0.cs.map(desOf).filter(Boolean));
  const already = ['J7', 'R10', 'R11', 'TP1', 'TP6'].every((d) => presentDes.has(d)) && MOVES.every((m) => { const c = st0.cs.find((z) => desOf(z) === m.des); if (!c) return false; const s = stateOf(c); return near(s.x, m.x) && near(s.y, m.y) && s.rot === ((m.rot % 360) + 360) % 360; });
  out.mode = already ? 'ALREADY_APPLIED_VERIFY_ONLY' : 'APPLY';

  if (!already) {
    for (const des of OLD_HEADERS) { if (compsByDes(st0, des).length !== 1) err('OLD_HEADER_MISSING', des); }
    for (const n of NEW_COMPS) {
      // J2/J3/J4/J5 are intentionally replaced in place: their old male header designators exist at preflight.
      if (presentDes.has(n.des) && !OLD_HEADERS.includes(n.des)) err('NEW_DES_ALREADY_EXISTS', n.des);
      if (!onGrid(n.x) || !onGrid(n.y)) err('OFF_GRID_COMP', `${n.des} (${n.x},${n.y})`);
    }
    for (const id of REMOVE_WIRES) if (!st0.ws.some((w) => String(w.primitiveId) === id)) err('OLD_WIRE_MISSING', id);
    for (const m of MOVES) { if (compsByDes(st0, m.des).length !== 1) err('MOVE_COMP_MISSING', m.des); }
    const allNewSegs = [];
    for (const g of WIRE_GROUPS) {
      if (!g.segs || !g.segs.length) { err('EMPTY_GROUP', g.key); continue; }
      if (orderSegs(g.segs) === null) err('GROUP_DISCONNECTED', g.key);
      const seen = new Set();
      for (const s of g.segs) {
        const [x1, y1, x2, y2] = s.map(Number);
        if (!onGrid(x1) || !onGrid(y1) || !onGrid(x2) || !onGrid(y2)) err('SEG_OFF_GRID', `${g.key} ${s}`);
        if (x1 !== x2 && y1 !== y2) err('SEG_DIAGONAL', `${g.key} ${s}`);
        if (x1 === x2 && y1 === y2) err('SEG_ZERO', `${g.key} ${s}`);
        const k = segKey(s); if (seen.has(k)) err('SEG_DUP_IN_GROUP', `${g.key} ${k}`); seen.add(k);
        allNewSegs.push({ g: g.key, s });
      }
      if (g.flag) {
        const [fx, fy] = [g.flag.x, g.flag.y];
        if (!g.segs.some((s) => (near(s[0], fx) && near(s[1], fy)) || (near(s[2], fx) && near(s[3], fy)))) err('FLAG_NOT_ENDPOINT', `${g.key} @${fx},${fy}`);
      }
    }
    const segOwner = new Map();
    for (const x of allNewSegs) { const k = segKey(x.s); if (segOwner.has(k)) err('SEG_DUP_ACROSS_GROUPS', `${segOwner.get(k)} vs ${x.g} ${k}`); else segOwner.set(k, x.g); }
    const remIds = new Set(st0.ws.map((w) => String(w.primitiveId)).filter((id) => !REMOVE_WIRES.includes(id)));
    const existingSegs = [];
    for (const id of remIds) { const sg = st0.srcGroups[id]; if (sg) for (const s of sg.lines) existingSegs.push({ id, s }); }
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
    out.preflight = { errors: out.errors.length, newSegs: allNewSegs.length, existingSegs: existingSegs.length };
    if (out.errors.length) { out.ok = false; out.aborted = 'PREFLIGHT_FAILED'; return out; }

    // 1) delete old wires
    try { out.delWiresRet = await eda.sch_PrimitiveWire.delete(REMOVE_WIRES); } catch (e) { err('DEL_WIRES_THROW', e); }
    await sleep(1200);
    const st1a = await readAll();
    for (const id of REMOVE_WIRES) if (st1a.ws.some((w) => String(w.primitiveId) === id)) err('OLD_WIRE_STILL_PRESENT', id);

    // 2) delete old male headers J2-J5
    const oldHeaderIds = [];
    for (const des of OLD_HEADERS) { const c = st1a.cs.find((z) => desOf(z) === des); if (c) oldHeaderIds.push(String(c.primitiveId)); }
    try { out.delHeadersRet = await eda.sch_PrimitiveComponent.delete(oldHeaderIds); } catch (e) { err('DEL_HEADERS_THROW', e); }
    await sleep(1200);
    const st1b = await readAll();
    for (const des of OLD_HEADERS) if (compsByDes(st1b, des).length) err('OLD_HEADER_STILL_PRESENT', des);

    // 3) move C8/C9/C2
    out.moves = [];
    for (const m of MOVES) {
      const c = st1b.cs.find((z) => desOf(z) === m.des);
      if (!c) { err('MOVE_COMP_NOT_FOUND', m.des); continue; }
      let ret = null;
      try { ret = await eda.sch_PrimitiveComponent.modify(String(c.primitiveId), { x: m.x, y: m.y, rotation: m.rot }); } catch (e) { err('MOVE_THROW', `${m.des} ${String(e).slice(0, 150)}`); }
      out.moves.push({ des: m.des, ret: ret && ret.ok !== false ? 'ok' : JSON.stringify(ret).slice(0, 120) });
      await sleep(600);
    }
    await sleep(1200);
    await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
    const st1c = await readAll();
    for (const m of MOVES) {
      const c = st1c.cs.find((z) => desOf(z) === m.des); if (!c) { err('MOVED_COMP_MISSING', m.des); continue; }
      const s = stateOf(c);
      if (!near(s.x, m.x) || !near(s.y, m.y) || s.rot !== ((m.rot % 360) + 360) % 360) err('MOVE_STATE', `${m.des} live=${JSON.stringify(s)} expected=${m.x},${m.y},${m.rot}`);
      const pins = st1c.pins[String(c.primitiveId)] || []; const pm = {}; for (const p of pins) pm[p.n] = p;
      for (const [pn, exp] of Object.entries(m.pins)) if (!pm[pn] || !near(pm[pn].x, exp[0]) || !near(pm[pn].y, exp[1])) err('MOVE_PIN', `${m.des}.${pn} expected=${exp} actual=${JSON.stringify(pm[pn])}`);
    }
    if (out.errors.length) { out.ok = false; out.aborted = 'MOVE_FAILED'; return out; }

    // 4) add new components
    const created = [];
    for (const n of NEW_COMPS) {
      let dev = null;
      try { dev = await eda.lib_Device.getByLcscIds(n.lcsc); } catch (e) { err('DEV_LOOKUP_THROW', `${n.des} ${e}`); continue; }
      if (!dev) { err('DEV_NOT_FOUND', `${n.des} ${n.lcsc}`); continue; }
      let r = null;
      try { r = await eda.sch_SourcePrimitiveComponent.add({ projectId: String(PROJECT), schematicName: 'Schematic1', pageName: PAGE_NAME, libraryUuid: dev.libraryUuid, name: dev.name, x: n.x, y: n.y, designator: n.des, rotation: n.rot, mirror: false }); } catch (e) { err('COMP_ADD_THROW', `${n.des} ${String(e).slice(0, 150)}`); continue; }
      if (!r || !r.ok) { err('COMP_ADD_FAILED', `${n.des} ${JSON.stringify(r && r.error)}`); continue; }
      created.push({ des: n.des, id: String(r.value.primitiveId), lcsc: n.lcsc });
      await sleep(350);
    }
    await sleep(1500);
    await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
    const st2 = await readAll();
    out.createdComponents = created;
    for (const n of NEW_COMPS) {
      const c = st2.cs.find((z) => desOf(z) === n.des); if (!c) { err('NEW_COMP_MISSING', n.des); continue; }
      const s = stateOf(c);
      if (!near(s.x, n.x) || !near(s.y, n.y) || s.rot !== ((n.rot % 360) + 360) % 360) err('NEW_COMP_STATE', `${n.des} live=${JSON.stringify(s)} expected=${n.x},${n.y},${n.rot}`);
      const pins = st2.pins[String(c.primitiveId)] || []; const pm = {}; for (const p of pins) pm[p.n] = p;
      for (const [pn, exp] of Object.entries(n.pins)) if (!pm[pn] || !near(pm[pn].x, exp[0]) || !near(pm[pn].y, exp[1])) err('PIN_PREDICTION_MISMATCH', `${n.des}.${pn} expected=${exp} actual=${JSON.stringify(pm[pn])}`);
      if (pins.length !== Object.keys(n.pins).length) err('PIN_COUNT_MISMATCH', `${n.des} live=${pins.length}`);
    }
    if (out.errors.length) {
      out.aborted = 'COMPONENT_VERIFY_FAILED';
      try { await eda.sch_PrimitiveComponent.delete(created.map((x) => x.id)); } catch (e) {}
      return out;
    }

    // 5) attributes
    const attrOf = (st, compId, key) => st.attrs.find((a) => String(a.parentPrimitiveId) === String(compId) && a.key === key);
    const compIdByDes = (st, des) => { const c = st.cs.find((z) => desOf(z) === des); return c ? String(c.primitiveId) : null; };
    const attrOps = [];
    async function attrSet(des, key, patch, why) {
      const id = compIdByDes(st2, des); if (!id) { err('ATTR_PARENT_MISSING', `${des}.${key}`); return; }
      const a = attrOf(st2, id, key); if (!a) { err('ATTR_MISSING', `${des}.${key}`); return; }
      const ret = await modifyAttr(a.primitiveId, patch);
      attrOps.push({ des, key, attrId: a.primitiveId, patch, why, ret: ret && (ret.value !== undefined ? ret.value : ret) });
    }
    // moved caps: keep Name ={Value} visible; set positions
    for (const m of MOVES) {
      if (m.attrPos.Designator) await attrSet(m.des, 'Designator', { x: m.attrPos.Designator[0], y: m.attrPos.Designator[1], fontSize: null }, 'readability position');
      if (m.attrPos.Name) await attrSet(m.des, 'Name', { x: m.attrPos.Name[0], y: m.attrPos.Name[1], valueVisible: true, fontSize: null }, 'readability position');
    }
    // new headers: Name ={Manufacturer Part} visible, positions as existing / planned
    for (const n of NEW_COMPS) {
      if (n.attrPos) {
        for (const key of ['Designator', 'Name']) {
          const p = n.attrPos[key]; if (!p) continue;
          const patch = { x: p[0], y: p[1], fontSize: null };
          if (key === 'Name') { patch.value = '={Manufacturer Part}'; patch.valueVisible = !n.hideName; } else patch.valueVisible = true;
          await attrSet(n.des, key, patch, 'readability / default font');
        }
      } else {
        for (const key of ['Designator', 'Name']) {
          const id = compIdByDes(st2, n.des); const a = id ? attrOf(st2, id, key) : null;
          if (a && a.fontSize !== null && a.fontSize !== undefined) await attrSet(n.des, key, { fontSize: null }, 'default font');
          // R10/R11 are resistors: keep library-default Name "={Value}" (changing to ={Manufacturer Part} triggers
          // DRC ATTRMATCHCODE and is semantically wrong). Only test points (C238131) need Name kept as ={Manufacturer Part};
          // for them hide the long "5019" value below.
          if (key === 'Name' && a && n.hideName) await attrSet(n.des, key, { value: '={Manufacturer Part}', fontSize: null }, 'TP name source');
        }
      }
    }
    // Hide test-point Name text in a separate modify call (combined value+valueVisible=false did not stick in scratch run)
    for (const n of NEW_COMPS.filter((x) => x.hideName)) {
      const id = compIdByDes(st2, n.des); const a = attrOf(st2, id, 'Name'); if (!a) continue;
      const ret = await modifyAttr(a.primitiveId, { valueVisible: false });
      attrOps.push({ des: n.des, key: 'Name', attrId: a.primitiveId, patch: { valueVisible: false }, why: 'hide test point library name', ret: ret && (ret.value !== undefined ? ret.value : ret) });
    }
    await sleep(800);
    out.attrOps = attrOps;

    // 6) create new wire groups + flags
    const createdGroups = [];
    for (const g of WIRE_GROUPS) {
      const ord = orderSegs(g.segs); if (!ord) { err('ORDER_FAILED', g.key); continue; }
      const ids = []; let fail = false;
      for (let i = 0; i < ord.length; i++) {
        let r = null, e = null;
        try { r = i === 0 ? await eda.sch_PrimitiveWire.create([ord[i]], g.net) : await eda.sch_PrimitiveWire.create([ord[i]]); } catch (er) { e = String(er).slice(0, 180); }
        const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null; ids.push(id);
        if (e || !id) { err('CREATE_WIRE_FAILED', `${g.key}#${i} ${e || 'no id'} ${JSON.stringify(r).slice(0, 120)}`); fail = true; break; }
        await sleep(260);
      }
      if (fail) continue;
      const gid = ids[0]; if (ids.some((id) => id && id !== gid)) err('SPLIT_WIRE_GROUP', `${g.key} ids=${JSON.stringify(ids)}`);
      createdGroups.push({ key: g.key, net: g.net, groupId: gid });
      if (g.flag) {
        let r = null, e = null;
        try { r = await eda.sch_PrimitiveComponent.createNetFlag(g.flag.type, g.flag.net, g.flag.x, g.flag.y, g.flag.rot, false); } catch (er) { e = String(er).slice(0, 180); }
        if (e || !(r && r.primitiveId)) err('CREATE_FLAG_FAILED', `${g.key} ${e || JSON.stringify(r).slice(0, 140)}`);
        await sleep(260);
      }
    }
    await sleep(1500);
    out.createdGroupsCount = createdGroups.length;
    if (out.errors.length) { out.ok = false; out.aborted = 'WIRE_CREATE_ERRORS'; return out; }

    const st3 = await readAll();
    for (const g of WIRE_GROUPS) {
      const cg = createdGroups.find((x) => x.key === g.key); if (!cg) continue;
      const names = st3.attrs.filter((a) => String(a.parentPrimitiveId) === cg.groupId && a.key === 'Name');
      if (names.length !== 1) { err('NAME_ATTR_COUNT', `${g.key} count=${names.length}`); continue; }
      const a = names[0]; const wantVis = !!g.nameVisible;
      if (!!a.valueVisible !== wantVis) { const ret = await modifyAttr(a.primitiveId, { valueVisible: wantVis }); if (ret && ret.ok === false) err('NAME_VIS_FAILED', g.key); }
      if (g.namePos) { const ret2 = await modifyAttr(a.primitiveId, { x: g.namePos[0], y: g.namePos[1] }); if (ret2 && ret2.ok === false) err('NAME_POS_FAILED', g.key); }
    }
    for (const g of WIRE_GROUPS) {
      if (!g.flag) continue;
      const fc = flagByNetXY(st3, g.flag.net, g.flag.x, g.flag.y);
      if (!fc) { err('FLAG_READBACK_MISSING', g.key); continue; }
      const na = st3.attrs.find((a) => String(a.parentPrimitiveId) === String(fc.primitiveId) && a.key === 'Name');
      if (!na) { err('FLAG_NAME_ATTR_MISSING', g.key); continue; }
      if (String(na.value) !== g.flag.net) err('FLAG_NAME_VALUE', g.key);
      if (na.valueVisible !== true) { const ret = await modifyAttr(na.primitiveId, { valueVisible: true }); if (ret && ret.ok === false) err('FLAG_NAME_VIS_FAILED', g.key); }
    }

    // 6b) preserve original J2.1 NC declaration after replacing the male header with female header
    {
      const stSn = await readAll();
      const j2 = stSn.cs.find((z) => desOf(z) === 'J2');
      const p1 = j2 ? (stSn.pins[String(j2.primitiveId)] || []).find((p) => p.n === '1') : null;
      if (!j2 || !p1 || !p1.pinId) err('J2_PIN1_ID_MISSING', JSON.stringify(p1));
      else {
        let ret = null;
        try { ret = await eda.sch_SourcePin.setNoConnect({ projectId: String(PROJECT), schematicName: 'Schematic1', pageName: PAGE_NAME, primitiveId: String(j2.primitiveId), pinId: p1.pinId, noConnect: true }); } catch (e) { err('J2_PIN1_NC_THROW', String(e).slice(0, 150)); }
        out.j2Pin1Nc = { pinId: p1.pinId, ret: ret && ret.ok !== false ? 'ok' : JSON.stringify(ret).slice(0, 120) };
        await sleep(400);
      }
    }

    // 7) texts: title update + annotation creation
    const ts0 = (await eda.sch_PrimitiveText.getAll()) || [];
    const title = ts0.find((t) => String(t.content || '').includes('UNO R3 排针'));
    if (title) {
      let r = null; try { r = await eda.sch_PrimitiveText.modify(title.primitiveId, { x: title.x, y: title.y, content: NEW_TITLE }); } catch (e) { err('TITLE_MODIFY_THROW', e); }
      out.titleModify = { id: title.primitiveId, ret: r && r.ok !== false ? 'ok' : JSON.stringify(r).slice(0, 120) };
      await sleep(1500);
    } else warn('TITLE_NOT_FOUND', 'old title containing UNO R3 排针 not found');
    out.textCreate = [];
    for (const t of NEW_TEXTS) {
      let r = null, e = null;
      try { r = await eda.sch_PrimitiveText.create(t.x, t.y, t.content, 0, '#1E90FF', null, t.size, false, false, false, 3); } catch (er) { e = String(er).slice(0, 180); }
      const tid = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
      out.textCreate.push({ key: t.key, id: tid, err: e });
      if (e || !tid) err('TEXT_CREATE_FAILED', `${t.key} ${e || JSON.stringify(r).slice(0, 120)}`);
      await sleep(350);
    }
    // Text.modify may be overridden/async when followed immediately by Text.create; re-assert title once after creates.
    {
      const tsx = (await eda.sch_PrimitiveText.getAll()) || [];
      const tt = tsx.find((x) => String(x.content || '').includes('UNO R3 排针') || String(x.content || '').includes('UNO R3 接口'));
      if (tt && String(tt.content) !== NEW_TITLE) {
        try { await eda.sch_PrimitiveText.modify(tt.primitiveId, { x: tt.x, y: tt.y, content: NEW_TITLE }); } catch (e) { err('TITLE_REAPPLY_THROW', String(e).slice(0, 150)); }
        await sleep(1500);
        out.titleReapplied = true;
      }
    }
    await sleep(1000);
  }

  // readback/verification
  const st4 = await readAll();
  out.after = { comps: st4.cs.length, wires: st4.ws.length, attrs: st4.attrs.length, texts: st4.texts.length };
  for (const m of MOVES) {
    const c = st4.cs.find((z) => desOf(z) === m.des); if (!c) { err('VERIFY_MOVED_MISSING', m.des); continue; }
    const s = stateOf(c);
    if (!near(s.x, m.x) || !near(s.y, m.y) || s.rot !== ((m.rot % 360) + 360) % 360) err('VERIFY_MOVED_STATE', `${m.des} ${JSON.stringify(s)}`);
    const pins = st4.pins[String(c.primitiveId)] || [];
    for (const p of pins) { const exp = m.pins[p.n]; if (!exp || !near(p.x, exp[0]) || !near(p.y, exp[1])) err('VERIFY_MOVED_PIN', `${m.des}.${p.n} ${p.x},${p.y}`); }
  }
  for (const n of NEW_COMPS) {
    const c = st4.cs.find((z) => desOf(z) === n.des); if (!c) { err('VERIFY_COMP_MISSING', n.des); continue; }
    const s = stateOf(c);
    if (!near(s.x, n.x) || !near(s.y, n.y) || s.rot !== ((n.rot % 360) + 360) % 360) err('VERIFY_COMP_STATE', `${n.des} ${JSON.stringify(s)}`);
    const pins = st4.pins[String(c.primitiveId)] || [];
    for (const p of pins) { const exp = n.pins[p.n]; if (!exp || !near(p.x, exp[0]) || !near(p.y, exp[1])) err('VERIFY_PIN', `${n.des}.${p.n} ${p.x},${p.y}`); }
  }
  // J2.1 NC verification (original baseline had J2.1 NC)
  {
    const j2 = st4.cs.find((z) => desOf(z) === 'J2');
    const p1 = j2 ? (st4.pins[String(j2.primitiveId)] || []).find((p) => p.n === '1') : null;
    out.j2Pin1 = p1 ? { noConnected: p1.noConnected } : null;
    if (!p1 || !p1.noConnected) err('VERIFY_J2_PIN1_NC', JSON.stringify(out.j2Pin1));
  }
  for (const g of WIRE_GROUPS) {
    const want = segsKey(g.segs);
    const hit = Object.entries(st4.srcGroups).find(([, sg]) => sg.lines.length && segsKey(sg.lines) === want);
    if (!hit) { err('VERIFY_GROUP_MISSING', g.key); continue; }
    const [gid, sg] = hit;
    if (sg.nets.length !== 1 || sg.nets[0] !== g.net) err('VERIFY_GROUP_NET', `${g.key} nets=${JSON.stringify(sg.nets)} want=${g.net}`);
    const names = st4.attrs.filter((a) => String(a.parentPrimitiveId) === gid && a.key === 'Name');
    if (names.length !== 1) err('VERIFY_NAME_COUNT', `${g.key} count=${names.length}`);
    else {
      if (String(names[0].value) !== g.net) err('VERIFY_NAME_VALUE', `${g.key}`);
      if (!!names[0].valueVisible !== !!g.nameVisible) err('VERIFY_NAME_VIS', `${g.key} vis=${names[0].valueVisible}`);
    }
    if (g.flag) {
      const fc = flagByNetXY(st4, g.flag.net, g.flag.x, g.flag.y); if (!fc) { err('VERIFY_FLAG_MISSING', g.key); continue; }
      const s = stateOf(fc);
      if (!near(s.x, g.flag.x) || !near(s.y, g.flag.y) || s.rot !== ((g.flag.rot % 360) + 360) % 360) err('VERIFY_FLAG_STATE', g.key);
      const na = st4.attrs.find((a) => String(a.parentPrimitiveId) === String(fc.primitiveId) && a.key === 'Name');
      if (!na || String(na.value) !== g.flag.net || na.valueVisible !== true) err('VERIFY_FLAG_NAME', g.key);
    }
  }
  // headers / J7 names verification
  out.headerNames = {};
  for (const des of ['J2', 'J3', 'J4', 'J5', 'J7']) {
    const c = st4.cs.find((z) => desOf(z) === des); const a = c && st4.attrs.find((x) => String(x.parentPrimitiveId) === String(c.primitiveId) && x.key === 'Name');
    out.headerNames[des] = a ? { value: a.value, vis: a.valueVisible, fs: a.fontSize } : null;
    if (!a || String(a.value) !== '={Manufacturer Part}' || a.valueVisible !== true) err('VERIFY_HEADER_NAME', `${des} ${JSON.stringify(out.headerNames[des])}`);
  }
  // TPs: name hidden, designator visible
  out.tpCheck = {};
  for (const des of ['TP1', 'TP2', 'TP3', 'TP4', 'TP5', 'TP6']) {
    const c = st4.cs.find((z) => desOf(z) === des); const a = c && st4.attrs.find((x) => String(x.parentPrimitiveId) === String(c.primitiveId) && x.key === 'Name');
    out.tpCheck[des] = a ? { vis: a.valueVisible, fs: a.fontSize } : null;
    if (!a || a.valueVisible !== false) err('VERIFY_TP_NAME_HIDDEN', `${des} ${JSON.stringify(out.tpCheck[des])}`);
  }
  // texts
  const tContents = st4.texts.map((t) => String(t.content || ''));
  out.textCheck = { title: tContents.find((c) => c.includes('UNO R3 接口')) || null, notes: NEW_TEXTS.map((t) => ({ key: t.key, present: tContents.some((c) => c.includes(t.content.slice(0, 12))) })) };
  if (!out.textCheck.title) err('VERIFY_TITLE_MISSING', 'new title not found');
  for (const x of out.textCheck.notes) if (!x.present) err('VERIFY_TEXT_MISSING', x.key);
  // netlist readback
  try {
    const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
    const netMap = {};
    for (const k of Object.keys(nl.components || {})) {
      const c = nl.components[k]; const des = (c.props && c.props.Designator) || k;
      for (const [pin, info] of Object.entries(c.pinInfoMap || {})) { const net = (info || {}).net; if (net) (netMap[net] = netMap[net] || []).push(des + '.' + String((info || {}).number ?? pin)); }
    }
    for (const n of Object.keys(netMap)) netMap[n].sort();
    out.netCount = Object.keys(netMap).length; out.connCount = Object.values(netMap).reduce((s, x) => s + x.length, 0); out.netMap = netMap;
  } catch (e) { err('NETLIST_READBACK', e); }
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => String(e));
  out.drc = Array.isArray(drc) ? drc.map((e) => ({ type: e.type, rule: e.rule, prims: (e.primitives || []).map((p) => p.designator + '.' + p.name) })) : String(drc).slice(0, 200);
  out.drcN = Array.isArray(drc) ? drc.length : null;
  if (out.errors.length === 0 && !already) {
    const sv = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 160));
    out.save = sv; if (sv !== true) err('SAVE_FAILED', String(sv)); await sleep(1000);
  } else if (already) out.save = 'SKIP_READONLY';
  out.ok = out.errors.length === 0;
} catch (e) { out.fatal = String((e && e.stack) || e).slice(0, 1200); out.ok = false; }
return out;
