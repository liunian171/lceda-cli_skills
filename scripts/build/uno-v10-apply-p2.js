/**
 * uno-v10-apply-p2.js —— UNO R3 完善 v10 · P2「电源与复位指示」整改
 *
 * 改动（用户 2026-12-22 确认）：
 *  - C12 10uF (C2922480) 加在 U3 5V 输入树 (U3.3 VIN / D1.K / +5V flag 的 +5V 树)，分支到 C12.1 (65,430)，GND 就近；
 *    保留现有 D1 VIN→+5V 防反接/ORing 与 U3/C7；VIN 仅 5V 级（不做 12V 稳压）。
 *  - RESET 增强：C13 100nF RESET→GND；D3 1N4148WS 钳位（K=+5V@470,710，A=RESET）；R5/C5/SW1 保留原位。
 *  - SW1 内部短接 canonical：SW1.1=RESET、SW1.3=GND；SW1.2/SW1.4 显式 NC，不再外部并线。
 *  - C7 Name literal -> ={Value} 并可见（修复 DRC ATTRMATCHCODE，同 C6）。
 *
 * 用法：lceda-pro invoke --session <sid> --code-file scripts/build/uno-v10-apply-p2.js [--args '{"projectId":"..."}']
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PROJECT_DEFAULT = '06510fed4095edb453cb41b70b00c1d1f09f67e935ab59a5028c7c84fcdfd881';
const PAGE_UUID = '0603b73e03590200';
const PAGE_NAME = '电源与复位指示';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'uno-v10-apply-p2', steps: [], errors: [], warnings: [] };
const err = (code, detail) => out.errors.push({ code, detail: String(detail) });
const warn = (code, detail) => out.warnings.push({ code, detail: String(detail) });

const REMOVE_WIRES = ['b381c07f3f3c42fe', 'fe0d668b84edc503'];
const REMOVE_OLD_FLAGS = [{ net: 'GND', x: 440, y: 410, rot: 0 }];
const KEEP_FLAG_5V = { net: '+5V', x: 185, y: 400, rot: 0 };

const NEW_COMPS = [
  { des: 'C12', lcsc: 'C2922480', x: 80, y: 620, rot: 270, pins: { 1: [80, 640], 2: [80, 600] } },
  { des: 'D3', lcsc: 'C909968', x: 420, y: 710, rot: 180, pins: { 1: [440, 710], 2: [400, 710] } },
  { des: 'C13', lcsc: 'C1591', x: 480, y: 500, rot: 270, pins: { 1: [480, 520], 2: [480, 480] } },
];

const WIRE_GROUPS = [
  { key: 'C12_5V', net: '+5V', segs: [[45, 640, 80, 640]], flag: { type: 'Power', net: '+5V', x: 45, y: 640, rot: 0 }, nameVisible: false },
  { key: 'C12_GND', net: 'GND', segs: [[80, 600, 80, 570]], flag: { type: 'Ground', net: 'GND', x: 80, y: 570, rot: 0 }, nameVisible: false },
  {
    key: 'RESET_TREE', net: 'RESET',
    segs: [[350, 550, 380, 550], [380, 550, 420, 550], [420, 550, 420, 520], [420, 520, 420, 460], [420, 520, 480, 520], [380, 550, 380, 650], [380, 650, 380, 710], [380, 710, 400, 710], [380, 650, 400, 650]],
    nameVisible: true, namePos: [350, 550],
    note: 'RESET tree: SW1.1 (420,460) / C5.2 (420,550) / C13.1 (480,520) / R5.1 (400,650) / D3.A (400,710); Name on dedicated stub [350,550→380,550]; SW1.2 is NC (no second arm)',
  },
  { key: 'D3_CLAMP_5V', net: '+5V', segs: [[440, 710, 470, 710]], flag: { type: 'Power', net: '+5V', x: 470, y: 710, rot: 0 }, nameVisible: false },
  { key: 'SW1_GND', net: 'GND', segs: [[420, 430, 420, 400]], flag: { type: 'Ground', net: 'GND', x: 420, y: 400, rot: 0 }, nameVisible: false },
  { key: 'C13_GND', net: 'GND', segs: [[480, 480, 530, 480]], flag: { type: 'Ground', net: 'GND', x: 530, y: 480, rot: 0 }, nameVisible: false },
];

const COMP_ATTR_POS = [
  { des: 'C12', key: 'Designator', x: 95, y: 630 },
  { des: 'C12', key: 'Name', x: 95, y: 608 },
  { des: 'D3', key: 'Designator', x: 405, y: 725 },
  { des: 'D3', key: 'Name', x: 395, y: 690 },
  { des: 'C13', key: 'Designator', x: 495, y: 505 },
  { des: 'C13', key: 'Name', x: 495, y: 485 },
];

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
  return { cs, ws, attrs, pins, srcGroups };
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
  out.before = { comps: st0.cs.length, wires: st0.ws.length, attrs: st0.attrs.length };
  out.drcBefore = ((await eda.sch_Drc.check(true, false, true).catch(() => [])) || []).map((e) => ({ type: e.type, rule: e.rule }));

  const presentDes = new Set(st0.cs.map(desOf).filter(Boolean));
  const already = NEW_COMPS.every((n) => presentDes.has(n.des));
  out.mode = already ? 'ALREADY_APPLIED_VERIFY_ONLY' : 'APPLY';

  if (!already) {
    // preflight old items
    for (const des of ['C12', 'D3', 'C13']) if (presentDes.has(des)) err('NEW_DES_ALREADY_EXISTS', des);
    for (const id of REMOVE_WIRES) if (!st0.ws.some((w) => String(w.primitiveId) === id)) err('OLD_WIRE_MISSING', id);
    for (const f of REMOVE_OLD_FLAGS) {
      const hits = st0.cs.filter((c) => c.componentType === 'netflag' && String(c.net) === f.net && near(c.x, f.x) && near(c.y, f.y));
      if (hits.length !== 1) err('OLD_FLAG_MISSING', `${f.net}@${f.x},${f.y} count=${hits.length}`);
    }
    if (!flagByNetXY(st0, KEEP_FLAG_5V.net, KEEP_FLAG_5V.x, KEEP_FLAG_5V.y)) err('KEEP_FLAG_MISSING', '+5V@185,400');
    for (const n of NEW_COMPS) if (!onGrid(n.x) || !onGrid(n.y)) err('OFF_GRID_COMP', `${n.des} (${n.x},${n.y})`);
    // wire geometry preflight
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

    // delete old wires + old GND flag
    const oldFlagIds = [];
    for (const f of REMOVE_OLD_FLAGS) {
      const hit = st0.cs.find((c) => c.componentType === 'netflag' && String(c.net) === f.net && near(c.x, f.x) && near(c.y, f.y));
      if (hit) oldFlagIds.push(String(hit.primitiveId));
    }
    try { out.delWiresRet = await eda.sch_PrimitiveWire.delete(REMOVE_WIRES); } catch (e) { err('DEL_WIRES_THROW', e); }
    await sleep(1100);
    try { out.delFlagsRet = await eda.sch_PrimitiveComponent.delete(oldFlagIds); } catch (e) { err('DEL_FLAGS_THROW', e); }
    await sleep(1100);
    const st1 = await readAll();
    for (const id of REMOVE_WIRES) if (st1.ws.some((w) => String(w.primitiveId) === id)) err('OLD_WIRE_STILL_PRESENT', id);
    for (const f of REMOVE_OLD_FLAGS) if (flagByNetXY(st1, f.net, f.x, f.y)) err('OLD_FLAG_STILL_PRESENT', `${f.net}@${f.x},${f.y}`);
    if (out.errors.length) { out.ok = false; out.aborted = 'DELETE_FAILED'; return out; }

    // add new components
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
      const c = st2.cs.find((z) => desOf(z) === n.des);
      if (!c) { err('NEW_COMP_MISSING', n.des); continue; }
      const s = stateOf(c);
      if (!near(s.x, n.x) || !near(s.y, n.y) || s.rot !== ((n.rot % 360) + 360) % 360) err('NEW_COMP_STATE', `${n.des} live=${JSON.stringify(s)} expected=${n.x},${n.y},${n.rot}`);
      const pins = st2.pins[String(c.primitiveId)] || [];
      const pm = {}; for (const p of pins) pm[p.n] = p;
      for (const [pn, exp] of Object.entries(n.pins)) {
        if (!pm[pn] || !near(pm[pn].x, exp[0]) || !near(pm[pn].y, exp[1])) err('PIN_PREDICTION_MISMATCH', `${n.des}.${pn} expected ${exp} actual ${JSON.stringify(pm[pn])}`);
      }
      if (pins.length !== Object.keys(n.pins).length) err('PIN_COUNT_MISMATCH', `${n.des} live=${pins.length}`);
    }
    if (out.errors.length) {
      out.aborted = 'COMPONENT_VERIFY_FAILED';
      try { await eda.sch_PrimitiveComponent.delete(created.map((x) => x.id)); } catch (e) {}
      return out;
    }

    // attribute fixes/polish
    const attrOf = (st, compId, key) => st.attrs.find((a) => String(a.parentPrimitiveId) === String(compId) && a.key === key);
    const compIdByDes = (st, des) => { const c = st.cs.find((z) => desOf(z) === des); return c ? String(c.primitiveId) : null; };
    const attrOps = [];
    async function attrSet(des, key, patch, why) {
      const id = compIdByDes(st2, des); if (!id) { err('ATTR_PARENT_MISSING', `${des}.${key}`); return; }
      const a = attrOf(st2, id, key); if (!a) { err('ATTR_MISSING', `${des}.${key}`); return; }
      const ret = await modifyAttr(a.primitiveId, patch);
      attrOps.push({ des, key, attrId: a.primitiveId, patch, why, ret: ret && (ret.value !== undefined ? ret.value : ret) });
    }
    // C7 Name fix (same recipe as C6 on P1)
    {
      const c7id = compIdByDes(st2, 'C7'); const a = c7id ? attrOf(st2, c7id, 'Name') : null;
      if (!a) err('C7_NAME_ATTR_MISSING', 'C7.Name');
      else {
        const ret = await modifyAttr(a.primitiveId, { value: '={Value}', valueVisible: true, x: 165, y: 280, fontSize: null });
        attrOps.push({ des: 'C7', key: 'Name', attrId: a.primitiveId, patch: { value: '={Value}', valueVisible: true, x: 165, y: 280, fontSize: null }, why: 'E34 DRC ATTRMATCHCODE + show 10uF', ret: ret && (ret.value !== undefined ? ret.value : ret) });
      }
    }
    // C12/C13 Name -> ={Value} visible (C2922480 library default is literal long name, font 6.75)
    await attrSet('C12', 'Name', { value: '={Value}', valueVisible: true, fontSize: null }, '10uF value visible + default font');
    await attrSet('C13', 'Name', { value: '={Value}', valueVisible: true, fontSize: null }, '100nF value visible + default font');
    for (const p of COMP_ATTR_POS) await attrSet(p.des, p.key, { x: p.x, y: p.y, fontSize: null }, 'readability position');
    await sleep(700);
    out.attrOps = attrOps;

    // create new wire groups + flags
    const createdGroups = [];
    for (const g of WIRE_GROUPS) {
      const ord = orderSegs(g.segs); if (!ord) { err('ORDER_FAILED', g.key); continue; }
      const ids = []; let fail = false;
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
        if (e || !(r && r.primitiveId)) err('CREATE_FLAG_FAILED', `${g.key} ${e || JSON.stringify(r).slice(0, 140)}`);
        await sleep(260);
      }
    }
    await sleep(1500);
    out.createdGroupsCount = createdGroups.length;
    if (out.errors.length) { out.ok = false; out.aborted = 'WIRE_CREATE_ERRORS'; return out; }

    // Name visibility / positions + flag Name visibility
    const st3 = await readAll();
    for (const g of WIRE_GROUPS) {
      const cg = createdGroups.find((x) => x.key === g.key); if (!cg) continue;
      const names = st3.attrs.filter((a) => String(a.parentPrimitiveId) === cg.groupId && a.key === 'Name');
      if (names.length !== 1) { err('NAME_ATTR_COUNT', `${g.key} count=${names.length}`); continue; }
      const a = names[0]; const wantVis = !!g.nameVisible;
      if (!!a.valueVisible !== wantVis) { const ret = await modifyAttr(a.primitiveId, { valueVisible: wantVis }); if (ret && ret.ok === false) err('NAME_VIS_FAILED', `${g.key}`); }
      if (g.namePos) { const ret2 = await modifyAttr(a.primitiveId, { x: g.namePos[0], y: g.namePos[1] }); if (ret2 && ret2.ok === false) err('NAME_POS_FAILED', `${g.key}`); }
    }
    for (const g of WIRE_GROUPS) {
      if (!g.flag) continue;
      const fc = flagByNetXY(st3, g.flag.net, g.flag.x, g.flag.y);
      if (!fc) { err('FLAG_READBACK_MISSING', `${g.key}`); continue; }
      const na = st3.attrs.find((a) => String(a.parentPrimitiveId) === String(fc.primitiveId) && a.key === 'Name');
      if (!na) { err('FLAG_NAME_ATTR_MISSING', `${g.key}`); continue; }
      if (String(na.value) !== g.flag.net) err('FLAG_NAME_VALUE', `${g.key}`);
      if (na.valueVisible !== true) { const ret = await modifyAttr(na.primitiveId, { valueVisible: true }); if (ret && ret.ok === false) err('FLAG_NAME_VIS_FAILED', `${g.key}`); }
    }

    // SW1 canonical NC: pins 2 (B) & 4 (D) -> noConnect true
    const stNC = await readAll();
    const sw = stNC.cs.find((z) => desOf(z) === 'SW1');
    if (!sw) err('SW1_MISSING', 'SW1');
    else {
      const ps = stNC.pins[String(sw.primitiveId)] || [];
      out.sw1Nc = [];
      for (const pn of ['2', '4']) {
        const p = ps.find((x) => x.n === pn);
        if (!p || !p.pinId) { err('SW1_PIN_ID_MISSING', `pin ${pn}`); continue; }
        let ret = null;
        try {
          ret = await eda.sch_SourcePin.setNoConnect({ projectId: String(PROJECT), schematicName: 'Schematic1', pageName: PAGE_NAME, primitiveId: String(sw.primitiveId), pinId: p.pinId, noConnect: true });
        } catch (e) { err('SET_NC_THROW', `SW1.${pn} ${String(e).slice(0, 150)}`); }
        out.sw1Nc.push({ pin: pn, pinId: p.pinId, ret: ret && ret.ok !== false ? 'ok' : JSON.stringify(ret).slice(0, 120) });
        await sleep(300);
      }
    }
    await sleep(1200);
  }

  // readback/verification
  const st4 = await readAll();
  out.after = { comps: st4.cs.length, wires: st4.ws.length, attrs: st4.attrs.length };
  for (const n of NEW_COMPS) {
    const c = st4.cs.find((z) => desOf(z) === n.des); if (!c) { err('VERIFY_COMP_MISSING', n.des); continue; }
    const s = stateOf(c);
    if (!near(s.x, n.x) || !near(s.y, n.y) || s.rot !== ((n.rot % 360) + 360) % 360) err('VERIFY_COMP_STATE', `${n.des} ${JSON.stringify(s)}`);
    const pins = st4.pins[String(c.primitiveId)] || [];
    for (const p of pins) { const exp = n.pins[p.n]; if (!exp || !near(p.x, exp[0]) || !near(p.y, exp[1])) err('VERIFY_PIN', `${n.des}.${p.n} ${p.x},${p.y}`); }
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
      const fc = flagByNetXY(st4, g.flag.net, g.flag.x, g.flag.y);
      if (!fc) { err('VERIFY_FLAG_MISSING', `${g.key}`); continue; }
      const s = stateOf(fc);
      if (!near(s.x, g.flag.x) || !near(s.y, g.flag.y) || s.rot !== ((g.flag.rot % 360) + 360) % 360) err('VERIFY_FLAG_STATE', `${g.key}`);
      const na = st4.attrs.find((a) => String(a.parentPrimitiveId) === String(fc.primitiveId) && a.key === 'Name');
      if (!na || String(na.value) !== g.flag.net || na.valueVisible !== true) err('VERIFY_FLAG_NAME', `${g.key}`);
    }
  }
  // C7 & C12/C13 attr verification
  const attrCheck = {};
  for (const [des, key] of [['C7', 'Name'], ['C12', 'Name'], ['C13', 'Name']]) {
    const c = st4.cs.find((z) => desOf(z) === des); const a = c && st4.attrs.find((x) => String(x.parentPrimitiveId) === String(c.primitiveId) && x.key === key);
    attrCheck[des + '.' + key] = a ? { value: a.value, vis: a.valueVisible, x: a.x, y: a.y, fs: a.fontSize } : null;
    if (!a || String(a.value) !== '={Value}' || a.valueVisible !== true) err('VERIFY_NAME_ATTR', `${des}.${key} ${JSON.stringify(attrCheck[des + '.' + key])}`);
  }
  out.attrCheck = attrCheck;
  // SW1 pins / NC verification
  const sw4 = st4.cs.find((z) => desOf(z) === 'SW1');
  if (sw4) {
    const ps = st4.pins[String(sw4.primitiveId)] || [];
    out.sw1Pins = ps.map((p) => ({ n: p.n, x: p.x, y: p.y, noConnected: p.noConnected }));
    for (const pn of ['2', '4']) { const p = ps.find((p) => p.n === pn); if (!p || !p.noConnected) err('SW1_NC_NOT_SET', `SW1.${pn} ${JSON.stringify(p)}`); }
  }
  // netlist readback snapshot
  try {
    const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
    const netMap = {};
    for (const k of Object.keys(nl.components || {})) {
      const c = nl.components[k]; const des = (c.props && c.props.Designator) || k;
      for (const [pin, info] of Object.entries(c.pinInfoMap || {})) { const net = (info || {}).net; if (net) (netMap[net] = netMap[net] || []).push(des + '.' + String((info || {}).number ?? pin)); }
    }
    for (const n of Object.keys(netMap)) netMap[n].sort();
    out.netCount = Object.keys(netMap).length;
    out.connCount = Object.values(netMap).reduce((s, x) => s + x.length, 0);
    out.netMap = netMap;
  } catch (e) { err('NETLIST_READBACK', e); }
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => String(e));
  out.drc = Array.isArray(drc) ? drc.map((e) => ({ type: e.type, rule: e.rule, prims: (e.primitives || []).map((p) => p.name) })) : String(drc).slice(0, 200);
  out.drcN = Array.isArray(drc) ? drc.length : null;
  if (out.errors.length === 0 && !already) {
    const sv = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 160));
    out.save = sv; if (sv !== true) err('SAVE_FAILED', String(sv)); await sleep(1000);
  } else if (already) out.save = 'SKIP_READONLY';
  out.ok = out.errors.length === 0;
} catch (e) { out.fatal = String((e && e.stack) || e).slice(0, 1200); out.ok = false; }
return out;
