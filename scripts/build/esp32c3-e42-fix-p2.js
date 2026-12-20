/**
 * E42 / L-079 原工程就地修复 · P2（主控与下载复位）
 *   c21-mcu : C5/C6 从 U1 下方移到 U1 左侧，上端与 U1.1(3V3)=(280,285) 同高；+3V3 水平母线向左，
 *             同排 GND 落 C5/C6 中点 (160,245)。
 *   c22-rst-boot: SW1/SW2 代表脚改右侧 SW1.2=EN / SW1.4=GND / SW2.2=IO9 / SW2.4=GND（左侧 1/3 显式 NC）；
 *             EN/IO9 从右侧出线并采用同一布线范式（EN 标签移到节点右侧 (360,590)）。
 * 只改该页相关 WIRE 组/netflag/属性/SW 引脚 NC 状态；不改其它网络。
 * 运行：lceda-pro invoke --session <sid> --code-file scripts/build/esp32c3-e42-fix-p2.js
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PAGE_UUID = '88902fbb7c8eba23';
const PAGE_NAME = '主控与下载复位';
const SCH = 'Schematic1';
const out = { ok: false, script: 'esp32c3-e42-fix-p2', page: null, steps: [], errors: [], warnings: [], removed: [], created: [] };
const err = (m) => out.errors.push(String(m));

const parseSrc = (src) => {
  const recs = [];
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||');
    if (p < 0) continue;
    try {
      const head = JSON.parse(ln.slice(0, p).trim());
      const body = JSON.parse(ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim());
      recs.push({ type: head.type, id: head.id, body });
    } catch (e) { /* ignore */ }
  }
  return recs;
};
const groupsFromSource = (src) => {
  const recs = parseSrc(src);
  const netByGroup = {};
  for (const r of recs) if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) netByGroup[String(r.body.parentId)] = String(r.body.value);
  const g = {};
  for (const r of recs) if (r.type === 'LINE' && r.body && r.body.lineGroup) {
    const k = String(r.body.lineGroup);
    (g[k] = g[k] || { net: netByGroup[k] || '', segs: [] }).segs.push([r.body.startX, -r.body.startY, r.body.endX, -r.body.endY]);
  }
  return g;
};
const canon = (s) => { const a = [Number(s[0]), Number(s[1]), Number(s[2]), Number(s[3])]; return (a[0] > a[2] || (a[0] === a[2] && a[1] > a[3])) ? [a[2], a[3], a[0], a[1]] : a; };
const segKeySet = (segs) => [...new Set(segs.map((s) => canon(s).join(',')))].sort().join('|');
const wid = (w) => String(w.primitiveId ?? w.id ?? '');
const numv = (v) => (v && typeof v === 'object' && 'value' in v) ? Number(v.value) : Number(v);
const pinNo = (p) => String(p.pinNumber ?? p.number ?? p.n ?? '');
const pinNcRaw = (p) => { try { const v = p.noConnected; if (v === true || v === false) return v; } catch (e) {} try { return typeof p.getState_NoConnected === 'function' ? p.getState_NoConnected() : undefined; } catch (e) {} return undefined; };

// ---------------- old (pre-E42) targets ----------------
const OLD_WIRES = [
  // c21
  { id: 'b2a9dc673c69cd67', key: 'g_3v3_mcu', net: '+3V3', segs: [[190, 140, 190, 285], [190, 285, 280, 285], [190, 140, 300, 140], [300, 140, 340, 140], [450, 140, 340, 140]] },
  { id: 'ea381a97e979de4e', key: 'g_gnd_c5c6', net: 'GND', segs: [[260, 100, 300, 100], [340, 100, 300, 100]] },
  // c22
  { id: 'be3598f764415a41', key: 'g_en', net: 'EN', segs: [[120, 590, 100, 590], [100, 590, 100, 610], [100, 610, 330, 610], [330, 610, 330, 520], [330, 520, 300, 520], [330, 510, 330, 520], [310, 510, 330, 510], [380, 510, 330, 510]] },
  { id: '78f743b4c9a721b6', key: 'g_io9_boot', net: 'IO9', segs: [[120, 690, 100, 690], [100, 690, 100, 710], [100, 710, 330, 710], [330, 710, 330, 640], [300, 640, 330, 640], [360, 640, 330, 640]] },
  { id: '9dfe56955222da41', key: 'g_sw1_gnd', net: 'GND', segs: [[120, 540, 120, 560]] },
  { id: '5a2865f704e370e9', key: 'g_sw2_gnd', net: 'GND', segs: [[80, 660, 120, 660]] },
];
const OLD_FLAGS = [
  { id: '91af8757fffc5328', key: 'f_3v3_mcu', net: '+3V3', x: 450, y: 140, rot: 0 },
  { id: 'ebc94426fff6273b', key: 'f_gnd_c5c6', net: 'GND', x: 260, y: 100, rot: 0 },
  { id: '9cd32ebba10cd5c3', key: 'f_sw1_gnd', net: 'GND', x: 120, y: 540, rot: 0 },
  { id: 'b5cf902463188565', key: 'f_sw2_gnd', net: 'GND', x: 80, y: 660, rot: 0 },
];
const OLD_COMPS = [
  { id: '1eb6bf34d60e856b', ref: 'C5', x: 300, y: 120, rot: 270 },
  { id: '7ab03f1a1c94552f', ref: 'C6', x: 340, y: 120, rot: 270 },
];

// ---------------- new (E42) targets ----------------
const NEW_WIRES = [
  { key: 'g_3v3_mcu', net: '+3V3', segs: [[100, 285, 140, 285], [140, 285, 180, 285], [180, 285, 280, 285]] },
  { key: 'g_gnd_c5c6', net: 'GND', segs: [[140, 245, 160, 245], [160, 245, 180, 245]] },
  { key: 'g_en', net: 'EN', segs: [[160, 590, 330, 590], [330, 590, 330, 520], [300, 520, 330, 520], [330, 520, 380, 520], [380, 520, 380, 510], [330, 590, 360, 590]] },
  { key: 'g_io9_boot', net: 'IO9', segs: [[160, 690, 330, 690], [330, 690, 330, 640], [300, 640, 330, 640], [330, 640, 360, 640]] },
  { key: 'g_sw1_gnd', net: 'GND', segs: [[160, 560, 160, 540]] },
  { key: 'g_sw2_gnd', net: 'GND', segs: [[160, 660, 160, 640]] },
];
const NEW_FLAGS = [
  { key: 'f_3v3_mcu', type: 'Power', net: '+3V3', x: 100, y: 285, rot: 0, showName: true },
  { key: 'f_gnd_c5c6', type: 'Ground', net: 'GND', x: 160, y: 245, rot: 0, showName: true },
  { key: 'f_sw1_gnd', type: 'Ground', net: 'GND', x: 160, y: 540, rot: 0, showName: true },
  { key: 'f_sw2_gnd', type: 'Ground', net: 'GND', x: 160, y: 640, rot: 0, showName: true },
];
const LABEL_PATCH = {
  g_en: { x: 360, y: 590, net: 'EN' },
  g_io9_boot: { x: 360, y: 640, net: 'IO9' },
};
const MOVES = [
  { id: '1eb6bf34d60e856b', ref: 'C5', from: [300, 120], to: [140, 265], anchors: { Designator: [155, 265], Name: [155, 255] } },
  { id: '7ab03f1a1c94552f', ref: 'C6', from: [340, 120], to: [180, 265], anchors: { Designator: [195, 265], Name: [195, 255] } },
];
const NC_CHANGE = [
  // 旧态：2/4 NC，1/3 入网。新态：1/3 NC，2/4 入网。
  { ref: 'SW1', id: '77fa2e5b49898273', ncTrue: ['1', '3'], ncFalse: ['2', '4'] },
  { ref: 'SW2', id: '8d6258f6695c09ab', ncTrue: ['1', '3'], ncFalse: ['2', '4'] },
];

try {
  const info = await eda.dmt_Project.getCurrentProjectInfo();
  const PID = String(info.uuid);
  out.projectId = PID;
  const tab = PAGE_UUID + '@' + PID;
  const openRet = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e));
  let ready = await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => false);
  if (ready === false && typeof openRet === 'string' && openRet && openRet !== tab) ready = await eda.dmt_EditorControl.waitForDocumentReady(openRet, 20000).catch(() => false);
  if (ready === false) err('DOCUMENT_NOT_READY ' + tab);
  await eda.dmt_EditorControl.activateDocument(typeof openRet === 'string' && openRet ? openRet : tab).catch(() => null);
  await sleep(900);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
  out.page = cur ? { uuid: String(cur.uuid), name: String(cur.name) } : null;
  if (!cur || String(cur.uuid) !== PAGE_UUID) err('NOT_ACTIVE_PAGE ' + JSON.stringify(out.page));
  if (out.errors.length) return out;

  const getWires = async () => (await eda.sch_PrimitiveWire.getAll()) || [];
  const getComps = async () => (await eda.sch_PrimitiveComponent.getAll()) || [];
  const getAttrs = async () => (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const getSrc = async () => eda.sys_FileManager.getDocumentSource('active');
  const readPins = async (id) => (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || [];

  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(300);

  // ---------- 1. preconditions ----------
  const ws0 = await getWires();
  const cs0 = await getComps();
  const g0 = groupsFromSource(await getSrc());
  const wireById = new Map(ws0.map((w) => [wid(w), w]));
  const compById = new Map(cs0.map((c) => [String(c.primitiveId ?? c.id), c]));
  const oldWireIds = OLD_WIRES.filter((w) => wireById.has(w.id)).map((w) => w.id);
  const oldFlagIds = OLD_FLAGS.filter((f) => compById.has(f.id)).map((f) => f.id);
  const isNewWire = (nw) => Object.values(g0).some((g) => g.net === nw.net && segKeySet(g.segs) === segKeySet(nw.segs));
  const isNewFlag = (nf) => cs0.some((c) => String(c.componentType ?? '') === 'netflag' && String(c.net ?? '') === nf.net && numv(c.x) === nf.x && numv(c.y) === nf.y);
  out.before = { wireCount: ws0.length, compCount: cs0.length, oldWireIds, oldFlagIds };
  if (!oldWireIds.length && !oldFlagIds.length && NEW_WIRES.every(isNewWire) && NEW_FLAGS.every(isNewFlag)) { out.ok = true; out.alreadyFixed = true; return out; }
  if (oldWireIds.length !== OLD_WIRES.length) { err('PRECONDITION old wires missing: ' + JSON.stringify(OLD_WIRES.map((w) => w.id).filter((id) => !wireById.has(id)))); }
  if (oldFlagIds.length !== OLD_FLAGS.length) { err('PRECONDITION old flags missing: ' + JSON.stringify(OLD_FLAGS.map((f) => f.id).filter((id) => !compById.has(id)))); }
  for (const w of OLD_WIRES) {
    const gs = g0[w.id];
    if (!gs || gs.net !== w.net || segKeySet(gs.segs) !== segKeySet(w.segs)) err('PRECONDITION wire ' + w.key + ' (' + w.id + ') geometry/net mismatch: ' + JSON.stringify(gs));
  }
  for (const f of OLD_FLAGS) {
    const c = compById.get(f.id);
    if (!c || String(c.componentType ?? '') !== 'netflag' || String(c.net ?? '') !== f.net || numv(c.x) !== f.x || numv(c.y) !== f.y) err('PRECONDITION flag ' + f.key + ' mismatch');
  }
  for (const m of MOVES) {
    const c = compById.get(m.id);
    if (!c || numv(c.x) !== m.from[0] || numv(c.y) !== m.from[1]) err('PRECONDITION comp ' + m.ref + ' not at expected old pos');
  }
  // baseline pins for SW NC check
  const pinsBefore = {};
  for (const nc of NC_CHANGE) {
    const ps = await readPins(nc.id);
    pinsBefore[nc.ref] = ps.map((p) => ({ n: pinNo(p), nc: pinNcRaw(p), pid: String(p.primitiveId ?? ''), x: numv(p.x), y: numv(p.y) }));
  }
  out.pinsBefore = pinsBefore;
  for (const nc of NC_CHANGE) {
    const by = Object.fromEntries(pinsBefore[nc.ref].map((p) => [p.n, p.nc]));
    for (const n of nc.ncTrue) if (by[n] !== false) err('PRECONDITION ' + nc.ref + '.' + n + ' expected old nc=false, got ' + by[n]);
    for (const n of nc.ncFalse) if (by[n] !== true) err('PRECONDITION ' + nc.ref + '.' + n + ' expected old nc=true, got ' + by[n]);
  }
  // attrs sanity for C5/C6
  const attrs0 = await getAttrs();
  const attrInfo = (ref) => attrs0.filter((a) => { const c = compById.get(String(a.parentPrimitiveId ?? '')); return c && String(c.designator ?? '') === ref && ['Designator', 'Name'].includes(a.key); }).map((a) => ({ id: String(a.primitiveId), key: a.key, x: a.x, y: a.y, fs: a.fontSize ?? null, vis: a.valueVisible ?? null, align: a.alignMode ?? null }));
  out.attrsBefore = { C5: attrInfo('C5'), C6: attrInfo('C6') };
  if (out.errors.length) return out;

  // ---------- 2. NC pins: SW1/SW2 1&3 -> NC true, 2&4 -> NC false ----------
  out.ncOps = [];
  for (const nc of NC_CHANGE) {
    for (const p of pinsBefore[nc.ref]) {
      const want = nc.ncTrue.includes(p.n) ? true : (nc.ncFalse.includes(p.n) ? false : null);
      if (want === null) continue;
      let pinId = p.pid;
      if (!pinId) { try { const geo = await eda.sch_SourcePin.getGeometry({ projectId: PID, schematicName: SCH, pageName: PAGE_NAME, primitiveId: nc.id }); const arr = geo && (geo.value || geo.data || geo); const hit = Array.isArray(arr) ? arr.find((x) => String(x.pinNumber ?? x.number ?? x.n ?? '') === p.n) : null; if (hit && hit.pinId) pinId = String(hit.pinId); } catch (e) { /* fallthrough */ } }
      if (!pinId) { err('NC_PIN_ID_UNRESOLVED ' + nc.ref + '.' + p.n); continue; }
      if (pinId.indexOf(nc.id + '-') !== 0) pinId = nc.id + '-' + pinId;
      let r = null, e = null;
      try { r = await eda.sch_SourcePin.setNoConnect({ projectId: PID, schematicName: SCH, pageName: PAGE_NAME, primitiveId: nc.id, pinId, noConnect: want }); } catch (ex) { e = String((ex && ex.message) || ex); }
      out.ncOps.push({ ref: nc.ref, pin: p.n, pinId, want, ok: r && r.ok !== undefined ? r.ok : null, err: e, r: e ? null : JSON.stringify(r).slice(0, 160) });
      if (e) err('NC_SET_EXC ' + nc.ref + '.' + p.n + ': ' + e);
      await sleep(160);
    }
  }
  await sleep(800);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  out.ncReadback = {};
  for (const nc of NC_CHANGE) {
    const ps = await readPins(nc.id);
    const m = {}; for (const p of ps) m[pinNo(p)] = pinNcRaw(p);
    out.ncReadback[nc.ref] = m;
    for (const n of nc.ncTrue) if (m[n] !== true) err('NC_READBACK ' + nc.ref + '.' + n + ' expected true got ' + m[n]);
    for (const n of nc.ncFalse) if (m[n] !== false) err('NC_READBACK ' + nc.ref + '.' + n + ' expected false got ' + m[n]);
  }
  if (out.errors.length) return out;

  // ---------- 3. remove old wires ----------
  for (const w of OLD_WIRES) {
    let r = null, e = null;
    try { r = await eda.sch_SourcePrimitiveWire.remove({ projectId: PID, schematicName: SCH, pageName: PAGE_NAME, primitiveId: w.id }); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.removed.push({ kind: 'wire', key: w.key, id: w.id, ok: r && r.ok !== undefined ? r.ok : null, err: e });
    if (e) err('WIRE_REMOVE_EXC ' + w.key + ': ' + e);
    await sleep(600);
  }
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(400);
  // ---------- 4. remove old flags ----------
  for (const f of OLD_FLAGS) {
    let r = null, e = null;
    try { r = await eda.sch_SourcePrimitiveComponent.remove({ projectId: PID, schematicName: SCH, pageName: PAGE_NAME, primitiveId: f.id }); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.removed.push({ kind: 'flag', key: f.key, id: f.id, ok: r && r.ok !== undefined ? r.ok : null, err: e });
    if (e) err('FLAG_REMOVE_EXC ' + f.key + ': ' + e);
    await sleep(600);
  }
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(600);
  const ws1 = await getWires(); const cs1 = await getComps();
  const idsStill = new Set(ws1.map(wid));
  for (const w of OLD_WIRES) if (idsStill.has(w.id)) err('WIRE_STILL_PRESENT ' + w.key + ' ' + w.id);
  const compIdsStill = new Set(cs1.map((c) => String(c.primitiveId ?? c.id)));
  for (const f of OLD_FLAGS) if (compIdsStill.has(f.id)) err('FLAG_STILL_PRESENT ' + f.key + ' ' + f.id);
  if (out.errors.length) return out;

  // ---------- 5. move C5/C6 ----------
  out.moves = [];
  for (const m of MOVES) {
    let r = null, e = null;
    try { r = await eda.sch_SourcePrimitiveComponent.update({ projectId: PID, schematicName: SCH, pageName: PAGE_NAME, primitiveId: m.id, x: m.to[0], y: m.to[1] }); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.moves.push({ ref: m.ref, id: m.id, to: m.to, ok: r && r.ok !== undefined ? r.ok : null, err: e, raw: e ? null : JSON.stringify(r).slice(0, 160) });
    if (e) err('COMP_MOVE_EXC ' + m.ref + ': ' + e);
    await sleep(400);
  }
  await sleep(900);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);

  // ---------- 6. create new wires ----------
  const createdWire = {};
  for (const w of NEW_WIRES) {
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveWire.create(w.segs, w.net); } catch (ex) { e = String((ex && ex.message) || ex); }
    const id = typeof r === 'string' ? r : (r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null);
    createdWire[w.key] = id || null;
    out.created.push({ kind: 'wire', key: w.key, net: w.net, id, raw: id ? null : JSON.stringify(r).slice(0, 300), err: e });
    if (e) err('WIRE_CREATE_EXC ' + w.key + ': ' + e);
    await sleep(320);
  }
  await sleep(700);
  // ---------- 7. create new flags ----------
  const createdFlag = {};
  for (const f of NEW_FLAGS) {
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, f.rot, false); } catch (ex) { e = String((ex && ex.message) || ex); }
    const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : (typeof r === 'string' ? r : null);
    createdFlag[f.key] = id || null;
    out.created.push({ kind: 'flag', key: f.key, type: f.type, net: f.net, x: f.x, y: f.y, rot: f.rot, id, raw: id ? null : JSON.stringify(r).slice(0, 300), err: e });
    if (e) err('FLAG_CREATE_EXC ' + f.key + ': ' + e);
    await sleep(320);
  }
  await sleep(900);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(300);

  // ---------- 8. attribute patches: flag Names visible; wire Names (labels visible+pos, others hidden) ----------
  let attrs = await getAttrs();
  const nameAttrFor = (parent) => attrs.filter((a) => String(a.parentPrimitiveId ?? '') === parent && a.key === 'Name');
  out.attrOps = [];
  for (const fc of out.created.filter((c) => c.kind === 'flag' && c.id)) {
    const names = nameAttrFor(fc.id);
    if (!names.length) { err('FLAG_NAME_MISSING ' + fc.key + ' ' + fc.id); continue; }
    for (const a of names) {
      if (a.valueVisible === true) continue;
      let r = null, e = null;
      try { r = await eda.sch_PrimitiveAttribute.modify(String(a.primitiveId), { valueVisible: true }); } catch (ex) { e = String((ex && ex.message) || ex); }
      out.attrOps.push({ kind: 'flagNameVis', key: fc.key, attrId: String(a.primitiveId), from: a.valueVisible, to: true, err: e });
      if (e) err('FLAG_NAME_MODIFY_EXC ' + fc.key + ': ' + e);
      await sleep(150);
    }
  }
  for (const w of NEW_WIRES) {
    const id = createdWire[w.key];
    if (!id) continue;
    const names = nameAttrFor(id);
    if (names.length !== 1) { err('WIRE_NAME_COUNT ' + w.key + ' = ' + names.length); continue; }
    const a = names[0];
    const lab = LABEL_PATCH[w.key];
    const patch = lab ? { valueVisible: true, x: lab.x, y: lab.y, rotation: 0 } : { valueVisible: false };
    const need = lab ? (a.valueVisible !== true || numv(a.x) !== lab.x || numv(a.y) !== lab.y) : (a.valueVisible !== false);
    if (!need) continue;
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveAttribute.modify(String(a.primitiveId), patch); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.attrOps.push({ kind: 'wireName', key: w.key, attrId: String(a.primitiveId), value: a.value, from: { vis: a.valueVisible, x: a.x, y: a.y }, patch, err: e });
    if (e) err('WIRE_NAME_MODIFY_EXC ' + w.key + ': ' + e);
    await sleep(180);
  }
  // component attributes: ensure anchors (Designator/Name) at desired positions; normalize fonts of C5.
  for (const m of MOVES) {
    const csNow = await getComps();
    const cNow = csNow.find((c) => String(c.primitiveId ?? c.id) === m.id);
    const attrsNow = await getAttrs();
    for (const key of ['Designator', 'Name']) {
      const a = attrsNow.find((x) => String(x.parentPrimitiveId ?? '') === m.id && x.key === key);
      if (!a) { err('COMP_ATTR_MISSING ' + m.ref + ' ' + key); continue; }
      const want = m.anchors[key];
      const patch = {};
      if (numv(a.x) !== want[0] || numv(a.y) !== want[1]) { patch.x = want[0]; patch.y = want[1]; }
      if (a.fontSize !== null && a.fontSize !== undefined) patch.fontSize = null;
      if (key === 'Name' && a.valueVisible !== true) patch.valueVisible = true;
      if (Object.keys(patch).length) {
        let r = null, e = null;
        try { r = await eda.sch_PrimitiveAttribute.modify(String(a.primitiveId), patch); } catch (ex) { e = String((ex && ex.message) || ex); }
        out.attrOps.push({ kind: 'compAttr', ref: m.ref, key, attrId: String(a.primitiveId), from: { x: a.x, y: a.y, fs: a.fontSize ?? null, vis: a.valueVisible ?? null }, patch, err: e });
        if (e) err('COMP_ATTR_MODIFY_EXC ' + m.ref + ' ' + key + ': ' + e);
        await sleep(180);
      }
    }
  }
  await sleep(700);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);

  // ---------- 9. readback ----------
  const ws2 = await getWires(); const cs2 = await getComps(); attrs = await getAttrs();
  const g2 = groupsFromSource(await getSrc());
  out.after = { wireCount: ws2.length, compCount: cs2.length, groups: {}, flags: {}, comps: {}, nc: {} };
  for (const nw of NEW_WIRES) {
    const hit = Object.entries(g2).find(([, g]) => g.net === nw.net && segKeySet(g.segs) === segKeySet(nw.segs));
    out.after.groups[nw.key] = hit ? { groupId: hit[0], ok: true } : { ok: false };
    if (!hit) err('WIRE_READBACK_MISSING ' + nw.key);
  }
  for (const nf of NEW_FLAGS) {
    const hit = cs2.find((c) => String(c.componentType ?? '') === 'netflag' && String(c.net ?? '') === nf.net && numv(c.x) === nf.x && numv(c.y) === nf.y);
    const names = hit ? attrs.filter((a) => String(a.parentPrimitiveId ?? '') === String(hit.primitiveId ?? hit.id) && a.key === 'Name').map((a) => ({ value: a.value, vis: a.valueVisible })) : [];
    const ok = !!hit && names.some((n) => n.vis === true);
    out.after.flags[nf.key] = { ok, id: hit ? String(hit.primitiveId ?? hit.id) : null, names };
    if (!hit) err('FLAG_READBACK_MISSING ' + nf.key); else if (!ok) err('FLAG_NAME_NOT_VISIBLE ' + nf.key + ' ' + JSON.stringify(names));
  }
  for (const w of NEW_WIRES.filter((x) => LABEL_PATCH[x.key])) {
    const id = createdWire[w.key]; const lab = LABEL_PATCH[w.key];
    const names = attrs.filter((a) => String(a.parentPrimitiveId ?? '') === id && a.key === 'Name');
    const ok = names.length === 1 && names[0].valueVisible === true && numv(names[0].x) === lab.x && numv(names[0].y) === lab.y && names[0].value === lab.net;
    out.after.groups[w.key].label = names.map((a) => ({ id: String(a.primitiveId), value: a.value, vis: a.valueVisible, x: numv(a.x), y: numv(a.y) }));
    if (!ok) err('LABEL_READBACK ' + w.key + ' ' + JSON.stringify(names.map((a) => ({ v: a.value, vis: a.valueVisible, x: a.x, y: a.y }))));
  }
  for (const m of MOVES) {
    const c = cs2.find((x) => String(x.primitiveId ?? x.id) === m.id);
    const ps = c ? await readPins(m.id) : [];
    const pMap = {}; for (const p of ps) pMap[pinNo(p)] = [numv(p.x), numv(p.y)];
    const aDs = attrs.filter((a) => String(a.parentPrimitiveId ?? '') === m.id);
    const rec = { x: c ? numv(c.x) : null, y: c ? numv(c.y) : null, rot: c ? numv(c.rotation) : null, pins: pMap,
      Designator: (() => { const a = aDs.find((q) => q.key === 'Designator'); return a ? { x: numv(a.x), y: numv(a.y), fs: a.fontSize ?? null, vis: a.valueVisible } : null; })(),
      Name: (() => { const a = aDs.find((q) => q.key === 'Name'); return a ? { x: numv(a.x), y: numv(a.y), fs: a.fontSize ?? null, vis: a.valueVisible, value: a.value } : null; })() };
    out.after.comps[m.ref] = rec;
    if (!c || numv(c.x) !== m.to[0] || numv(c.y) !== m.to[1]) err('COMP_MOVE_READBACK ' + m.ref);
    if (rec.Designator && (rec.Designator.x !== m.anchors.Designator[0] || rec.Designator.y !== m.anchors.Designator[1])) err('DESIGNATOR_POS ' + m.ref + ' ' + JSON.stringify(rec.Designator));
    if (rec.Name && (rec.Name.x !== m.anchors.Name[0] || rec.Name.y !== m.anchors.Name[1] || rec.Name.vis !== true)) err('NAME_ATTR ' + m.ref + ' ' + JSON.stringify(rec.Name));
    if (rec.Designator && rec.Designator.fs !== null) err('FONT_NOT_NORMALIZED ' + m.ref + ' Designator fs=' + rec.Designator.fs);
    if (rec.Name && rec.Name.fs !== null) err('FONT_NOT_NORMALIZED ' + m.ref + ' Name fs=' + rec.Name.fs);
  }
  for (const nc of NC_CHANGE) {
    const ps = await readPins(nc.id); const m = {}; for (const p of ps) m[pinNo(p)] = pinNcRaw(p);
    out.after.nc[nc.ref] = m;
    for (const n of nc.ncTrue) if (m[n] !== true) err('NC_READBACK_AFTER ' + nc.ref + '.' + n);
    for (const n of nc.ncFalse) if (m[n] !== false) err('NC_READBACK_AFTER ' + nc.ref + '.' + n);
  }
  if (out.errors.length) return out;

  // ---------- 10. save + DRC ----------
  let sv = null;
  try { sv = await eda.sch_Document.save(); } catch (ex) { err('SAVE_EXC ' + String((ex && ex.message) || ex)); }
  out.saved = sv === true || (sv && sv.ok === true);
  await sleep(900);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  let drc = [];
  try { drc = (await eda.sch_Drc.check(true, false, true)) || []; } catch (ex) { err('DRC_EXC ' + String((ex && ex.message) || ex)); }
  out.drc = drc.map((d) => ({ type: d.type, rule: d.rule, names: (d.primitives || []).map((p) => p.name || p.primitiveId).slice(0, 3) }));
  if (!out.saved) err('SAVE_FAILED ' + JSON.stringify(sv).slice(0, 200));
  if (out.drc.length) err('DRC_NOT_ZERO ' + out.drc.length);
  out.ok = out.errors.length === 0;
} catch (e) {
  err(String((e && e.stack) || e));
}
return out;
