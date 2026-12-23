/* L-129 P1 partial +3V3: Top local link U2.2 (+3V3 output) -> C4.1 (HF output decoupler). Width .30mm straight.
 * Only partial net; other +3V3 branches pending. Preserves existing copper; idempotent own net only. */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';const NET='+3V3';
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(650);
const cs=await eda.pcb_PrimitiveComponent.getAll();if(cs.length!==36||cs.some(c=>c.getState_Layer()!==1))throw new Error('expected36Top');
const oldL=await eda.pcb_PrimitiveLine.getAll(),oldA=await eda.pcb_PrimitiveArc.getAll(),oldV=await eda.pcb_PrimitiveVia.getAll();const own=o=>o.getState_Net()===NET;
const out={ok:false,removed:{lines:oldL.filter(own).length,arcs:oldA.filter(own).length,vias:oldV.filter(own).length},preserved:{lines:oldL.filter(o=>!own(o)).length,arcs:oldA.filter(o=>!own(o)).length,vias:oldV.filter(o=>!own(o)).length},ids:[],errors:[]};
for(const v of oldV.filter(own))await eda.pcb_PrimitiveVia.delete([v.getState_PrimitiveId()]);for(const l of oldL.filter(own))await eda.pcb_PrimitiveLine.delete([l.getState_PrimitiveId()]);for(const a of oldA.filter(own))await eda.pcb_PrimitiveArc.delete([a.getState_PrimitiveId()]);await sleep(700);
try{
 const links=[
  {a:[15.669,28.999],b:[17.851,29.251],w:.30,note:'U2.2 output -> C4.1 HF decoupler, prior L-129 verified'},
  {a:[0.706,35.199],b:[0.706,36.701],w:.25,note:'R10.1 -> R8.1 same +3V3 strap rail, 1.502mm vertical short direct'},
  {a:[0.706,36.701],b:[0.706,38.801],w:.25,note:'R8.1 -> R7.1 same +3V3 pull-up rail, 2.100mm vertical short direct'},
  {a:[2.189,45.809],b:[3.950,45.700],w:.25,note:'C6.1 -> U1.1 local +3V3 pin, 1.764mm short direct'},
 ];
 for(const l of links){const d=Math.hypot(l.b[0]-l.a[0],l.b[1]-l.a[1]);if(d>3.5001)throw new Error('long direct '+d);const o=await eda.pcb_PrimitiveLine.create(NET,1,l.a[0]*MM,l.a[1]*MM,l.b[0]*MM,l.b[1]*MM,l.w*MM,false);out.ids.push(o.getState_PrimitiveId());await sleep(140);}
 // L-134 long route R5.1 -> J2.2: vertical/north then rounded r.25 into horizontal east, Top w.25mm.
 let o=await eda.pcb_PrimitiveLine.create(NET,1,1.25*MM,8.357*MM,1.25*MM,13.019*MM,.25*MM,false);out.ids.push(o.getState_PrimitiveId());await sleep(140);
 o=await eda.pcb_PrimitiveArc.create(NET,1,1.25*MM,13.019*MM,1.50*MM,13.269*MM,-90,.25*MM,1,false);out.ids.push(o.getState_PrimitiveId());await sleep(140);
 o=await eda.pcb_PrimitiveLine.create(NET,1,1.50*MM,13.269*MM,5.08*MM,13.269*MM,.25*MM,false);out.ids.push(o.getState_PrimitiveId());await sleep(140);
 await sleep(1400);out.counts={lines:(await eda.pcb_PrimitiveLine.getAll()).length,arcs:(await eda.pcb_PrimitiveArc.getAll()).length,vias:(await eda.pcb_PrimitiveVia.getAll()).length};out.saved=!!(await eda.pcb_Document.save());await sleep(700);out.ok=out.saved;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
