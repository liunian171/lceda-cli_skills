// 渲染 UNO R3 原理图整页 → base64（用 sch_Document.renderRegion，源数据直出）
const A = __CLI__.args;
const res = await eda.sch_Document.renderRegion({
  projectId: A.projectId,
  schematicName: 'Schematic1',
  pageName: 'P1',
  region: { minX: A.minX, minY: A.minY, maxX: A.maxX, maxY: A.maxY },
  width: A.width || 1800,
  format: 'png',
});
const file = res && res.value instanceof Blob ? res.value : (res instanceof Blob ? res : null);
if (!file) return { ok: false, raw: String(res) };
const b64 = await new Promise((resolve, reject) => {
  const r = new FileReader();
  r.onload = () => resolve(String(r.result).split(',')[1] || '');
  r.onerror = reject;
  r.readAsDataURL(file);
});
return { ok: true, size: file.size, b64 };
