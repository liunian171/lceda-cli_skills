// 选中指定图元 → 缩放到选中 → 截图（最可靠的"看到某根线"手段）
// 用法: --args '{"ids":["e1202"]}'
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const ids = args.ids || [];
const ret = { ids };

try {
  ret.selected = await eda.sch_SelectControl.doSelectPrimitives(ids);
} catch (e) { ret.selErr = String(e).slice(0, 200); }
try {
  ret.zoom = await eda.dmt_EditorControl.zoomToSelectedPrimitives();
} catch (e) { ret.zoomErr = String(e).slice(0, 200); }
await new Promise((r) => setTimeout(r, 1200));

const blob = await eda.dmt_EditorControl.getCurrentRenderedAreaImage();
ret.blobSize = blob && blob.size;
ret.b64 = await new Promise((res, rej) => {
  const r = new FileReader();
  r.onload = () => res(String(r.result).split(',')[1] || '');
  r.onerror = rej;
  r.readAsDataURL(blob);
});
if (args.clear) { try { await eda.sch_SelectControl.clearSelected(); } catch (e) {} }
return ret;
