/* L-130 / straight_short_same_net_L130:
 * Short same-net local pairs that are already essentially axis-aligned or cannot safely be centred further
 * are connected by one straight Top segment (width .20mm), instead of detouring into orthogonal bends.
 * P2 local legs only: EN R7.2-C7.1; IO8 R8.2-U1.7; IO9 R10.2-U1.8; IO2 R9.2-U1.16.
 * Other pads of each P2 net remain pending. Idempotent for these four nets only; preserves all other copper. */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';
const links=[
 {net:'EN',a:[2.212,38.801],b:[2.212,40.5],reason:'R7.2↔C7.1 short .699mm at which ref loss/rise delay near U1.2; only these two EN pads are within local RC, other EN pads pending'},
 {net:'IO8',a:[2.212,36.701],b:[3.95,36.7],reason:'R8.2↔U1.7 only 1.738mm, essentially horizontal, already same row; no centring move can improve without disturbing accepted rail'},
 {net:'IO9',a:[2.212,35.199],b:[3.95,35.199],reason:'R10.2↔U1.8 1.738mm exact horizontal same row; straight direct'},
 {net:'IO2',a:[23.95,42.7],b:[21.45,42.7],reason:'R9.2↔U1.16 2.500mm exact horizontal same row across clear corridor; no centring move needed'},
];
const nets=[...new Set(links.map(l=>l.net))];
for(const l of links){const d=Math.hypot(l.b[0]-l.a[0],l.b[1]-l.a[1]);if(d>3.0001)throw new Error('not short: '+l.net+' '+d);}
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(650);
const cs=await eda.pcb_PrimitiveComponent.getAll();if(cs.length!==36||cs.some(c=>c.getState_Layer()!==1))throw new Error('expected36Top');
const oldL=await eda.pcb_PrimitiveLine.getAll(),oldA=await eda.pcb_PrimitiveArc.getAll(),oldV=await eda.pcb_PrimitiveVia.getAll();const own=o=>nets.includes(o.getState_Net());
const out={ok:false,rule:'straight_short_same_net_L130',removed:{lines:oldL.filter(own).length,arcs:oldA.filter(own).length,vias:oldV.filter(own).length},preserved:{lines:oldL.filter(o=>!own(o)).length,arcs:oldA.filter(o=>!own(o)).length,vias:oldV.filter(o=>!own(o)).length},created:[],errors:[]};
for(const v of oldV.filter(own))await eda.pcb_PrimitiveVia.delete([v.getState_PrimitiveId()]);for(const l of oldL.filter(own))await eda.pcb_PrimitiveLine.delete([l.getState_PrimitiveId()]);for(const a of oldA.filter(own))await eda.pcb_PrimitiveArc.delete([a.getState_PrimitiveId()]);await sleep(700);
try{for(const l of links){const o=await eda.pcb_PrimitiveLine.create(l.net,1,l.a[0]*MM,l.a[1]*MM,l.b[0]*MM,l.b[1]*MM,.20*MM,false);out.created.push({...l,id:o.getState_PrimitiveId(),lengthMm:Math.round(Math.hypot(l.b[0]-l.a[0],l.b[1]-l.a[1])*1000)/1000});await sleep(140);}await sleep(1500);out.counts={lines:(await eda.pcb_PrimitiveLine.getAll()).length,arcs:(await eda.pcb_PrimitiveArc.getAll()).length,vias:(await eda.pcb_PrimitiveVia.getAll()).length};out.saved=!!(await eda.pcb_Document.save());await sleep(700);out.ok=out.saved&&out.errors.length===0;return out;}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
