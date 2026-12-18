// 多图页核验：逐页打开，采集器件/导线/标签/框/文本/DRC，供离线比对
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PAGES = [
  ['P1', '1ea7c759aced6d86'],
  ['P2', '0603b73e03590200'],
  ['P3', '602cb164be67eaef'],
  ['P4', '0fd386047b36706a'], // 项目明细表（唯一显示明细表的专用页）
];
const out = { pages: {} };
for (const [tag, uuid] of PAGES) {
  try {
    await eda.dmt_EditorControl.openDocument(uuid);
    await eda.dmt_EditorControl.waitForDocumentReady(uuid, 20000).catch(() => null);
    await sleep(1500);
    const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
    const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
    const comps = cs.map((c) => {
      const o = { id: c.primitiveId };
      try {
        o.des = c.getState_Designator();
        o.x = c.getState_X(); o.y = c.getState_Y();
      } catch (e) { o.err = String(e).slice(0, 60); }
      return o;
    });
    const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
    const wireIds = new Set(ws.map((w) => w.primitiveId));
    const wires = ws.map((w) => ({ id: w.primitiveId, net: w.net || '', line: w.line }));
    const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
    const labels = attrs
      .filter((a) => (a.key === 'Name' || a.key === 'Global Net Name') && a.value && a.valueVisible !== false && wireIds.has(a.parentPrimitiveId))
      .map((a) => ({ id: a.primitiveId, key: a.key, text: String(a.value), x: a.x, y: a.y, rot: a.rotation, parent: a.parentPrimitiveId }));
    const ts = (await eda.sch_PrimitiveText.getAll()) || [];
    const texts = ts.map((t) => ({ id: t.primitiveId, content: String(t.content || ''), x: t.x, y: t.y, fontSize: t.fontSize, bold: t.bold, alignMode: t.alignMode }));
    const rs = (await eda.sch_PrimitiveRectangle.getAll()) || [];
    const rects = rs.map((r) => {
      let st = {};
      try {
        st = {
          x: r.getState_TopLeftX ? r.getState_TopLeftX() : r.x,
          y: r.getState_TopLeftY ? r.getState_TopLeftY() : r.y,
          w: r.getState_Width ? r.getState_Width() : r.width,
          h: r.getState_Height ? r.getState_Height() : r.height,
        };
      } catch (e) { st.err = String(e).slice(0, 60); }
      return { id: r.primitiveId, ...st };
    });
    let drc = [];
    try { drc = await eda.sch_Drc.check(true, false, true); } catch (e) { drc = String(e).slice(0, 120); }
    out.pages[tag] = {
      uuid, cur: cur && cur.name,
      comps, wires, labels, texts,
      rectCount: rects.length, rects,
      drcN: Array.isArray(drc) ? drc.length : String(drc),
      drcHead: Array.isArray(drc) ? drc.slice(0, 6).map((e) => e.type + ':' + (e.rule || '')) : [],
    };
  } catch (e) { out.pages[tag] = { err: String((e && e.stack) || e).slice(0, 300) }; }
}
return out;
