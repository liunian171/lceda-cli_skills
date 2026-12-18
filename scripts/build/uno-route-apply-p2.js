// 自动生成：UNO R3 簇内走线重建 P2（电源与复位指示）
// 删旧导线 → 重建保留单引脚桩线 → 按计划创建簇内连接走线 → save
const PAGE_UUID = '0603b73e03590200';
const PAGE_NAME = '电源与复位指示';
const KEPT = [{"net": "VIN", "segs": [[70, 370, 130, 370]]}, {"net": "+5V", "segs": [[520, 380, 460, 380]]}, {"net": "DTR", "segs": [[360, 310, 420, 310]]}, {"net": "+5V", "segs": [[690, 350, 750, 350]]}, {"net": "D13", "segs": [[890, 350, 950, 350]]}];
const ROUTES = [{"net": "+3V3", "segs": [[210.0, 460.0, 215.0, 460.0], [215.0, 460.0, 215.0, 415.0], [215.0, 415.0, 75.0, 415.0], [75.0, 415.0, 75.0, 460.0], [75.0, 460.0, 100.0, 460.0]], "seed": true}, {"net": "+3V3", "segs": [[130.0, 300.0, 125.0, 300.0], [125.0, 300.0, 125.0, 360.0], [125.0, 360.0, 135.0, 360.0], [135.0, 360.0, 135.0, 415.0]], "seed": false}, {"net": "+5V", "segs": [[100.0, 450.0, 95.0, 450.0], [95.0, 450.0, 95.0, 420.0], [95.0, 420.0, 175.0, 420.0], [175.0, 420.0, 175.0, 370.0], [175.0, 370.0, 170.0, 370.0]], "seed": true}, {"net": "GND", "segs": [[170.0, 300.0, 175.0, 300.0], [175.0, 300.0, 175.0, 330.0], [175.0, 330.0, 65.0, 330.0], [65.0, 330.0, 65.0, 470.0], [65.0, 470.0, 100.0, 470.0]], "seed": true}, {"net": "GND", "segs": [[420.0, 430.0, 415.0, 430.0], [415.0, 430.0, 415.0, 420.0], [415.0, 420.0, 465.0, 420.0], [465.0, 420.0, 465.0, 430.0], [465.0, 430.0, 460.0, 430.0]], "seed": true}, {"net": "RESET", "segs": [[420.0, 460.0, 395.0, 460.0], [395.0, 460.0, 395.0, 380.0], [395.0, 380.0, 420.0, 380.0]], "seed": true}, {"net": "RESET", "segs": [[460.0, 460.0, 465.0, 460.0], [465.0, 460.0, 465.0, 490.0], [465.0, 490.0, 415.0, 490.0], [415.0, 490.0, 415.0, 460.0]], "seed": false}, {"net": "RESET", "segs": [[460.0, 310.0, 465.0, 310.0], [465.0, 310.0, 465.0, 350.0], [465.0, 350.0, 415.0, 350.0], [415.0, 350.0, 415.0, 380.0]], "seed": false}, {"net": "D13_LED", "segs": [[950.0, 425.0, 945.0, 425.0], [945.0, 425.0, 945.0, 380.0], [945.0, 380.0, 995.0, 380.0], [995.0, 380.0, 995.0, 350.0], [995.0, 350.0, 990.0, 350.0]], "seed": true}, {"net": "GND", "segs": [[990.0, 425.0, 995.0, 425.0], [995.0, 425.0, 995.0, 460.0], [995.0, 460.0, 745.0, 460.0], [745.0, 460.0, 745.0, 430.0], [745.0, 430.0, 750.0, 430.0]], "seed": true}, {"net": "PWR_LED", "segs": [[790.0, 350.0, 795.0, 350.0], [795.0, 350.0, 795.0, 430.0], [795.0, 430.0, 790.0, 430.0]], "seed": true}];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P2', created: 0, keptCreated: 0, keptErr: [], routeErr: [], steps: [] };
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
