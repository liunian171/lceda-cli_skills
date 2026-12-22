/* L-126 P1 EXT_5V: J2.1 TH -> D8.2 via x-left corridor. Top straight from D8.2 to via (6.35,21.90),
 * Bottom width.30mm down x6.35 between J2 TH pads (right edge5.93) and USB_VBUS trunk (left edge6.80),
 * then rounded r.25 corner into J2.1 centre (5.08,10.729). Preserves all existing copper. Idempotent own net only. */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';const NET='EXT_5V';const V={x:6.35,y:21.90};
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(650);
const cs=await eda.pcb_PrimitiveComponent.getAll();if(cs.length!==36||cs.some(c=>c.getState_Layer()!==1))throw new Error('expected36Top');
const oldL=await eda.pcb_PrimitiveLine.getAll(),oldA=await eda.pcb_PrimitiveArc.getAll(),oldV=await eda.pcb_PrimitiveVia.getAll();const own=o=>o.getState_Net()===NET;
const out={ok:false,removed:{lines:oldL.filter(own).length,arcs:oldA.filter(own).length,vias:oldV.filter(own).length},preserved:{lines:oldL.filter(o=>!own(o)).length,arcs:oldA.filter(o=>!own(o)).length,vias:oldV.filter(o=>!own(o)).length},errors:[],ids:[]};
for(const v of oldV.filter(own))await eda.pcb_PrimitiveVia.delete([v.getState_PrimitiveId()]);for(const l of oldL.filter(own))await eda.pcb_PrimitiveLine.delete([l.getState_PrimitiveId()]);for(const a of oldA.filter(own))await eda.pcb_PrimitiveArc.delete([a.getState_PrimitiveId()]);await sleep(700);
try{
 const via=await eda.pcb_PrimitiveVia.create(NET,V.x*MM,V.y*MM,.30*MM,.50*MM);out.ids.push(via.getState_PrimitiveId());await sleep(120);
 // Top straight pad centre -> via centre, width .30mm.
 let o=await eda.pcb_PrimitiveLine.create(NET,1,11.364*MM,21.90*MM,V.x*MM,V.y*MM,.30*MM,false);out.ids.push(o.getState_PrimitiveId());await sleep(120);
 // Bottom via -> corner fillet start (6.35,10.979) -> arc end (6.10,10.729) -> J2.1 centre.
 o=await eda.pcb_PrimitiveLine.create(NET,2,V.x*MM,V.y*MM,6.35*MM,10.979*MM,.30*MM,false);out.ids.push(o.getState_PrimitiveId());await sleep(120);
 o=await eda.pcb_PrimitiveArc.create(NET,2,6.35*MM,10.979*MM,6.10*MM,10.729*MM,-90,.30*MM,1,false);out.ids.push(o.getState_PrimitiveId());await sleep(120);
 o=await eda.pcb_PrimitiveLine.create(NET,2,6.10*MM,10.729*MM,5.08*MM,10.729*MM,.30*MM,false);out.ids.push(o.getState_PrimitiveId());await sleep(1600);
 out.counts={lines:(await eda.pcb_PrimitiveLine.getAll()).length,arcs:(await eda.pcb_PrimitiveArc.getAll()).length,vias:(await eda.pcb_PrimitiveVia.getAll()).length};out.saved=!!(await eda.pcb_Document.save());await sleep(800);out.ok=out.saved;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
