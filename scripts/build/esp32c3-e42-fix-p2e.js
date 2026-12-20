/**
 * E42 精修 · P2-e（渲染目检最终方案）
 *   - SW1.4/SW2.4 接地改为“水平向右 40”：Ground@(200,560)/@(200,660) rot0（与 p2b 同几何）
 *   - 隐藏 SW1/SW2 的 Name 显示（valueVisible=false，value '={Manufacturer Part}' 保留），
 *     这样向右的 GND 符号不再压住型号文字 "TS-1187A-B-A-B"(x≈130..199)。
 *   - SW1 Designator y 由 595 复位到 605（与 SW2 的 705 同偏移；型号文字隐藏后不再有 "SW1 GND" 观感）。
 *   输入是 p2d + SW1 位号 y=595 的中间态。
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PAGE_UUID = '88902fbb7c8eba23';
const PAGE_NAME = '主控与下载复位';
const SCH = 'Schematic1';
const out = { ok: false, script: 'esp32c3-e42-fix-p2e', errors: [], removed: [], created: [], attrOps: [] };
const err = (m) => out.errors.push(String(m));
const numv = (v) => (v && typeof v === 'object' && 'value' in v) ? Number(v.value) : Number(v);
const wid = (w) => String(w.primitiveId ?? w.id ?? '');
const parseSrc = (src) => { const recs = []; for (const ln of String(src || '').split(/\r?\n/)) { const p = ln.indexOf('||'); if (p < 0) continue; try { const head = JSON.parse(ln.slice(0, p).trim()); const body = JSON.parse(ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim()); recs.push({ type: head.type, id: head.id, body }); } catch (e) {} } return recs; };
const groupsFromSource = (src) => { const recs = parseSrc(src); const netByGroup = {}; for (const r of recs) if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) netByGroup[String(r.body.parentId)] = String(r.body.value); const g = {}; for (const r of recs) if (r.type === 'LINE' && r.body && r.body.lineGroup) { const k = String(r.body.lineGroup); (g[k] = g[k] || { net: netByGroup[k] || '', segs: [] }).segs.push([r.body.startX, -r.body.startY, r.body.endX, -r.body.endY]); } return g; };
const canon = (s) => { const a = [Number(s[0]), Number(s[1]), Number(s[2]), Number(s[3])]; return (a[0] > a[2] || (a[0] === a[2] && a[1] > a[3])) ? [a[2], a[3], a[0], a[1]] : a; };
const segKeySet = (segs) => [...new Set(segs.map((s) => canon(s).join(',')))].sort().join('|');

const OLD_WIRES = [
  { id: 'cf703b1c434ec82e', key: 'g_sw1_gnd', net: 'GND', segs: [[160, 560, 160, 540]] },
  { id: 'a1acd8e417adc4e5', key: 'g_sw2_gnd', net: 'GND', segs: [[160, 660, 160, 640]] },
];
const OLD_FLAGS = [
  { id: '358096a08edd2777', key: 'f_sw1_gnd', net: 'GND', x: 160, y: 540 },
  { id: 'd42bf7eb562b1185', key: 'f_sw2_gnd', net: 'GND', x: 160, y: 640 },
];
const NEW_WIRES = [
  { key: 'g_sw1_gnd', net: 'GND', segs: [[160, 560, 200, 560]] },
  { key: 'g_sw2_gnd', net: 'GND', segs: [[160, 660, 200, 660]] },
];
const NEW_FLAGS = [
  { key: 'f_sw1_gnd', type: 'Ground', net: 'GND', x: 200, y: 560, rot: 0 },
  { key: 'f_sw2_gnd', type: 'Ground', net: 'GND', x: 200, y: 660, rot: 0 },
];
const HIDE_NAMES = [
  { ref: 'SW1', id: 'bf49b061ef46357c' },
  { ref: 'SW2', id: 'c62bc9653512887b' },
];
const SW1_DSG = { id: '520d700eaea4ec04', from: 595, to: 605 };

try {
  const PID = String((await eda.dmt_Project.getCurrentProjectInfo()).uuid);
  out.projectId = PID;
  const tab = PAGE_UUID + '@' + PID;
  await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch(() => null);
  let ready = await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => false);
  if (ready === false) { await sleep(800); ready = await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => false); }
  if (ready === false) err('DOCUMENT_NOT_READY');
  await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
  await sleep(900);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
  out.page = cur ? { uuid: String(cur.uuid), name: String(cur.name) } : null;
  if (!cur || String(cur.uuid) !== PAGE_UUID) err('NOT_ACTIVE_PAGE ' + JSON.stringify(out.page));
  if (out.errors.length) return out;

  const getWires = async () => (await eda.sch_PrimitiveWire.getAll()) || [];
  const getComps = async () => (await eda.sch_PrimitiveComponent.getAll()) || [];
  const getAttrs = async () => (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const getSrc = async () => eda.sys_FileManager.getDocumentSource('active');
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(300);

  const ws0 = await getWires(); const cs0 = await getComps(); const g0 = groupsFromSource(await getSrc());
  const wireById = new Map(ws0.map((w) => [wid(w), w]));
  const compById = new Map(cs0.map((c) => [String(c.primitiveId ?? c.id), c]));
  const attrs0 = await getAttrs();
  const isNewWire = (nw) => Object.values(g0).some((g) => g.net === nw.net && segKeySet(g.segs) === segKeySet(nw.segs));
  const isNewFlag = (nf) => cs0.some((c) => String(c.componentType ?? '') === 'netflag' && String(c.net ?? '') === nf.net && numv(c.x) === nf.x && numv(c.y) === nf.y);
  out.before = { wireCount: ws0.length, compCount: cs0.length };
  if (NEW_WIRES.every(isNewWire) && NEW_FLAGS.every(isNewFlag) && !OLD_WIRES.some((w) => wireById.has(w.id)) && !OLD_FLAGS.some((f) => compById.has(f.id))) { out.ok = true; out.alreadyFixed = true; return out; }
  for (const w of OLD_WIRES) {
    const gs = g0[w.id];
    if (!wireById.has(w.id) || !gs || gs.net !== w.net || segKeySet(gs.segs) !== segKeySet(w.segs)) err('PRECONDITION wire ' + w.key + ' mismatch: ' + JSON.stringify(gs));
  }
  for (const f of OLD_FLAGS) {
    const c = compById.get(f.id);
    if (!c || String(c.componentType ?? '') !== 'netflag' || String(c.net ?? '') !== f.net || numv(c.x) !== f.x || numv(c.y) !== f.y) err('PRECONDITION flag ' + f.key + ' mismatch');
  }
  for (const hn of HIDE_NAMES) {
    const a = attrs0.find((x) => String(x.primitiveId) === hn.id);
    if (!a || a.key !== 'Name' || String(a.value) !== '={Manufacturer Part}') err('PRECONDITION hide attr ' + hn.ref + ' mismatch: ' + JSON.stringify(a ? { key: a.key, value: a.value } : null));
  }
  const dsg0 = attrs0.find((x) => String(x.primitiveId) === SW1_DSG.id);
  if (!dsg0 || dsg0.key !== 'Designator' || dsg0.value !== 'SW1' || Number(dsg0.y) !== SW1_DSG.from) err('PRECONDITION SW1 Designator: ' + JSON.stringify(dsg0 ? { y: dsg0.y } : null));
  if (out.errors.length) return out;

  for (const w of OLD_WIRES) {
    let r = null, e = null;
    try { r = await eda.sch_SourcePrimitiveWire.remove({ projectId: PID, schematicName: SCH, pageName: PAGE_NAME, primitiveId: w.id }); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.removed.push({ kind: 'wire', key: w.key, id: w.id, ok: r && r.ok !== undefined ? r.ok : null, err: e });
    if (e) err('WIRE_REMOVE_EXC ' + w.key + ': ' + e);
    await sleep(600);
  }
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(400);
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
  for (const w of OLD_WIRES) if (idsStill.has(w.id)) err('WIRE_STILL_PRESENT ' + w.key);
  const compStill = new Set(cs1.map((c) => String(c.primitiveId ?? c.id)));
  for (const f of OLD_FLAGS) if (compStill.has(f.id)) err('FLAG_STILL_PRESENT ' + f.key);
  if (out.errors.length) return out;

  const createdWire = {};
  for (const w of NEW_WIRES) {
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveWire.create(w.segs, w.net); } catch (ex) { e = String((ex && ex.message) || ex); }
    const id = typeof r === 'string' ? r : (r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null);
    createdWire[w.key] = id || null;
    out.created.push({ kind: 'wire', key: w.key, net: w.net, id, raw: id ? null : JSON.stringify(r).slice(0, 300), err: e });
    if (e || !id) err('WIRE_CREATE_FAILED ' + w.key + ': ' + (e || JSON.stringify(r).slice(0, 200)));
    await sleep(320);
  }
  await sleep(700);
  for (const f of NEW_FLAGS) {
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, f.rot, false); } catch (ex) { e = String((ex && ex.message) || ex); }
    const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : (typeof r === 'string' ? r : null);
    out.created.push({ kind: 'flag', key: f.key, type: f.type, net: f.net, x: f.x, y: f.y, rot: f.rot, id, raw: id ? null : JSON.stringify(r).slice(0, 300), err: e });
    if (e || !id) err('FLAG_CREATE_FAILED ' + f.key + ': ' + (e || JSON.stringify(r).slice(0, 200)));
    await sleep(320);
  }
  await sleep(900);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(300);
  if (out.errors.length) return out;

  let attrs = await getAttrs();
  const nameAttrFor = (parent) => attrs.filter((a) => String(a.parentPrimitiveId ?? '') === parent && a.key === 'Name');
  for (const fc of out.created.filter((c) => c.kind === 'flag' && c.id)) {
    const names = nameAttrFor(fc.id);
    if (!names.length) { err('FLAG_NAME_MISSING ' + fc.key); continue; }
    for (const a of names) {
      if (a.valueVisible === true) continue;
      let r = null, e = null;
      try { r = await eda.sch_PrimitiveAttribute.modify(String(a.primitiveId), { valueVisible: true }); } catch (ex) { e = String((ex && ex.message) || ex); }
      out.attrOps.push({ kind: 'flagNameVis', key: fc.key, attrId: String(a.primitiveId), err: e });
      if (e) err('FLAG_NAME_MODIFY_EXC ' + fc.key + ': ' + e);
      await sleep(150);
    }
  }
  for (const w of NEW_WIRES) {
    const id = createdWire[w.key];
    if (!id) continue;
    const names = nameAttrFor(id);
    if (names.length !== 1) { err('WIRE_NAME_COUNT ' + w.key + ' = ' + names.length); continue; }
    if (names[0].valueVisible === false) continue;
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveAttribute.modify(String(names[0].primitiveId), { valueVisible: false }); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.attrOps.push({ kind: 'wireNameHide', key: w.key, attrId: String(names[0].primitiveId), err: e });
    if (e) err('WIRE_NAME_HIDE_EXC ' + w.key + ': ' + e);
    await sleep(160);
  }
  for (const hn of HIDE_NAMES) {
    if (attrs.find((a) => String(a.primitiveId) === hn.id).valueVisible === false) continue;
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveAttribute.modify(hn.id, { valueVisible: false }); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.attrOps.push({ kind: 'switchNameHide', ref: hn.ref, attrId: hn.id, err: e });
    if (e) err('SW_NAME_HIDE_EXC ' + hn.ref + ': ' + e);
    await sleep(160);
  }
  {
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveAttribute.modify(SW1_DSG.id, { y: SW1_DSG.to }); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.attrOps.push({ kind: 'sw1DesignatorY', from: SW1_DSG.from, to: SW1_DSG.to, err: e });
    if (e) err('SW1_DSG_MODIFY_EXC: ' + e);
    await sleep(160);
  }
  await sleep(700);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);

  const ws2 = await getWires(); const cs2 = await getComps(); attrs = await getAttrs(); const g2 = groupsFromSource(await getSrc());
  out.after = { wireCount: ws2.length, compCount: cs2.length, groups: {}, flags: {}, attrs: {} };
  for (const nw of NEW_WIRES) {
    const hit = Object.entries(g2).find(([, g]) => g.net === nw.net && segKeySet(g.segs) === segKeySet(nw.segs));
    out.after.groups[nw.key] = hit ? { groupId: hit[0], ok: true } : { ok: false };
    if (!hit) err('WIRE_READBACK_MISSING ' + nw.key);
    const id = createdWire[nw.key];
    const names = attrs.filter((a) => String(a.parentPrimitiveId ?? '') === id && a.key === 'Name').map((a) => ({ vis: a.valueVisible }));
    if (names.length !== 1 || names[0].vis !== false) err('WIRE_NAME_NOT_HIDDEN ' + nw.key + ' ' + JSON.stringify(names));
  }
  for (const nf of NEW_FLAGS) {
    const hit = cs2.find((c) => String(c.componentType ?? '') === 'netflag' && String(c.net ?? '') === nf.net && numv(c.x) === nf.x && numv(c.y) === nf.y);
    const names = hit ? attrs.filter((a) => String(a.parentPrimitiveId ?? '') === String(hit.primitiveId ?? hit.id) && a.key === 'Name').map((a) => ({ value: a.value, vis: a.valueVisible })) : [];
    const ok = !!hit && names.some((n) => n.vis === true);
    out.after.flags[nf.key] = { ok, id: hit ? String(hit.primitiveId ?? hit.id) : null };
    if (!hit) err('FLAG_READBACK_MISSING ' + nf.key); else if (!ok) err('FLAG_NAME_NOT_VISIBLE ' + nf.key);
  }
  for (const hn of HIDE_NAMES) {
    const a = attrs.find((x) => String(x.primitiveId) === hn.id);
    out.after.attrs[hn.ref + '.Name'] = a ? { vis: a.valueVisible, value: a.value } : null;
    if (!a || a.valueVisible !== false) err('SW_NAME_NOT_HIDDEN ' + hn.ref);
  }
  const d2 = attrs.find((x) => String(x.primitiveId) === SW1_DSG.id);
  out.after.attrs['SW1.Designator'] = d2 ? { x: d2.x, y: d2.y } : null;
  if (!d2 || Number(d2.y) !== SW1_DSG.to) err('SW1_DSG_READBACK ' + (d2 ? d2.y : null));
  if (out.errors.length) return out;

  let sv = null;
  try { sv = await eda.sch_Document.save(); } catch (ex) { err('SAVE_EXC ' + String((ex && ex.message) || ex)); }
  out.saved = sv === true || (sv && sv.ok === true);
  await sleep(900);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  let drc = [];
  try { drc = (await eda.sch_Drc.check(true, false, true)) || []; } catch (ex) { err('DRC_EXC ' + String((ex && ex.message) || ex)); }
  out.drc = drc.length;
  if (!out.saved) err('SAVE_FAILED');
  if (out.drc) err('DRC_NOT_ZERO ' + out.drc);
  out.ok = out.errors.length === 0;
} catch (e) { err(String((e && e.stack) || e)); }
return out;
