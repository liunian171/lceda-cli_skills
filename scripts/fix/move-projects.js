/**
 * move-projects.js —— 把指定工程移入文件夹（工程树操作，不动图元数据）
 *
 * 用法: --code-file scripts/fix/move-projects.js \
 *   --args '{"folderName":"USB拓展坞·AI副本","projectUuids":["d458c680…","460ca605…"]}'
 *
 * 要点（实测/文档）：
 *  - createFolder(folderName, teamUuid, parentFolderUuid?, description?) → uuid | undefined
 *  - moveProjectToFolder(projectUuid, folderUuid?) → boolean；folderUuid 省略 = 移回根目录
 *  - 工程树异步：创建/移动后必须等 1.5s 再回读，否则拿到旧数据（remarks 明示）
 *  - 幂等：同名文件夹已存在则复用，不重复创建
 *  - 记录每个工程移动前的 folderUuid，便于回退
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const folderName = args.folderName;
const projectUuids = args.projectUuids || [];
if (!folderName) throw new Error('MISSING_folderName');

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const info = await eda.dmt_Project.getCurrentProjectInfo();
const teamUuid = info.teamUuid;

// ---- 1. 建/复用文件夹 ----
const existing = (await eda.dmt_Folder.getAllFoldersUuid(teamUuid)) || [];
let folderUuid = null;
let created = false;
for (const fu of existing) {
  const f = await eda.dmt_Folder.getFolderInfo(teamUuid, fu);
  if (f && (f.folderName || f.name) === folderName) { folderUuid = fu; break; }
}
if (!folderUuid) {
  folderUuid = await eda.dmt_Folder.createFolder(folderName, teamUuid);
  created = true;
}
await sleep(1600);

// ---- 2. 记录原位置 ----
const before = [];
for (const pu of projectUuids) {
  const p = await eda.dmt_Project.getProjectInfo(pu);
  before.push({ uuid: pu, name: p && (p.friendlyName || p.name), folder: (p && p.folderUuid) || null });
}

// ---- 3. 移动（位置参数优先，对象形式兜底）----
const moves = [];
for (const pu of projectUuids) {
  let ok = null, form = null, err = null;
  try { ok = await eda.dmt_Project.moveProjectToFolder(pu, folderUuid); form = '(pu,fu)'; }
  catch (e) {
    err = String(e).slice(0, 120);
    try { ok = await eda.dmt_Project.moveProjectToFolder({ projectUuid: pu, folderUuid }); form = '({pu,fu})'; err = null; }
    catch (e2) { err = String(e2).slice(0, 120); }
  }
  moves.push({ uuid: pu, ok, form, err });
}
await sleep(1800);

// ---- 4. 回读验证 ----
const after = [];
const all = (await eda.dmt_Project.getAllProjectsUuid(teamUuid)) || [];
for (const pu of all) {
  const p = await eda.dmt_Project.getProjectInfo(pu);
  if (!p) continue;
  if (projectUuids.indexOf(pu) >= 0) {
    after.push({ uuid: pu, name: p.friendlyName || p.name, folder: p.folderUuid || null, inTarget: p.folderUuid === folderUuid });
  }
}
const folderInfo = await eda.dmt_Folder.getFolderInfo(teamUuid, folderUuid);

return {
  folderName, folderUuid, created, teamUuid,
  moved: moves, before,
  verified: after,
  allInTarget: after.length === projectUuids.length && after.every((x) => x.inTarget),
  folderExists: !!(folderInfo && (folderInfo.folderName || folderInfo.name)),
  folderParent: folderInfo && folderInfo.parentFolderUuid,
};
