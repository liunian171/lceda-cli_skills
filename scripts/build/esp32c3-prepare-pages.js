/**
 * ESP32-C3 最小系统板：独立新工程的图页与明细表准备脚本（非整图生成器）。
 * 只对新建的 ESP32-C3 工程写入；不改 UNO R3。
 * 目标：4 页 = 3 张电路页（隐藏明细表）+ 1 张专用明细页（显示明细表）。
 */
const PID = 'd800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa';
const TARGET = {
  'USB-C供电与LDO': { showTitle: false },
  '主控与下载复位': { showTitle: false },
  '扩展排针与指示': { showTitle: false },
  '项目明细表': { showTitle: true },
};
const ORDER = Object.keys(TARGET);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { steps: [], writeCalls: [], errors: [], ok: false, expectedProjectId: PID };
const cur = await eda.dmt_Project.getCurrentProjectInfo();
out.current = cur ? { uuid: cur.uuid, friendlyName: cur.friendlyName, name: cur.name } : null;
if (!cur || String(cur.uuid) !== PID || cur.friendlyName !== 'ESP32-C3 最小系统板 · 原理图') {
  out.errors.push('TARGET_PROJECT_MISMATCH');
  return out;
}
const data = cur.data || [];
let schematic = null;
for (const d of data) if (d && d.schematic && d.schematic.uuid) { schematic = d.schematic; break; }
if (!schematic) { out.errors.push('SCHEMATIC_NOT_FOUND'); return out; }
const SCH_UUID = schematic.uuid;
out.schematicUuid = SCH_UUID;

async function pages() {
  await eda.dmt_Project.waitForReady().catch(() => false);
  return (await eda.dmt_Schematic.getAllSchematicPagesInfo()) || [];
}
async function closeIfOpen(pageUuid) {
  let tab = null;
  try { tab = await eda.dmt_EditorControl.openDocument(pageUuid); } catch (e) {}
  if (!tab) return { closed: false, reason: 'NO_TAB' };
  try { await eda.dmt_EditorControl.closeDocument(tab); } catch (e) { return { closed: false, err: String(e) }; }
  await sleep(350);
  return { closed: true, tab };
}
async function activatePage(pageUuid) {
  const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
  if (!tab) throw new Error('OPEN_DOCUMENT_FAILED ' + pageUuid);
  const ready = await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000);
  if (ready === false) throw new Error('DOCUMENT_NOT_READY ' + pageUuid);
  const act = await eda.dmt_EditorControl.activateDocument(tab);
  await sleep(650);
  const curPage = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  if (!curPage || String(curPage.uuid) !== String(pageUuid)) throw new Error('NOT_ACTIVE_PAGE ' + pageUuid);
  return { tab, ready, act };
}
async function rename(pageUuid, name) {
  const r = await eda.dmt_Schematic.modifySchematicPageName(pageUuid, name);
  out.writeCalls.push({ mid: 'modifySchematicPageName', pageUuid, name, r });
  await sleep(450);
  await eda.dmt_Project.waitForReady().catch(() => false);
  return r;
}

try {
  let ps = await pages();
  out.beforePages = ps.map((p) => ({ uuid: p.uuid, name: p.name, showTitleBlock: p.showTitleBlock, parentSchematicUuid: p.parentSchematicUuid }));
  if (!ps.length) throw new Error('NO_PAGES');
  // 1) 将默认 P1 重命名为第一张电路页；改名之前先按规范隐藏明细表并保存。
  let p1 = ps.find((p) => String(p.uuid) === '668acfa8456ee81d') || ps.find((p) => p.name === 'P1') || ps[0];
  const p1Act = await activatePage(p1.uuid);
  let tbr = await eda.dmt_Schematic.modifySchematicPageTitleBlock(false);
  out.writeCalls.push({ mid: 'modifySchematicPageTitleBlock', pageUuid: p1.uuid, value: false, r: tbr });
  let saveRet = await eda.sch_Document.save();
  out.writeCalls.push({ mid: 'save', pageUuid: p1.uuid, r: saveRet });
  await sleep(500);
  const closed1 = await eda.dmt_EditorControl.closeDocument(p1Act.tab);
  out.steps.push({ k: 'closeP1', closed: closed1 });
  await sleep(350);
  if (p1.name !== ORDER[0]) out.steps.push({ k: 'renameP1', r: await rename(p1.uuid, ORDER[0]) });

  // 2) 创建其余 3 页，创建后关闭标签页再改名（否则改名可能返回 false）。
  ps = await pages();
  for (const name of ORDER.slice(1)) {
    if (ps.some((p) => p.name === name)) continue;
    const nu = await eda.dmt_Schematic.createSchematicPage(SCH_UUID);
    out.writeCalls.push({ mid: 'createSchematicPage', ret: nu, wantedName: name });
    if (!nu) throw new Error('CREATE_PAGE_FAILED ' + name);
    await sleep(550);
    await closeIfOpen(nu);
    const rr = await rename(nu, name);
    out.steps.push({ k: 'createRename', uuid: nu, name, r: rr });
    ps = await pages();
  }

  // 3) 逐页显式设置明细表显示状态，保存并回读；仅项目明细表页为 true。
  ps = await pages();
  const final = [];
  for (const name of ORDER) {
    const p = (await pages()).find((x) => x.name === name);
    if (!p) throw new Error('PAGE_MISSING_AFTER_RENAME ' + name);
    const wanted = TARGET[name].showTitle;
    const act = await activatePage(p.uuid);
    const tr = await eda.dmt_Schematic.modifySchematicPageTitleBlock(wanted);
    out.writeCalls.push({ mid: 'modifySchematicPageTitleBlock', pageUuid: p.uuid, name, value: wanted, r: tr });
    const sv = await eda.sch_Document.save();
    out.writeCalls.push({ mid: 'save', pageUuid: p.uuid, name, r: sv });
    await sleep(500);
    const info = await eda.dmt_Schematic.getSchematicPageInfo(p.uuid);
    final.push({ uuid: info.uuid, name: info.name, showTitleBlock: info.showTitleBlock, pageNo: info.pageNo ?? null, parentSchematicUuid: info.parentSchematicUuid });
    if (Boolean(info.showTitleBlock) !== wanted) out.errors.push(`TITLE_BLOCK_MISMATCH ${name}: got ${info.showTitleBlock}, wanted ${wanted}`);
    // 关闭当前页标签，避免影响后续页改名/激活。
    try { await eda.dmt_EditorControl.closeDocument(act.tab); } catch (e) {}
    await sleep(300);
  }
  out.finalPages = final;
  // 重新打开第一张电路页，给下一阶段一个明确的活动页。
  const pFirst = final.find((p) => p.name === ORDER[0]);
  if (pFirst) { const act = await activatePage(pFirst.uuid); out.activeAfter = { name: ORDER[0], tab: act.tab }; }
  await eda.dmt_Project.waitForReady().catch(() => false);
  out.ok = out.errors.length === 0 && final.length === 4 && final.every((p) => Boolean(p.showTitleBlock) === TARGET[p.name].showTitle);
} catch (e) {
  out.errors.push(String((e && e.stack) || e));
  out.ok = false;
}
return out;
