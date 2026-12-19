// uno-usb-opt-fix2-p1.js —— UNO R3 P1 USB 优化第二轮（用户补充要求，2026-12-19）
// 用户要求：
//  1) 滤波电容 C6 仍要直接连到 U2.VCC 引脚，只是 +5V 标签共享（一个 Power 符号，不再各接一个）
//  2) J1 的 A1B12 / pin1 / pin4 三个 GND 引脚要连在一起，共享同一个 GND 标签（一个 Ground 符号）
// 同时修掉首轮渲染暴露的 3 处图形冲突：
//  3) R3 的 Ground 符号 rot0→rot180（原 rot0 文字中心 (160,385) 压 UD_N/USB_DP 两条横线）
//  4) R4 的 GND 短线改走引脚下方 L 形，符号移到 (136,365) rot0，避免与原 +5V 文字/符号重叠
//  5) +5V_B4A9 的 Power 符号 170→168，避开 R4 新走线与文字 1 单位贴边
// 预期：wire 28→28（删 7 建 7），comp 21→18（删 8 建 5），net 39 / 连接 137 不变
const PAGE_UUID = '1ea7c759aced6d86';
const PID = '50890104b60a4ad58b9ec7504028c606';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1-usb-opt-fix2', steps: [] };
const flat = (line) => {
  const L = line || [];
  if (Array.isArray(L[0])) return L.map((p) => [p[0], p[1], p[2], p[3]]);
  const pts = [];
  for (let i = 0; i + 1 < L.length; i += 2) pts.push([L[i], L[i + 1]]);
  const segs = [];
  for (let i = 0; i + 1 < pts.length; i++) segs.push([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]]);
  return segs;
};
try {
  const TAB = PAGE_UUID + '@' + PID;
  await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch(() => null);
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));

  // ---- 0) 基线断言（首轮优化后状态） ----
  const ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
  const cs0 = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.before = { wires: ws0.length, comps: cs0.length };
  const WDEL = [
    'fd9e6d322de04bad', // R4 GND 旧直线
    'a80529d0bf64e2b3', // +5V_B4A9 旧线（170 起）
    '2c944ece416df709', // +5V_U2 独立桩
    '870284ff4cc86721', // +5V_C6 独立桩
    '931011f801d169d3', // GND_A1B12 独立桩
    '68ed08045b3db774', // GND_SHELL1
    '71beed720073f537', // GND_SHELL4
  ];
  const CDEL = [
    'b7dc2a60452306cd', // Ground R4 (160,350)
    '8ca71456dec103fc', // Ground R3 (160,410) rot0
    'bb19d936915a3222', // Power +5V_B4A9 (170,340)
    'e683bf99ca6d23c0', // Power +5V_U2 (925,415)
    'da01d090e8b57cb6', // Power +5V_C6 (955,415)
    '12808e8bd8497b13', // Ground A1B12 (310,440)
    '8b4f2416ab407b9f', // Ground SHELL1 (380,480)
    'e063be34dfb150af', // Ground SHELL4 (420,470)
  ];
  const wid0 = new Set(ws0.map((w) => String(w.primitiveId)));
  const cid0 = new Set(cs0.map((c) => String(c.primitiveId)));
  const missW = WDEL.filter((id) => !wid0.has(id));
  const missC = CDEL.filter((id) => !cid0.has(id));
  out.missing = { wires: missW, comps: missC };
  if (missW.length || missC.length) throw new Error('BASELINE_MISSING w=' + missW.join(',') + ' c=' + missC.join(','));

  // ---- 1) 删旧线 / 旧符号 ----
  out.wireDel = await eda.sch_PrimitiveWire.delete(WDEL).catch((e) => 'ERR ' + String(e).slice(0, 120));
  await sleep(1200);
  out.compDel = await eda.sch_PrimitiveComponent.delete(CDEL).catch((e) => 'ERR ' + String(e).slice(0, 120));
  await sleep(1500);

  // ---- 2) 新建导线（净名 GND / +5V） ----
  const NEWW = [
    { key: 'GND_R4b', net: 'GND', segs: [[180, 350, 180, 365], [180, 365, 136, 365]] },
    { key: '+5V_B4A9b', net: '+5V', segs: [[330, 340, 168, 340]] },
    { key: '+5V_VCC_A', net: '+5V', segs: [[905, 415, 955, 415]] },
    { key: '+5V_VCC_B', net: '+5V', segs: [[955, 415, 980, 415]] },
    { key: 'GND_A1B12_pin1', net: 'GND', segs: [[330, 440, 330, 475], [330, 475, 380, 475], [380, 475, 380, 460]] },
    { key: 'GND_pin1_pin4', net: 'GND', segs: [[380, 460, 390, 460]] },
    { key: 'GND_pin4_flag', net: 'GND', segs: [[390, 460, 390, 480]] },
  ];
  out.wireCreate = [];
  for (const n of NEWW) {
    let r;
    try { r = await eda.sch_PrimitiveWire.create(n.segs, n.net); } catch (e) { r = 'ERR ' + String(e).slice(0, 140); }
    n.id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
    out.wireCreate.push([n.key, n.net, JSON.stringify(n.segs), n.id || String(r).slice(0, 140)]);
    await sleep(250);
  }
  await sleep(1200);

  // ---- 3) 新建 netflag 符号 ----
  const NEWF = [
    { key: 'GND_R3', type: 'Ground', net: 'GND', x: 160, y: 410, rot: 180 },
    { key: 'GND_R4b', type: 'Ground', net: 'GND', x: 136, y: 365, rot: 0 },
    { key: 'GND_SHELL', type: 'Ground', net: 'GND', x: 390, y: 480, rot: 180 },
    { key: '+5V_B4A9', type: 'Power', net: '+5V', x: 168, y: 340, rot: 0 },
    { key: '+5V_VCC', type: 'Power', net: '+5V', x: 955, y: 415, rot: 0 },
  ];
  out.flagCreate = [];
  for (const f of NEWF) {
    let r;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, f.rot, false); } catch (e) { r = 'ERR ' + String(e).slice(0, 140); }
    f.id = r && r.primitiveId ? String(r.primitiveId) : null;
    out.flagCreate.push([f.key, f.type, f.net, f.x, f.y, f.rot, f.id || String(r).slice(0, 140), r && r.componentType, r && r.net]);
    await sleep(250);
  }
  await sleep(1800);

  // ---- 4) 隐藏 7 根新线的自动 Name ----
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  out.attrOps = [];
  for (const n of NEWW) {
    if (!n.id) continue;
    const na = attrs.filter((a) => String(a.parentPrimitiveId) === n.id && a.key === 'Name');
    for (const a of na) {
      if (a.valueVisible === false) { out.attrOps.push([n.key, 'alreadyHidden', a.primitiveId]); continue; }
      let r;
      try { r = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: false }); } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
      out.attrOps.push([n.key, 'hideName', a.primitiveId, a.x, a.y, r]);
      await sleep(150);
    }
  }
  await sleep(1200);

  // ---- 5) 回读 ----
  const ws2 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.afterWires = ws2.length;
  out.wires = ws2.map((w) => ({ id: w.primitiveId, net: w.net, segs: flat(w.line) }));
  const cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.afterComps = cs2.length;
  const nfIds = NEWF.map((f) => f.id).filter(Boolean);
  out.flagsAfter = [];
  for (const c of cs2.filter((x) => nfIds.includes(String(x.primitiveId)))) {
    let pins = [];
    try { pins = ((await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) || []).map((p) => ({ n: String(p.pinNumber), x: p.x, y: p.y, len: p.pinLength, rot: p.rotation })); } catch (e) { pins = ['ERR']; }
    out.flagsAfter.push({ id: c.primitiveId, type: c.componentType, net: c.net, x: c.x, y: c.y, rot: c.rotation, pins });
  }
  const attrs2 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const newWIds = NEWW.map((n) => n.id).filter(Boolean);
  out.newWireAttrs = attrs2.filter((a) => newWIds.includes(String(a.parentPrimitiveId))).map((a) => ({ id: a.primitiveId, key: a.key, val: a.value, x: a.x, y: a.y, vis: a.valueVisible, parent: a.parentPrimitiveId }));
  out.flagAttrs = attrs2.filter((a) => nfIds.includes(String(a.parentPrimitiveId)) && (a.key === 'Name' || a.key === 'Global Net Name')).map((a) => ({ id: a.primitiveId, key: a.key, val: a.value, x: a.x, y: a.y, vis: a.valueVisible, parent: a.parentPrimitiveId }));

  // ---- 6) DRC + save ----
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 120);
  out.drc = Array.isArray(drc) ? drc.slice(0, 15).map((e) => ({ type: e.type, rule: e.rule, net: e.net })) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 120));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 700); }
return out;
