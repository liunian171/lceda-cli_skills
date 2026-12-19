// uno-v8-apply-p1.js —— UNO R3 P1（USB输入与串口）USB 簇对齐重排（用户 m00119 指令）
// 1) 删掉 J1 簇 8 根旧线（保留 U2/CH340C 侧 8 根）
// 2) 电阻对齐到对应引脚：R1(200,480)→(120,390) 对 DP1(A6,390)；R2(200,420)→(200,380) 对 DN1(A7,380)；
//    R3(200,350)→(200,410) 对 CC1(A5,410)；R4(200,290)→(200,350) 对 CC2(B5,350)
// 3) 重建 12 根线（每根一次 create(segs, net)，单 wire 单 Name）
//    上侧 GND 组 {A1B12,1,4}=GND；下侧 GND 组 {B1A12,2,3}=USB_GND（新网，与 GND 分开）
// 4) 两条壳脚 U 线的 Name 属性挪到 U 内空白处
// 5) DRC + save
const PAGE_UUID = '1ea7c759aced6d86';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1-v8', steps: [] };
try {
  const TAB = PAGE_UUID + '@50890104b60a4ad58b9ec7504028c606';
  const op = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid; out.open = op; out.ready = rd;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));

  // ---- 0) 现状 ----
  const ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wiresBefore = ws0.map((w) => w.primitiveId);
  const DEL_IDS = ['b61cf7423d11c087', '7092c3a9fd44d12e', 'dfbb6387058749ee', 'a3dbdb54b15c3864', '9f72312c5f993c94', '762eb99fe2ea54af', '65360a5aa0b07258', 'afd039f5f6c08ec0'];
  const have = new Set(out.wiresBefore);
  out.missingDel = DEL_IDS.filter((id) => !have.has(id));
  if (out.missingDel.length) throw new Error('DEL_IDS_NOT_PRESENT:' + out.missingDel.join(','));

  // ---- 1) 删旧线 ----
  out.wireDel = await eda.sch_PrimitiveWire.delete(DEL_IDS).catch((e) => 'ERR ' + String(e).slice(0, 120));
  await sleep(1500);
  const ws1 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wiresAfterDel = ws1.map((w) => w.primitiveId);
  if (ws1.length !== 8) throw new Error('AFTER_DEL_COUNT_' + ws1.length);

  // ---- 2) 移动电阻 ----
  const MOVES = [
    { id: '1d273715423c50cf', ref: 'R1', x: 120, y: 390 },
    { id: 'd84e9c782df9da41', ref: 'R2', x: 200, y: 380 },
    { id: '1b1a6c83e4aa5e08', ref: 'R3', x: 200, y: 410 },
    { id: '9cb81992f3adfcbd', ref: 'R4', x: 200, y: 350 },
  ];
  out.moves = [];
  for (const m of MOVES) {
    let r;
    try { r = await eda.sch_PrimitiveComponent.modify(m.id, { x: m.x, y: m.y, rotation: 180 }); } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
    out.moves.push([m.ref, m.x, m.y, r]);
    await sleep(200);
  }
  await sleep(1500);

  // ---- 3) 建新线 ----
  const NEW = [
    { net: 'CC1', segs: [[220, 410, 330, 410]] },
    { net: 'CC2', segs: [[220, 350, 330, 350]] },
    { net: 'USB_DP', segs: [[140, 390, 330, 390]] },
    { net: 'USB_DN', segs: [[220, 380, 330, 380]] },
    { net: 'UD_P', segs: [[100, 390, 40, 390]] },
    { net: 'UD_N', segs: [[180, 380, 120, 380]] },
    { net: 'GND', segs: [[180, 410, 120, 410]] },
    { net: 'GND', segs: [[180, 350, 120, 350]] },
    { net: 'GND', segs: [[330, 440, 240, 440]] },
    { net: 'GND', segs: [[380, 460, 345, 460], [345, 460, 345, 475], [345, 475, 390, 475], [390, 475, 390, 460]] },
    { net: 'USB_GND', segs: [[330, 330, 220, 330]] },
    { net: 'USB_GND', segs: [[380, 310, 345, 310], [345, 310, 345, 290], [345, 290, 390, 290], [390, 290, 390, 310]] },
  ];
  out.create = [];
  for (const n of NEW) {
    let r;
    try { r = await eda.sch_PrimitiveWire.create(n.segs, n.net); } catch (e) { r = 'ERR ' + String(e).slice(0, 120); }
    out.create.push([n.net, JSON.stringify(n.segs), r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : String(r).slice(0, 100)]);
    await sleep(250);
  }
  await sleep(2000);

  // ---- 4) 重读线 + 属性，挪两条 U 线的 Name ----
  const ws2 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wiresAfter = ws2.map((w) => ({ id: w.primitiveId, net: w.net, line: w.line }));
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  out.attrMove = [];
  // 上壳 U：首段 380,460 -> 345,460；下壳 U：首段 380,310 -> 345,310
  const findWire = (a, b, c, d) => ws2.find((w) => {
    const L = w.line || [];
    for (let i = 0; i + 3 < L.length; i += 4) if (L[i] === a && L[i + 1] === b && L[i + 2] === c && L[i + 3] === d) return true;
    return false;
  });
  const upW = findWire(380, 460, 345, 460);
  const dnW = findWire(380, 310, 345, 310);
  out.upW = upW && upW.primitiveId; out.dnW = dnW && dnW.primitiveId;
  const targets = [];
  if (upW) targets.push({ w: upW.primitiveId, x: 360, y: 467 });
  if (dnW) targets.push({ w: dnW.primitiveId, x: 352, y: 300 });
  for (const t of targets) {
    const nas = attrs.filter((a) => a.parentPrimitiveId === t.w && a.key === 'Name');
    for (const a of nas) {
      let r;
      try { r = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { x: t.x, y: t.y }); } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
      out.attrMove.push([t.w, a.primitiveId, a.value, a.x, a.y, '->', t.x, t.y, r]);
      await sleep(200);
    }
  }
  await sleep(1200);

  // ---- 5) DRC + save ----
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 120);
  out.drcHead = Array.isArray(drc) ? drc.slice(0, 12).map((e) => (e.type || '') + ':' + (e.rule || '') + ':' + (e.message || e.desc || '')) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 120));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 600); }
return out;
