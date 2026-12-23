/* L-152 experiment: clone user's working GND POUR1 settings/polygon to Top/Bottom/Inner1.
 * Same raw polygon R,-210,2035,1390,2305; solid, preserveSilos=false, save before rebuild.
 */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const PCB='4945e25ee5f84cd8';const names={1:'GND_TOP_L152',2:'GND_BOTTOM_L152',15:'GND_INNER1_L152'};
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(800);
const out={created:[],before:[],after:[],errors:[]};
async function inv(){const a=[];for(const raw of await eda.pcb_PrimitivePour.getAll()){const p=await eda.pcb_PrimitivePour.get(raw.primitiveId);const c=await p.getCopperRegion().catch(()=>null);a.push({id:raw.primitiveId,name:p.getState_PourName(),layer:p.getState_Layer(),net:p.getState_Net(),silos:p.getState_PreserveSilos(),fills:c&&c.pourFills?c.pourFills.length:null});}return a;}
try{
 out.before=await inv();
 for(const [layer,name] of [[1,names[1]],[2,names[2]],[15,names[15]]]){
  const poly=eda.pcb_MathPolygon.createPolygon(['R',-210,2035,1390,2305,0,0]);
  const p=await eda.pcb_PrimitivePour.create('GND',layer,poly,'solid',false,name,0,10,false);await sleep(650);out.created.push({id:p.getState_PrimitiveId(),layer,name});
 }
 out.saved1=!!(await eda.pcb_Document.save());await sleep(1500);
 const r=await eda.pcb_PrimitivePour.rebuildAllCopperRegions();out.rebuiltLen=r&&r.length;await sleep(8000);
 out.after=await inv();out.poured=(await eda.pcb_PrimitivePoured.getAll()).length;out.saved=!!(await eda.pcb_Document.save());await sleep(1800);out.ok=out.saved;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
