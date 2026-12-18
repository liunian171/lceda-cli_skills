// 自动生成：UNO R3 簇内走线重建 P1（USB输入与串口）
// 删旧导线 → 重建保留单引脚桩线 → 按计划创建簇内连接走线 → save
const PAGE_UUID = '1ea7c759aced6d86';
const PAGE_NAME = 'USB输入与串口';
const KEPT = [{"net": "UD_P", "segs": [[450, 480, 390, 480]]}, {"net": "UD_N", "segs": [[450, 420, 390, 420]]}, {"net": "D0", "segs": [[755, 495, 815, 495]]}, {"net": "D1", "segs": [[755, 485, 815, 485]]}, {"net": "UD_P", "segs": [[755, 465, 815, 465]]}, {"net": "UD_N", "segs": [[755, 455, 815, 455]]}, {"net": "DTR", "segs": [[965, 475, 905, 475]]}];
const ROUTES = [{"net": "+5V", "segs": [[180.0, 430.0, 155.0, 430.0], [155.0, 430.0, 155.0, 340.0], [155.0, 340.0, 180.0, 340.0]], "seed": true}, {"net": "CC1", "segs": [[350.0, 350.0, 265.0, 350.0], [265.0, 350.0, 265.0, 285.0], [265.0, 285.0, 145.0, 285.0], [145.0, 285.0, 145.0, 410.0], [145.0, 410.0, 180.0, 410.0]], "seed": true}, {"net": "CC2", "segs": [[350.0, 290.0, 275.0, 290.0], [275.0, 290.0, 275.0, 275.0], [275.0, 275.0, 135.0, 275.0], [135.0, 275.0, 135.0, 350.0], [135.0, 350.0, 180.0, 350.0]], "seed": true}, {"net": "GND", "segs": [[230.0, 310.0, 230.0, 290.0], [230.0, 290.0, 240.0, 290.0], [240.0, 290.0, 240.0, 310.0]], "seed": true}, {"net": "GND", "segs": [[180.0, 330.0, 175.0, 330.0], [175.0, 330.0, 175.0, 290.0], [175.0, 290.0, 230.0, 290.0]], "seed": false}, {"net": "GND", "segs": [[180.0, 440.0, 150.0, 440.0], [150.0, 440.0, 150.0, 330.0], [150.0, 330.0, 175.0, 330.0]], "seed": false}, {"net": "GND", "segs": [[230.0, 460.0, 230.0, 465.0], [230.0, 465.0, 175.0, 465.0], [175.0, 465.0, 175.0, 440.0]], "seed": false}, {"net": "GND", "segs": [[240.0, 460.0, 240.0, 470.0], [240.0, 470.0, 230.0, 470.0], [230.0, 470.0, 230.0, 465.0]], "seed": false}, {"net": "GND", "segs": [[390.0, 290.0, 395.0, 290.0], [395.0, 290.0, 395.0, 315.0], [395.0, 315.0, 260.0, 315.0], [260.0, 315.0, 260.0, 290.0], [260.0, 290.0, 240.0, 290.0]], "seed": false}, {"net": "GND", "segs": [[390.0, 350.0, 395.0, 350.0], [395.0, 350.0, 395.0, 315.0]], "seed": false}, {"net": "USB_DN", "segs": [[180.0, 380.0, 140.0, 380.0], [140.0, 380.0, 140.0, 400.0], [140.0, 400.0, 180.0, 400.0]], "seed": true}, {"net": "USB_DN", "segs": [[350.0, 420.0, 265.0, 420.0], [265.0, 420.0, 265.0, 485.0], [265.0, 485.0, 140.0, 485.0], [140.0, 485.0, 140.0, 400.0]], "seed": false}, {"net": "USB_DP", "segs": [[180.0, 390.0, 135.0, 390.0], [135.0, 390.0, 135.0, 370.0], [135.0, 370.0, 180.0, 370.0]], "seed": true}, {"net": "USB_DP", "segs": [[350.0, 480.0, 275.0, 480.0], [275.0, 480.0, 275.0, 495.0], [275.0, 495.0, 130.0, 495.0], [130.0, 495.0, 130.0, 390.0], [130.0, 390.0, 135.0, 390.0]], "seed": false}, {"net": "+5V", "segs": [[840.0, 280.0, 835.0, 280.0], [835.0, 280.0, 835.0, 330.0], [835.0, 330.0, 970.0, 330.0], [970.0, 330.0, 970.0, 505.0], [970.0, 505.0, 905.0, 505.0]], "seed": true}, {"net": "CH_V3", "segs": [[840.0, 360.0, 750.0, 360.0], [750.0, 360.0, 750.0, 475.0], [750.0, 475.0, 815.0, 475.0]], "seed": true}, {"net": "GND", "segs": [[880.0, 360.0, 885.0, 360.0], [885.0, 360.0, 885.0, 400.0], [885.0, 400.0, 740.0, 400.0], [740.0, 400.0, 740.0, 505.0], [740.0, 505.0, 815.0, 505.0]], "seed": true}, {"net": "GND", "segs": [[880.0, 280.0, 885.0, 280.0], [885.0, 280.0, 885.0, 360.0]], "seed": false}];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1', created: 0, keptCreated: 0, keptErr: [], routeErr: [], steps: [] };
try {
  const TAB = PAGE_UUID + '@50890104b60a4ad58b9ec7504028c606';
  const op = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid; out.open = op; out.ready = rd;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));
  // 1) 删旧导线（带 net 的 Name 标签随线删除）
  const ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wiresBefore = ws0.length;
  const wids = ws0.map((w) => w.primitiveId);
  out.wireDel = wids.length ? await eda.sch_PrimitiveWire.delete(wids).catch((e) => 'ERR ' + String(e).slice(0, 100)) : null;
  await sleep(1200);
  out.wiresAfterDel = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  // 2) 重建保留单引脚桩线（原坐标）
  for (let i = 0; i < KEPT.length; i++) {
    const k = KEPT[i];
    try {
      const w = await eda.sch_PrimitiveWire.create(k.segs, k.net);
      if (w && (w.primitiveId || typeof w === 'string')) out.keptCreated++;
      else out.keptErr.push([k.net, k.segs, String(w).slice(0, 60)]);
    } catch (e) { out.keptErr.push([k.net, k.segs, String(e).slice(0, 100)]); }
    await sleep(120);
  }
  await sleep(500);
  // 3) 创建簇内连接走线（同一 net 的多次 create 会并入同一 WIRE 组，端点落段内时自动打断）
  //    仅首条传 net（播种唯一一个 Name 属性），后续不传 net 自动继承，避免 ONENETNAME
  for (let i = 0; i < ROUTES.length; i++) {
    const r = ROUTES[i];
    try {
      const w = r.seed ? await eda.sch_PrimitiveWire.create(r.segs, r.net)
                       : await eda.sch_PrimitiveWire.create(r.segs);
      if (w && (w.primitiveId || typeof w === 'string')) out.created++;
      else out.routeErr.push([r.net, r.segs, String(w).slice(0, 60)]);
    } catch (e) { out.routeErr.push([r.net, r.segs, String(e).slice(0, 120)]); }
    await sleep(120);
  }
  await sleep(1500);
  out.wiresAfter = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  out.expected = KEPT.length + ROUTES.length;
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 80);
  out.drcHead = Array.isArray(drc) ? drc.slice(0, 10).map((e) => e.type + ':' + (e.rule || '')) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 400); }
return out;
