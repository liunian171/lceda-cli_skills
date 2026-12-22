/**
 * uno-l118-apply.js — L-118 画后三处画法调整（E48 之后）
 * args: { page: 'P1'|'P2'|'P3' }；projectId 省略=当前工程；若传必须等于当前工程 UUID。
 * 先在 headless 副本验证再对 live 执行；每页一次运行，误差中止不 save。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const TAG = String(args.page || '');
const PAGES = {
  P1: { uuid: '1ea7c759aced6d86', name: 'USB输入与串口', baseComps: 38, baseWires: 41 },
  P2: { uuid: '0603b73e03590200', name: '电源与复位指示', baseComps: 29, baseWires: 20 },
  P3: { uuid: '602cb164be67eaef', name: '主控晶振排针', baseComps: 47, baseWires: 84 },
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const near = (a, b, eps = 0.01) => Math.abs(Number(a) - Number(b)) <= eps;
const out = { tag: 'uno-l118-apply', page: TAG, ts: new Date().toISOString(), errors: [], steps: [] };
const err = (code, detail) => out.errors.push({ code, detail: String(detail).slice(0, 500) });
const step = (s) => out.steps.push(s);
function desOf(c) { try { return c.getState_Designator(); } catch (e) { return null; } }
function compPos(c) { return { x: Number(c.x != null ? c.x : (c.getState_X ? c.getState_X() : NaN)), y: Number(c.y != null ? c.y : (c.getState_Y ? c.getState_Y() : NaN)) }; }
function compRot(c) { try { return Number(c.getState_Rotation ? c.getState_Rotation() : (c.rotation != null ? c.rotation : 0)); } catch (e) { return 0; } }
function compNet(c, attrs) { const a = (attrs || []).find((x) => String(x.parentPrimitiveId) === String(c.primitiveId) && x.key === 'Global Net Name'); return a ? String(a.value) : String(c.net || ''); }
function parseSource(src) { const groups = {}; for (const ln of String(src || '').split(/\r?\n/)) { const p = ln.indexOf('||'); if (p < 0) continue; let h, b; try { h = JSON.parse(ln.slice(0, p).trim()); b = JSON.parse(ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim()); } catch (e) { continue; } if (h.type === 'LINE' && b && b.lineGroup) { const g = String(b.lineGroup); (groups[g] = groups[g] || { lines: [], nets: [] }).lines.push([Number(b.startX), -Number(b.startY), Number(b.endX), -Number(b.endY)]); } if (h.type === 'ATTR' && b && b.key === 'NET' && b.parentId) { const g = String(b.parentId); (groups[g] = groups[g] || { lines: [], nets: [] }).nets.push(String(b.value)); } } return groups; }
function lineHas(g, ax, ay, bx, by) { return (g.lines || []).some((l) => (near(l[0], ax) && near(l[1], ay) && near(l[2], bx) && near(l[3], by)) || (near(l[0], bx) && near(l[1], by) && near(l[2], ax) && near(l[3], ay))); }

async function readState() {
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || []; const ws = (await eda.sch_PrimitiveWire.getAll()) || []; const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || []; const texts = (await eda.sch_PrimitiveText.getAll()) || []; const rects = (await eda.sch_PrimitiveRectangle.getAll()) || [];
  let src = ''; try { src = await eda.sys_FileManager.getDocumentSource('active'); } catch (e) {}
  const pins = {}; for (const c of cs) { try { pins[String(c.primitiveId)] = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) || []; } catch (e) { pins[String(c.primitiveId)] = []; } }
  return { cs, ws, attrs, texts, rects, sourceGroups: parseSource(src), pins };
}
async function modAttr(id, patch, label) { let r = null, e = null; try { r = await eda.sch_PrimitiveAttribute.modify(id, patch); } catch (er) { e = String(er).slice(0, 200); } await sleep(90); if (e || (r && r.ok === false)) { err('ATTR_MODIFY_FAILED', `${label || ''} id=${id} ${e || JSON.stringify(r).slice(0, 160)}`); return false; } return true; }
async function deleteWires(ids, label) { if (!ids.length) return true; let r = null, e = null; try { r = await eda.sch_PrimitiveWire.delete(ids.map(String)); } catch (er) { e = String(er).slice(0, 200); } await sleep(700); if (e || (r && r.ok === false)) { err('DELETE_WIRES_FAILED', `${label} ${e || JSON.stringify(r).slice(0, 160)}`); return false; } return true; }
async function deleteComps(ids, label) { if (!ids.length) return true; let r = null, e = null; try { r = await eda.sch_PrimitiveComponent.delete(ids.map(String)); } catch (er) { e = String(er).slice(0, 200); } await sleep(600); if (e || (r && r.ok === false)) { err('DELETE_COMPS_FAILED', `${label} ${e || JSON.stringify(r).slice(0, 160)}`); return false; } return true; }
function orderSegsBFS(lines) { if (!lines.length) return null; const key = (p) => `${Math.round(p[0] * 100)},${Math.round(p[1] * 100)}`; const used = new Array(lines.length).fill(false); const nodes = new Set([key([lines[0][0], lines[0][1]]), key([lines[0][2], lines[0][3]])]); const outSegs = [lines[0]]; used[0] = true; let guard = 0; while (outSegs.length < lines.length && guard++ < lines.length * lines.length + 10) { let added = false; for (let i = 0; i < lines.length; i++) { if (used[i]) continue; const l = lines[i]; if (nodes.has(key([l[0], l[1]])) || nodes.has(key([l[2], l[3]]))) { used[i] = true; outSegs.push(l); nodes.add(key([l[0], l[1]])); nodes.add(key([l[2], l[3]])); added = true; } } if (!added) break; } return outSegs.length === lines.length ? outSegs : null; }
async function createWireGroup(lines, net, label) { const ord = orderSegsBFS(lines); if (!ord) { err('GROUP_NOT_CONNECTED', label); return null; } const ids = []; for (let i = 0; i < ord.length; i++) { let r = null, e = null; try { r = i === 0 ? await eda.sch_PrimitiveWire.create([ord[i]], net) : await eda.sch_PrimitiveWire.create([ord[i]]); } catch (er) { e = String(er).slice(0, 200); } const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null; if (e || !id) { err('CREATE_WIRE_FAILED', `${label}#${i} ${e || JSON.stringify(r).slice(0, 160)}`); return null; } ids.push(id); await sleep(210); } if (ids.some((id) => id !== ids[0])) err('SPLIT_WIRE_GROUP', `${label} ids=${JSON.stringify(ids)}`); return ids[0]; }
async function createFlag(type, net, x, y, rot, label) { let r = null, e = null; try { r = await eda.sch_PrimitiveComponent.createNetFlag(type, net, x, y, rot, false); } catch (er) { e = String(er).slice(0, 200); } await sleep(500); if (e || !(r && r.primitiveId)) { err('CREATE_FLAG_FAILED', `${label} ${e || JSON.stringify(r).slice(0, 160)}`); return null; } const st = await readState(); const fc = st.cs.find((c) => c.componentType === 'netflag' && compNet(c, st.attrs) === net && near(compPos(c).x, x) && near(compPos(c).y, y)); if (!fc) { err('FLAG_NOT_FOUND_AFTER_CREATE', `${label} ${net}@${x},${y}`); return null; } const na = st.attrs.find((a) => String(a.parentPrimitiveId) === String(fc.primitiveId) && a.key === 'Name'); if (na && na.valueVisible !== true) await modAttr(na.primitiveId, { valueVisible: true }, `flagName ${net}@${x},${y}`); return String(fc.primitiveId); }
function findCompByDes(st, des) { return st.cs.find((c) => desOf(c) === des); }
function findFlag(st, net, x, y) { return st.cs.find((c) => c.componentType === 'netflag' && compNet(c, st.attrs) === net && near(compPos(c).x, x) && near(compPos(c).y, y)); }
function pinOf(st, comp, n) { const arr = st.pins[String(comp.primitiveId)] || []; const p = arr.find((q) => String(q.n != null ? q.n : (q.pinNumber != null ? q.pinNumber : q.number)) === String(n)); return p ? { x: Number(p.x), y: Number(p.y) } : null; }
function groupKeyByPred(st, pred) { const hits = []; for (const [gid, g] of Object.entries(st.sourceGroups)) if (pred(gid, g)) hits.push(gid); return hits; }
async function setGroupLabel(gid, text, x, y) { const s = await readState(); const na = s.attrs.find((a) => String(a.parentPrimitiveId) === String(gid) && a.key === 'Name'); if (!na) { err('GROUP_NAME_ATTR_MISSING', `${text} gid=${gid}`); return; } const patch = { x, y, valueVisible: true, fontSize: null }; if (String(na.value) !== String(text)) patch.value = String(text); await modAttr(na.primitiveId, patch, `label ${text} @${x},${y}`); }
async function hideSpecialWireNames(tag) { const st = await readState(); const wireIds = new Set(st.ws.map((w) => String(w.primitiveId))); let n = 0; for (const a of st.attrs) { if (a.key === 'Name' && wireIds.has(String(a.parentPrimitiveId)) && a.valueVisible === true && ['GND', '+5V', '+3V3', 'VIN', 'VBUS_IN', 'VBUS_FUSED'].includes(String(a.value))) { await modAttr(a.primitiveId, { valueVisible: false }, `${tag} hide special Name`); n++; } } return n; }
async function moveCompSet(comp, nx, ny, opts = {}) { const old = compPos(comp); let r = null, e = null; const patch = { x: nx, y: ny }; if (opts.rotation !== undefined) patch.rotation = opts.rotation; try { r = await eda.sch_PrimitiveComponent.modify(String(comp.primitiveId), patch); } catch (er) { e = String(er).slice(0, 200); } await sleep(500); if (e || (r && r.ok === false)) { err('MOVE_COMP_FAILED', `${desOf(comp) || comp.componentType} (${old.x},${old.y})->(${nx},${ny}) ${e || JSON.stringify(r).slice(0, 160)}`); return false; } return true; }

async function runP1() {
  let st = await readState();
  const c10 = findCompByDes(st, 'C10'), f1 = findCompByDes(st, 'F1');
  if (!c10 || !f1) { err('P1_COMPS_MISSING', `${!!c10},${!!f1}`); return; }
  const p10 = compPos(c10), pf1 = compPos(f1);
  if (!(near(p10.x, 110) && near(p10.y, 550) && near(pf1.x, 200) && near(pf1.y, 560))) err('P1_UNEXPECTED_POS', `C10=${p10.x},${p10.y} F1=${pf1.x},${pf1.y}`);
  // old groups: C10 VBUS_IN [75,570->110,570], F1 VBUS_IN [150,560->180,560], C10 GND x110 y500..530
  const del = groupKeyByPred(st, (gid, g) => {
    const nets = g.nets || [];
    if (nets.includes('VBUS_IN') && (lineHas(g, 75, 570, 110, 570) || lineHas(g, 150, 560, 180, 560))) return true;
    if (nets.includes('GND') && g.lines.some((l) => near(l[0], 110) && near(l[2], 110) && Math.min(l[1], l[3]) <= 500.01 && Math.max(l[1], l[3]) >= 529.99)) return true;
    return false;
  });
  if (del.length !== 3) err('P1_OLD_GROUPS_UNEXPECTED', `count=${del.length} ${del.join(',')}`);
  await deleteWires(del, 'P1 old C10/F1 power groups');
  const oldFlag = findFlag(st, 'VBUS_IN', 75, 570); if (!oldFlag) err('P1_OLD_C10_FLAG_MISSING', 'VBUS_IN@75,570'); else await deleteComps([String(oldFlag.primitiveId)], 'P1 old C10 VBUS_IN flag');
  if (!findFlag(st, 'VBUS_IN', 150, 560)) err('P1_SHARED_VBUSIN_FLAG_MISSING', 'VBUS_IN@150,560');
  if (!findFlag(st, 'GND', 110, 500)) err('P1_C10_GND_FLAG_MISSING', 'GND@110,500');
  // move C10 to y540, align top pin y560 with F1.1
  const oldA = st.attrs.filter((a) => String(a.parentPrimitiveId) === String(c10.primitiveId));
  if (!(await moveCompSet(c10, 110, 540))) return;
  for (const a of oldA) {
    if (a.key === 'Designator') await modAttr(a.primitiveId, { x: 125, y: 540, fontSize: null }, 'C10.Designator');
    if (a.key === 'Name') await modAttr(a.primitiveId, { x: 125, y: 530, fontSize: null, valueVisible: true }, 'C10.Name');
  }
  await sleep(500);
  // verify pins
  st = await readState(); const c10b = findCompByDes(st, 'C10'); const pp1 = pinOf(st, c10b, '1'), pp2 = pinOf(st, c10b, '2');
  if (!pp1 || !pp2 || !(near(pp1.x, 110) && near(pp1.y, 560) && near(pp2.x, 110) && near(pp2.y, 520))) err('P1_C10_PINS_UNEXPECTED', JSON.stringify({ pp1, pp2 }));
  // new shared VBUS_IN group through existing flag @150,560 to both C10.1 and F1.1
  await createWireGroup([[110, 560, 150, 560], [150, 560, 180, 560]], 'VBUS_IN', 'P1 shared VBUS_IN flag group');
  // new C10 GND wire to existing flag @110,500 (pin2 moved to 110,520)
  await createWireGroup([[110, 500, 110, 520]], 'GND', 'P1 C10 GND');
  const nH = await hideSpecialWireNames('P1');
  step(`P1: C10 moved to 110,540; shared VBUS_IN@150,560 with F1.1; C10.1@110,560; C10.2@110,520→GND@110,500; hiddenNames=${nH}`);
  await sleep(900);
}

async function runP2() {
  let st = await readState();
  const u3 = findCompByDes(st, 'U3'), c7 = findCompByDes(st, 'C7');
  if (!u3 || !c7) { err('P2_COMPS_MISSING', `${!!u3},${!!c7}`); return; }
  const pu = compPos(u3), pc = compPos(c7);
  if (!(near(pu.x, 160) && near(pu.y, 460) && near(pc.x, 150) && near(pc.y, 300))) err('P2_UNEXPECTED_POS', `U3=${pu.x},${pu.y} C7=${pc.x},${pc.y}`);
  const del = groupKeyByPred(st, (gid, g) => {
    const nets = g.nets || [];
    if (nets.includes('+3V3') && (lineHas(g, 150, 320, 190, 320) || lineHas(g, 210, 460, 240, 460))) return true;
    return false;
  });
  if (del.length !== 2) err('P2_OLD_GROUPS_UNEXPECTED', `count=${del.length} ${del.join(',')}`);
  await deleteWires(del, 'P2 old C7/U3.4 +3V3 groups');
  const fOld = findFlag(st, '+3V3', 190, 350); if (!fOld) err('P2_OLD_C7_FLAG_MISSING', '+3V3@190,350'); else await deleteComps([String(fOld.primitiveId)], 'P2 old C7 +3V3 flag');
  if (!findFlag(st, '+3V3', 240, 460)) err('P2_U34_FLAG_MISSING', '+3V3@240,460');
  if (!findFlag(st, '+3V3', 55, 460)) err('P2_U32_FLAG_MISSING', '+3V3@55,460');
  await createWireGroup([[150, 320, 210, 320], [210, 320, 210, 460], [210, 460, 240, 460]], '+3V3', 'P2 C7.1-U3.4 shared +3V3');
  const nH = await hideSpecialWireNames('P2');
  step(`P2: C7.1(150,320)—210,320—210,460(U3.4)—240,460 Power +3V3 shared; old C7 flag@190,350 deleted; hiddenNames=${nH}`);
  await sleep(900);
}

async function runP3() {
  let st = await readState();
  const c3 = findCompByDes(st, 'C3'), c4 = findCompByDes(st, 'C4'), y1 = findCompByDes(st, 'Y1');
  if (!c3 || !c4 || !y1) { err('P3_COMPS_MISSING', `${!!c3},${!!c4},${!!y1}`); return; }
  const p3 = compPos(c3), p4 = compPos(c4), py = compPos(y1);
  if (!(near(p3.x, 150) && near(p3.y, 640) && near(p4.x, 150) && near(p4.y, 500) && near(py.x, 150) && near(py.y, 570))) err('P3_UNEXPECTED_POS', `C3=${p3.x},${p3.y} C4=${p4.x},${p4.y} Y1=${py.x},${py.y}`);
  // delete old local XTAL groups (both endpoints x<=270) but keep U1-side stubs (x500..560)
  const del = groupKeyByPred(st, (gid, g) => {
    const nets = g.nets || [];
    if ((nets.includes('XTAL1') || nets.includes('XTAL2')) && g.lines.every((l) => Math.max(l[0], l[2]) <= 270)) return true;
    if (nets.includes('GND') && (lineHas(g, 165, 640, 225, 640) || lineHas(g, 165, 500, 225, 500))) return true;
    return false;
  });
  if (del.length !== 4) err('P3_OLD_GROUPS_UNEXPECTED', `count=${del.length} ${del.join(',')}`);
  await deleteWires(del, 'P3 old crystal groups');
  const f3 = findFlag(st, 'GND', 225, 640), f4 = findFlag(st, 'GND', 225, 500);
  if (!f3 || !f4) err('P3_OLD_CRYSTAL_GND_FLAGS_MISSING', `${!!f3},${!!f4}`);
  await deleteComps([f3, f4].filter(Boolean).map((f) => String(f.primitiveId)), 'P3 old crystal GND flags');
  // move C3/C4 to vertical under-left / under-right with top pins on y570
  const a3 = st.attrs.filter((a) => String(a.parentPrimitiveId) === String(c3.primitiveId));
  const a4 = st.attrs.filter((a) => String(a.parentPrimitiveId) === String(c4.primitiveId));
  // note: this library's 22pF crystal caps use ±15 world pin offset (anchor555 -> pins570/540), unlike ±20 electrolytics
  if (!(await moveCompSet(c3, 80, 555, { rotation: 270 }))) return;
  if (!(await moveCompSet(c4, 215, 555, { rotation: 270 }))) return;
  for (const a of a3) {
    if (a.key === 'Designator') await modAttr(a.primitiveId, { x: 95, y: 555, fontSize: null, valueVisible: true }, 'C3.Designator');
    if (a.key === 'Name') await modAttr(a.primitiveId, { x: 95, y: 535, fontSize: null, valueVisible: true }, 'C3.Name');
  }
  for (const a of a4) {
    if (a.key === 'Designator') await modAttr(a.primitiveId, { x: 230, y: 555, fontSize: null, valueVisible: true }, 'C4.Designator');
    if (a.key === 'Name') await modAttr(a.primitiveId, { x: 230, y: 535, fontSize: null, valueVisible: true }, 'C4.Name');
  }
  await sleep(600);
  st = await readState(); const c3b = findCompByDes(st, 'C3'), c4b = findCompByDes(st, 'C4');
  const c3p1 = pinOf(st, c3b, '1'), c3p2 = pinOf(st, c3b, '2'), c4p1 = pinOf(st, c4b, '1'), c4p2 = pinOf(st, c4b, '2');
  if (!c3p1 || !c3p2 || !c4p1 || !c4p2 || !(near(c3p1.x, 80) && near(c3p1.y, 570) && near(c3p2.x, 80) && near(c3p2.y, 540) && near(c4p1.x, 215) && near(c4p1.y, 570) && near(c4p2.x, 215) && near(c4p2.y, 540))) err('P3_CAP_PINS_UNEXPECTED', JSON.stringify({ c3p1, c3p2, c4p1, c4p2 }));
  // crystal trees: Y1 horizontal at y570; C3/C4 top pins on the same horizontal line; short vertical branch up to labels
  let g;
  g = await createWireGroup([[80, 570, 115, 570], [115, 570, 130, 570], [115, 570, 115, 600]], 'XTAL1', 'P3 XTAL1 clean local tree');
  if (g) await setGroupLabel(g, 'XTAL1', 115, 600);
  g = await createWireGroup([[170, 570, 195, 570], [195, 570, 215, 570], [195, 570, 195, 600]], 'XTAL2', 'P3 XTAL2 clean local tree');
  if (g) await setGroupLabel(g, 'XTAL2', 195, 600);
  // GND flags directly below vertical cap bottom pins
  await createWireGroup([[80, 500, 80, 540]], 'GND', 'P3 C3 GND'); await createFlag('Ground', 'GND', 80, 500, 0, 'P3 C3 GND');
  await createWireGroup([[215, 500, 215, 540]], 'GND', 'P3 C4 GND'); await createFlag('Ground', 'GND', 215, 500, 0, 'P3 C4 GND');
  const nH = await hideSpecialWireNames('P3');
  step(`P3: C3→(80,555) rot270 pins1@570/2@540 GND@80,500; C4→(215,555) rot270 pins1@570/2@540 GND@215,500; XTAL1 label@115,600 / XTAL2 label@195,600; hiddenNames=${nH}`);
  await sleep(900);
}

try {
  const P = PAGES[TAG]; if (!P) throw new Error('BAD_PAGE');
  const pi = await eda.dmt_Project.getCurrentProjectInfo(); const PROJECT = String(pi.uuid);
  if (args.projectId && String(args.projectId) !== PROJECT) throw new Error('PROJECT_ID_MISMATCH');
  out.projectId = PROJECT;
  const tab = P.uuid + '@' + PROJECT;
  await eda.dmt_EditorControl.openDocument(P.uuid).catch(() => null); await eda.dmt_EditorControl.waitForDocumentReady(tab, 15000).catch(() => null);
  let cur = null; for (let k = 0; k < 14; k++) { await eda.dmt_EditorControl.activateDocument(tab).catch(() => null); await sleep(700); cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null); if (cur && cur.uuid === P.uuid) break; await eda.dmt_EditorControl.openDocument(P.uuid).catch(() => null); }
  if (!cur || cur.uuid !== P.uuid) throw new Error('NOT_ACTIVE ' + TAG);
  await sleep(900);
  const st0 = await readState(); out.before = { comps: st0.cs.length, wires: st0.ws.length, groups: Object.keys(st0.sourceGroups).length };
  if (st0.cs.length !== P.baseComps || st0.ws.length !== P.baseWires) err('UNEXPECTED_BASELINE_COUNTS', `${TAG} comps=${st0.cs.length}/${P.baseComps} wires=${st0.ws.length}/${P.baseWires}`);
  if (!out.errors.length) { if (TAG === 'P1') await runP1(); else if (TAG === 'P2') await runP2(); else await runP3(); }
  await sleep(1000);
  const stEnd = await readState(); const drc = await eda.sch_Drc.check(true, false, true).catch((e) => [{ rule: 'DRC_THROW', detail: String(e) }]);
  out.after = { comps: stEnd.cs.length, wires: stEnd.ws.length, groups: Object.keys(stEnd.sourceGroups).length };
  out.drc = Array.isArray(drc) ? drc.map((e) => ({ type: e.type, rule: e.rule, prims: (e.primitives || []).map((p) => p.name || p) })) : String(drc).slice(0, 200);
  if (out.errors.length === 0) { out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 160)); if (out.save !== true) err('SAVE_FAILED', out.save); } else out.save = 'SKIPPED_DUE_TO_ERRORS';
  out.ok = out.errors.length === 0 && out.save === true;
} catch (e) { out.fatal = String((e && e.stack) || e).slice(0, 1200); out.ok = false; }
return out;
