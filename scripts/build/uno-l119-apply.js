/**
 * uno-l119-apply.js — L-119 走线顺序规范整改：同网局部支路“标识 → 电容 → 目标引脚”
 * args: { page: 'P1'|'P2'|'P3' }；projectId 省略=当前工程；若传必须等于当前工程 UUID。
 * 基线为 L-118 终态（P1 37/40, P2 28/19, P3 47/84 comps/wires）。先在 headless 副本验证再对 live 执行。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const TAG = String(args.page || '');
const PAGES = {
  P1: { uuid: '1ea7c759aced6d86', baseComps: 37, baseWires: 40 },
  P2: { uuid: '0603b73e03590200', baseComps: 28, baseWires: 19 },
  P3: { uuid: '602cb164be67eaef', baseComps: 47, baseWires: 84 },
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const near = (a, b, eps = 0.01) => Math.abs(Number(a) - Number(b)) <= eps;
const out = { tag: 'uno-l119-apply', page: TAG, ts: new Date().toISOString(), errors: [], steps: [] };
const err = (code, detail) => out.errors.push({ code, detail: String(detail).slice(0, 500) });
const step = (s) => out.steps.push(s);
const desOf = (c) => { try { return c.getState_Designator(); } catch (e) { return null; } };
const compPos = (c) => ({ x: Number(c.getState_X ? c.getState_X() : c.x), y: Number(c.getState_Y ? c.getState_Y() : c.y) });
const compNet = (c, attrs) => { const a = (attrs || []).find((x) => String(x.parentPrimitiveId) === String(c.primitiveId) && x.key === 'Global Net Name'); return a ? String(a.value) : String(c.net || ''); };
function parseSource(src) { const groups = {}; for (const ln of String(src || '').split(/\r?\n/)) { const p = ln.indexOf('||'); if (p < 0) continue; let h, b; try { h = JSON.parse(ln.slice(0, p).trim()); b = JSON.parse(ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim()); } catch (e) { continue; } if (h.type === 'LINE' && b && b.lineGroup) { const g = String(b.lineGroup); (groups[g] = groups[g] || { lines: [], nets: [] }).lines.push([Number(b.startX), -Number(b.startY), Number(b.endX), -Number(b.endY)]); } if (h.type === 'ATTR' && b && b.key === 'NET' && b.parentId) { const g = String(b.parentId); (groups[g] = groups[g] || { lines: [], nets: [] }).nets.push(String(b.value)); } } return groups; }
function lineHas(g, ax, ay, bx, by) { return (g.lines || []).some((l) => (near(l[0], ax) && near(l[1], ay) && near(l[2], bx) && near(l[3], by)) || (near(l[0], bx) && near(l[1], by) && near(l[2], ax) && near(l[3], ay))); }
async function readState() {
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || []; const ws = (await eda.sch_PrimitiveWire.getAll()) || []; const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  let src = ''; try { src = await eda.sys_FileManager.getDocumentSource('active'); } catch (e) {}
  const pins = {}; for (const c of cs) { try { pins[String(c.primitiveId)] = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) || []; } catch (e) { pins[String(c.primitiveId)] = []; } }
  return { cs, ws, attrs, sourceGroups: parseSource(src), pins };
}
async function modAttr(id, patch, label) { let r = null, e = null; try { r = await eda.sch_PrimitiveAttribute.modify(id, patch); } catch (er) { e = String(er).slice(0, 200); } await sleep(90); if (e || (r && r.ok === false)) { err('ATTR_MODIFY_FAILED', `${label || ''} id=${id} ${e || JSON.stringify(r).slice(0, 160)}`); return false; } return true; }
async function deleteWires(ids, label) { if (!ids.length) return true; let r = null, e = null; try { r = await eda.sch_PrimitiveWire.delete(ids.map(String)); } catch (er) { e = String(er).slice(0, 200); } await sleep(700); if (e || (r && r.ok === false)) { err('DELETE_WIRES_FAILED', `${label} ${e || JSON.stringify(r).slice(0, 160)}`); return false; } return true; }
async function deleteComps(ids, label) { if (!ids.length) return true; let r = null, e = null; try { r = await eda.sch_PrimitiveComponent.delete(ids.map(String)); } catch (er) { e = String(er).slice(0, 200); } await sleep(600); if (e || (r && r.ok === false)) { err('DELETE_COMPS_FAILED', `${label} ${e || JSON.stringify(r).slice(0, 160)}`); return false; } return true; }
function orderSegsBFS(lines) { if (!lines.length) return null; const key = (p) => `${Math.round(p[0] * 100)},${Math.round(p[1] * 100)}`; const used = new Array(lines.length).fill(false); const nodes = new Set([key([lines[0][0], lines[0][1]]), key([lines[0][2], lines[0][3]])]); const outSegs = [lines[0]]; used[0] = true; let guard = 0; while (outSegs.length < lines.length && guard++ < lines.length * lines.length + 10) { let added = false; for (let i = 0; i < lines.length; i++) { if (used[i]) continue; const l = lines[i]; if (nodes.has(key([l[0], l[1]])) || nodes.has(key([l[2], l[3]]))) { used[i] = true; outSegs.push(l); nodes.add(key([l[0], l[1]])); nodes.add(key([l[2], l[3]])); added = true; } } if (!added) break; } return outSegs.length === lines.length ? outSegs : null; }
async function createWireGroup(lines, net, label) { const ord = orderSegsBFS(lines); if (!ord) { err('GROUP_NOT_CONNECTED', label); return null; } const ids = []; for (let i = 0; i < ord.length; i++) { let r = null, e = null; try { r = i === 0 ? await eda.sch_PrimitiveWire.create([ord[i]], net) : await eda.sch_PrimitiveWire.create([ord[i]]); } catch (er) { e = String(er).slice(0, 200); } const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null; if (e || !id) { err('CREATE_WIRE_FAILED', `${label}#${i} ${e || JSON.stringify(r).slice(0, 160)}`); return null; } ids.push(id); await sleep(210); } if (ids.some((id) => id !== ids[0])) err('SPLIT_WIRE_GROUP', `${label} ids=${JSON.stringify(ids)}`); return ids[0]; }
async function createFlag(type, net, x, y, rot, label) { let r = null, e = null; try { r = await eda.sch_PrimitiveComponent.createNetFlag(type, net, x, y, rot, false); } catch (er) { e = String(er).slice(0, 200); } await sleep(500); if (e || !(r && r.primitiveId)) { err('CREATE_FLAG_FAILED', `${label} ${e || JSON.stringify(r).slice(0, 160)}`); return null; } const st = await readState(); const fc = st.cs.find((c) => c.componentType === 'netflag' && compNet(c, st.attrs) === net && near(compPos(c).x, x) && near(compPos(c).y, y)); if (!fc) { err('FLAG_NOT_FOUND_AFTER_CREATE', `${label} ${net}@${x},${y}`); return null; } const na = st.attrs.find((a) => String(a.parentPrimitiveId) === String(fc.primitiveId) && a.key === 'Name'); if (na && na.valueVisible !== true) await modAttr(na.primitiveId, { valueVisible: true }, `flagName ${net}@${x},${y}`); return String(fc.primitiveId); }
const findCompByDes = (st, des) => st.cs.find((c) => desOf(c) === des);
const findFlag = (st, net, x, y) => st.cs.find((c) => c.componentType === 'netflag' && compNet(c, st.attrs) === net && near(compPos(c).x, x) && near(compPos(c).y, y));
function pinOf(st, comp, n) { const arr = st.pins[String(comp.primitiveId)] || []; const p = arr.find((q) => String(q.n != null ? q.n : (q.pinNumber != null ? q.pinNumber : q.number)) === String(n)); return p ? { x: Number(p.x), y: Number(p.y) } : null; }
function groupKeyByPred(st, pred) { const hits = []; for (const [gid, g] of Object.entries(st.sourceGroups)) if (pred(gid, g)) hits.push(gid); return hits; }
async function setGroupLabel(gid, text, x, y) { const s = await readState(); const na = s.attrs.find((a) => String(a.parentPrimitiveId) === String(gid) && a.key === 'Name'); if (!na) { err('GROUP_NAME_ATTR_MISSING', `${text} gid=${gid}`); return; } const patch = { x, y, valueVisible: true, fontSize: null }; if (String(na.value) !== String(text)) patch.value = String(text); await modAttr(na.primitiveId, patch, `label ${text} @${x},${y}`); }
async function hideSpecialWireNames(tag) { const st = await readState(); const wireIds = new Set(st.ws.map((w) => String(w.primitiveId))); let n = 0; for (const a of st.attrs) { if (a.key === 'Name' && wireIds.has(String(a.parentPrimitiveId)) && a.valueVisible === true && ['GND', '+5V', '+3V3', 'VIN', 'VBUS_IN', 'VBUS_FUSED'].includes(String(a.value))) { await modAttr(a.primitiveId, { valueVisible: false }, `${tag} hide special Name`); n++; } } return n; }
async function moveCompSet(comp, nx, ny, opts = {}) { let r = null, e = null; const patch = { x: nx, y: ny }; if (opts.rotation !== undefined) patch.rotation = opts.rotation; try { r = await eda.sch_PrimitiveComponent.modify(String(comp.primitiveId), patch); } catch (er) { e = String(er).slice(0, 200); } await sleep(500); if (e || (r && r.ok === false)) { err('MOVE_COMP_FAILED', `${desOf(comp) || comp.componentType} -> (${nx},${ny}) ${e || JSON.stringify(r).slice(0, 160)}`); return false; } return true; }
// Shift one frame's circuit (real comps + their attrs + wire groups + netflags) by dx,dy. Netflags are recreated because
// sch_PrimitiveComponent.modify refuses netflag objects; wires are deleted/recreated to keep coordinates consistent.
async function shiftClusterInFrame(frame, dx, dy, tag) {
  const st = await readState();
  const inside = (x, y) => x >= frame.x1 - 0.01 && x <= frame.x2 + 0.01 && y >= frame.y1 - 0.01 && y <= frame.y2 + 0.01;
  const real = [], flagCs = [], oldGroups = [];
  for (const c of st.cs) { const p = compPos(c); if (!inside(p.x, p.y)) continue; if (c.componentType === 'netflag') flagCs.push({ c, net: compNet(c, st.attrs), x: p.x, y: p.y, rot: Number(c.getState_Rotation ? c.getState_Rotation() : 0) }); else { const des = desOf(c); if (des) real.push({ c, des, x: p.x, y: p.y }); } }
  for (const [gid, g] of Object.entries(st.sourceGroups)) { const pts = [...g.lines.flatMap((l) => [[l[0], l[1]], [l[2], l[3]]])]; if (pts.length && pts.every(([x, y]) => inside(x, y))) oldGroups.push({ gid, lines: g.lines, net: (g.nets || [])[0] || '' }); }
  if (real.length !== 4 || flagCs.length !== 7 || oldGroups.length !== 7) { err('SHIFT_UNEXPECTED_CONTENT', `${tag} real=${real.length} flags=${flagCs.length} groups=${oldGroups.length}`); return false; }
  await deleteWires(oldGroups.map((g) => g.gid), `${tag} shift wires`);
  await deleteComps(flagCs.map((f) => String(f.c.primitiveId)), `${tag} shift flags`);
  for (const r of real) {
    if (!(await moveCompSet(r.c, r.x + dx, r.y + dy))) return false;
    for (const a of st.attrs.filter((a) => String(a.parentPrimitiveId) === String(r.c.primitiveId))) {
      if (a.x != null && a.y != null) await modAttr(a.primitiveId, { x: Number(a.x) + dx, y: Number(a.y) + dy }, `${tag} ${r.des}.${a.key} shift`);
    }
  }
  await sleep(500);
  for (const g of oldGroups) {
    const shifted = g.lines.map((l) => [l[0] + dx, l[1] + dy, l[2] + dx, l[3] + dy]);
    await createWireGroup(shifted, g.net, `${tag} shift wire ${g.gid}`);
  }
  for (const f of flagCs) { const type = f.net === 'GND' ? 'Ground' : 'Power'; await createFlag(type, f.net, f.x + dx, f.y + dy, f.rot, `${tag} shift flag ${f.net}`); }
  await sleep(700);
  return true;
}

async function runP1() {
  let st = await readState();
  const c10 = findCompByDes(st, 'C10'), f1 = findCompByDes(st, 'F1'), c1 = findCompByDes(st, 'C1');
  if (!c10 || !f1 || !c1) { err('P1_COMPS_MISSING', `${!!c10},${!!f1},${!!c1}`); return; }
  const p10 = compPos(c10), pf1 = compPos(f1), pc1 = compPos(c1);
  if (!(near(p10.x, 110) && near(p10.y, 540) && near(pf1.x, 200) && near(pf1.y, 560) && near(pc1.x, 665) && near(pc1.y, 275))) err('P1_UNEXPECTED_POS', `C10=${p10.x},${p10.y} F1=${pf1.x},${pf1.y} C1=${pc1.x},${pc1.y}`);
  // C10/VBUS_IN: old group has flag(150,560) between C10.1(110) and F1.1(180); move flag to outer left (75,560) => flag — C10 — F1.1
  const delV = groupKeyByPred(st, (gid, g) => (g.nets || []).includes('VBUS_IN') && (lineHas(g, 150, 560, 180, 560) || lineHas(g, 110, 560, 150, 560)));
  if (delV.length !== 1) err('P1_VBUSIN_GROUP_UNEXPECTED', `count=${delV.length}`);
  await deleteWires(delV, 'P1 old VBUS_IN group');
  const fOldV = findFlag(st, 'VBUS_IN', 150, 560); if (!fOldV) err('P1_OLD_VBUSIN_FLAG_MISSING', 'VBUS_IN@150,560'); else await deleteComps([String(fOldV.primitiveId)], 'P1 old VBUS_IN flag');
  await createWireGroup([[75, 560, 110, 560], [110, 560, 180, 560]], 'VBUS_IN', 'P1 VBUS_IN flag-C10-F1 rail');
  await createFlag('Power', 'VBUS_IN', 75, 560, 0, 'P1 VBUS_IN outer-left flag');
  // C1/CH_V3: old label(760,295) sat between C1.1(665,295) and U2.4(790,295); move label to outer-left branch (640,295)->(640,320) => label — C1 — U2.4
  const delCh = groupKeyByPred(st, (gid, g) => (g.nets || []).includes('CH_V3') && lineHas(g, 665, 295, 790, 295));
  if (delCh.length !== 1) err('P1_CHV3_GROUP_UNEXPECTED', `count=${delCh.length}`);
  await deleteWires(delCh, 'P1 old CH_V3 group');
  let g = await createWireGroup([[640, 295, 665, 295], [665, 295, 790, 295], [640, 295, 640, 320]], 'CH_V3', 'P1 CH_V3 label-C1-U2 rail');
  if (g) await setGroupLabel(g, 'CH_V3', 640, 320);
  const nH = await hideSpecialWireNames('P1');
  step(`P1: VBUS_IN flag→(75,560), rail [75→110→180] = Flag—C10.1—F1.1; CH_V3 label→(640,320) via branch [640,295→640,320], rail [640→665→790] = Label—C1.1—U2.4; hiddenNames=${nH}`);
  await sleep(900);
}

async function runP2() {
  let st = await readState();
  const c7 = findCompByDes(st, 'C7'), c12 = findCompByDes(st, 'C12'), u3 = findCompByDes(st, 'U3');
  if (!c7 || !c12 || !u3) { err('P2_COMPS_MISSING', `${!!c7},${!!c12},${!!u3}`); return; }
  const p7 = compPos(c7), p12 = compPos(c12), pu3 = compPos(u3);
  if (!(near(p7.x, 150) && near(p7.y, 300) && near(p12.x, 50) && near(p12.y, 430) && near(pu3.x, 160) && near(pu3.y, 460))) err('P2_UNEXPECTED_POS', `C7=${p7.x},${p7.y} C12=${p12.x},${p12.y} U3=${pu3.x},${pu3.y}`);
  // C7/+3V3: old flag(240,460) sat outside U3.4(210,460), with C7.1(150,320) further away via (210,320); move flag to outer-left (120,320) => +3V3 — C7.1 — ... — U3.4
  const del7 = groupKeyByPred(st, (gid, g) => (g.nets || []).includes('+3V3') && (lineHas(g, 150, 320, 210, 320) || lineHas(g, 210, 460, 240, 460)));
  if (del7.length !== 1) err('P2_C7_GROUP_UNEXPECTED', `count=${del7.length}`);
  await deleteWires(del7, 'P2 old C7/U3.4 +3V3 group');
  const fOld7 = findFlag(st, '+3V3', 240, 460); if (!fOld7) err('P2_OLD_U34_FLAG_MISSING', '+3V3@240,460'); else await deleteComps([String(fOld7.primitiveId)], 'P2 old +3V3 flag');
  await createWireGroup([[120, 320, 150, 320], [150, 320, 210, 320], [210, 320, 210, 460]], '+3V3', 'P2 +3V3 flag-C7-U3.4 rail');
  await createFlag('Power', '+3V3', 120, 320, 0, 'P2 +3V3 outer-left flag');
  // C12/+5V: old flag(185,400) route reached junction(75,450) between C12.1(50,450) and U3.3(100,450); move flag to outer-left of C12.1 via (35,480)->(35,450)->(50,450) => +5V — C12.1 — U3.3 (and D1.2).
  // (Placing it directly above C12 at (50,480) collides with U3.2's local +3V3 flag at (55,460); x35 route keeps visual clearance.)
  const del12 = groupKeyByPred(st, (gid, g) => (g.nets || []).includes('+5V') && (lineHas(g, 50, 450, 75, 450) || lineHas(g, 185, 400, 75, 400)));
  if (del12.length !== 1) err('P2_C12_GROUP_UNEXPECTED', `count=${del12.length}`);
  await deleteWires(del12, 'P2 old +5V group');
  const fOld12 = findFlag(st, '+5V', 185, 400); if (!fOld12) err('P2_OLD_5V_FLAG_MISSING', '+5V@185,400'); else await deleteComps([String(fOld12.primitiveId)], 'P2 old +5V flag');
  await createWireGroup([[35, 450, 35, 480], [35, 450, 50, 450], [50, 450, 75, 450], [75, 450, 100, 450], [75, 400, 75, 450], [75, 400, 185, 400], [185, 370, 185, 400], [170, 370, 185, 370]], '+5V', 'P2 +5V flag-C12-U3.3/D1.2 tree');
  await createFlag('Power', '+5V', 35, 480, 0, 'P2 +5V outer-left-of-C12 flag');
  // L-119 center rule: moving both outer flags left widened the circuit bbox to [35..210] in frame [20..300] (dx=-37.5 > 28 tolerance).
  // Shift the whole P2 c1 circuit +30 x (all 4 real comps, 7 flags, 7 wire groups) -> bbox [65..240], center 152.5 vs 160 (dx=-7.5) within tolerance.
  const shifted = await shiftClusterInFrame({ x1: 20, y1: 20, x2: 300, y2: 760 }, 30, 0, 'P2c1');
  if (!shifted) return;
  const nH = await hideSpecialWireNames('P2');
  step(`P2: +3V3 flag→(120,320): Flag—C7.1(150,320)—(210,320)—(210,460) U3.4; +5V flag→(35,480) via (35,450): Flag—C12.1(50,450)—(75,450)—U3.3(100,450), D1.2 branch via (75,400)-(185,400)-(185,370); then whole c1 circuit shifted +30 x (all coords +30) for frame centering; hiddenNames=${nH}`);
  await sleep(900);
}

async function runP3() {
  let st = await readState();
  const c2 = findCompByDes(st, 'C2'), c3 = findCompByDes(st, 'C3'), c4 = findCompByDes(st, 'C4'), c9 = findCompByDes(st, 'C9');
  if (!c2 || !c3 || !c4 || !c9) { err('P3_COMPS_MISSING', `${!!c2},${!!c3},${!!c4},${!!c9}`); return; }
  const p2 = compPos(c2), p3 = compPos(c3), p4 = compPos(c4), p9 = compPos(c9);
  if (!(near(p2.x, 1050) && near(p2.y, 535) && near(p3.x, 80) && near(p3.y, 555) && near(p4.x, 215) && near(p4.y, 555) && near(p9.x, 1000) && near(p9.y, 515))) err('P3_UNEXPECTED_POS', `C2=${p2.x},${p2.y} C3=${p3.x},${p3.y} C4=${p4.x},${p4.y} C9=${p9.x},${p9.y}`);
  // XTAL1: old label node(115,570) sat between C3.1(80,570) and Y1.1(130,570); move label branch to outer-left (55,570)->(55,600): Label—C3—Y1.1
  const delX1 = groupKeyByPred(st, (gid, g) => (g.nets || []).includes('XTAL1') && Math.max(...g.lines.flatMap((l) => [l[0], l[2]])) <= 200 && g.lines.some((l) => Math.max(l[0], l[2]) >= 129));
  if (delX1.length !== 1) err('P3_XTAL1_GROUP_UNEXPECTED', `count=${delX1.length} ${delX1.join(',')}`);
  await deleteWires(delX1, 'P3 old XTAL1 group');
  let g = await createWireGroup([[55, 570, 80, 570], [80, 570, 130, 570], [55, 570, 55, 600]], 'XTAL1', 'P3 XTAL1 outer-label-C3-Y1.1');
  if (g) await setGroupLabel(g, 'XTAL1', 55, 600);
  // XTAL2: old label node(195,570) sat between Y1.2(170,570) and C4.1(215,570); move label branch to outer-right (230,570)->(230,600): Y1.2—C4—Label
  const delX2 = groupKeyByPred(st, (gid, g) => (g.nets || []).includes('XTAL2') && Math.max(...g.lines.flatMap((l) => [l[0], l[2]])) <= 250 && g.lines.some((l) => Math.min(l[0], l[2]) <= 171));
  if (delX2.length !== 1) err('P3_XTAL2_GROUP_UNEXPECTED', `count=${delX2.length} ${delX2.join(',')}`);
  await deleteWires(delX2, 'P3 old XTAL2 group');
  g = await createWireGroup([[170, 570, 215, 570], [215, 570, 230, 570], [230, 570, 230, 600]], 'XTAL2', 'P3 XTAL2 Y1.2-C4-outer-label');
  if (g) await setGroupLabel(g, 'XTAL2', 230, 600);
  // C9/+5V: old flag(970,505) attached at junction(970,535) between U1.18(900,535) and C9.1(1000,535). Move C9 left to x970 and +5V flag to outer-right stub (1015,515): U1.18—C9—Flag
  const a9 = st.attrs.filter((a) => String(a.parentPrimitiveId) === String(c9.primitiveId));
  if (!(await moveCompSet(c9, 970, 515))) return;
  for (const a of a9) {
    if (a.key === 'Designator') await modAttr(a.primitiveId, { x: 986, y: 512, fontSize: null, valueVisible: true }, 'C9.Designator');
    if (a.key === 'Name') await modAttr(a.primitiveId, { x: 986, y: 470, fontSize: null, valueVisible: true }, 'C9.Name');
  }
  const delG9 = groupKeyByPred(st, (gid, g2) => (g2.nets || []).includes('GND') && (lineHas(g2, 1000, 465, 1000, 495) || lineHas(g2, 1000, 465, 1000, 515)));
  if (delG9.length !== 1) err('P3_C9_GND_GROUP_UNEXPECTED', `count=${delG9.length}`);
  await deleteWires(delG9, 'P3 old C9 GND group');
  const fOldG9 = findFlag(st, 'GND', 1000, 465); if (!fOldG9) err('P3_OLD_C9_GND_FLAG_MISSING', 'GND@1000,465'); else await deleteComps([String(fOldG9.primitiveId)], 'P3 old C9 GND flag');
  const delP9 = groupKeyByPred(st, (gid, g2) => (g2.nets || []).includes('+5V') && (lineHas(g2, 900, 535, 970, 535) || lineHas(g2, 970, 535, 1000, 535)));
  if (delP9.length !== 1) err('P3_C9_5V_GROUP_UNEXPECTED', `count=${delP9.length}`);
  await deleteWires(delP9, 'P3 old C9 +5V group');
  const fOldP9 = findFlag(st, '+5V', 970, 505); if (!fOldP9) err('P3_OLD_U1_5V_FLAG_MISSING', '+5V@970,505'); else await deleteComps([String(fOldP9.primitiveId)], 'P3 old C9 +5V flag');
  st = await readState(); const c9b = findCompByDes(st, 'C9'); const q1 = pinOf(st, c9b, '1'), q2 = pinOf(st, c9b, '2');
  if (!q1 || !q2 || !(near(q1.x, 970) && near(q1.y, 535) && near(q2.x, 970) && near(q2.y, 495))) err('P3_C9_PINS_UNEXPECTED', JSON.stringify({ q1, q2 }));
  await createWireGroup([[970, 465, 970, 495]], 'GND', 'P3 C9 GND below'); await createFlag('Ground', 'GND', 970, 465, 0, 'P3 C9 Ground');
  await createWireGroup([[900, 535, 970, 535], [970, 535, 1015, 535], [1015, 515, 1015, 535]], '+5V', 'P3 U1.18-C9-+5V flag');
  await createFlag('Power', '+5V', 1015, 515, 180, 'P3 U1.18 outer +5V flag');
  // C2/AREF: old label(975,555) sat between U1.20(900,555) and C2.1(1050,555); extend rail past C2 to outer-right label(1085,555): U1.20—C2—AREF
  const delAr = groupKeyByPred(st, (gid, g2) => (g2.nets || []).includes('AREF') && lineHas(g2, 900, 555, 1050, 555));
  if (delAr.length !== 1) err('P3_AREF_GROUP_UNEXPECTED', `count=${delAr.length}`);
  await deleteWires(delAr, 'P3 old AREF group');
  g = await createWireGroup([[900, 555, 1050, 555], [1050, 555, 1085, 555]], 'AREF', 'P3 AREF U1.20-C2-outer label');
  if (g) await setGroupLabel(g, 'AREF', 1085, 555);
  const nH = await hideSpecialWireNames('P3');
  step(`P3: XTAL1 label→(55,600) node(55,570): Label—C3(80)—Y1.1(130); XTAL2 label→(230,600) node(230,570): Y1.2(170)—C4(215)—Label; C9→(970,515) labels(986,512/470), GND@(970,465) wire[970,465→970,495], +5V group [900→970→1015] + [1015,515→1015,535] flag(1015,515) rot180; AREF rail [900→1050→1085] label(1085,555); hiddenNames=${nH}`);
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
