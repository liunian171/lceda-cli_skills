/**
 * E42 / L-079 原工程就地修复 · P1（USB-C供电与LDO · c12-ldo）
 *   g_in_gnd : Ground@(190,550) → 水平中点 (240,550)；线改为 (220,550)-(240,550)-(260,550)
 *   g_out_gnd: Ground@(740,530) → 水平中点 (620,560)；线改为 (600,560)-(620,560)-(640,560)
 * 只删/建这两个 WIRE 组与两个 Ground 符号；不改器件、不改其它网络。
 * 幂等：若已为目标新态则直接返回 ok；若既非旧态也非新态则中止（不写）。
 * 运行：lceda-pro invoke --session <sid> --code-file scripts/build/esp32c3-e42-fix-p1.js
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PAGE_UUID = '01e8a8f033fb9259';
const PAGE_NAME = 'USB-C供电与LDO';
const SCH = 'Schematic1';
const out = { ok: false, script: 'esp32c3-e42-fix-p1', page: null, steps: [], errors: [], warnings: [], removed: [], created: [] };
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

const OLD_WIRES = [
  { id: '686181d58378022e', key: 'g_in_gnd', net: 'GND', segs: [[190, 550, 220, 550], [260, 550, 220, 550]] },
  { id: 'f6424276419d058d', key: 'g_out_gnd', net: 'GND', segs: [[740, 530, 700, 530], [700, 530, 700, 560], [700, 560, 640, 560], [600, 560, 640, 560]] },
];
const OLD_FLAGS = [
  { id: 'c0eb1fd3bc8f4da0', key: 'f_in_gnd', net: 'GND', x: 190, y: 550, rot: 0 },
  { id: '0a6f8fc90c369372', key: 'f_out_gnd', net: 'GND', x: 740, y: 530, rot: 0 },
];
const NEW_WIRES = [
  { key: 'g_in_gnd', net: 'GND', segs: [[220, 550, 240, 550], [240, 550, 260, 550]] },
  { key: 'g_out_gnd', net: 'GND', segs: [[600, 560, 620, 560], [620, 560, 640, 560]] },
];
const NEW_FLAGS = [
  { key: 'f_in_gnd', type: 'Ground', net: 'GND', x: 240, y: 550, rot: 0, showName: true },
  { key: 'f_out_gnd', type: 'Ground', net: 'GND', x: 620, y: 560, rot: 0, showName: true },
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

  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(300);

  // ---------- 1. classify: old state / new state ----------
  const ws0 = await getWires();
  const cs0 = await getComps();
  const g0 = groupsFromSource(await getSrc());
  const wireById = new Map(ws0.map((w) => [wid(w), w]));
  const flagById = new Map(cs0.filter((c) => String(c.componentType ?? '') === 'netflag').map((c) => [String(c.primitiveId ?? c.id), c]));
  const isNewWire = (nw) => Object.values(g0).some((g) => g.net === nw.net && segKeySet(g.segs) === segKeySet(nw.segs));
  const isNewFlag = (nf) => cs0.some((c) => String(c.componentType ?? '') === 'netflag' && String(c.net ?? '') === nf.net
    && numv(c.x) === nf.x && numv(c.y) === nf.y);
  const oldWireIds = OLD_WIRES.filter((w) => wireById.has(w.id)).map((w) => w.id);
  const oldFlagIds = OLD_FLAGS.filter((f) => flagById.has(f.id)).map((f) => f.id);
  const anyOld = oldWireIds.length || oldFlagIds.length;
  const allNew = NEW_WIRES.every(isNewWire) && NEW_FLAGS.every(isNewFlag);
  out.before = {
    wireCount: ws0.length, compCount: cs0.length, oldWireIds, oldFlagIds,
    newWiresPresent: NEW_WIRES.map((w) => ({ key: w.key, present: isNewWire(w) })),
    newFlagsPresent: NEW_FLAGS.map((f) => ({ key: f.key, present: isNewFlag(f) })),
  };
  if (allNew && !anyOld) { out.ok = true; out.alreadyFixed = true; out.saved = false; return out; }
  if (!anyOld) { err('PRECONDITION: neither old targets nor new layout found'); return out; }
  if (oldWireIds.length !== OLD_WIRES.length || oldFlagIds.length !== OLD_FLAGS.length) {
    err('PRECONDITION: partial old state wireIds=' + JSON.stringify(oldWireIds) + ' flagIds=' + JSON.stringify(oldFlagIds)); return out;
  }
  // verify old geometry matches expected (ids + nets)
  for (const w of OLD_WIRES) {
    const live = wireById.get(w.id);
    const gs = g0[w.id];
    if (!gs || gs.net !== w.net || segKeySet(gs.segs) !== segKeySet(w.segs)) err('PRECONDITION: wire ' + w.key + ' (' + w.id + ') geometry/net mismatch: ' + JSON.stringify(gs));
  }
  for (const f of OLD_FLAGS) {
    const live = flagById.get(f.id);
    if (!live || String(live.net ?? '') !== f.net || numv(live.x) !== f.x || numv(live.y) !== f.y) err('PRECONDITION: flag ' + f.key + ' mismatch');
  }
  if (out.errors.length) return out;

  // ---------- 2. remove old wires ----------
  for (const w of OLD_WIRES) {
    let r = null, e = null;
    try { r = await eda.sch_SourcePrimitiveWire.remove({ projectId: PID, schematicName: SCH, pageName: PAGE_NAME, primitiveId: w.id }); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.removed.push({ kind: 'wire', key: w.key, id: w.id, r: typeof r === 'object' ? JSON.parse(JSON.stringify(r)) : r, err: e });
    if (e) err('WIRE_REMOVE_EXC ' + w.id + ': ' + e);
    await sleep(650);
  }
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(500);
  // ---------- 3. remove old flags ----------
  for (const f of OLD_FLAGS) {
    let r = null, e = null;
    try { r = await eda.sch_SourcePrimitiveComponent.remove({ projectId: PID, schematicName: SCH, pageName: PAGE_NAME, primitiveId: f.id }); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.removed.push({ kind: 'flag', key: f.key, id: f.id, r: typeof r === 'object' ? JSON.parse(JSON.stringify(r)) : r, err: e });
    if (e) err('FLAG_REMOVE_EXC ' + f.id + ': ' + e);
    await sleep(650);
  }
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(700);
  const ws1 = await getWires();
  const cs1 = await getComps();
  const idsStill = new Set(ws1.map(wid));
  for (const w of OLD_WIRES) if (idsStill.has(w.id)) err('WIRE_STILL_PRESENT ' + w.key + ' ' + w.id);
  const compIdsStill = new Set(cs1.map((c) => String(c.primitiveId ?? c.id)));
  for (const f of OLD_FLAGS) if (compIdsStill.has(f.id)) err('FLAG_STILL_PRESENT ' + f.key + ' ' + f.id);
  if (out.errors.length) return out;

  // ---------- 4. create new wires ----------
  for (const w of NEW_WIRES) {
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveWire.create(w.segs, w.net); } catch (ex) { e = String((ex && ex.message) || ex); }
    const id = typeof r === 'string' ? r : (r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null);
    out.created.push({ kind: 'wire', key: w.key, net: w.net, segs: w.segs, id, raw: id ? null : JSON.stringify(r).slice(0, 300), err: e });
    if (e) err('WIRE_CREATE_EXC ' + w.key + ': ' + e);
    await sleep(350);
  }
  await sleep(600);
  // ---------- 5. create new flags ----------
  for (const f of NEW_FLAGS) {
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, f.rot, false); } catch (ex) { e = String((ex && ex.message) || ex); }
    const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : (typeof r === 'string' ? r : null);
    out.created.push({ kind: 'flag', key: f.key, type: f.type, net: f.net, x: f.x, y: f.y, rot: f.rot, id, raw: id ? null : JSON.stringify(r).slice(0, 300), err: e });
    if (e) err('FLAG_CREATE_EXC ' + f.key + ': ' + e);
    await sleep(350);
  }
  await sleep(900);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(300);

  // ---------- 6. flag Names: show (showName=true) ----------
  let attrs = await getAttrs();
  for (const fc of out.created.filter((c) => c.kind === 'flag' && c.id)) {
    const names = attrs.filter((a) => String(a.parentPrimitiveId ?? '') === fc.id && a.key === 'Name');
    if (!names.length) { err('FLAG_NAME_MISSING ' + fc.key + ' ' + fc.id); continue; }
    for (const a of names) {
      if (a.valueVisible === true) continue;
      let r = null, e = null;
      try { r = await eda.sch_PrimitiveAttribute.modify(String(a.primitiveId), { valueVisible: true }); } catch (ex) { e = String((ex && ex.message) || ex); }
      fc.nameVisibleOp = { attrId: String(a.primitiveId), r: typeof r === 'object' ? JSON.parse(JSON.stringify(r)) : r, err: e };
      if (e) err('FLAG_NAME_MODIFY_EXC ' + fc.key + ': ' + e);
      await sleep(200);
    }
  }

  // ---------- 6b. new wires' auto-generated Names: these are unlabeled GND rows -> hide ----------
  attrs = await getAttrs();
  for (const wc of out.created.filter((c) => c.kind === 'wire' && c.id)) {
    const names = attrs.filter((a) => String(a.parentPrimitiveId ?? '') === wc.id && a.key === 'Name');
    if (names.length !== 1) { err('WIRE_NAME_COUNT ' + wc.key + ' = ' + names.length); continue; }
    if (names[0].valueVisible === false) continue;
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveAttribute.modify(String(names[0].primitiveId), { valueVisible: false }); } catch (ex) { e = String((ex && ex.message) || ex); }
    wc.nameHidden = { attrId: String(names[0].primitiveId), from: names[0].valueVisible, to: false, err: e };
    if (e) err('WIRE_NAME_HIDE_EXC ' + wc.key + ': ' + e);
    await sleep(180);
  }

  // ---------- 7. readback ----------
  await sleep(700);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  const ws2 = await getWires();
  const cs2 = await getComps();
  attrs = await getAttrs();
  const g2 = groupsFromSource(await getSrc());
  out.after = { wireCount: ws2.length, compCount: cs2.length, groups: {} };
  for (const nw of NEW_WIRES) {
    const hit = Object.entries(g2).find(([, g]) => g.net === nw.net && segKeySet(g.segs) === segKeySet(nw.segs));
    out.after.groups[nw.key] = hit ? { groupId: hit[0], net: hit[1].net, segs: hit[1].segs, ok: true } : { ok: false };
    if (!hit) err('WIRE_READBACK_MISSING ' + nw.key);
  }
  for (const nf of NEW_FLAGS) {
    const hit = cs2.find((c) => String(c.componentType ?? '') === 'netflag' && String(c.net ?? '') === nf.net && numv(c.x) === nf.x && numv(c.y) === nf.y);
    const names = hit ? attrs.filter((a) => String(a.parentPrimitiveId ?? '') === String(hit.primitiveId ?? hit.id) && a.key === 'Name').map((a) => ({ value: a.value, vis: a.valueVisible })) : [];
    out.after.flags = out.after.flags || {};
    out.after.flags[nf.key] = hit ? { id: String(hit.primitiveId ?? hit.id), x: numv(hit.x), y: numv(hit.y), rot: numv(hit.rotation ?? 0), net: String(hit.net ?? ''), names, ok: names.some((n) => n.vis === true) } : { ok: false };
    if (!hit) err('FLAG_READBACK_MISSING ' + nf.key);
    else if (names.length === 0 || !names.some((n) => n.vis === true)) err('FLAG_NAME_NOT_VISIBLE ' + nf.key + ' ' + JSON.stringify(names));
  }
  if (out.errors.length) return out;

  // ---------- 8. save + DRC ----------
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
