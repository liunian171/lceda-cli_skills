// uno-usb-opt-fix3-p1.js —— USB 优化修正三：按 WIRE 组语义重建共享网络导线 + 对齐 5 单位网格
// 背景（fix2 后实测）：
//  - 同网多次 create 传 net 会在同一 WIRE 组叠加多条 Name → DRC ONENETNAME（+5V、GND）
//  - 分支组正确写法：首段带 net 创建，后续并入同组的段不传 net（探针 _probe_branch.js：g2 net '' 且不加 Name）
//  - 136/168 不在 5 单位网格 → DRC NETOBJECTONGRID×4
// 动作：
//  1) 删 fix2 的 5 个问题组（shell GND 树、VCC +5V 组、R4b、+5V_B4A9b、R3 变空的线）与 2 个离网符号（136,365 / 168,340）
//  2) 重建：R3 GND 线；R4 GND 线→Ground(140,365) rot0；+5V_B4A9 → Power(165,340) rot0；
//     VCC/C6 组：W1(905..955, net +5V) + W2(955..980, 不带 net)，共用既有 Power(955,415)；
//     shell GND 组：A(A1B12→pin1, net GND) + B(pin1→pin4, 不带 net) + C(pin4→Ground(390,480), 不带 net)
//  3) 隐藏新组自动 Name；DRC + 回读 + save
const PAGE_UUID = '1ea7c759aced6d86';
const PID = '50890104b60a4ad58b9ec7504028c606';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1-usb-opt-fix3' };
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

  const WDEL = ['0434e711de908f68', '8c597af632427694', '275a5bfb1ceccdef', '25e7ca01e15f4ac5', '1069aa9ce089d1f7'];
  const CDEL = ['5d8042a25d59ff45', '22483a177e2cad63'];
  const ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
  const cs0 = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.before = { wires: ws0.length, comps: cs0.length };
  const wid0 = new Set(ws0.map((w) => String(w.primitiveId)));
  const cid0 = new Set(cs0.map((c) => String(c.primitiveId)));
  out.missing = { wires: WDEL.filter((i) => !wid0.has(i)), comps: CDEL.filter((i) => !cid0.has(i)) };
  if (out.missing.wires.length || out.missing.comps.length) throw new Error('BASELINE_MISSING ' + JSON.stringify(out.missing));
  // 保留的网格符号必须存在
  out.keepFlags = ['329e74df60120303', '86555fce93fffeac', 'be3576e9bc2e64b5'].map((id) => [id, cid0.has(id)]);

  out.wireDel = await eda.sch_PrimitiveWire.delete(WDEL).catch((e) => 'ERR ' + String(e).slice(0, 120));
  await sleep(1200);
  out.compDel = await eda.sch_PrimitiveComponent.delete(CDEL).catch((e) => 'ERR ' + String(e).slice(0, 120));
  await sleep(1200);

  const createdW = [];
  const mk = async (key, segs, net) => {
    let r;
    try {
      r = net === undefined ? await eda.sch_PrimitiveWire.create(segs) : await eda.sch_PrimitiveWire.create(segs, net);
    } catch (e) { r = 'ERR ' + String(e).slice(0, 140); }
    const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
    createdW.push({ key, id, net: net === undefined ? '(omit)' : net, rnet: r && r.net });
    await sleep(350);
    return id;
  };
  // 单线 + 新符号
  await mk('GND_R3', [[180, 410, 160, 410]], 'GND');
  await mk('GND_R4', [[180, 350, 180, 365], [180, 365, 140, 365]], 'GND');
  await mk('+5V_B4A9', [[330, 340, 165, 340]], '+5V');
  // +5V VCC/C6 共享组（Power 955,415 保留）
  await mk('VCC_A', [[905, 415, 955, 415]], '+5V');
  await mk('VCC_B', [[955, 415, 980, 415]], undefined);
  // shell GND 共享组（Ground 390,480 保留）
  await mk('SHELL_A', [[330, 440, 330, 475], [330, 475, 380, 475], [380, 475, 380, 460]], 'GND');
  await mk('SHELL_B', [[380, 460, 390, 460]], undefined);
  await mk('SHELL_C', [[390, 460, 390, 480]], undefined);
  await sleep(1200);

  // 新符号（网格 5）
  const NEWF = [
    { key: 'GND_R4', type: 'Ground', net: 'GND', x: 140, y: 365, rot: 0 },
    { key: '+5V_B4A9', type: 'Power', net: '+5V', x: 165, y: 340, rot: 0 },
  ];
  out.flagCreate = [];
  for (const f of NEWF) {
    let r;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, f.rot, false); } catch (e) { r = 'ERR ' + String(e).slice(0, 140); }
    f.id = r && r.primitiveId ? String(r.primitiveId) : null;
    out.flagCreate.push([f.key, f.type, f.net, f.x, f.y, f.rot, f.id || String(r).slice(0, 140), r && r.componentType, r && r.net]);
    await sleep(300);
  }
  await sleep(1600);

  // 隐藏新组上的自动 Name（每组应只有 1 条）
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const wids = [...new Set(createdW.map((c) => c.id).filter(Boolean))];
  const names = attrs.filter((a) => wids.includes(String(a.parentPrimitiveId)) && a.key === 'Name');
  out.nameAttrs = names.map((a) => ({ id: a.primitiveId, parent: a.parentPrimitiveId, val: a.value, x: a.x, y: a.y, vis: a.valueVisible }));
  out.attrOps = [];
  for (const a of names) {
    if (a.valueVisible === false) continue;
    let r;
    try { r = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: false }); } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
    out.attrOps.push([a.primitiveId, a.parent, a.value, r && r !== true ? String(r).slice(0, 40) : r]);
    await sleep(150);
  }
  await sleep(1200);

  // 回读
  const ws2 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.after = { wires: ws2.length, comps: ((await eda.sch_PrimitiveComponent.getAll()) || []).length };
  out.groups = [...new Set(createdW.map((c) => c.id).filter(Boolean))].map((id) => {
    const w = ws2.find((x) => String(x.primitiveId) === id);
    return { id, net: w ? w.net : null, members: createdW.filter((c) => c.id === id).map((c) => c.key) };
  });
  out.newFlagAttrs = attrs.filter((a) => NEWF.map((f) => f.id).includes(String(a.parentPrimitiveId)) && (a.key === 'Name' || a.key === 'Global Net Name')).map((a) => ({ key: a.key, val: a.value, x: a.x, y: a.y, vis: a.valueVisible, parent: a.parentPrimitiveId }));
  const reused = ['329e74df60120303', '86555fce93fffeac', 'be3576e9bc2e64b5'];
  out.reusedFlags = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter((c) => reused.includes(String(c.primitiveId))).map((c) => ({ id: c.primitiveId, type: c.componentType, net: c.net, x: c.x, y: c.y, rot: c.rotation }));
  // 每根线 net 是否空
  out.emptyNetWires = ws2.filter((w) => !w.net).map((w) => w.primitiveId);
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 100));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 120);
  out.drc = Array.isArray(drc) ? drc.slice(0, 15).map((e) => ({ type: e.type, rule: e.rule, net: e.net })) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 120));
  await sleep(1200);
  const ws3 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.postSave = { wires: ws3.length, emptyNetWires: ws3.filter((w) => !w.net).map((w) => w.primitiveId), nets: ws3.filter((w) => String(w.primitiveId) === '0434' || true).length };
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 800); }
return out;
