/**
 * dump-page.js —— 只读导出「当前激活图页」完整几何：器件+引脚 / 导线 / 标签 / 矩形 / 文本
 *
 * 用法：先激活图页（或 openDocument 后调用），再
 *   lceda-pro invoke --session <sid> --code-file scripts/audit/dump-page.js > design/xxx.json
 * 输出 value = { cur:{uuid,name}, comps:[{id,des,name,x,y,pins:[{n,name,x,y,nc}]}],
 *                wires:[{id,net,line}], labels:[{id,key,text,x,y,rot,visible,parent}],
 *                rects:[{id,x,y,w,h}], texts:[{id,content,x,y,fontSize,bold}] }
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
await eda.sch_Document.waitForAllDocsConsistent();
await sleep(300);

const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
const out = { cur: cur ? { uuid: cur.uuid, name: cur.name } : null };

const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
out.comps = [];
for (const c of cs) {
  const id = c.primitiveId;
  let des = null, name = null, x = null, y = null;
  try { des = c.getState_Designator(); name = c.getState_Name(); x = c.getState_X(); y = c.getState_Y(); } catch (e) {}
  let ps = [];
  try { ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []; } catch (e) {}
  out.comps.push({
    id, des, name, x, y,
    pins: ps.map((p) => ({
      n: String(p.pinNumber ?? p.number ?? ''),
      name: p.pinName || p.name || null,
      x: p.x, y: p.y, nc: p.noConnected === true,
    })),
  });
}

const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
out.wires = ws.map((w) => ({
  id: w.primitiveId, net: String(w.net || ''), line: w.line,
}));

const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
out.labels = attrs
  .filter((a) => (a.key === 'Name' || a.key === 'Global Net Name') && a.value != null && String(a.value) !== '')
  .filter((a) => {
    // 只保留挂在导线/符号上的可见网络标签；排除器件本体属性（parent=器件且坐标 0/0 占位）
    if (a.key === 'Global Net Name') return true;
    const pid = a.parentPrimitiveId || null;
    return pid && !out.comps.some((c) => c.id === pid);
  })
  .map((a) => ({
    id: a.primitiveId, key: a.key, text: String(a.value),
    x: a.x, y: a.y, rot: a.rotation, visible: a.valueVisible !== false, parent: a.parentPrimitiveId || null,
  }));

const rs = (await eda.sch_PrimitiveRectangle.getAll()) || [];
out.rects = rs.map((r) => {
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
out.texts = ts.map((t) => ({
  id: t.primitiveId, content: String(t.content || ''), x: t.x, y: t.y,
  fontSize: t.fontSize, bold: t.bold, alignMode: t.alignMode,
}));

return out;
