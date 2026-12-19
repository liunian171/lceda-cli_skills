// uno-usb-opt-apply-p1.js —— UNO R3 P1（USB输入与串口）USB 部分优化（用户「对USB部分进行优化」，2026-12-19）
// 依据：AGENTS 硬约束 15（特殊网络 GND/+5V 用 netflag 符号）、硬约束 14（网络标签成列对齐）、blind-check B2/B4 清理
// 1) 删 7 根旧线：c1 R4/R3/A1B12 的 GND 文本桩、上壳 GND hook、c1 两根 +5V 文本桩、c2 U2.16–C6.1 +5V 线
// 2) 新建 9 根线：GND 20 单位短线×5（含上壳 pin1/pin4）、+5V 短线×4；全部隐藏自动 Name
// 3) 新建 9 个 netflag：Ground×5（R4/R3 rot0；A1B12/pin1/pin4 rot180 朝上）+ Power×4（c1×2、c2×2，rot0）
// 4) 挪 10 个 Name 标签：c1 分组两列（上 2 个 x=250 / 下 5 个 x=285）、UD_N→(125,380)、hook USB_GND→(345,300) 修 B2、CH_V3→(785,385) 补齐 x=785 列修 B4
// 5) R4 Name 文字下移 2（335→333）避免新 +5V 导线压字；DRC + save
const PAGE_UUID = '1ea7c759aced6d86';
const PID = '50890104b60a4ad58b9ec7504028c606';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1-usb-opt', steps: [] };
const flat = (line) => {
  const L = line || [];
  if (Array.isArray(L[0])) return L.map((p) => [p[0], p[1], p[2], p[3]]);
  const pts = [];
  for (let i = 0; i + 1 < L.length; i += 2) pts.push([L[i], L[i + 1]]);
  const segs = [];
  for (let i = 0; i + 1 < pts.length; i++) segs.push([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]]);
  return segs;
};
const normSegs = (segs) => segs.map((s) => [s[0], s[1], s[2], s[3]]);
const sameSegs = (line, segs) => {
  const A = flat(line);
  if (A.length !== segs.length) return false;
  // 允许整体反向（compare both forward and reversed chain）
  const fwd = A.every((a, i) => { const b = segs[i]; return (a[0] === b[0] && a[1] === b[1] && a[2] === b[2] && a[3] === b[3]); });
  if (fwd) return true;
  const B = A.slice().reverse().map((a) => [a[2], a[3], a[0], a[1]]);
  return B.every((a, i) => { const b = segs[i]; return (a[0] === b[0] && a[1] === b[1] && a[2] === b[2] && a[3] === b[3]); });
};
try {
  const TAB = PAGE_UUID + '@' + PID;
  const op = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid; out.open = op; out.ready = rd;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));

  // ---- 0) 基线断言 ----
  const ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wiresBefore = ws0.length;
  const DEL = ['e940a2c0278b8e42', 'debfc158dd2933bf', 'cd45fcba8024f0c9', '7c0786902cc2531c', 'a0969b0f57b25175', '7a3bad5db8246f93', 'c391f5fbd6b57eb5'];
  const have = new Set(ws0.map((w) => w.primitiveId));
  out.delPresent = DEL.filter((id) => have.has(id)).length;
  const alreadyApplied = ws0.length === 28 && out.delPresent === 0;
  if (!alreadyApplied && !(ws0.length === 26 && out.delPresent === 7)) throw new Error('BASELINE_WIRE_COUNT_' + ws0.length + '_del' + out.delPresent);
  const cs0 = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const cids = new Set(cs0.map((c) => c.primitiveId));
  const NEED = ['280e05fd932d6c8c', '85484087b31870be', '1b1a6c83e4aa5e08', '9cb81992f3adfcbd', '36b1359f3c7c1c69'];
  out.missingComp = NEED.filter((id) => !cids.has(id));
  if (out.missingComp.length) throw new Error('COMP_MISSING:' + out.missingComp.join(','));

  // ---- 1) 删 7 根旧线 ----
  if (!alreadyApplied && out.delPresent === 7) {
    out.wireDel = await eda.sch_PrimitiveWire.delete(DEL).catch((e) => 'ERR ' + String(e).slice(0, 120));
    await sleep(1500);
  } else out.wireDel = 'skipped(already-deleted)';
  const ws1 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wiresAfterDel = ws1.length;
  if (ws1.length !== (alreadyApplied ? 28 : 19)) throw new Error('AFTER_DEL_COUNT_' + ws1.length);

  // ---- 2) 新建 9 根线（幂等：同 net 同 segs 复用） ----
  const NEW = [
    { key: 'GND_R4', net: 'GND', segs: [[160, 350, 180, 350]] },
    { key: 'GND_R3', net: 'GND', segs: [[160, 410, 180, 410]] },
    { key: 'GND_A1B12', net: 'GND', segs: [[310, 440, 330, 440]] },
    { key: 'GND_SHELL1', net: 'GND', segs: [[380, 460, 380, 480]] },
    { key: 'GND_SHELL4', net: 'GND', segs: [[390, 460, 390, 470], [390, 470, 420, 470]] },
    { key: '+5V_B4A9', net: '+5V', segs: [[170, 340, 330, 340]] },
    { key: '+5V_A4B9', net: '+5V', segs: [[280, 430, 330, 430]] },
    { key: '+5V_U2', net: '+5V', segs: [[905, 415, 925, 415]] },
    { key: '+5V_C6', net: '+5V', segs: [[980, 415, 955, 415]] },
  ];
  out.create = [];
  const wsNow = (await eda.sch_PrimitiveWire.getAll()) || [];
  for (const n of NEW) {
    const ex = wsNow.find((w) => String(w.net || '') === n.net && sameSegs(w.line, n.segs));
    if (ex) { n.id = String(ex.primitiveId); out.create.push([n.key, 'exists', n.id]); continue; }
    let r;
    try { r = await eda.sch_PrimitiveWire.create(n.segs, n.net); } catch (e) { r = 'ERR ' + String(e).slice(0, 120); }
    n.id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
    out.create.push([n.key, n.net, JSON.stringify(n.segs), n.id || String(r).slice(0, 120)]);
    await sleep(300);
  }
  await sleep(1500);

  // ---- 3) 新建 9 个 netflag（幂等：按 type/net/x/y 复用）----
  const FLAGS = [
    { key: 'GND_R4', type: 'Ground', net: 'GND', x: 160, y: 350, rot: 0 },
    { key: 'GND_R3', type: 'Ground', net: 'GND', x: 160, y: 410, rot: 0 },
    { key: 'GND_A1B12', type: 'Ground', net: 'GND', x: 310, y: 440, rot: 180 },
    { key: 'GND_SHELL1', type: 'Ground', net: 'GND', x: 380, y: 480, rot: 180 },
    { key: 'GND_SHELL4', type: 'Ground', net: 'GND', x: 420, y: 470, rot: 180 },
    { key: '+5V_B4A9', type: 'Power', net: '+5V', x: 170, y: 340, rot: 0 },
    { key: '+5V_A4B9', type: 'Power', net: '+5V', x: 280, y: 430, rot: 0 },
    { key: '+5V_U2', type: 'Power', net: '+5V', x: 925, y: 415, rot: 0 },
    { key: '+5V_C6', type: 'Power', net: '+5V', x: 955, y: 415, rot: 0 },
  ];
  out.flags = [];
  const csNow = (await eda.sch_PrimitiveComponent.getAll()) || [];
  for (const f of FLAGS) {
    const ex = csNow.find((c) => c.componentType === 'netflag' && String(c.net || '') === f.net && c.x === f.x && c.y === f.y);
    if (ex) { f.id = String(ex.primitiveId); out.flags.push([f.key, 'exists', f.id]); continue; }
    let r;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, f.rot, false); } catch (e) { r = 'ERR ' + String(e).slice(0, 140); }
    f.id = r && r.primitiveId ? String(r.primitiveId) : null;
    out.flags.push([f.key, f.type, f.net, f.x, f.y, f.rot, f.id || String(r).slice(0, 140), r && r.componentType, r && r.net]);
    await sleep(300);
  }
  await sleep(1800);

  // ---- 4) 属性：隐藏 9 根新线的自动 Name；挪 10 个标签；R4 Name 下移 ----
  const attrs1 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  out.attrOps = [];
  const newIds = NEW.map((n) => n.id).filter(Boolean);
  for (const n of NEW) {
    if (!n.id) continue;
    const na = attrs1.filter((a) => a.parentPrimitiveId === n.id && a.key === 'Name');
    for (const a of na) {
      let r;
      try { r = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: false }); } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
      out.attrOps.push([n.key, 'hideName', a.primitiveId, a.x, a.y, r]);
      await sleep(200);
    }
  }
  const LMOVES = [
    ['USB_GND_top', '1aa86e74e7e44126', 250, 330],
    ['CC2', 'ed0116b6115ee5ec', 250, 350],
    ['USB_DP_stub', 'ac54dd6814f77fc1', 285, 370],
    ['USB_DN_dn1', '9ee549e8eafb4770', 285, 380],
    ['USB_DP_long', '8d342b56f66d2510', 285, 390],
    ['USB_DN_stub', '5e3027f386b367f4', 285, 400],
    ['CC1', '684ca589e8570054', 285, 410],
    ['UD_N', '6580558ba6154437', 125, 380],
    ['USB_GND_hook', 'bf8433fe564302c6', 345, 300],
    ['CH_V3', 'f37c8aa5aac776d1', 785, 385],
  ];
  for (const [k, aid, x, y] of LMOVES) {
    let r;
    try { r = await eda.sch_PrimitiveAttribute.modify(aid, { x, y }); } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
    out.attrOps.push([k, aid, x, y, r]);
    await sleep(200);
  }
  // R4 Name 335 -> 333（避免新 +5V 导线压字）
  const r4 = attrs1.filter((a) => a.parentPrimitiveId === '9cb81992f3adfcbd' && a.key === 'Name');
  for (const a of r4) {
    let r;
    try { r = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { x: 190, y: 333 }); } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
    out.attrOps.push(['R4.Name', a.primitiveId, 190, 333, r]);
    await sleep(200);
  }
  await sleep(1500);

  // ---- 5) 回读 ----
  const ws2 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wireCount = ws2.length;
  out.wires = ws2.map((w) => ({ id: w.primitiveId, net: w.net, segs: flat(w.line) }));
  const attrs2 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  out.newWireAttrs = attrs2.filter((a) => newIds.includes(a.parentPrimitiveId)).map((a) => ({ id: a.primitiveId, key: a.key, val: a.value, x: a.x, y: a.y, vis: a.valueVisible, parent: a.parentPrimitiveId }));
  const flagIds = FLAGS.map((f) => f.id).filter(Boolean);
  out.flagAttrs = attrs2.filter((a) => flagIds.includes(a.parentPrimitiveId)).map((a) => ({ id: a.primitiveId, key: a.key, val: a.value, x: a.x, y: a.y, vis: a.valueVisible, parent: a.parentPrimitiveId }));
  out.labelAttrs = attrs2.filter((a) => a.key === 'Name' && a.valueVisible !== false && ['1aa86e74e7e44126', 'ed0116b6115ee5ec', 'ac54dd6814f77fc1', '9ee549e8eafb4770', '8d342b56f66d2510', '5e3027f386b367f4', '684ca589e8570054', '6580558ba6154437', 'bf8433fe564302c6', 'f37c8aa5aac776d1'].includes(a.primitiveId)).map((a) => ({ id: a.primitiveId, val: a.value, x: a.x, y: a.y, vis: a.valueVisible }));
  out.r4Name = attrs2.filter((a) => a.parentPrimitiveId === '9cb81992f3adfcbd' && a.key === 'Name').map((a) => ({ id: a.primitiveId, x: a.x, y: a.y }));
  const cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.compCount = cs2.length;
  out.flagsAfter = [];
  for (const c of cs2.filter((x) => flagIds.includes(x.primitiveId))) {
    let pins = [];
    try { pins = ((await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) || []).map((p) => ({ n: String(p.pinNumber), x: p.x, y: p.y, len: p.pinLength, rot: p.rotation })); } catch (e) { pins = ['ERR']; }
    out.flagsAfter.push({ id: c.primitiveId, type: c.componentType, net: c.net, x: c.x, y: c.y, rot: c.rotation, pins });
  }

  // ---- 6) DRC + save ----
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 120);
  out.drc = Array.isArray(drc) ? drc.slice(0, 15).map((e) => ({ type: e.type, rule: e.rule, net: e.net })) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 120));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 700); }
return out;
