// 探针A：Source 路径放器件 + 引脚几何 + 同名网络是否跨组合并
const A = __CLI__.args;
const base = { projectId: A.projectId, schematicName: 'Schematic1', pageName: 'P1' };
const out = { tag: 'probeA', base };

const r = await eda.sch_SourcePrimitiveComponent.add({
  ...base, libraryUuid: A.libraryUuid || 'lcsc', name: '0603WAF1002T5E',
  x: 200, y: 200, designator: 'R1', rotation: 0, mirror: false,
});
out.add1 = r;

if (r.ok) {
  const id = r.value.primitiveId;
  const g = await eda.sch_SourcePin.getGeometry({ ...base, primitiveId: id });
  out.pins = g.ok ? g.value : g.error;
}
return out;
