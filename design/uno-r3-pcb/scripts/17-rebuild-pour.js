const sleep=(ms)=>new Promise(r=>setTimeout(r,ms)); const pi=await eda.dmt_Project.getCurrentProjectInfo(); if(!String(pi.uuid).startsWith('a5dd')) throw new Error('NOT_COPY');
const pcbs=await eda.dmt_Pcb.getAllPcbsInfo(); const tab=await eda.dmt_EditorControl.openDocument(pcbs[0].uuid); await eda.dmt_EditorControl.waitForDocumentReady(tab,30000); await eda.dmt_EditorControl.activateDocument(tab); await sleep(900);
const before=await eda.pcb_PrimitivePour.getAll(); const out={beforePours:before.length};
out.save1=!!(await eda.pcb_Document.save()); await sleep(1600);
try{const rr=await eda.pcb_PrimitivePour.rebuildAllCopperRegions(); out.rebuildReturned=rr&&rr.length;}catch(e){out.rebuildError=String(e&&e.stack||e);}
await sleep(12000); out.pouredCount=(await eda.pcb_PrimitivePoured.getAll()).length; out.pours=[];
for(const raw of before){ const p=await eda.pcb_PrimitivePour.get(raw.getState_PrimitiveId()); const reg=await p.getCopperRegion(); out.pours.push({id:p.getState_PrimitiveId(),layer:p.getState_Layer(),net:p.getState_Net(),name:p.getState_PourName(),silos:p.getState_PreserveSilos(),fills:reg&&reg.pourFills?reg.pourFills.length:null}); }
out.save2=!!(await eda.pcb_Document.save()); await sleep(2000); out.pouredAfterSave=(await eda.pcb_PrimitivePoured.getAll()).length; out.ok=out.pouredAfterSave>0&&out.pours.every(p=>p.fills>0); return out;