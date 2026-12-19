// uno-v9-apply-p1.js —— UNO R3 P1（USB输入与串口）U2/CH340C 簇重排（用户 m00753 指令）
// 1) 删 3 根旧线：U2.1 GND 绕行线、U2.16 +5V 折线、U2.4 CH_V3 折线
// 2) C1(700,470)→(680,385)：pin1(700,385) 对 U2.4 V3；pin2(660,385) 负端 → 短线 → 独立 Ground 符号 (640,385)
//    C6(1000,420)→(1000,415)：pin1(980,415) 对 U2.16 VCC；pin2(1020,415) 负端 → 短线 → 独立 Ground 符号 (1040,415)
//    U2.1 (815,415) → 短线 → 独立 Ground 符号 (740,415)
// 3) 新建 5 根线（CH_V3 / +5V / GND×3），GND 线 Name 隐藏（地网用符号表达，不用普通文本标签）
// 4) 挪 C1/C6 的 Designator/Name 文字；DRC + save
const PAGE_UUID = '1ea7c759aced6d86';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1-v9', steps: [] };
try {
  const TAB = PAGE_UUID + '@50890104b60a4ad58b9ec7504028c606';
  const op = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid; out.open = op; out.ready = rd;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));

  // ---- 0) 现状断言（可续跑：若上一轮已删线/已移件则跳过对应步骤）----
  const ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wiresBefore = ws0.length;
  const DEL = ['fdc31024fc6eec5c', '18ae329a611f2022', '4a3dcdbb702c4feb'];
  const have = new Set(ws0.map((w) => w.primitiveId));
  out.delPresent = DEL.filter((id) => have.has(id)).length;
  const alreadyApplied = ws0.length === 26 && out.delPresent === 0;
  if (!alreadyApplied && !(ws0.length === 24 && out.delPresent === 3) && !(ws0.length === 21 && out.delPresent === 0)) throw new Error('BASELINE_WIRE_COUNT_' + ws0.length + '_del' + out.delPresent);
  const cs0 = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const cids = new Set(cs0.map((c) => c.primitiveId));
  const NEED = ['88ba925927f98b48', '36b1359f3c7c1c69', '85484087b31870be'];
  out.missingComp = NEED.filter((id) => !cids.has(id));
  if (out.missingComp.length) throw new Error('COMP_MISSING:' + out.missingComp.join(','));

  // ---- 1) 删 3 根旧线 ----
  if (out.delPresent === 3) {
    out.wireDel = await eda.sch_PrimitiveWire.delete(DEL).catch((e) => 'ERR ' + String(e).slice(0, 120));
    await sleep(1500);
  } else out.wireDel = 'skipped(already-deleted)';
  const ws1 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wiresAfterDel = ws1.length;
  if (ws1.length !== (alreadyApplied ? 26 : 21)) throw new Error('AFTER_DEL_COUNT_' + ws1.length);

  // ---- 2) 移 C1 / C6 ----
  const MOVES = [
    { id: '88ba925927f98b48', ref: 'C1', x: 680, y: 385 },
    { id: '36b1359f3c7c1c69', ref: 'C6', x: 1000, y: 415 },
  ];
  out.moves = [];
  for (const m of MOVES) {
    let r;
    try { r = await eda.sch_PrimitiveComponent.modify(m.id, { x: m.x, y: m.y }); } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
    out.moves.push([m.ref, m.x, m.y, r]);
    await sleep(300);
  }
  await sleep(1500);
  const pinsOf = async (id) => ((await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []).map((p) => [String(p.pinNumber ?? p.number ?? ''), p.x, p.y]);
  out.c1pins = await pinsOf('88ba925927f98b48');
  out.c6pins = await pinsOf('36b1359f3c7c1c69');
  const expectPin = (pins, n, x, y, tag) => { const p = (pins || []).find((q) => String(q[0]) === String(n)); if (!p || p[1] !== x || p[2] !== y) throw new Error('PIN_MISMATCH_' + tag + '.' + n + '=' + JSON.stringify(p)); };
  expectPin(out.c1pins, 1, 700, 385, 'C1'); expectPin(out.c1pins, 2, 660, 385, 'C1');
  expectPin(out.c6pins, 1, 980, 415, 'C6'); expectPin(out.c6pins, 2, 1020, 415, 'C6');

  // ---- 3) 新建 5 根线（幂等：若已存在同 net 同几何的线则复用，不重复创建）----
  const NEW = [
    { key: 'CH_V3', net: 'CH_V3', segs: [[700, 385, 815, 385]], name: { x: 704, y: 385 } },
    { key: '+5V', net: '+5V', segs: [[905, 415, 980, 415]], name: { x: 930, y: 415 } },
    { key: 'GND_U2', net: 'GND', segs: [[740, 415, 815, 415]], hide: true },
    { key: 'GND_C1', net: 'GND', segs: [[640, 385, 660, 385]], hide: true },
    { key: 'GND_C6', net: 'GND', segs: [[1020, 415, 1040, 415]], hide: true },
  ];
  const sameSegs = (line, segs) => {
    const L = line || [];
    const A = [];
    for (let i = 0; i + 3 < L.length; i += 4) A.push([L[i], L[i + 1], L[i + 2], L[i + 3]]);
    if (A.length !== segs.length) return false;
    return segs.every((s, i) => { const a = A[i]; return (a[0] === s[0] && a[1] === s[1] && a[2] === s[2] && a[3] === s[3]) || (a[0] === s[2] && a[1] === s[3] && a[2] === s[0] && a[3] === s[1]); });
  };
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

  // ---- 4) 新建 3 个独立 Ground 网络标识（锚点 = 引脚点，rot 0 朝下；幂等：已存在同坐标同网符号则复用）----
  const FLAGS = [
    { key: 'GND_C1', x: 640, y: 385 },
    { key: 'GND_C6', x: 1040, y: 415 },
    { key: 'GND_U2', x: 740, y: 415 },
  ];
  out.flags = [];
  const csNow = (await eda.sch_PrimitiveComponent.getAll()) || [];
  for (const f of FLAGS) {
    const ex = csNow.find((c) => c.componentType === 'netflag' && String(c.net || '') === 'GND' && c.x === f.x && c.y === f.y);
    if (ex) { f.id = String(ex.primitiveId); out.flags.push([f.key, 'exists', f.id]); continue; }
    let r;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', f.x, f.y, 0, false); } catch (e) { r = 'ERR ' + String(e).slice(0, 140); }
    f.id = r && r.primitiveId ? String(r.primitiveId) : null;
    out.flags.push([f.key, f.x, f.y, f.id || String(r).slice(0, 140), r && r.componentType, r && r.net]);
    await sleep(300);
  }
  await sleep(1500);

  // ---- 5) 属性：挪 CH_V3/+5V 的 Name，隐藏 3 根 GND 线的 Name ----
  const attrs1 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  out.attrOps = [];
  for (const n of NEW) {
    if (!n.id) continue;
    const na = attrs1.filter((a) => a.parentPrimitiveId === n.id && a.key === 'Name');
    out.attrOps.push([n.key, 'nameAttrs', na.map((a) => ({ id: a.primitiveId, val: a.value, x: a.x, y: a.y, vis: a.valueVisible }))]);
    for (const a of na) {
      let r;
      try {
        if (n.hide) r = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: false });
        else r = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { x: n.name.x, y: n.name.y });
      } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
      out.attrOps.push([n.key, 'modify', a.primitiveId, r]);
      await sleep(200);
    }
  }
  // C1 / C6 可见文字随器件移动（相对偏移不变）
  const ATTR_MOVES = [
    { key: 'C1.Designator', attr: '52bc42cf4fb3ca05', x: 670, y: 395 },
    { key: 'C1.Name', attr: '4cc069bed4a99d99', x: 670, y: 365 },
    { key: 'C6.Designator', attr: '9b0cdfde5335d960', x: 990, y: 425 },
  ];
  for (const m of ATTR_MOVES) {
    let r;
    try { r = await eda.sch_PrimitiveAttribute.modify(m.attr, { x: m.x, y: m.y }); } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
    out.attrOps.push([m.key, m.attr, m.x, m.y, r]);
    await sleep(200);
  }
  await sleep(1500);

  // ---- 6) 回读 ----
  const ws2 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wireCount = ws2.length;
  out.wires = ws2.map((w) => ({ id: w.primitiveId, net: w.net, line: w.line }));
  const attrs2 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const newIds = NEW.map((n) => n.id).filter(Boolean);
  const flagIds = FLAGS.map((f) => f.id).filter(Boolean);
  out.newWireAttrs = attrs2.filter((a) => newIds.includes(a.parentPrimitiveId)).map((a) => ({ id: a.primitiveId, key: a.key, val: a.value, x: a.x, y: a.y, vis: a.valueVisible, parent: a.parentPrimitiveId }));
  out.flagAttrs = attrs2.filter((a) => flagIds.includes(a.parentPrimitiveId)).map((a) => ({ id: a.primitiveId, key: a.key, val: a.value, x: a.x, y: a.y, vis: a.valueVisible, parent: a.parentPrimitiveId }));
  out.compTextAttrs = attrs2.filter((a) => ['52bc42cf4fb3ca05', '4cc069bed4a99d99', '9b0cdfde5335d960'].includes(a.primitiveId)).map((a) => ({ id: a.primitiveId, key: a.key, val: a.value, x: a.x, y: a.y, vis: a.valueVisible }));
  const cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.compCount = cs2.length;
  out.flagsAfter = [];
  for (const c of cs2.filter((x) => flagIds.includes(x.primitiveId))) {
    out.flagsAfter.push({ id: c.primitiveId, type: c.componentType, net: c.net, x: c.x, y: c.y, pins: await pinsOf(c.primitiveId) });
  }

  // ---- 7) DRC + save ----
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 120);
  out.drc = Array.isArray(drc) ? drc.slice(0, 15).map((e) => ({ type: e.type, rule: e.rule, net: e.net, prims: (e.primitives || []).map((p) => (p.designator || '') + '.' + (p.name || '') + '|' + p.primitiveId).slice(0, 6) })) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 120));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 700); }
return out;
