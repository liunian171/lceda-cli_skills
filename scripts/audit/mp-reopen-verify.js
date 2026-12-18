// 持久化复核：关闭三页标签 → 逐页重新打开 → 读取计数/位号/名称/DRC
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PID = '50890104b60a4ad58b9ec7504028c606';
const PAGES = [
  ['P1', '1ea7c759aced6d86'],
  ['P2', '0603b73e03590200'],
  ['P3', '602cb164be67eaef'],
  ['P4', '0fd386047b36706a'], // 项目明细表（唯一显示明细表的专用页）
];
const out = { closed: [], pages: {} };
try {
  for (const [tag, uuid] of PAGES) {
    try { out.closed.push([tag, await eda.dmt_EditorControl.closeDocument(uuid + '@' + PID)]); } catch (e) { out.closed.push([tag, 'ERR ' + String(e).slice(0, 60)]); }
  }
  await sleep(800);
  for (const [tag, uuid] of PAGES) {
    const o = {};
    try {
      o.open = await eda.dmt_EditorControl.openDocument(uuid).catch((e) => 'ERR ' + String(e).slice(0, 80));
      o.ready = await eda.dmt_EditorControl.waitForDocumentReady(uuid, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
      await sleep(1500);
      const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
      o.cur = cur && cur.name;
      const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
      o.comps = cs.map((c) => {
        let d = null, n = null, x = null, y = null;
        try { d = c.getState_Designator(); n = c.getState_Name(); x = c.getState_X(); y = c.getState_Y(); } catch (e) {}
        return { id: c.primitiveId, des: d, nm: n, x, y };
      });
      const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
      o.wires = ws.length;
      o.texts = ((await eda.sch_PrimitiveText.getAll()) || []).map((t) => String(t.content || ''));
      o.rects = ((await eda.sch_PrimitiveRectangle.getAll()) || []).length;
      const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
      o.drcN = Array.isArray(drc) ? drc.length : String(drc);
      o.drcHead = Array.isArray(drc) ? drc.slice(0, 5).map((e) => e.type + ':' + (e.rule || '')) : [];
    } catch (e) { o.err = String((e && e.stack) || e).slice(0, 300); }
    out.pages[tag] = o;
  }
  out.pageList = (await eda.dmt_Schematic.getCurrentSchematicAllSchematicPagesInfo()).map((p) => [p.uuid, p.name]);
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 400); }
return out;
