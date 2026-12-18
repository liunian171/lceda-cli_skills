// 只读：列出当前页 WIRE 组 + 组级 NET/Name 属性 + DRC 明细
const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
const rows = ws.map((w) => {
  const id = w.primitiveId;
  const la = attrs.filter((a) => a.parentPrimitiveId === id).map((a) => ({
    id: a.primitiveId, key: a.key, val: String(a.value), x: a.x, y: a.y, rot: a.rotation, vis: a.valueVisible, kv: a.keyVisible,
  }));
  return { id, net: String(w.net || ''), nSeg: (w.getState_Line ? (w.getState_Line() || []).length : -1), attrs: la };
});
const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + e);
const d = Array.isArray(drc) ? drc.map((e) => JSON.stringify(e).slice(0, 300)) : String(drc).slice(0, 300);
return { wires: rows, drcN: Array.isArray(drc) ? drc.length : -1, drc: d };
