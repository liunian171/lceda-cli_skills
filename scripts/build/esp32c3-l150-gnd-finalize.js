/* L-150 GND copper pours: Top/Bottom with proven API recipe:
 * solid, preserveSilos=true, inset .5mm rectangle; save BEFORE rebuild; rebuildAll after save.
 * Preserve existing filled GND_Inner1_L150 on layer15.
 */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(700);
const out={ok:false,created:[],poured:[],pours:[],errors:[]};
try{
 for(const [layer,name] of [[1,'GND_Top_L150'],[2,'GND_Bottom_L150']]){
  const ex=(await eda.pcb_PrimitivePour.getAll()).find(p=>p.layer===layer);if(ex){out.errors.push('layer already has pour '+layer);continue;}
  const poly=eda.pcb_MathPolygon.createPolygon(['R',0.5*MM,0.5*MM,24.4*MM,45.8*MM,0,0]);
  const p=await eda.pcb_PrimitivePour.create('GND',layer,poly,'solid',true,name,0,10,false);await sleep(700);out.created.push({id:p.getState_PrimitiveId(),layer,name});
 }
 await eda.pcb_Document.save();await sleep(1300);
 const r=await eda.pcb_PrimitivePour.rebuildAllCopperRegions();out.rebuiltLen=r&&r.length;await sleep(8000);
 out.poured=(await eda.pcb_PrimitivePoured.getAll()).map(x=>({id:x.getState_PrimitiveId?.(),layer:x.getState_Layer?.()}));
 for(const raw of await eda.pcb_PrimitivePour.getAll()){const p=await eda.pcb_PrimitivePour.get(raw.primitiveId);out.pours.push({id:raw.primitiveId,layer:p.getState_Layer(),net:p.getState_Net(),name:p.getState_PourName(),silos:p.getState_PreserveSilos()});}
 out.saved=!!(await eda.pcb_Document.save());await sleep(1200);out.ok=out.saved&&out.poured.length>=3&&out.errors.length===0;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
