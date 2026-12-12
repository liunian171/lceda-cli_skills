// 强制重绘：重新激活/打开文档 → 选中 → 缩放 → 带 tabId 截图
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const schDoc = args.doc || '2e50054eb3ec4fbd97473eda266bd795';
const ret = {};

try {
  ret.tabId = await eda.dmt_EditorControl.openDocument(schDoc);
} catch (e) { ret.openErr = String(e).slice(0, 200); }
try { ret.ready = await eda.dmt_EditorControl.waitForDocumentReady(schDoc, 30000); } catch (e) { ret.readyErr = String(e).slice(0, 120); }
await new Promise((r) => setTimeout(r, 1500));

if (args.ids && args.ids.length) {
  try { await eda.sch_SelectControl.doSelectPrimitives(args.ids); } catch (e) { ret.selErr = String(e).slice(0, 150); }
  try { ret.zoom = await eda.dmt_EditorControl.zoomToSelectedPrimitives(); } catch (e) { ret.zoomErr = String(e).slice(0, 150); }
} else {
  try { ret.zoom = await eda.dmt_EditorControl.zoomToAllPrimitives(); } catch (e) { ret.zoomErr = String(e).slice(0, 150); }
}
await new Promise((r) => setTimeout(r, 2500));

const blob = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(ret.tabId || undefined);
ret.blobSize = blob && blob.size;
ret.b64 = await new Promise((res, rej) => {
  const r = new FileReader();
  r.onload = () => res(String(r.result).split(',')[1] || '');
  r.onerror = rej;
  r.readAsDataURL(blob);
});
if (args.clear) { try { await eda.sch_SelectControl.clearSelected(); } catch (e) {} }
return ret;
