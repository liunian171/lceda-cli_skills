// 选中 → 缩放 → 连截多帧，返回最后一帧（规避「截图落后一帧」）
// 用法: --args '{"ids":["e1202"],"frames":3,"waitMs":1500}'
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const ids = args.ids || [];
const frames = args.frames || 3;
const waitMs = args.waitMs || 1500;
const ret = { ids, frames: [] };

const grab = async () => {
  const blob = await eda.dmt_EditorControl.getCurrentRenderedAreaImage();
  return await new Promise((res, rej) => {
    const r = new FileReader();
    r.onload = () => res({ size: blob.size, b64: String(r.result).split(',')[1] || '' });
    r.onerror = rej;
    r.readAsDataURL(blob);
  });
};

if (ids.length) {
  try { ret.selected = await eda.sch_SelectControl.doSelectPrimitives(ids); } catch (e) { ret.selErr = String(e).slice(0, 150); }
  try { ret.zoom = await eda.dmt_EditorControl.zoomToSelectedPrimitives(); } catch (e) { ret.zoomErr = String(e).slice(0, 150); }
} else if (args.region) {
  try { ret.zoom = await eda.dmt_EditorControl.zoomToRegion(args.region); } catch (e) { ret.zoomErr = String(e).slice(0, 150); }
} else {
  try { ret.zoom = await eda.dmt_EditorControl.zoomToAllPrimitives(); } catch (e) { ret.zoomErr = String(e).slice(0, 150); }
}

let last = null;
for (let i = 0; i < frames; i++) {
  await new Promise((r) => setTimeout(r, waitMs));
  const f = await grab();
  ret.frames.push({ i, size: f.size, len: f.b64.length });
  last = f;
}
ret.blobSize = last.size;
ret.b64 = last.b64;
if (args.clear) { try { await eda.sch_SelectControl.clearSelected(); } catch (e) {} }
return ret;
