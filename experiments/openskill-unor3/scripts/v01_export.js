// Save current doc source/exports + render PNG. args: {tag:'v1', pngWidth: 2338}
const args = __CLI__.args || {};
const tag = args.tag || 'v1';
const base = 'D:/666Workplace/uno-r3-by-openskill/';
const out = {};
async function save(name, blob) {
  try {
    if (!blob) { out[name] = 'undefined'; return; }
    const ok = await eda.sys_FileSystem.saveFileToFileSystem(base + name, blob);
    out[name] = { name: blob.name, size: blob.size, ok };
  } catch (e) { out[name] = 'ERR ' + String(e).slice(0, 200); }
}
// 1. raw page source
let src = null;
try { src = await eda.sys_FileManager.getDocumentSource(); out.srcLen = src ? src.length : 0; } catch (e) { out.srcErr = String(e); }
if (src) await save('export/' + tag + '_page_src.esch2', new Blob([src], { type: 'text/plain;charset=utf-8' }));
// 2. document file (full esch2 with symbols?)
try {
  const f = await eda.sys_FileManager.getDocumentFile('UNO_R3_' + tag);
  out.docFile = f ? { name: f.name, size: f.size } : 'undefined';
  if (f) await save('export/UNO_R3_' + tag + '.esch2', f);
} catch (e) { out.docFileErr = String(e).slice(0, 200); }
// 3. project file
try {
  const f = await eda.sys_FileManager.getProjectFile('UNO_R3_' + tag);
  out.projFile = f ? { name: f.name, size: f.size } : 'undefined';
  if (f) await save('export/UNO_R3_' + tag + '.epru', f);
} catch (e) { out.projFileErr = String(e).slice(0, 200); }
// 4. PNG full page
try {
  const res = args.pngWidth ? { width: args.pngWidth } : undefined;
  const f = await eda.sch_ManufactureData.getPngFile('UNO_R3_' + tag, res);
  out.png = f ? { name: f.name, size: f.size } : 'undefined';
  if (f) await save('shots/' + tag + '_full.png', f);
} catch (e) { out.pngErr = String(e).slice(0, 200); }
return out;
