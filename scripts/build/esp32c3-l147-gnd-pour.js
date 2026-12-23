/* L-147 GND finishing: full-board solid GND pours on Top and Bottom.
 * Rectangular polygon R(x,y,width,height) inset 0.30mm inside board 25.4x46.8mm: x=.3,y=.3,w=24.8,h=46.2.
 * Rebuilds own named pours if present; unrelated pours preserved.
 */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(650);
const out={ok:false,created:[],rebuilt:null,pours:[],errors:[]};const cs=await eda.pcb_PrimitiveComponent.getAll();if(cs.length!==36)throw new Error('expected36');
const existing=await eda.pcb_PrimitivePour.getAll();const defs=[{layer:1,name:'GND_Top_L147'},{layer:2,name:'GND_Bottom_L147'}];
try{
 for(const raw of existing){const p=await eda.pcb_PrimitivePour.get(raw.primitiveId);if(defs.some(d=>d.name.toUpperCase()===String(p.getState_PourName()).toUpperCase())){await eda.pcb_PrimitivePour.delete([raw.primitiveId]);await sleep(500);out.errors.push('replaced own '+raw.primitiveId);}}
 for(const d of defs){
  const poly=eda.pcb_MathPolygon.createPolygon(['R',0.3*MM,0.3*MM,24.8*MM,46.2*MM,0,0]);
  const p=await eda.pcb_PrimitivePour.create('GND',d.layer,poly,'solid',false,d.name,0,10,false);await sleep(700);
  const id=p.getState_PrimitiveId();await eda.pcb_PrimitivePour.modify(id,{net:'GND'});await sleep(500);out.created.push({id,...d});
 }
 const r=await eda.pcb_PrimitivePour.rebuildAllCopperRegions();out.rebuilt=Array.isArray(r)?r.length:(r&&r.length!==undefined?r.length:true);await sleep(6000);
 for(const raw of await eda.pcb_PrimitivePour.getAll()){
  const p=await eda.pcb_PrimitivePour.get(raw.primitiveId);const c=await p.getCopperRegion().catch(()=>null);
  out.pours.push({id:raw.primitiveId,layer:p.getState_Layer(),net:p.getState_Net(),name:p.getState_PourName(),fills:c&&c.pourFills?c.pourFills.length:null});
 }
 out.saved=!!(await eda.pcb_Document.save());await sleep(1200);out.ok=out.saved&&out.pours.filter(p=>p.net==='GND').length>=2;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
