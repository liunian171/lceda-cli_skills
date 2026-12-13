// UNO R3 最小系统板 · 步骤1：建工程 + 建原理图文档 + 打开
// 用法：
//   lceda-pro invoke --session <sid> --timeout 120000 --code-file scripts/build/uno-r3-step1.js
const TAG = 'UnoR3MinSys';

const friendly = 'Arduino UNO R3 最小系统板 · 原理图';
const projName = 'uno-r3-minsys-' + Date.now();
const desc = [
  'UNO R3 最小系统板原理图（ATmega328P-AU + CH340C + 5V/3.3V 供电 + UNO R3 排针）',
  '',
  '【当前所处的开发阶段】AI Agent 直接操作 lceda-pro CLI 绘制原理图 —— 身份2「践行者」阶段，',
  '对应执行表 E16（原理图绘制）+ E9a（导线写入范式），全部元器件放置、网络命名、连线均由 CLI 完成，非 GUI 手绘。',
  '工程内所有图元均可由 CLI 回读与复现。',
].join('\n');

const projectUuid = await eda.dmt_Project.createProject(
  friendly,
  projName,
  undefined,
  undefined,
  desc
);
if (!projectUuid) throw new Error('createProject 返回 undefined');

await eda.dmt_Project.waitForReady().catch(() => false);
const opened = await eda.dmt_Project.openProject(projectUuid);
await eda.dmt_Project.waitForReady().catch(() => false);
const cur = await eda.dmt_Project.getCurrentProjectInfo().catch(() => null);

const schematicUuid = await eda.dmt_Schematic.createSchematic();
if (!schematicUuid) throw new Error('createSchematic 返回 undefined');
await eda.dmt_Project.waitForReady().catch(() => false);

const schInfo = await eda.dmt_Schematic.getSchematicInfo(schematicUuid);

let tabId = null, docReady = false;
try {
  tabId = await eda.dmt_EditorControl.openDocument(schematicUuid);
  docReady = await eda.dmt_EditorControl.waitForDocumentReady(schematicUuid, 30000);
} catch (e) {
  tabId = 'ERR:' + (e && e.message);
}

return {
  TAG,
  projectUuid,
  opened,
  currentProject: cur ? { uuid: cur.uuid, friendlyName: cur.friendlyName, name: cur.projectName || cur.name } : null,
  schematicUuid,
  schInfo,
  tabId,
  docReady,
};
