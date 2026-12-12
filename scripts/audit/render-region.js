// 用 sch_Document.renderRegion 精确渲染（不依赖 GUI 视口，永远是最新数据）
// 用法: --args '{"region":{"minX":90,"minY":600,"maxX":200,"maxY":700},"width":1400,"format":"png"}'
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PROJECT = args.projectId || '460ca6057dbd4eb98d4ab3bd9b4e5908';
const SCH = args.schematicName || 'Schematic1';
const PAGE = args.pageName || 'P1';

const toB64 = (f) => new Promise((res, rej) => {
  const r = new FileReader();
  r.onload = () => res(String(r.result).split(',')[1] || '');
  r.onerror = rej;
  r.readAsDataURL(f);
});

const opt = {
  projectId: PROJECT, schematicName: SCH, pageName: PAGE,
  region: args.region, format: args.format || 'png',
};
if (args.width) opt.width = args.width;

// 注意：renderRegion 自身也返回 {ok, value:File} —— 与 CLI 信封同构，必须再剥一层
const res = await eda.sch_Document.renderRegion(opt);
const file = res && res.value instanceof Blob ? res.value : res;
if (!(file instanceof Blob)) throw new Error('RENDER_NOT_BLOB:' + Object.prototype.toString.call(file));
return { size: file.size, type: file.type, region: args.region, width: args.width || null, b64: await toB64(file) };
