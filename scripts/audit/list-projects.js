/**
 * list-projects.js —— 只读：列出当前团队下所有工程 + 现有文件夹，用于归集副本
 *
 * 为什么需要：工程树里同名「USB拓展坞」有 3 个（原件 / AI测试副本 / 修复验证），
 * 肉眼分不清哪个能删。此脚本给出 uuid / 名称 / 描述 / 文件夹归属 / 时间戳。
 *
 * 用法: --code-file scripts/audit/list-projects.js [--args '{"teamUuid":"..."}']
 * 未打开工程时 getCurrentProjectInfo() 为空，可显式传 teamUuid；文件夹归属按
 * getAllProjectsUuid(teamUuid, folderUuid) 反查（getProjectInfo.folderUuid 不回填，P34）。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
let info = null;
try { info = await eda.dmt_Project.getCurrentProjectInfo(); } catch (e) { info = null; }
const teamUuid = args.teamUuid || (info && info.teamUuid);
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

// folderUuid 在 getProjectInfo 中可能恒为空；用文件夹成员接口反查。
const membership = {};
for (const f of folders) {
  if (!f.uuid) continue;
  try {
    const ids = await eda.dmt_Project.getAllProjectsUuid(teamUuid, f.uuid);
    for (const pu of ids || []) {
      (membership[pu] = membership[pu] || []).push(f.uuid);
    }
  } catch (e) { f.membershipErr = String(e).slice(0, 120); }
}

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
      folder: p.folderUuid || (membership[pu] && membership[pu][0]) || null,
      folders: membership[pu] || [],
      collab: p.collaborationMode || null,
      isCurrent: pu === curUuid,
    });
  }
} catch (e) { projects = [{ err: String(e).slice(0, 160) }]; }

return {
  current: { uuid: curUuid, short: short(curUuid), name: info && (info.projectFriendlyName || info.name) },
  teamUuid,
  folderCount: folders.length,
  folders: folders.map((f) => {
    const members = Object.keys(membership).filter((pu) => membership[pu].includes(f.uuid));
    return { ...f, members };
  }),
  projectCount: projects.length,
  projects,
};
