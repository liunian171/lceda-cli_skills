const out = {};
// clean the two test components first
try { out.del = await eda.sch_PrimitiveComponent.delete(["40cba8bd9aa8bcbd", "c9b3c525ee67cdd6"]); } catch (e) { out.delErr = String(e); }
const rect = await eda.sch_PrimitiveRectangle.create(35, 785, 505, 295, 6, 0, '#4A7EBB', 'none', 1, 1, null);
out.rect = { id: rect.getState_PrimitiveId(), tl: [rect.getState_TopLeftX(), rect.getState_TopLeftY()], w: rect.getState_Width(), h: rect.getState_Height(), cr: rect.getState_CornerRadius(), rot: rect.getState_Rotation(), color: rect.getState_Color(), fill: rect.getState_FillColor(), lw: rect.getState_LineWidth(), lt: rect.getState_LineType() };
const text = await eda.sch_PrimitiveText.create(47, 767, '1. 测试模块 (TEST)', 0, '#1F4E79', null, 12, true, false, false, 3);
out.text = { id: text.getState_PrimitiveId(), x: text.getState_X(), y: text.getState_Y(), color: text.getState_TextColor(), fs: text.getState_FontSize(), bold: text.getState_Bold(), align: text.getState_AlignMode(), font: text.getState_FontName() };
const w1 = await eda.sch_PrimitiveWire.create([[100, 740, 150, 740]], 'SIG_A', null, null, null);
out.w1 = { id: w1.getState_PrimitiveId(), line: w1.getState_Line(), net: w1.getState_Net(), color: w1.getState_Color(), lw: w1.getState_LineWidth() };
const w2 = await eda.sch_PrimitiveWire.create([[140, 700, 200, 700]], null, '#D90000', 2, null);
out.w2 = { id: w2.getState_PrimitiveId(), line: w2.getState_Line(), net: w2.getState_Net(), color: w2.getState_Color(), lw: w2.getState_LineWidth() };
const fp = await eda.sch_PrimitiveComponent.createNetFlag('Power', '5V', 140, 700, 0, false);
out.fp = { id: fp.getState_PrimitiveId(), x: fp.getState_X(), y: fp.getState_Y(), rot: fp.getState_Rotation(), net: fp.getState_Net && fp.getState_Net(), name: fp.getState_Name && fp.getState_Name(), ctype: fp.getState_ComponentType && fp.getState_ComponentType() };
try { out.fpPins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(fp.getState_PrimitiveId())).map(p => [p.x, p.y, p.pinNumber, p.pinName]); } catch (e) { out.fpPinsErr = String(e); }
const fg = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', 120, 600, 0, false);
out.fg = { id: fg.getState_PrimitiveId(), x: fg.getState_X(), y: fg.getState_Y(), rot: fg.getState_Rotation() };
try { out.fgPins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(fg.getState_PrimitiveId())).map(p => [p.x, p.y, p.pinNumber, p.pinName]); } catch (e) { out.fgPinsErr = String(e); }
const p1 = await eda.sch_PrimitiveComponent.createNetPort('BI', 'TEST_NET', 300, 740, 0, false);
out.p1 = { id: p1.getState_PrimitiveId(), x: p1.getState_X(), y: p1.getState_Y(), rot: p1.getState_Rotation(), name: p1.getState_Name && p1.getState_Name() };
try { out.p1Pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(p1.getState_PrimitiveId())).map(p => [p.x, p.y, p.pinNumber, p.pinName]); } catch (e) { out.p1PinsErr = String(e); }
const p2 = await eda.sch_PrimitiveComponent.createNetPort('BI', 'TEST_NET', 500, 740, 180, false);
out.p2 = { id: p2.getState_PrimitiveId(), x: p2.getState_X(), y: p2.getState_Y(), rot: p2.getState_Rotation() };
try { out.p2Pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(p2.getState_PrimitiveId())).map(p => [p.x, p.y, p.pinNumber, p.pinName]); } catch (e) { out.p2PinsErr = String(e); }
const src = await eda.sys_FileManager.getDocumentSource();
out.srcLen = src ? src.length : 0;
out.srcTail = src ? src.slice(-6000) : null;
return out;
