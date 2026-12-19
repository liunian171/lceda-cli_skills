/**
 * ESP32-C3 收尾：在全部电气/文字写入之后重新固化明细表显示策略。
 * 电路页 P1~P3 = false，项目明细表页 P4 = true；逐页激活、修改、save、回读。
 * 背景：prepare-pages 初次设置后，后续簇写入使显示策略回到默认 true（重开探针实测），故收尾必须重设。
 */
const PID = 'd800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
if (String((await eda.dmt_Project.getCurrentProjectInfo()).uuid) !== PID) throw new Error('PROJECT_MISMATCH');
const PAGES = [
  ['P1', '01e8a8f033fb9259', 'USB-C供电与LDO', false],
  ['P2', '88902fbb7c8eba23', '主控与下载复位', false],
  ['P3', '394c8e9db00ce82c', '扩展排针与指示', false],
  ['P4', '4476396133677876', '项目明细表', true],
];
const out = { ok: false, pages: [], errors: [] };
try {
  for (const [tag, uuid, name, want] of PAGES) {
    const tab = await eda.dmt_EditorControl.openDocument(uuid);
    if (!(await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000))) throw new Error('NOT_READY ' + tag);
    await eda.dmt_EditorControl.activateDocument(tab);
    await sleep(850);
    const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
    if (!cur || String(cur.uuid) !== uuid) throw new Error('NOT_ACTIVE ' + tag);
    const before = cur.showTitleBlock;
    let mod = null;
    if (cur.showTitleBlock !== want) {
      mod = await eda.dmt_Schematic.modifySchematicPageTitleBlock(want);
      await sleep(800);
    }
    const sv = await eda.sch_Document.save();
    await sleep(700);
    const info = await eda.dmt_Schematic.getSchematicPageInfo(uuid);
    out.pages.push({ tag, name: info.name, before, want, mod, save: sv, after: info.showTitleBlock });
    if (Boolean(info.showTitleBlock) !== want) out.errors.push(`TITLE_BLOCK_MISMATCH ${tag}: ${info.showTitleBlock} != ${want}`);
    if (sv !== true) out.errors.push('SAVE_FAILED ' + tag);
    try { await eda.dmt_EditorControl.closeDocument(tab); } catch (e) {}
    await sleep(350);
  }
  out.ok = out.errors.length === 0;
} catch (e) { out.errors.push(String((e && e.stack) || e)); }
return out;
