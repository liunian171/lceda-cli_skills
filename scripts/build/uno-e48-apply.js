/**
 * uno-e48-apply.js — L-115/E48 UNO R3 画后 7 条整改
 * args: { page: 'P1'|'P2'|'P3' }，projectId 必须等于当前会话工程 UUID（可省略，默认当前工程）。
 * 先在 design/_tmp scratch 验证，再对 live 执行；每一步回读错误即中止但可能已部分修改，需备份恢复。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const TAG = String(args.page || '');
const PAGES = {
  P1: { uuid: '1ea7c759aced6d86', name: 'USB输入与串口', baseComps: 38, baseWires: 41 },
  P2: { uuid: '0603b73e03590200', name: '电源与复位指示', baseComps: 28, baseWires: 19 },
  P3: { uuid: '602cb164be67eaef', name: '主控晶振排针', baseComps: 31, baseWires: 89 },
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const near = (a, b, eps = 0.01) => Math.abs(Number(a) - Number(b)) <= eps;
const out = { tag: 'uno-e48-apply', page: TAG, ts: new Date().toISOString(), errors: [], steps: [] };
const err = (code, detail) => out.errors.push({ code, detail: String(detail).slice(0, 500) });
const log = (msg) => out.steps.push(msg);

function desOf(c) { try { return c.getState_Designator(); } catch (e) { return null; } }
function compNet(c, attrs) { const a = (attrs || []).find((x) => String(x.parentPrimitiveId) === String(c.primitiveId) && x.key === 'Global Net Name'); return a ? String(a.value) : String(c.net || ''); }
function compPos(c) { return { x: Number(c.x != null ? c.x : (c.getState_X ? c.getState_X() : NaN)), y: Number(c.y != null ? c.y : (c.getState_Y ? c.getState_Y() : NaN)) }; }
function compRot(c) { try { return Number(c.getState_Rotation ? c.getState_Rotation() : (c.rotation != null ? c.rotation : 0)); } catch (e) { return 0; } }
function lineHas(g, ax, ay, bx, by) { return (g.lines || []).some((l) => (near(l[0], ax) && near(l[1], ay) && near(l[2], bx) && near(l[3], by)) || (near(l[0], bx) && near(l[1], by) && near(l[2], ax) && near(l[3], ay))); }

function parseSource(src) {
  const groups = {};
  const records = [];
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||'); if (p < 0) continue;
    let head, body;
    try { head = JSON.parse(ln.slice(0, p).trim()); body = JSON.parse(ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim()); } catch (e) { continue; }
    records.push({ type: head.type, id: head.id, body });
    if (head.type === 'LINE' && body && body.lineGroup) {
      const g = String(body.lineGroup); (groups[g] = groups[g] || { lines: [], nets: [] }).lines.push([Number(body.startX), -Number(body.startY), Number(body.endX), -Number(body.endY)]);
    }
    if (head.type === 'ATTR' && body && body.key === 'NET' && body.parentId) {
      const g = String(body.parentId); (groups[g] = groups[g] || { lines: [], nets: [] }).nets.push(String(body.value));
    }
  }
  return { groups, records };
}

async function activate() {
  const P = PAGES[TAG]; if (!P) throw new Error('BAD_PAGE ' + TAG);
  const pi = await eda.dmt_Project.getCurrentProjectInfo();
  const PROJECT = String(pi.uuid);
  if (args.projectId && String(args.projectId) !== PROJECT) throw new Error('PROJECT_ID_MISMATCH args=' + args.projectId + ' current=' + PROJECT);
  out.projectId = PROJECT;
  const tab = P.uuid + '@' + PROJECT;
  await eda.dmt_EditorControl.openDocument(P.uuid).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(tab, 15000).catch(() => null);
  let cur = null;
  for (let k = 0; k < 14; k++) { await eda.dmt_EditorControl.activateDocument(tab).catch(() => null); await sleep(700); cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null); if (cur && cur.uuid === P.uuid) break; await eda.dmt_EditorControl.openDocument(P.uuid).catch(() => null); }
  if (!cur || cur.uuid !== P.uuid) throw new Error('NOT_ACTIVE ' + TAG);
  out.pageName = cur.name;
  await sleep(900);
}

async function readState() {
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const texts = (await eda.sch_PrimitiveText.getAll()) || [];
  const rects = (await eda.sch_PrimitiveRectangle.getAll()) || [];
  let src = ''; try { src = await eda.sys_FileManager.getDocumentSource('active'); } catch (e) {}
  const ps = parseSource(src);
  const pins = {};
  for (const c of cs) { try { pins[String(c.primitiveId)] = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) || []; } catch (e) { pins[String(c.primitiveId)] = []; } }
  return { cs, ws, attrs, texts, rects, sourceGroups: ps.groups, pins };
}

async function modAttr(id, patch, label) {
  let r = null, e = null;
  try { r = await eda.sch_PrimitiveAttribute.modify(id, patch); } catch (er) { e = String(er).slice(0, 200); }
  await sleep(90);
  if (e || (r && r.ok === false)) { err('ATTR_MODIFY_FAILED', `${label || ''} id=${id} ${e || JSON.stringify(r).slice(0, 160)}`); return false; }
  return true;
}
async function deleteWires(ids, label) {
  if (!ids.length) return true;
  let r = null, e = null;
  try { r = await eda.sch_PrimitiveWire.delete(ids.map(String)); } catch (er) { e = String(er).slice(0, 200); }
  await sleep(700);
  if (e || (r && r.ok === false)) { err('DELETE_WIRES_FAILED', `${label || ''} ${e || JSON.stringify(r).slice(0, 160)}`); return false; }
  return true;
}
async function deleteComps(ids, label) {
  if (!ids.length) return true;
  let r = null, e = null;
  try { r = await eda.sch_PrimitiveComponent.delete(ids.map(String)); } catch (er) { e = String(er).slice(0, 200); }
  await sleep(600);
  if (e || (r && r.ok === false)) { err('DELETE_COMPS_FAILED', `${label || ''} ${e || JSON.stringify(r).slice(0, 160)}`); return false; }
  return true;
}

function orderSegsBFS(lines) {
  if (!lines.length) return null;
  const key = (p) => `${Math.round(p[0] * 100)},${Math.round(p[1] * 100)}`;
  const used = new Array(lines.length).fill(false);
  const nodes = new Set([key([lines[0][0], lines[0][1]]), key([lines[0][2], lines[0][3]])]);
  const outSegs = [lines[0]]; used[0] = true;
  let guard = 0;
  while (outSegs.length < lines.length && guard++ < lines.length * lines.length + 10) {
    let added = false;
    for (let i = 0; i < lines.length; i++) {
      if (used[i]) continue;
      const l = lines[i];
      if (nodes.has(key([l[0], l[1]])) || nodes.has(key([l[2], l[3]]))) {
        used[i] = true; outSegs.push(l); nodes.add(key([l[0], l[1]])); nodes.add(key([l[2], l[3]])); added = true;
      }
    }
    if (!added) break;
  }
  if (outSegs.length !== lines.length) return null;
  return outSegs;
}

// create a wire group from connected segments; returns group id (primitiveId returned by first segment)
async function createWireGroup(lines, net, label) {
  const ord = orderSegsBFS(lines);
  if (!ord) { err('GROUP_NOT_CONNECTED', label); return null; }
  const ids = [];
  for (let i = 0; i < ord.length; i++) {
    let r = null, e = null;
    try { r = i === 0 ? await eda.sch_PrimitiveWire.create([ord[i]], net) : await eda.sch_PrimitiveWire.create([ord[i]]); } catch (er) { e = String(er).slice(0, 200); }
    const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
    if (e || !id) { err('CREATE_WIRE_FAILED', `${label}#${i} ${e || JSON.stringify(r).slice(0, 160)}`); return null; }
    ids.push(id);
    await sleep(210);
  }
  if (ids.some((id) => id !== ids[0])) err('SPLIT_WIRE_GROUP', `${label} ids=${JSON.stringify(ids)}`);
  return ids[0];
}

async function createFlag(type, net, x, y, rot, label) {
  let r = null, e = null;
  try { r = await eda.sch_PrimitiveComponent.createNetFlag(type, net, x, y, rot, false); } catch (er) { e = String(er).slice(0, 200); }
  await sleep(500);
  if (e || !(r && r.primitiveId)) { err('CREATE_FLAG_FAILED', `${label || ''} ${net}@${x},${y} ${e || JSON.stringify(r).slice(0, 160)}`); return null; }
  const st = await readState();
  const fc = st.cs.find((c) => c.componentType === 'netflag' && compNet(c, st.attrs) === net && near(compPos(c).x, x) && near(compPos(c).y, y));
  if (!fc) { err('FLAG_NOT_FOUND_AFTER_CREATE', `${label || ''} ${net}@${x},${y}`); return null; }
  const na = st.attrs.find((a) => String(a.parentPrimitiveId) === String(fc.primitiveId) && a.key === 'Name');
  if (na && na.valueVisible !== true) await modAttr(na.primitiveId, { valueVisible: true }, `flagName ${net}@${x},${y}`);
  return String(fc.primitiveId);
}

// move real components/flags by delta and shift their finite-coordinate attributes by the same delta
async function shiftComps(st, compsInFrame, dx, dy, label) {
  const moved = [];
  const attrOld = [];
  for (const c of compsInFrame) {
    const p = compPos(c);
    const oldAttrs = st.attrs.filter((a) => String(a.parentPrimitiveId) === String(c.primitiveId));
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveComponent.modify(String(c.primitiveId), { x: p.x + dx, y: p.y + dy }); } catch (er) { e = String(er).slice(0, 200); }
    await sleep(160);
    if (e || (r && r.ok === false)) { err('MOVE_COMP_FAILED', `${label || ''} ${desOf(c) || c.componentType}@${p.x},${p.y} ${e || JSON.stringify(r).slice(0, 160)}`); continue; }
    moved.push({ id: String(c.primitiveId), des: desOf(c), old: p, neu: { x: p.x + dx, y: p.y + dy } });
    for (const a of oldAttrs) {
      const ax = Number(a.x), ay = Number(a.y);
      if (a.x !== null && a.x !== undefined && a.y !== null && a.y !== undefined && Number.isFinite(ax) && Number.isFinite(ay)) {
        if (String(a.parentPrimitiveId) === String(c.primitiveId)) attrOld.push({ id: String(a.primitiveId), key: a.key, val: String(a.value), oldX: ax, oldY: ay, compId: String(c.primitiveId), comp: desOf(c) || c.componentType });
      }
    }
  }
  await sleep(700);
  for (const a of attrOld) {
    await modAttr(a.id, { x: a.oldX + dx, y: a.oldY + dy }, `shiftAttr ${a.comp}.${a.key}`);
  }
  await sleep(700);
  return { moved, attrOld };
}

async function shiftFrame(bounds, dx, dy, name) {
  const st = await readState();
  const inB = (x, y) => x >= bounds.x1 - 0.01 && x <= bounds.x2 + 0.01 && y >= bounds.y1 - 0.01 && y <= bounds.y2 + 0.01;
  // groups fully inside frame
  const gids = [];
  for (const [gid, g] of Object.entries(st.sourceGroups)) {
    if (!g.lines.length) continue;
    if (g.lines.every((l) => inB(l[0], l[1]) && inB(l[2], l[3]))) gids.push(gid);
  }
  const gidsSet = new Set(gids);
  // sanity: wire primitive count vs source groups
  const allGroupIds = new Set(Object.keys(st.sourceGroups));
  const missingInWires = gids.filter((id) => !st.ws.some((w) => String(w.primitiveId) === id));
  if (missingInWires.length) { err('GROUP_ID_MISMATCH', `${name} ${missingInWires.slice(0, 3).join(',')} ws=${st.ws.length} groups=${allGroupIds.size}`); return null; }
  const compsInFrame = st.cs.filter((c) => { const p = compPos(c); return c.componentType !== 'sheet' && c.componentType !== 'netflag' && inB(p.x, p.y); });
  const flagsInFrame = st.cs.filter((c) => { const p = compPos(c); return c.componentType === 'netflag' && inB(p.x, p.y); });
  const textsInFrame = st.texts.filter((t) => inB(Number(t.x), Number(t.y)));
  // old group data
  const oldGroups = gids.map((gid) => {
    const g = st.sourceGroups[gid];
    const labs = st.attrs.filter((a) => String(a.parentPrimitiveId) === String(gid) && a.key === 'Name').map((a) => ({ id: String(a.primitiveId), vis: a.valueVisible, text: String(a.value), x: Number(a.x), y: Number(a.y), fs: a.fontSize }));
    return { gid, net: (g.nets || [])[0] || '', lines: g.lines.map((l) => l.slice()), labels: labs };
  });
  // 1) delete wires
  const delIds = st.ws.filter((w) => gidsSet.has(String(w.primitiveId))).map((w) => String(w.primitiveId));
  if (delIds.length !== gids.length) err('FRAME_WIRE_ID_COUNT', `${name} delIds=${delIds.length} gids=${gids.length}`);
  await deleteWires(delIds, 'shiftFrame ' + name);
  // 2) move real components; netflags cannot use Component.modify ("仅当器件类型为元件时") -> delete & recreate at shifted anchors
  const oldFlags = flagsInFrame.map((f) => {
    const p = compPos(f); const net = compNet(f, st.attrs);
    const na = st.attrs.find((a) => String(a.parentPrimitiveId) === String(f.primitiveId) && a.key === 'Name');
    const ga = st.attrs.find((a) => String(a.parentPrimitiveId) === String(f.primitiveId) && a.key === 'Global Net Name');
    return { id: String(f.primitiveId), x: p.x, y: p.y, rot: compRot(f), net, type: net === 'GND' ? 'Ground' : 'Power', nameAttr: na ? { x: Number(na.x), y: Number(na.y), vis: na.valueVisible } : null, globalAttr: ga && ga.x != null && ga.y != null ? { x: Number(ga.x), y: Number(ga.y) } : null };
  });
  out.steps.push(`shiftFrame ${name}: groups=${oldGroups.length} comps=${compsInFrame.length} flags=${oldFlags.length} texts=${textsInFrame.length} dx=${dx} dy=${dy}`);
  if (oldFlags.length) await deleteComps(oldFlags.map((f) => f.id), 'shiftFrame flags ' + name);
  const mv = await shiftComps(st, compsInFrame, dx, dy, name);
  // 3) move texts
  for (const t of textsInFrame) {
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveText.modify(String(t.primitiveId), { x: Number(t.x) + dx, y: Number(t.y) + dy, content: String(t.content) }); } catch (er) { e = String(er).slice(0, 180); }
    await sleep(120);
    if (e || (r && r.ok === false)) err('MOVE_TEXT_FAILED', `${name} ${t.primitiveId} ${e || JSON.stringify(r).slice(0, 120)}`);
  }
  await sleep(700);
  // 4) recreate wires shifted
  const created = [];
  for (const g of oldGroups) {
    const lines = g.lines.map((l) => [l[0] + dx, l[1] + dy, l[2] + dx, l[3] + dy]);
    const ngid = await createWireGroup(lines, g.net, `shift ${name} ${g.gid}`);
    if (!ngid) continue;
    created.push({ old: g, newGid: ngid });
  }
  await sleep(1500);
  // 5) restore label attrs of new groups
  const st2 = await readState();
  for (const c of created) {
    const g = c.old;
    const nas = st2.attrs.filter((a) => String(a.parentPrimitiveId) === String(c.newGid) && a.key === 'Name');
    if (nas.length !== 1) { err('SHIFT_NAME_ATTR_COUNT', `${name} old=${g.gid} new=${c.newGid} count=${nas.length}`); continue; }
    if (!g.labels.length) continue;
    const l0 = g.labels[0];
    await modAttr(nas[0].primitiveId, { x: l0.x + dx, y: l0.y + dy, valueVisible: !!l0.vis, fontSize: l0.fs === undefined ? null : l0.fs }, `restoreLabel ${name} ${g.net}`);
  }
  // 6) recreate netflags at shifted positions and restore their Name/Global attr positions
  for (const f of oldFlags) {
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x + dx, f.y + dy, f.rot, false); } catch (er) { e = String(er).slice(0, 200); }
    await sleep(380);
    const nid = r && r.primitiveId ? String(r.primitiveId) : null;
    if (e || !nid) { err('SHIFT_FLAG_CREATE_FAILED', `${name} ${f.net}@${f.x + dx},${f.y + dy} ${e || JSON.stringify(r).slice(0, 160)}`); continue; }
    const stF = await readState();
    const na = stF.attrs.find((a) => String(a.parentPrimitiveId) === nid && a.key === 'Name');
    if (na) await modAttr(na.primitiveId, { x: f.nameAttr ? f.nameAttr.x + dx : f.x + dx, y: f.nameAttr ? f.nameAttr.y + dy : f.y + dy, valueVisible: true, fontSize: null }, `shiftFlagName ${name} ${f.net}`);
    else err('SHIFT_FLAG_NAME_ATTR_MISSING', `${name} ${f.net}@${f.x + dx},${f.y + dy}`);
    const ga = stF.attrs.find((a) => String(a.parentPrimitiveId) === nid && a.key === 'Global Net Name');
    if (ga && f.globalAttr) await modAttr(ga.primitiveId, { x: f.globalAttr.x + dx, y: f.globalAttr.y + dy }, `shiftFlagGlobal ${name} ${f.net}`);
  }
  await sleep(900);
  const st3 = await readState();
  out.steps.push(`shiftFrame ${name}: after comps=${st3.cs.length} wires=${st3.ws.length} groups=${Object.keys(st3.sourceGroups).length}`);
  if (st3.ws.length !== st.ws.length) err('SHIFT_WIRE_COUNT_CHANGED', `${name} ${st.ws.length}->${st3.ws.length}`);
  if (st3.cs.length !== st.cs.length) err('SHIFT_COMP_COUNT_CHANGED', `${name} ${st.cs.length}->${st3.cs.length}`);
  return st3;
}

function findCompByDes(st, des) { return st.cs.find((c) => desOf(c) === des); }
function findFlag(st, net, x, y) { return st.cs.find((c) => c.componentType === 'netflag' && compNet(c, st.attrs) === net && near(compPos(c).x, x) && near(compPos(c).y, y)); }
function pinOf(st, comp, n) { const arr = st.pins[String(comp.primitiveId)] || []; const p = arr.find((q) => String(q.n != null ? q.n : q.number) === String(n)); return p ? { x: Number(p.x), y: Number(p.y) } : null; }
function groupWithLine(st, net, x1, y1, x2, y2) {
  for (const [gid, g] of Object.entries(st.sourceGroups)) {
    if (net && !(g.nets || []).includes(net)) continue;
    for (const l of g.lines) {
      if ((near(l[0], x1) && near(l[1], y1) && near(l[2], x2) && near(l[3], y2)) || (near(l[0], x2) && near(l[1], y2) && near(l[2], x1) && near(l[3], y1))) return gid;
    }
  }
  return null;
}
function groupAtPoint(st, net, x, y) {
  for (const [gid, g] of Object.entries(st.sourceGroups)) {
    if (net && !(g.nets || []).includes(net)) continue;
    for (const l of g.lines) {
      if (near(l[0], l[2])) { if (near(x, l[0]) && y >= Math.min(l[1], l[3]) - 0.01 && y <= Math.max(l[1], l[3]) + 0.01) return gid; }
      else if (near(l[1], l[3])) { if (near(y, l[1]) && x >= Math.min(l[0], l[2]) - 0.01 && x <= Math.max(l[0], l[2]) + 0.01) return gid; }
    }
  }
  return null;
}

// ======================================================================
// P1
// ======================================================================
async function runP1() {
  // 1) center frames: c1 dy=-110, c2 dx=-25 dy=-90
  await shiftFrame({ x1: 20, y1: 20, x2: 550, y2: 760 }, 0, -110, 'P1c1');
  await shiftFrame({ x1: 580, y1: 20, x2: 1150, y2: 760 }, -25, -90, 'P1c2');
  if (out.errors.length) return;
  let st = await readState();
  // 2) C10 near F1/D2 (currently at 80,580 after shift)
  {
    const c10 = findCompByDes(st, 'C10'); if (!c10) { err('P1_C10_MISSING', 'C10'); return; }
    const p10 = compPos(c10); if (!(near(p10.x, 80) && near(p10.y, 580))) err('P1_C10_UNEXPECTED_POS', `${p10.x},${p10.y}`);
    const vflag = findFlag(st, 'VBUS_IN', 50, 600); const gflag = findFlag(st, 'GND', 80, 530);
    const gV = groupWithLine(st, 'VBUS_IN', 50, 600, 80, 600) || groupAtPoint(st, 'VBUS_IN', 65, 600);
    const gG = groupAtPoint(st, 'GND', 80, 545) || groupWithLine(st, 'GND', 80, 530, 80, 560);
    // identify C10 groups more robustly by wire endpoints matching pin coords (80,600)/(80,560)
    const gidsToDelete = new Set();
    for (const [gid, g] of Object.entries(st.sourceGroups)) {
      if (g.lines.some((l) => (near(l[0], 80) && near(l[1], 600) && near(l[2], 50) && near(l[3], 600)) || (near(l[0], 50) && near(l[1], 600) && near(l[2], 80) && near(l[3], 600)))) gidsToDelete.add(gid);
      if (g.lines.some((l) => near(l[0], 80) && near(l[2], 80) && Math.min(l[1], l[3]) <= 530.01 && Math.max(l[1], l[3]) >= 559.99)) gidsToDelete.add(gid);
    }
    if (gidsToDelete.size !== 2) err('P1_C10_GROUPS_UNEXPECTED', `groups=${[...gidsToDelete].join(',')} gV=${gV} gG=${gG}`);
    await deleteWires([...gidsToDelete], 'P1 C10 old wires');
    if (vflag) await deleteComps([String(vflag.primitiveId)], 'P1 C10 old VBUS_IN flag'); else err('P1_C10_VFLAG_MISSING', 'VBUS_IN@50,600');
    if (gflag) await deleteComps([String(gflag.primitiveId)], 'P1 C10 old GND flag'); else err('P1_C10_GFLAG_MISSING', 'GND@80,530');
    // move C10 to (110,550): left-below F1, clear of F1 VBUS_IN text above and D2 USB_DP text below
    const oldA = st.attrs.filter((a) => String(a.parentPrimitiveId) === String(c10.primitiveId));
    let r = null; try { r = await eda.sch_PrimitiveComponent.modify(String(c10.primitiveId), { x: 110, y: 550 }); } catch (e) { err('P1_C10_MOVE_THROW', e); }
    await sleep(600);
    for (const a of oldA) if (['Designator', 'Name'].includes(a.key)) {
      const pos = a.key === 'Designator' ? [125, 550] : [125, 540];
      await modAttr(a.primitiveId, { x: pos[0], y: pos[1], fontSize: null }, `C10.${a.key}`);
    }
    await sleep(500);
    const gid1 = await createWireGroup([[75, 570, 110, 570]], 'VBUS_IN', 'P1 C10 VBUS_IN');
    await createFlag('Power', 'VBUS_IN', 75, 570, 0, 'P1 C10 VBUS_IN');
    const gid2 = await createWireGroup([[110, 500, 110, 530]], 'GND', 'P1 C10 GND');
    await createFlag('Ground', 'GND', 110, 500, 0, 'P1 C10 GND');
    out.steps.push(`P1 C10 moved to 110,550; groups ${gid1||'?'},${gid2||'?'}`);
    await sleep(700);
  }
  st = await readState();
  // 3) move C11 -> (990,305), C6 -> (1060,305), extend +5V rail to flag (1105,325)
  {
    const c11 = findCompByDes(st, 'C11'); const c6 = findCompByDes(st, 'C6'); if (!c11 || !c6) { err('P1_C11_C6_MISSING', 'C11/C6'); return; }
    const p11 = compPos(c11), p6 = compPos(c6);
    if (!(near(p11.x, 930) && near(p11.y, 305) && near(p6.x, 975) && near(p6.y, 305))) err('P1_C11_C6_UNEXPECTED', `C11=${p11.x},${p11.y} C6=${p6.x},${p6.y}`);
    // delete old rail, C11 GND wire, C6 GND wire; old flags +5V@1015,325 GND@930,265 GND@985,265
    const delG = new Set();
    for (const [gid, g] of Object.entries(st.sourceGroups)) {
      if ((g.nets || []).includes('+5V') && g.lines.some((l) => near(l[1], 325) && near(l[3], 325) && Math.min(l[0], l[2]) >= 879 && Math.max(l[0], l[2]) <= 1020)) delG.add(gid);
      if ((g.nets || []).includes('GND') && (g.lines.some((l) => near(l[0], 930) && near(l[2], 930) && Math.min(l[1], l[3]) <= 266 && Math.max(l[1], l[3]) >= 284) || g.lines.some((l) => near(l[0], 975) && near(l[2], 975) && Math.min(l[1], l[3]) <= 266 && Math.max(l[1], l[3]) >= 284))) delG.add(gid);
    }
    if (delG.size !== 3) err('P1_POWER_GROUPS_UNEXPECTED', `delG=${[...delG].join(',')}`);
    await deleteWires([...delG], 'P1 old C11/C6 rail/gnd');
    const fl5 = findFlag(st, '+5V', 1015, 325); const fg1 = findFlag(st, 'GND', 930, 265); const fg2 = findFlag(st, 'GND', 975, 265);
    if (!fl5 || !fg1 || !fg2) err('P1_OLD_FLAGS_MISSING', `${!!fl5},${!!fg1},${!!fg2}`);
    await deleteComps([fl5, fg1, fg2].filter(Boolean).map((x) => String(x.primitiveId)), 'P1 old C11/C6 flags');
    // move C11 by +60, C6 by +75 and set attrs
    for (const [comp, nx, dpos, npos] of [[c11, 990, [1005, 305], [1005, 295]], [c6, 1060, [1075, 305], [1075, 285]]]) {
      const old = compPos(comp); const oldAttrs = st.attrs.filter((a) => String(a.parentPrimitiveId) === String(comp.primitiveId));
      try { await eda.sch_PrimitiveComponent.modify(String(comp.primitiveId), { x: nx, y: old.y }); } catch (e) { err('P1_MOVE_C_THROW', e); }
      await sleep(500);
      for (const a of oldAttrs) if (a.key === 'Designator') await modAttr(a.primitiveId, { x: dpos[0], y: dpos[1], fontSize: null }, `${desOf(comp)}.Designator`);
      for (const a of oldAttrs) if (a.key === 'Name') await modAttr(a.primitiveId, { x: npos[0], y: npos[1], fontSize: null, valueVisible: true }, `${desOf(comp)}.Name`);
    }
    await sleep(600);
    // new rail + GND links + flags
    const gRail = await createWireGroup([[880, 325, 990, 325], [990, 325, 1060, 325], [1060, 325, 1105, 325]], '+5V', 'P1 new +5V rail');
    await createFlag('Power', '+5V', 1105, 325, 0, 'P1 rail +5V');
    const g11 = await createWireGroup([[990, 285, 990, 265]], 'GND', 'P1 C11 GND');
    await createFlag('Ground', 'GND', 990, 265, 0, 'P1 C11 GND');
    const g6 = await createWireGroup([[1060, 285, 1060, 265]], 'GND', 'P1 C6 GND');
    await createFlag('Ground', 'GND', 1060, 265, 0, 'P1 C6 GND');
    out.steps.push(`P1 C11=990,305 C6=1060,305 rail=${gRail||'?'} c11gnd=${g11||'?'} c6gnd=${g6||'?'}`);
    await sleep(800);
  }
  st = await readState();
  // 4) hide visible special-net Name attrs on wires (incl. auto Name of newly created VBUS_IN/GND flag groups)
  {
    const n = await hideSpecialWireNames('P1');
    out.steps.push(`P1 hidden special wire Name count=${n}`);
  }
  // 5) normalize all Designator/Name fontSize null for real comps
  {
    let n = 0;
    for (const c of st.cs) {
      const des = desOf(c); if (!des) continue;
      for (const key of ['Designator', 'Name']) {
        const a = st.attrs.find((x) => String(x.parentPrimitiveId) === String(c.primitiveId) && x.key === key);
        if (a && a.fontSize !== null && a.fontSize !== undefined) { await modAttr(a.primitiveId, { fontSize: null }, `${des}.${key}`); n++; }
      }
    }
    out.steps.push(`P1 fontSize null ops=${n}`);
  }
  await sleep(1000);
}

async function normalizeFonts(st) {
  let n = 0;
  for (const c of st.cs) {
    const des = desOf(c); if (!des) continue;
    for (const key of ['Designator', 'Name']) {
      const a = st.attrs.find((x) => String(x.parentPrimitiveId) === String(c.primitiveId) && x.key === key);
      if (a && a.fontSize !== null && a.fontSize !== undefined) { await modAttr(a.primitiveId, { fontSize: null }, `${des}.${key}`); n++; }
    }
  }
  return n;
}
async function hideSpecialWireNames(tag) {
  const st = await readState();
  const wireIds = new Set(st.ws.map((w) => String(w.primitiveId)));
  let n = 0;
  for (const a of st.attrs) {
    if (a.key === 'Name' && wireIds.has(String(a.parentPrimitiveId)) && a.valueVisible === true && ['GND', '+5V', '+3V3', 'VIN', 'VBUS_IN', 'VBUS_FUSED'].includes(String(a.value))) {
      await modAttr(a.primitiveId, { valueVisible: false }, `${tag} hide special Name @${a.x},${a.y}`); n++;
    }
  }
  return n;
}
async function moveCompSet(comp, nx, ny, opts = {}) {
  const old = compPos(comp);
  let r = null, e = null;
  const patch = { x: nx, y: ny }; if (opts.rotation !== undefined) patch.rotation = opts.rotation;
  try { r = await eda.sch_PrimitiveComponent.modify(String(comp.primitiveId), patch); } catch (er) { e = String(er).slice(0, 200); }
  await sleep(450);
  if (e || (r && r.ok === false)) { err('MOVE_COMP_FAILED', `${desOf(comp) || comp.componentType} (${old.x},${old.y})->(${nx},${ny}) ${e || JSON.stringify(r).slice(0, 160)}`); return false; }
  return true;
}

// ======================================================================
// P2
// ======================================================================
async function runP2() {
  // 1) center frames: c1 left in place (circuit-only bbox already centered within tolerance); c2 dy-160; c3 dy-140
  await shiftFrame({ x1: 330, y1: 20, x2: 550, y2: 760 }, 0, -160, 'P2c2');
  await shiftFrame({ x1: 580, y1: 20, x2: 1150, y2: 760 }, 0, -140, 'P2c3');
  if (out.errors.length) return;
  let st = await readState();
  const u3 = findCompByDes(st, 'U3'), c12 = findCompByDes(st, 'C12'), c7 = findCompByDes(st, 'C7');
  if (!u3 || !c12 || !c7) { err('P2_COMPS_MISSING', `${!!u3},${!!c12},${!!c7}`); return; }
  const pu3 = compPos(u3), pc12 = compPos(c12), pc7 = compPos(c7);
  if (!(near(pu3.x, 160) && near(pu3.y, 460) && near(pc12.x, 80) && near(pc12.y, 620) && near(pc7.x, 150) && near(pc7.y, 300))) err('P2_COMP_UNEXPECTED_POS', `U3=${pu3.x},${pu3.y} C12=${pc12.x},${pc12.y} C7=${pc7.x},${pc7.y}`);
  // identify groups to delete: old +3V3 wrap; old +5V U3/D1 group; old +5V C12 group; old GND C12; old U3.1 GND (moved up to free C12)
  const delG = new Set();
  for (const [gid, g] of Object.entries(st.sourceGroups)) {
    const nets = g.nets || [];
    if (nets.includes('+3V3') && lineHas(g, 210, 460, 225, 460)) delG.add(gid);
    if (nets.includes('+5V') && (lineHas(g, 85, 450, 100, 450) || lineHas(g, 45, 640, 80, 640))) delG.add(gid);
    if (nets.includes('GND') && g.lines.some((l) => near(l[0], 80) && near(l[2], 80) && Math.min(l[1], l[3]) <= 570.01 && Math.max(l[1], l[3]) >= 599.99)) delG.add(gid);
    if (nets.includes('GND') && lineHas(g, 45, 470, 100, 470)) delG.add(gid);
  }
  if (delG.size !== 5) err('P2_OLD_GROUPS_UNEXPECTED', `count=${delG.size} ${[...delG].join(',')}`);
  await deleteWires([...delG], 'P2 old 3V3/5V/C12 wires');
  const f3 = findFlag(st, '+3V3', 225, 460); const f5c = findFlag(st, '+5V', 45, 640); const fgc = findFlag(st, 'GND', 80, 570); const fg1 = findFlag(st, 'GND', 45, 470);
  const f5main = findFlag(st, '+5V', 185, 400);
  if (!f3 || !f5c || !fgc || !fg1 || !f5main) err('P2_FLAGS_MISSING', `${!!f3},${!!f5c},${!!fgc},${!!fg1},${!!f5main}`);
  await deleteComps([f3, f5c, fgc, fg1].filter(Boolean).map((f) => String(f.primitiveId)), 'P2 old flags');
  // move C12 from 80,620 to 50,430 (beside U3 VIN pin 100,450)
  const oldA12 = st.attrs.filter((a) => String(a.parentPrimitiveId) === String(c12.primitiveId));
  await moveCompSet(c12, 50, 430);
  await sleep(350);
  for (const a of oldA12) {
    if (a.key === 'Designator') await modAttr(a.primitiveId, { x: 65, y: 430, fontSize: null }, 'P2 C12.Designator');
    if (a.key === 'Name') await modAttr(a.primitiveId, { x: 65, y: 420, fontSize: null, valueVisible: true }, 'P2 C12.Name');
  }
  await sleep(500);
  // new local +3V3 Power flags (three isolated pin groups: U3.4, U3.2, C7.1) — original coordinates
  let gid;
  gid = await createWireGroup([[210, 460, 240, 460]], '+3V3', 'P2 U3.4 +3V3'); await createFlag('Power', '+3V3', 240, 460, 0, 'P2 U3.4 +3V3');
  gid = await createWireGroup([[55, 460, 100, 460]], '+3V3', 'P2 U3.2 +3V3'); await createFlag('Power', '+3V3', 55, 460, 0, 'P2 U3.2 +3V3');
  // C7.1 +3V3: route right/up around D1 (D1 body directly above at y370), flag at 190,350
  gid = await createWireGroup([[150, 320, 190, 320], [190, 320, 190, 350]], '+3V3', 'P2 C7.1 +3V3'); await createFlag('Power', '+3V3', 190, 350, 0, 'P2 C7.1 +3V3');
  // U3.1 GND: pin(100,470) -> x85 -> up to Ground @(85,500) rot180 (clears C12 at x50 and U3.2 +3V3 flag at x55..80)
  gid = await createWireGroup([[85, 470, 100, 470], [85, 470, 85, 500]], 'GND', 'P2 U3.1 GND'); await createFlag('Ground', 'GND', 85, 500, 180, 'P2 U3.1 GND');
  // C12 GND
  gid = await createWireGroup([[50, 380, 50, 410]], 'GND', 'P2 C12 GND'); await createFlag('Ground', 'GND', 50, 380, 0, 'P2 C12 GND');
  // +5V tree: C12.1(50,450) -> node75,450 -> U3.3(100,450); node75,450 -> 75,400 -> 185,400 (existing +5V flag) -> 185,370 -> D1.2(170,370)
  gid = await createWireGroup([[50, 450, 75, 450], [75, 450, 100, 450], [75, 400, 75, 450], [75, 400, 185, 400], [185, 370, 185, 400], [170, 370, 185, 370]], '+5V', 'P2 +5V tree');
  out.steps.push(`P2 new wires: U3.4=${gid || '?'}; C12 at 50,430`);
  await sleep(900);
  const nFont = await normalizeFonts(await readState());
  const nHide = await hideSpecialWireNames('P2');
  out.steps.push(`P2 fontSize ops=${nFont}, hidden special wire Names=${nHide}`);
  await sleep(900);
}

async function setGroupVisibleLabel(gid, text, x, y) {
  const s = await readState();
  const na = s.attrs.find((a) => String(a.parentPrimitiveId) === String(gid) && a.key === 'Name');
  if (!na) { err('GROUP_NAME_ATTR_MISSING', `${text} gid=${gid}`); return; }
  const patch = { x, y, valueVisible: true, fontSize: null };
  if (String(na.value) !== String(text)) patch.value = String(text);
  await modAttr(na.primitiveId, patch, `label ${text} @${x},${y}`);
}

// ======================================================================
// P3
// ======================================================================
async function runP3() {
  let st = await readState();
  const wantDel = []; // [ax,ay,bx,by,net|null,label]
  // crystal local stubs and cap grounds
  wantDel.push([165, 640, 225, 640, 'GND', 'C3 GND old']);
  wantDel.push([165, 500, 225, 500, 'GND', 'C4 GND old']);
  wantDel.push([70, 570, 130, 570, 'XTAL1', 'XTAL1 Y1 old']);
  wantDel.push([75, 640, 135, 640, 'XTAL1', 'XTAL1 C3 old']);
  wantDel.push([170, 570, 230, 570, 'XTAL2', 'XTAL2 Y1 old']);
  wantDel.push([75, 500, 135, 500, 'XTAL2', 'XTAL2 C4 old']);
  // U1 special nets old groups
  wantDel.push([440, 645, 560, 645, '+5V', 'C8-U1.4 +5V old']);
  wantDel.push([500, 625, 560, 625, '+5V', 'U1.6 +5V old']);
  wantDel.push([500, 655, 560, 655, 'GND', 'U1.3 GND old']);
  wantDel.push([500, 635, 560, 635, 'GND', 'U1.5 GND old']);
  wantDel.push([900, 535, 1000, 535, '+5V', 'U1.18 +5V old']);
  wantDel.push([900, 565, 960, 565, 'GND', 'U1.21 GND old']);
  // J2 special stubs
  wantDel.push([370, 255, 430, 255, '+5V', 'J2.2 +5V old']);
  wantDel.push([370, 225, 430, 225, '+5V', 'J2.5 +5V old']);
  wantDel.push([370, 235, 430, 235, '+3V3', 'J2.4 +3V3 old']);
  wantDel.push([370, 195, 430, 195, 'VIN', 'J2.8 VIN old']);
  wantDel.push([370, 215, 430, 215, 'GND', 'J2.6 GND old']);
  wantDel.push([370, 205, 430, 205, 'GND', 'J2.7 GND old']);
  // J5.7 GND, J6 power/ground
  wantDel.push([710, 215, 770, 215, 'GND', 'J5.7 GND old']);
  wantDel.push([600, 110, 660, 110, '+5V', 'J6.2 +5V old']);
  wantDel.push([600, 90, 660, 90, 'GND', 'J6.6 GND old']);
  // old R10/R11 wires
  wantDel.push([830, 120, 860, 120, 'A4', 'R10 old A4 stub']);
  wantDel.push([830, 80, 860, 80, 'A5', 'R11 old A5 stub']);
  wantDel.push([900, 120, 940, 120, '+5V', 'R10/R11 old +5V bus']);
  wantDel.push([960, 215, 1000, 215, 'A4', 'J7 old A4 stub']);
  wantDel.push([960, 225, 1000, 225, 'A5', 'J7 old A5 stub']);
  const delSet = new Set();
  for (const [ax, ay, bx, by, net, label] of wantDel) {
    let hits = 0;
    for (const [gid, g] of Object.entries(st.sourceGroups)) {
      if ((g.nets || []).includes(net) && lineHas(g, ax, ay, bx, by)) { delSet.add(gid); hits++; }
    }
    if (hits !== 1) err('P3_OLD_GROUP_MATCH', `${label} hits=${hits}`);
  }
  if (delSet.size !== wantDel.length) out.steps.push(`P3 old group match: ${delSet.size}/${wantDel.length}`);
  await deleteWires([...delSet], 'P3 old groups');
  // delete old R10/R11 +5V flag at (940,120)
  const oldR5 = findFlag(st, '+5V', 940, 120);
  if (!oldR5) err('P3_OLD_R5_FLAG_MISSING', '+5V@940,120');
  else await deleteComps([String(oldR5.primitiveId)], 'P3 old R10/R11 +5V flag');
  await sleep(500);

  // ---- crystal local shared trees + GND flags ----
  let g;
  g = await createWireGroup([[100, 570, 100, 600], [100, 600, 100, 640], [100, 640, 135, 640], [100, 570, 130, 570], [65, 600, 100, 600]], 'XTAL1', 'P3 XTAL1 local');
  if (g) await setGroupVisibleLabel(g, 'XTAL1', 65, 600);
  // XTAL2 goes around the right of C4's GND flag (x245 > wire end225 / flag+text ~232), then below at y460 to x100, up to C4.1 y500
  g = await createWireGroup([[170, 570, 245, 570], [245, 460, 245, 570], [100, 460, 245, 460], [100, 460, 100, 485], [100, 485, 100, 500], [100, 500, 135, 500], [65, 485, 100, 485]], 'XTAL2', 'P3 XTAL2 local');
  if (g) await setGroupVisibleLabel(g, 'XTAL2', 65, 485);
  await createWireGroup([[165, 640, 225, 640]], 'GND', 'P3 C3 GND'); await createFlag('Ground', 'GND', 225, 640, 0, 'P3 C3 GND');
  await createWireGroup([[165, 500, 225, 500]], 'GND', 'P3 C4 GND'); await createFlag('Ground', 'GND', 225, 500, 0, 'P3 C4 GND');
  out.steps.push('P3 crystal local trees created');

  // ---- U1 left/right special nets ----
  // C8.1(440,645) — U1.4(560,645) direct y645 wire; Power +5V at C8.1 side (410,645) rot0 (left of C8 body/labels; no vertical crossing)
  await createWireGroup([[410, 645, 440, 645], [440, 645, 560, 645]], '+5V', 'P3 C8-U1.4 +5V');
  await createFlag('Power', '+5V', 410, 645, 0, 'P3 C8-U1.4 +5V');
  // U1.6(560,625) -> x475 -> down to Power +5V @(475,595) rot180 (x475 > C8 symbol right edge ~452, < 500; stops at y625 above GND5 y635)
  await createWireGroup([[475, 625, 560, 625], [475, 595, 475, 625]], '+5V', 'P3 U1.6 +5V');
  await createFlag('Power', '+5V', 475, 595, 180, 'P3 U1.6 +5V');
  // U1.3 GND(560,655) straight left to Ground @(450,655) rot180 (body up; x450 left of x500 signal labels)
  await createWireGroup([[450, 655, 560, 655]], 'GND', 'P3 U1.3 GND');
  await createFlag('Ground', 'GND', 450, 655, 180, 'P3 U1.3 GND');
  // U1.5 GND(560,635) straight left to Ground @(460,635) rot0 (x460 just right of C8 symbol plates ~x428..452; body down clears +5V y625 starting x475)
  await createWireGroup([[460, 635, 560, 635]], 'GND', 'P3 U1.5 GND');
  await createFlag('Ground', 'GND', 460, 635, 0, 'P3 U1.5 GND');
  // U1.18 AVCC(900,535) -> node(970,535) -> C9.1(1000,535), branch down to Power +5V @(970,505) rot180; x970 > D13 stub end x960 so no crossing
  await createWireGroup([[900, 535, 970, 535], [970, 535, 1000, 535], [970, 505, 970, 535]], '+5V', 'P3 U1.18 +5V');
  await createFlag('Power', '+5V', 970, 505, 180, 'P3 U1.18 +5V');
  // U1.21 GND(900,565) -> Ground @(980,565) rot180 body up: clear of AREF y555 below and right-side signal stubs ending x960
  await createWireGroup([[900, 565, 980, 565]], 'GND', 'P3 U1.21 GND');
  await createFlag('Ground', 'GND', 980, 565, 180, 'P3 U1.21 GND');
  out.steps.push('P3 U1 special-net flags/trees created');

  // ---- J2 special nets ----
  await createWireGroup([[350, 255, 430, 255]], '+5V', 'P3 J2.2 +5V'); await createFlag('Power', '+5V', 350, 255, 0, 'P3 J2.2 +5V');
  await createWireGroup([[350, 225, 430, 225]], '+5V', 'P3 J2.5 +5V'); await createFlag('Power', '+5V', 350, 225, 180, 'P3 J2.5 +5V');
  await createWireGroup([[330, 235, 430, 235]], '+3V3', 'P3 J2.4 +3V3'); await createFlag('Power', '+3V3', 330, 235, 0, 'P3 J2.4 +3V3');
  await createWireGroup([[370, 215, 430, 215], [370, 205, 430, 205], [370, 205, 370, 215], [370, 180, 370, 205]], 'GND', 'P3 J2.6/7 GND tree'); await createFlag('Ground', 'GND', 370, 180, 0, 'P3 J2.6/7 GND');
  await createWireGroup([[410, 170, 410, 195], [410, 195, 430, 195]], 'VIN', 'P3 J2.8 VIN'); await createFlag('Power', 'VIN', 410, 170, 180, 'P3 J2.8 VIN');
  out.steps.push('P3 J2 special-net flags/tree created');

  // ---- J5.7 GND ----
  await createWireGroup([[700, 215, 770, 215]], 'GND', 'P3 J5.7 GND'); await createFlag('Ground', 'GND', 700, 215, 0, 'P3 J5.7 GND');
  // ---- J6 +5V / GND ----
  await createWireGroup([[600, 110, 700, 110]], '+5V', 'P3 J6.2 +5V'); await createFlag('Power', '+5V', 700, 110, 0, 'P3 J6.2 +5V');
  await createWireGroup([[600, 90, 700, 90]], 'GND', 'P3 J6.6 GND'); await createFlag('Ground', 'GND', 700, 90, 0, 'P3 J6.6 GND');
  out.steps.push('P3 J5/J6 special-net flags created');

  // ---- R10/R11 to J7 OLED cluster, rotation180 preserves pin1=signal(A4/A5), pin2=+5V ----
  st = await readState();
  const r10 = findCompByDes(st, 'R10'), r11 = findCompByDes(st, 'R11');
  if (!r10 || !r11) { err('P3_R10_R11_MISSING', 'R10/R11'); return; }
  const oldA10 = st.attrs.filter((a) => String(a.parentPrimitiveId) === String(r10.primitiveId));
  const oldA11 = st.attrs.filter((a) => String(a.parentPrimitiveId) === String(r11.primitiveId));
  await moveCompSet(r10, 915, 185, { rotation: 180 });
  await moveCompSet(r11, 915, 225, { rotation: 180 });
  await sleep(500);
  for (const a of oldA10) {
    if (a.key === 'Designator') await modAttr(a.primitiveId, { x: 905, y: 190, fontSize: null }, 'P3 R10.Designator');
    if (a.key === 'Name') await modAttr(a.primitiveId, { x: 905, y: 170, fontSize: null, valueVisible: true }, 'P3 R10.Name');
  }
  for (const a of oldA11) {
    if (a.key === 'Designator') await modAttr(a.primitiveId, { x: 905, y: 230, fontSize: null }, 'P3 R11.Designator');
    if (a.key === 'Name') await modAttr(a.primitiveId, { x: 905, y: 210, fontSize: null, valueVisible: true }, 'P3 R11.Name');
  }
  await sleep(500);
  g = await createWireGroup([[935, 185, 950, 185], [950, 185, 950, 215], [950, 215, 1000, 215]], 'A4', 'P3 A4 R10-J7');
  if (g) await setGroupVisibleLabel(g, 'A4', 970, 215);
  g = await createWireGroup([[935, 225, 1000, 225]], 'A5', 'P3 A5 R11-J7');
  if (g) await setGroupVisibleLabel(g, 'A5', 970, 225);
  await createWireGroup([[850, 205, 880, 205], [880, 185, 880, 205], [880, 205, 880, 225], [880, 185, 895, 185], [880, 225, 895, 225]], '+5V', 'P3 R10/R11 +5V bus');
  await createFlag('Power', '+5V', 850, 205, 0, 'P3 R10/R11 +5V');
  out.steps.push('P3 R10/R11 moved to 915,185/915,225 rot180 and wired directly to J7 + local +5V flag');
  await sleep(1000);
  const nh = await hideSpecialWireNames('P3');
  const nf = await normalizeFonts(await readState());
  out.steps.push(`P3 hidden special wire Names=${nh}, fontSize ops=${nf}`);
  await sleep(900);
}

// ======================================================================
try {
  await activate();
  const st0 = await readState();
  out.before = { comps: st0.cs.length, wires: st0.ws.length, groups: Object.keys(st0.sourceGroups).length, attrs: st0.attrs.length };
  const P = PAGES[TAG];
  if (!args.force && (st0.cs.length !== P.baseComps || st0.ws.length !== P.baseWires)) {
    err('UNEXPECTED_BASELINE_COUNTS', `${TAG} comps=${st0.cs.length}/${P.baseComps} wires=${st0.ws.length}/${P.baseWires}`);
  }
  if (!out.errors.length) {
    if (TAG === 'P1') await runP1();
    else if (TAG === 'P2') await runP2();
    else if (TAG === 'P3') await runP3();
    else err('NOT_IMPLEMENTED', TAG);
  }
  await sleep(800);
  const stEnd = await readState();
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => [{ rule: 'DRC_THROW', detail: String(e) }]);
  out.after = { comps: stEnd.cs.length, wires: stEnd.ws.length, groups: Object.keys(stEnd.sourceGroups).length, attrs: stEnd.attrs.length };
  out.drc = Array.isArray(drc) ? drc.map((e) => ({ type: e.type, rule: e.rule, prims: (e.primitives || []).map((p) => p.name || p) })) : String(drc).slice(0, 200);
  if (out.errors.length === 0) {
    out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 160));
    if (out.save !== true) err('SAVE_FAILED', out.save);
  } else out.save = 'SKIPPED_DUE_TO_ERRORS';
  out.ok = out.errors.length === 0 && out.save === true;
} catch (e) { out.fatal = String((e && e.stack) || e).slice(0, 1200); out.ok = false; }
return out;
