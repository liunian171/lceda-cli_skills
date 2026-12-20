/**
 * E42 精修 · P2（渲染目检后的调整）
 *   a) C5/C6 再左移 20 → anchor (120,265)/(160,265)：
 *        C6.Name "100nF" 文字框 [175..198] 与左侧标签列 x=220 净空 22（原 x=180 时到 218，贴住 IO5）。
 *      +3V3 母线改为 (80,285)-(120,285)-(160,285)-(280,285)，Power@(80,285) rot0；
 *      GND 行改为 (120,245)-(140,245)-(160,245)，Ground@(140,245) rot0。
 *   b) SW1.4/SW2.4 的 GND 由“向下”改为“水平向右 40”：SW1.4(160,560)→Ground@(200,560) rot0；
 *        SW2.4(160,660)→Ground@(200,660) rot0（原向下时 SW2 的 GND 文字落在 SW1 位号同一行）。
 * 输入是 E42 p2 之后的中间态；全部删除/新建对象按 id+net+坐标核对后执行。
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PAGE_UUID = '88902fbb7c8eba23';
const PAGE_NAME = '主控与下载复位';
const SCH = 'Schematic1';
const out = { ok: false, script: 'esp32c3-e42-fix-p2b', errors: [], removed: [], created: [], moves: [], attrOps: [], steps: [] };
const err = (m) => out.errors.push(String(m));
const numv = (v) => (v && typeof v === 'object' && 'value' in v) ? Number(v.value) : Number(v);
const wid = (w) => String(w.primitiveId ?? w.id ?? '');
const parseSrc = (src) => {
  const recs = [];
  for (const ln of String(src || '').split(/\r?\n/)) { const p = ln.indexOf('||'); if (p < 0) continue; try { const head = JSON.parse(ln.slice(0, p).trim()); const body = JSON.parse(ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim()); recs.push({ type: head.type, id: head.id, body }); } catch (e) {} }
  return recs;
};
const groupsFromSource = (src) => {
  const recs = parseSrc(src); const netByGroup = {};
  for (const r of recs) if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) netByGroup[String(r.body.parentId)] = String(r.body.value);
  const g = {};
  for (const r of recs) if (r.type === 'LINE' && r.body && r.body.lineGroup) { const k = String(r.body.lineGroup); (g[k] = g[k] || { net: netByGroup[k] || '', segs: [] }).segs.push([r.body.startX, -r.body.startY, r.body.endX, -r.body.endY]); }
  return g;
};
const canon = (s) => { const a = [Number(s[0]), Number(s[1]), Number(s[2]), Number(s[3])]; return (a[0] > a[2] || (a[0] === a[2] && a[1] > a[3])) ? [a[2], a[3], a[0], a[1]] : a; };
const segKeySet = (segs) => [...new Set(segs.map((s) => canon(s).join(',')))].sort().join('|');

const OLD_WIRES = [
  { id: '82c003ac193813a3', key: 'g_3v3_mcu', net: '+3V3' },
  { id: '011a9e46f35082fd', key: 'g_gnd_c5c6', net: 'GND' },
  { id: 'c2f3b9803cf0f0c9', key: 'g_sw1_gnd', net: 'GND' },
  { id: 'd36ed952ee2d5e9b', key: 'g_sw2_gnd', net: 'GND' },
];
const OLD_FLAGS = [
  { id: '58e07b7a3b467b73', key: 'f_3v3_mcu', net: '+3V3', x: 100, y: 285 },
  { id: 'a9d2f4047b71103c', key: 'f_gnd_c5c6', net: 'GND', x: 160, y: 245 },
  { id: 'c75a9cae6140af78', key: 'f_sw1_gnd', net: 'GND', x: 160, y: 540 },
  { id: 'e4757d7ad074f3fd', key: 'f_sw2_gnd', net: 'GND', x: 160, y: 640 },
];
const NEW_WIRES = [
  { key: 'g_3v3_mcu', net: '+3V3', segs: [[80, 285, 120, 285], [120, 285, 160, 285], [160, 285, 280, 285]] },
  { key: 'g_gnd_c5c6', net: 'GND', segs: [[120, 245, 140, 245], [140, 245, 160, 245]] },
  { key: 'g_sw1_gnd', net: 'GND', segs: [[160, 560, 200, 560]] },
  { key: 'g_sw2_gnd', net: 'GND', segs: [[160, 660, 200, 660]] },
];
const NEW_FLAGS = [
  { key: 'f_3v3_mcu', type: 'Power', net: '+3V3', x: 80, y: 285, rot: 0 },
  { key: 'f_gnd_c5c6', type: 'Ground', net: 'GND', x: 140, y: 245, rot: 0 },
  { key: 'f_sw1_gnd', type: 'Ground', net: 'GND', x: 200, y: 560, rot: 0 },
  { key: 'f_sw2_gnd', type: 'Ground', net: 'GND', x: 200, y: 660, rot: 0 },
];
const MOVES = [
  { id: '1eb6bf34d60e856b', ref: 'C5', from: [140, 265], to: [120, 265], dsg: [135, 265], name: [135, 255] },
  { id: '7ab03f1a1c94552f', ref: 'C6', from: [180, 265], to: [160, 265], dsg: [175, 265], name: [175, 255] },
];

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
  const isNewWire = (nw) => Object.values(g0).some((g) => g.net === nw.net && segKeySet(g.segs) === segKeySet(nw.segs));
  const isNewFlag = (nf) => cs0.some((c) => String(c.componentType ?? '') === 'netflag' && String(c.net ?? '') === nf.net && numv(c.x) === nf.x && numv(c.y) === nf.y);
  out.before = { wireCount: ws0.length, compCount: cs0.length, newWiresPresent: NEW_WIRES.map((w) => ({ key: w.key, present: isNewWire(w) })), newFlagsPresent: NEW_FLAGS.map((f) => ({ key: f.key, present: isNewFlag(f) })) };
  if (NEW_WIRES.every(isNewWire) && NEW_FLAGS.every(isNewFlag) && !OLD_WIRES.some((w) => wireById.has(w.id)) && !OLD_FLAGS.some((f) => compById.has(f.id))) { out.ok = true; out.alreadyFixed = true; return out; }
  for (const w of OLD_WIRES) {
    const live = wireById.get(w.id);
    if (!live) { err('PRECONDITION wire missing ' + w.key + ' ' + w.id); continue; }
    const gs = g0[w.id];
    if (!gs || gs.net !== w.net) err('PRECONDITION wire net mismatch ' + w.key + ': ' + JSON.stringify(gs));
  }
  for (const f of OLD_FLAGS) {
    const c = compById.get(f.id);
    if (!c || String(c.componentType ?? '') !== 'netflag' || String(c.net ?? '') !== f.net || numv(c.x) !== f.x || numv(c.y) !== f.y) err('PRECONDITION flag ' + f.key + ' mismatch: ' + JSON.stringify(c ? { net: c.net, x: numv(c.x), y: numv(c.y) } : null));
  }
  for (const m of MOVES) {
    const c = compById.get(m.id);
    if (!c || numv(c.x) !== m.from[0] || numv(c.y) !== m.from[1]) err('PRECONDITION comp ' + m.ref + ' pos ' + (c ? numv(c.x) + ',' + numv(c.y) : 'missing'));
  }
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

  out.moves = [];
  for (const m of MOVES) {
    let r = null, e = null;
    try { r = await eda.sch_SourcePrimitiveComponent.update({ projectId: PID, schematicName: SCH, pageName: PAGE_NAME, primitiveId: m.id, x: m.to[0], y: m.to[1] }); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.moves.push({ ref: m.ref, to: m.to, ok: r && r.ok !== undefined ? r.ok : null, err: e });
    if (e) err('COMP_MOVE_EXC ' + m.ref + ': ' + e);
    await sleep(400);
  }
  await sleep(900);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);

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
  const createdFlag = {};
  for (const f of NEW_FLAGS) {
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, f.rot, false); } catch (ex) { e = String((ex && ex.message) || ex); }
    const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : (typeof r === 'string' ? r : null);
    createdFlag[f.key] = id || null;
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
  // component attrs (they followed the component on update; verify & force target positions)
  attrs = await getAttrs();
  for (const m of MOVES) {
    for (const key of ['Designator', 'Name']) {
      const want = key === 'Designator' ? m.dsg : m.name;
      const a = attrs.find((x) => String(x.parentPrimitiveId ?? '') === m.id && x.key === key);
      if (!a) { err('COMP_ATTR_MISSING ' + m.ref + ' ' + key); continue; }
      if (numv(a.x) === want[0] && numv(a.y) === want[1]) continue;
      let r = null, e = null;
      try { r = await eda.sch_PrimitiveAttribute.modify(String(a.primitiveId), { x: want[0], y: want[1] }); } catch (ex) { e = String((ex && ex.message) || ex); }
      out.attrOps.push({ kind: 'compAttr', ref: m.ref, key, from: [a.x, a.y], to: want, err: e });
      if (e) err('COMP_ATTR_MODIFY_EXC ' + m.ref + ' ' + key + ': ' + e);
      await sleep(180);
    }
  }
  await sleep(700);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);

  // readback
  const ws2 = await getWires(); const cs2 = await getComps(); attrs = await getAttrs(); const g2 = groupsFromSource(await getSrc());
  out.after = { wireCount: ws2.length, compCount: cs2.length, groups: {}, flags: {}, comps: {} };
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
  for (const w of NEW_WIRES) {
    const id = createdWire[w.key];
    const names = attrs.filter((a) => String(a.parentPrimitiveId ?? '') === id && a.key === 'Name').map((a) => ({ vis: a.valueVisible, x: numv(a.x), y: numv(a.y) }));
    out.after.groups[w.key].names = names;
    if (names.length !== 1 || names[0].vis !== false) err('WIRE_NAME_NOT_HIDDEN ' + w.key + ' ' + JSON.stringify(names));
  }
  for (const m of MOVES) {
    const c = cs2.find((x) => String(x.primitiveId ?? x.id) === m.id);
    if (!c || numv(c.x) !== m.to[0] || numv(c.y) !== m.to[1]) err('COMP_MOVE_READBACK ' + m.ref + ' ' + (c ? numv(c.x) + ',' + numv(c.y) : 'missing'));
    const aD = attrs.find((a) => String(a.parentPrimitiveId ?? '') === m.id && a.key === 'Designator');
    const aN = attrs.find((a) => String(a.parentPrimitiveId ?? '') === m.id && a.key === 'Name');
    const rec = { Designator: aD ? { x: numv(aD.x), y: numv(aD.y), fs: aD.fontSize ?? null, vis: aD.valueVisible } : null, Name: aN ? { x: numv(aN.x), y: numv(aN.y), fs: aN.fontSize ?? null, vis: aN.valueVisible } : null };
    out.after.comps[m.ref] = rec;
    if (!rec.Designator || rec.Designator.x !== m.dsg[0] || rec.Designator.y !== m.dsg[1]) err('DESIGNATOR_POS ' + m.ref + ' ' + JSON.stringify(rec.Designator));
    if (!rec.Name || rec.Name.x !== m.name[0] || rec.Name.y !== m.name[1] || rec.Name.vis !== true) err('NAME_ATTR ' + m.ref + ' ' + JSON.stringify(rec.Name));
    if ((rec.Designator && rec.Designator.fs !== null) || (rec.Name && rec.Name.fs !== null)) err('FONT_NOT_NULL ' + m.ref);
  }
  if (out.errors.length) return out;

  let sv = null;
  try { sv = await eda.sch_Document.save(); } catch (ex) { err('SAVE_EXC ' + String((ex && ex.message) || ex)); }
  out.saved = sv === true || (sv && sv.ok === true);
  await sleep(900);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  let drc = [];
  try { drc = (await eda.sch_Drc.check(true, false, true)) || []; } catch (ex) { err('DRC_EXC ' + String((ex && ex.message) || ex)); }
  out.drc = drc.map((d) => ({ type: d.type, rule: d.rule, names: (d.primitives || []).map((p) => p.name || p.primitiveId).slice(0, 3) }));
  if (!out.saved) err('SAVE_FAILED');
  if (out.drc.length) err('DRC_NOT_ZERO ' + out.drc.length);
  out.ok = out.errors.length === 0;
} catch (e) { err(String((e && e.stack) || e)); }
return out;
