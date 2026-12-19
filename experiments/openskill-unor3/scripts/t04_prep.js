const pageUuid = "d7f0fc1377c039d0";
const ren = await eda.dmt_Schematic.modifySchematicPageName(pageUuid, "1_UNO_R3");
await eda.dmt_Project.waitForReady();
const pinfo = await eda.dmt_Schematic.getSchematicPageInfo(pageUuid);
const tabId = await eda.dmt_EditorControl.openDocument(pageUuid);
const ready = tabId ? await eda.dmt_EditorControl.waitForDocumentReady(tabId) : null;
await new Promise(r => setTimeout(r, 1500));
let comps = null, rects = null, texts = null, wires = null, err = null;
try {
  comps = (await eda.sch_PrimitiveComponent.getAll()).map(c => ({id: c.getState_PrimitiveId(), des: c.getState_Designator && c.getState_Designator(), x: c.getState_X(), y: c.getState_Y(), rot: c.getState_Rotation(), comp: c.getState_Component && c.getState_Component()}));
} catch(e) { err = String(e); }
try { rects = (await eda.sch_PrimitiveRectangle.getAll()).length; } catch(e) {}
try { texts = (await eda.sch_PrimitiveText.getAll()).length; } catch(e) {}
try { wires = (await eda.sch_PrimitiveWire.getAll()).length; } catch(e) {}
let srcLen = null, srcHead = null;
try { const s = await eda.sys_FileManager.getDocumentSource(); srcLen = s ? s.length : null; srcHead = s ? s.slice(0, 800) : null; } catch(e) { srcHead = String(e); }
return { ren, pageName: pinfo && pinfo.name, tabId, ready, comps, rects, texts, wires, srcLen, srcHead, err };
