// 截图：把当前文档画布渲染成 PNG（整页优先）
// 用法: invoke --code-file scripts/audit/shot.js --args '{"fit":true,"outName":"live"}'
// 返回 { project, docTitle, blobSize, b64 } —— 本地用 design/save-shot.py 解码落盘
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const fit = args.fit !== false;

const info = await eda.dmt_Project.getCurrentProjectInfo();
const ret = { project: info && info.friendlyName ? info.friendlyName : info };

if (fit) {
  try { await eda.dmt_EditorControl.zoomToAllPrimitives(); } catch (e) { ret.zoomErr = String(e); }
  await new Promise((r) => setTimeout(r, 900));
}

const blob = await eda.dmt_EditorControl.getCurrentRenderedAreaImage();
if (!blob) throw new Error('IMAGE_NULL');
ret.blobSize = blob.size;
ret.b64 = await new Promise((res, rej) => {
  const r = new FileReader();
  r.onload = () => res(String(r.result).split(',')[1] || '');
  r.onerror = rej;
  r.readAsDataURL(blob);
});
return ret;
