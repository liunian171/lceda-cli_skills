// 区域截图：缩放到指定画布区域后截视口
// 用法: --args '{"region":[100,600,200,700]}'  不带 region 则整页
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const ret = {};

let zoomed = 'none';
if (args.region) {
  const [x1, y1, x2, y2] = args.region;
  const tries = [
    () => eda.dmt_EditorControl.zoomToRegion([x1, y1, x2, y2]),
    () => eda.dmt_EditorControl.zoomToRegion(x1, y1, x2, y2),
    () => eda.dmt_EditorControl.zoomToRegion({ x1, y1, x2, y2 }),
    () => eda.dmt_EditorControl.zoomToRegion({ left: x1, top: y1, right: x2, bottom: y2 }),
  ];
  for (let i = 0; i < tries.length; i++) {
    try { const r = await tries[i](); zoomed = 'try' + i + ':' + JSON.stringify(r); break; }
    catch (e) { ret['err' + i] = String(e).slice(0, 120); }
  }
} else {
  try { await eda.dmt_EditorControl.zoomToAllPrimitives(); zoomed = 'all'; } catch (e) { ret.zoomErr = String(e); }
}
ret.zoomed = zoomed;
await new Promise((r) => setTimeout(r, 1200));

const blob = await eda.dmt_EditorControl.getCurrentRenderedAreaImage();
ret.blobSize = blob && blob.size;
ret.b64 = await new Promise((res, rej) => {
  const r = new FileReader();
  r.onload = () => res(String(r.result).split(',')[1] || '');
  r.onerror = rej;
  r.readAsDataURL(blob);
});
return ret;
