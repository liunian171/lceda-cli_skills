const sleep=(ms)=>new Promise(r=>setTimeout(r,ms)); const MM=39.37007874015748; const mm=(v)=>+(v*MM).toFixed(4);
const pi=await eda.dmt_Project.getCurrentProjectInfo(); if(!String(pi.uuid).startsWith('a5dd')) throw new Error('NOT_COPY');
const pcbs=await eda.dmt_Pcb.getAllPcbsInfo(); const tab=await eda.dmt_EditorControl.openDocument(pcbs[0].uuid); await eda.dmt_EditorControl.waitForDocumentReady(tab,30000); await eda.dmt_EditorControl.activateDocument(tab); await sleep(900);
const out={stage:'init',ok:false,errors:[]};
const existing=await eda.pcb_PrimitivePour.getAll(); out.existingPourCount=existing.length; if(existing.length){out.stage='guard';out.error='EXISTING_POURS';return out;}
const inset=0.4; const W=68.58,H=53.34;
for(const [layer,name] of [[1,'GND_TOP'],[2,'GND_BOTTOM']]){
  const poly=eda.pcb_MathPolygon.createPolygon(['R',mm(inset),mm(H-inset),mm(W-2*inset),mm(H-2*inset),0,0]);
  const p=await eda.pcb_PrimitivePour.create('GND',layer,poly,'solid',false,name,0,10,false); await sleep(500); out.errors.push('created '+(p&&p.getState_PrimitiveId?p.getState_PrimitiveId():'undefined')+' layer '+layer);
}
out.stage='created'; await sleep(800); out.save1=!!(await eda.pcb_Document.save()); await sleep(1500);
try{ const rr=await eda.pcb_PrimitivePour.rebuildAllCopperRegions(); out.rebuildReturned=rr&&rr.length; }catch(e){out.rebuildError=String(e&&e.stack||e);}
await sleep(9000);
out.pouredCount=(await eda.pcb_PrimitivePoured.getAll()).length;
out.pours=[]; for(const raw of await eda.pcb_PrimitivePour.getAll()){ let cr=null; try{cr=await eda.pcb_PrimitivePour.get(raw.getState_PrimitiveId());}catch(e){cr=raw;} let fills=null; try{const reg=await cr.getCopperRegion(); fills=reg&&reg.pourFills?reg.pourFills.length:null; out.stage='gotcopper';}catch(e){fills='ERR:'+String(e).slice(0,100);} out.pours.push({id:cr.getState_PrimitiveId(),layer:cr.getState_Layer(),net:cr.getState_Net(),name:cr.getState_PourName(),method:cr.getState_PourFillMethod(),silos:cr.getState_PreserveSilos(),fills}); }
out.save2=!!(await eda.pcb_Document.save()); await sleep(1500); out.pouredCountAfterSave=(await eda.pcb_PrimitivePoured.getAll()).length;
out.ok=out.pouredCount>0&&out.pours.every(p=>p.fills>0); out.stage=out.ok?'done':'readback'; return out;