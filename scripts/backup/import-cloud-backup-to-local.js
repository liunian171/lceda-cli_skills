/**
 * import-cloud-backup-to-local.js —— 将本地只读的云端 .epro2 备份导入为客户端本地工程（新建副本）
 *
 * 仅调用 sys_FileManager.importProjectByProjectFile 的
 * "Offline Client Local Path" 保存形态；不改云端工程，不覆盖同名本地工程。
 *
 * 用法（PowerShell 的 --args 有转义坑，建议用 Python subprocess 参数数组）:
 *   python -c "import subprocess; subprocess.run(['lceda-pro','invoke','--session','<sid>',
 *     '--code-file','scripts/backup/import-cloud-backup-to-local.js','--args',
 *     '{\"source\":\"...\",\"folderPath\":\"D:/666WorkSpace/LCEDA_WorkSpace/UNO-R3-local\"}'])"
 *
 * 前置：源 .epro2 必须已复制到 getEdaPath() 可读范围（如 <edaPath>\wb-backups\）；
 *       folderPath 须已存在。导入只创建本地副本，不自动打开。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
if (!args.source || !args.folderPath) throw new Error('ARGS_REQUIRED source folderPath');

const base = await eda.sys_FileSystem.getEdaPath();
const source = String(args.source).replaceAll('/', '\\');
if (!source.toLowerCase().startsWith(String(base).toLowerCase() + '\\')) {
  throw new Error('SOURCE_OUTSIDE_EDA_PATH ' + source);
}

const file = await eda.sys_FileSystem.readFileFromFileSystem(source);
if (!file) throw new Error('READ_FAILED ' + source);

const result = await eda.sys_FileManager.importProjectByProjectFile(
  file,
  'EasyEDA Pro',
  { importOption: 'ImportDocument' },
  {
    operation: 'Offline Client Local Path',
    folderPath: String(args.folderPath),
  },
);

return {
  ok: !!result,
  source,
  sourceFileName: file.name,
  sourceBytes: file.size,
  folderPath: String(args.folderPath),
  imported: result ? {
    itemType: result.itemType,
    uuid: result.uuid,
    friendlyName: result.friendlyName,
    teamUuid: result.teamUuid,
    folderUuid: result.folderUuid,
  } : null,
};
