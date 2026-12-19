/**
 * export-cloud-projects.js —— 只读导出本期工程引用的云端工程为本地 .epro2
 *
 * 仅调用 getProjectFileByProjectUuid；不改图元、不保存/重命名/移动云端工程。
 * 写入点：客户端 getEdaPath()/wb-backups/cloud-backup-<UTC stamp>/（不越权写外部目录），
 * 之后由 PowerShell 复制到仓库的 design/cloud-backups/<日期>/ 并逐包校验。
 *
 * 用法: lceda-pro invoke --session <SID> --timeout 300000 \
 *          --code-file scripts/backup/export-cloud-projects.js
 * 或传 {"projects":[{"uuid":"...","name":"..."}]} 覆盖默认清单。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const DEFAULT = [
  { uuid: 'c963cd8148dc4a7d808dea894826967b', name: 'USB拓展坞', role: 'USB 拓展坞原件（正式基线）' },
  { uuid: 'd458c680c8f14b8eac6d55df59e80e9a', name: 'USB拓展坞-AI测试副本', role: 'USB 拓展坞 AI 测试副本（历史损坏件）' },
  { uuid: '460ca6057dbd4eb98d4ab3bd9b4e5908', name: 'USB拓展坞-AI修复验证', role: 'USB 拓展坞 AI 修复验证（历史归档）' },
  { uuid: '50890104b60a4ad58b9ec7504028c606', name: 'Arduino UNO R3 最小系统板 · 原理图', role: 'UNO R3 主工程（当前）' },
  { uuid: 'aa2731c417644e8da2796cf3268d75e0', name: 'Arduino UNO R3 最小系统板', role: 'UNO R3 开源 skill 实验工程' },
  { uuid: 'c037499e554647fba12a601efb40204b', name: '立创·庐山派Lite-K230D-CanMV开发板_copy', role: 'K230D 只读规范参考工程' },
];
const projects = Array.isArray(args.projects) && args.projects.length ? args.projects : DEFAULT;
const base = await eda.sys_FileSystem.getEdaPath();
const stamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
const dir = base + '\\wb-backups\\cloud-backup-' + stamp;
const result = { kind: 'cloud-project-export', createdAt: new Date().toISOString(), dir, results: [] };
try {
  const created = await eda.sys_FileSystem.createDirectoryInFileSystem(dir);
  result.mkdir = created;
} catch (e) { result.mkdirError = String(e).slice(0, 200); }
for (const p of projects) {
  const short = String(p.uuid).slice(0, 8);
  const safeName = String(p.name).replace(/[\\/:*?"<>|]/g, '_');
  const fileName = short + '__' + safeName + '.epro2';
  const row = { uuid: p.uuid, requestedName: p.name, role: p.role || '', fileName, savedOk: false };
  try {
    const f = await eda.sys_FileManager.getProjectFileByProjectUuid(p.uuid, p.name);
    if (!f || typeof f.size !== 'number') throw new Error('NOT_FILE_OR_BLOB:' + Object.prototype.toString.call(f));
    row.originalBytes = f.size;
    row.type = Object.prototype.toString.call(f);
    const dest = dir + '\\' + fileName;
    row.savedOk = await eda.sys_FileSystem.saveFileToFileSystem(dest, new File([f], fileName, { type: 'application/octet-stream' }));
    row.savedPath = dest;
    if (row.savedOk !== true) throw new Error('SAVE_RETURNED_' + String(row.savedOk));
  } catch (e) { row.error = String(e).slice(0, 300); }
  result.results.push(row);
}
result.savedCount = result.results.filter((r) => r.savedOk === true).length;
result.failedCount = result.results.length - result.savedCount;
return result;
