/* L-128 P1 +5V: extend L-127 ORing link to C1.1, U2.3 and C3.1 on Top only.
 * D7.1->C1.1 w.40 straight; C1.1->right x19.0->up->left U2.3 w.30 with r.25 rounded corners; U2.3->C3.1 w.30 straight.
 * All existing copper preserved; only rebuilds +5V. */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';const NET='+5V';const W1=.40,W2=.30;
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(650);
const cs=await eda.pcb_PrimitiveComponent.getAll();if(cs.length!==36||cs.some(c=>c.getState_Layer()!==1))throw new Error('expected36Top');
const oldL=await eda.pcb_PrimitiveLine.getAll(),oldA=await eda.pcb_PrimitiveArc.getAll(),oldV=await eda.pcb_PrimitiveVia.getAll();const own=o=>o.getState_Net()===NET;
const out={ok:false,removed:{lines:oldL.filter(own).length,arcs:oldA.filter(own).length,vias:oldV.filter(own).length},preserved:{lines:oldL.filter(o=>!own(o)).length,arcs:oldA.filter(o=>!own(o)).length,vias:oldV.filter(o=>!own(o)).length},ids:[],errors:[]};
for(const v of oldV.filter(own))await eda.pcb_PrimitiveVia.delete([v.getState_PrimitiveId()]);for(const l of oldL.filter(own))await eda.pcb_PrimitiveLine.delete([l.getState_PrimitiveId()]);for(const a of oldA.filter(own))await eda.pcb_PrimitiveArc.delete([a.getState_PrimitiveId()]);await sleep(700);
const line=async(layer,a,b,w)=>{const o=await eda.pcb_PrimitiveLine.create(NET,layer,a[0]*MM,a[1]*MM,b[0]*MM,b[1]*MM,w*MM,false);out.ids.push(o.getState_PrimitiveId());await sleep(120);};
const arc=async(layer,a,b,ang,w)=>{const o=await eda.pcb_PrimitiveArc.create(NET,layer,a[0]*MM,a[1]*MM,b[0]*MM,b[1]*MM,ang,w*MM,1,false);out.ids.push(o.getState_PrimitiveId());await sleep(120);};
try{
 // L-159: D8 aligned with D7 at x=13.9. Route D8.1->inside-pad transition(15.42,22.2)->D7.1 so turns at
 // transition ~24deg and at D7.1 into the 43.1deg C1 link are both <=45deg.
 await line(1,[15.535,21.900],[15.420,22.200],W1);
 await line(1,[15.420,22.200],[15.535,24.351],W1);
 // L-131: D7.1->C1.1 is a 3.17mm local same-net direct link. Orthogonal alternative produced 3 DRC clearance errors
 // against adjacent objects and was reverted. short-direct limit is 3.5mm; this remains an allowed direct short exception.
 await line(1,[15.535,24.351],[17.851,26.52],W1); // D7.1->C1.1 direct short same-net lead
 await line(1,[17.851,26.52],[18.75,26.52],W2);
 await arc(1,[18.75,26.52],[19.0,26.77],90,W2);
 await line(1,[19.0,26.77],[19.0,31.05],W2);
 await arc(1,[19.0,31.05],[18.75,31.30],90,W2);
 await line(1,[18.75,31.30],[15.669,31.30],W2); // to U2.3, crosses own C3.1 pad bottom
 // U2.3 horizontal rail overlaps same-net C3.1 pad lower band; no extra diagonal tie (would form sharp corner at U2.3).
 await sleep(1500);out.counts={lines:(await eda.pcb_PrimitiveLine.getAll()).length,arcs:(await eda.pcb_PrimitiveArc.getAll()).length,vias:(await eda.pcb_PrimitiveVia.getAll()).length};out.saved=!!(await eda.pcb_Document.save());await sleep(700);out.ok=out.saved;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
