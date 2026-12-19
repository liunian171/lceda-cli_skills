const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const tab = await eda.dmt_EditorControl.openDocument(String(args.pageUuid));
const ready = await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000);
await eda.dmt_EditorControl.activateDocument(tab);
await sleep(900);
try { await eda.dmt_EditorControl.zoomToAllPrimitives(); } catch (e) {}
await sleep(1600);
const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
return { uuid: cur.uuid, name: cur.name, showTitleBlock: cur.showTitleBlock, ready };
