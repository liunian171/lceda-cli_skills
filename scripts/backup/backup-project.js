/**
 * backup-project.js —— 工程本地备份（整包 .epro2 + 落盘到 EDA 目录）
 *
 * 为什么不用 getCurrentRenderedAreaImage 那种 base64 回传：
 *   sys_FileSystem.saveFileToFileSystem(path, File) 可直接写盘（返回 true/false），
 *   但**只能写 getEdaPath() 之下**（本机 = C:\Users\LNN\Documents\LCEDA-Pro）。
 *   所以流程是：EDA 写到自己的目录 → 本地脚本再归档到工作区 design/backups/。
 *
 * 用法: invoke --code-file scripts/backup/backup-project.js --args '{"tag":"pre-change"}'
 * 返回: { dir, saved:[{name,path,size}] }
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PID = args.projectId || '460ca6057dbd4eb98d4ab3bd9b4e5908';
const NAME = args.name || 'USB拓展坞-AI修复验证';
const TAG = (args.tag || 'snap').replace(/[^\w\-]/g, '_');

const base = await eda.sys_FileSystem.getEdaPath();
const stamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 15); // yyyymmddHHMMSS
const dir = base + '\\wb-backups\\' + TAG + '-' + stamp;

const out = { dir, saved: [], errors: [] };

try { await eda.sys_FileSystem.createDirectoryInFileSystem(dir); }
catch (e) { out.errors.push({ stage: 'mkdir', err: String(e).slice(0, 160) }); }

// ---- 1. 整包 .epro2（唯一 100% 可重导入的完整备份）----
try {
  const f = await eda.sys_FileManager.getProjectFileByProjectUuid(PID, NAME);
  if (!(f instanceof Blob)) throw new Error('NOT_BLOB:' + Object.prototype.toString.call(f));
  const path = dir + '\\project.epro2';
  const ok = await eda.sys_FileSystem.saveFileToFileSystem(path, new File([f], 'project.epro2', { type: 'application/octet-stream' }));
  out.saved.push({ name: 'project.epro2', path, size: f.size, ok });
} catch (e) { out.errors.push({ stage: 'epro2', err: String(e).slice(0, 200) }); }

// ---- 2. 逐文档源数据（纯文本，可 diff，配合 postprocess.py 拆成 per-doc）----
const DOCS = args.docs || {
  '2e50054eb3ec4fbd97473eda266bd795': 'sch-P1',
  '8308b32267a745dc9b2eddec4f119212': 'pcb',
};
for (const uuid of Object.keys(DOCS)) {
  try {
    const src = await eda.sys_FileManager.getDocumentSource(uuid);
    if (typeof src !== 'string') throw new Error('NOT_STRING:' + Object.prototype.toString.call(src));
    const path = dir + '\\' + DOCS[uuid] + '.epru';
    const ok = await eda.sys_FileSystem.saveFileToFileSystem(path, new File([src], DOCS[uuid] + '.epru', { type: 'text/plain' }));
    out.saved.push({ name: DOCS[uuid] + '.epru', path, size: src.length, ok });
  } catch (e) { out.errors.push({ stage: 'source:' + DOCS[uuid], err: String(e).slice(0, 200) }); }
}

// ---- 3. 清单 ----
const manifest = { projectId: PID, projectName: NAME, tag: TAG, stamp, createdAt: new Date().toISOString(), files: out.saved };
try {
  const mp = dir + '\\manifest.json';
  const ok = await eda.sys_FileSystem.saveFileToFileSystem(mp, new File([JSON.stringify(manifest, null, 2)], 'manifest.json', { type: 'application/json' }));
  out.saved.push({ name: 'manifest.json', path: mp, ok });
} catch (e) { out.errors.push({ stage: 'manifest', err: String(e).slice(0, 160) }); }

return out;
