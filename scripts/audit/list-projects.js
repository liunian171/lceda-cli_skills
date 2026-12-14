/**
 * list-projects.js —— 只读：列出当前团队下所有工程 + 现有文件夹，用于归集副本
 *
 * 为什么需要：工程树里同名「USB拓展坞」有 3 个（原件 / AI测试副本 / 修复验证），
 * 肉眼分不清哪个能删。此脚本给出 uuid / 名称 / 描述 / 文件夹归属 / 时间戳。
 *
 * 用法: --code-file scripts/audit/list-projects.js
 */
const info = await eda.dmt_Project.getCurrentProjectInfo();
const teamUuid = info && info.teamUuid;
const curUuid = info && info.uuid;

const short = (u) => (u ? String(u).slice(0, 8) : null);

// ---- 文件夹 ----
let folders = [];
try {
  const folderUuids = await eda.dmt_Folder.getAllFoldersUuid(teamUuid);
  for (const fu of folderUuids || []) {
    const f = await eda.dmt_Folder.getFolderInfo(teamUuid, fu);
    if (f) folders.push({
      uuid: fu, name: f.folderName || f.name || null,
      parent: f.parentFolderUuid || null,
      isRoot: f.parentFolderUuid === teamUuid,
      desc: f.description || '',
    });
  }
} catch (e) { folders = [{ err: String(e).slice(0, 120) }]; }

// ---- 工程 ----
let projects = [];
try {
  // ★ 必须位置参数：传 {teamUuid} 返回空数组且不报错（P34）
  const uuids = await eda.dmt_Project.getAllProjectsUuid(teamUuid);
  for (const pu of uuids || []) {
    let p = null;
    try { p = await eda.dmt_Project.getProjectInfo(pu); } catch (e) { p = null; }
    if (!p) { projects.push({ uuid: pu, err: 'getProjectInfo failed' }); continue; }
    projects.push({
      uuid: pu, short: short(pu),
      name: p.friendlyName || p.projectFriendlyName || p.name || null,
      desc: (p.description || p.projectDescription || '').slice(0, 60),
      folder: p.folderUuid || null,
      collab: p.collaborationMode || null,
      isCurrent: pu === curUuid,
    });
  }
} catch (e) { projects = [{ err: String(e).slice(0, 160) }]; }

return {
  current: { uuid: curUuid, short: short(curUuid), name: info && (info.projectFriendlyName || info.name) },
  teamUuid,
  folderCount: folders.length,
  folders,
  projectCount: projects.length,
  projects,
};
