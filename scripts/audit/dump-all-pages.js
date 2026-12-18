/**
 * dump-all-pages.js —— 只读导出 P1~P3 每页完整几何（器件+引脚 / 导线 / 标签 / 矩形 / 文本）
 * 用法：lceda-pro invoke --session <sid> --code-file scripts/audit/dump-all-pages.js > design/xxx.json
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PID = '50890104b60a4ad58b9ec7504028c606';
const ARGS = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
let PAGES = [
  ['P1', '1ea7c759aced6d86'],
  ['P2', '0603b73e03590200'],
  ['P3', '602cb164be67eaef'],
];
if (ARGS.only) PAGES = PAGES.filter((p) => ARGS.only.includes(p[0]));
const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const out = [];
  for (let i = 0; i + 3 < line.length; i += 2) out.push([line[i], line[i + 1], line[i + 2], line[i + 3]]);
  return out;
};
const out = { pages: {} };
for (const [tag, uuid] of PAGES) {
  const o = {};
  try {
    const tab = uuid + '@' + PID;
    await eda.dmt_EditorControl.openDocument(uuid);
    await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => null);
    await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
    await sleep(1200);
    const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
    o.cur = cur ? { uuid: cur.uuid, name: cur.name } : null;
    if (!cur || cur.uuid !== uuid) throw new Error('NOT_ACTIVE:' + (cur && cur.name));

    const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
    o.comps = [];
    for (const c of cs) {
      const id = c.primitiveId;
      let des = null, name = null, x = null, y = null;
      try { des = c.getState_Designator(); name = c.getState_Name(); x = c.getState_X(); y = c.getState_Y(); } catch (e) {}
      let ps = [];
      try { ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []; } catch (e) {}
      o.comps.push({
        id, des, name, x, y,
        pins: ps.map((p) => ({
          n: String(p.pinNumber ?? p.number ?? ''),
          name: p.pinName || p.name || null,
          x: p.x, y: p.y, nc: p.noConnected === true,
        })),
      });
    }

    const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
    o.wires = ws.map((w) => {
      let ln = w.line;
      try { if (typeof w.getState_Line === 'function') ln = w.getState_Line(); } catch (e) {}
      let segs = toSegs(ln);
      // getState_Line 可能返回 [[x1,y1],[x2,y2],...] 顶点链形式
      if (segs.length && segs.every((s) => s[2] === undefined)) {
        const pts = ln.map((p) => [p[0], p[1]]);
        segs = [];
        for (let i = 0; i + 1 < pts.length; i++) segs.push([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]]);
      }
      let col = null;
      try { col = w.getState_Color ? w.getState_Color() : null; } catch (e) {}
      return { id: w.primitiveId, net: String(w.net || ''), segs, color: col };
    });

    const compIds = new Set(o.comps.map((c) => c.id));
    const wireIds = new Set(o.wires.map((w) => w.id));
    const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
    o.labels = attrs
      .filter((a) => (a.key === 'Name' || a.key === 'Global Net Name') && a.value != null && String(a.value) !== '')
      .map((a) => ({
        id: a.primitiveId, key: a.key, text: String(a.value),
        x: a.x, y: a.y, rot: a.rotation, visible: a.valueVisible !== false,
        parent: a.parentPrimitiveId || null,
        parentKind: wireIds.has(a.parentPrimitiveId) ? 'wire' : (compIds.has(a.parentPrimitiveId) ? 'comp' : 'other'),
      }));

    const rs = (await eda.sch_PrimitiveRectangle.getAll()) || [];
    o.rects = rs.map((r) => {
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

    const ts = (await eda.sch_PrimitiveText.getAll()) || [];
    o.texts = ts.map((t) => ({
      id: t.primitiveId, content: String(t.content || ''), x: t.x, y: t.y,
      fontSize: t.fontSize, bold: t.bold, alignMode: t.alignMode,
    }));
  } catch (e) { o.err = String((e && e.stack) || e).slice(0, 400); }
  out.pages[tag] = o;
}
return out;
