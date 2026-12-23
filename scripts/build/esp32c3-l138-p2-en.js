/* L-138 P2 EN complete:
 * - R7.2-C7.1 local direct retained.
 * - C7.1 pad interior (y40.451) -> narrow Top .18mm through U1.4/U1.5 pad gap -> x5.6 -> viaEN2(5.6,44.201).
 * - U1.2 -> viaEN2 east short.
 * - SW1.2 -> viaSW(8.8,20.8) short direct; SW1.2 -> J2.4 TH direct short link.
 * - Inner2 L3 (layerId16) viaEN2 -> east y44.201 then south x8.8 -> viaSW.
 * Idempotent own EN net only. Preserves all other copper.
 */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';const NET='EN';
const vias=[{x:5.600,y:44.201,tag:'EN upper via'},{x:8.800,y:20.800,tag:'EN SW1/J2 via'}];
const routes=[
 {layer:1,w:.20,r:0,pts:[[2.212,38.801],[2.212,40.500]],note:'R7.2-C7.1 local direct retained'},
 {layer:1,w:.18,r:.25,pts:[[2.212,40.451],[5.600,40.451],[5.600,44.201]],note:'from C7.1 pad copper through U1.4/U1.5 0.50mm gap (w.18) to viaEN2'},
 {layer:1,w:.20,r:0,pts:[[3.950,44.201],[5.600,44.201]],note:'U1.2 EN to viaEN2'},
 {layer:1,w:.20,r:0,pts:[[7.501,19.500],[8.800,20.800]],note:'SW1.2 to viaSW short direct'},
 {layer:1,w:.20,r:0,pts:[[7.501,19.500],[5.080,18.349]],note:'SW1.2 to J2.4 TH short direct'},
 {layer:16,w:.20,r:.30,pts:[[5.600,44.201],[8.800,44.201],[8.800,20.800]],note:'Inner2 L3 trunk viaEN2 east then south x8.8 -> viaSW'},
];
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1]],len=a=>Math.hypot(a[0],a[1]),unit=a=>{const l=len(a);return[a[0]/l,a[1]/l]},r6=x=>Math.round(x*1e6)/1e6;const errors=[];
function compile(rt){const pts=rt.pts,n=pts.length,corners=[];if(![1,2,16].includes(rt.layer))errors.push('layer');if(rt.w<.17||rt.w>2.54)errors.push('width');for(let i=1;i<n;i++){const d=sub(pts[i],pts[i-1]);if(len(d)<1e-6)errors.push('zero');if(Math.abs(d[0])>1e-9&&Math.abs(d[1])>1e-9&&!(n===2&&rt.r===0))errors.push('nonorth '+pts[i]);}if(n>=3&&rt.r>0){if(rt.r<.15-1e-9||rt.r>.5+1e-9)errors.push('radius');for(let i=1;i<n-1;i++){const p0=pts[i-1],p1=pts[i],p2=pts[i+1],v1=sub(p1,p0),v2=sub(p2,p1),l1=len(v1),l2=len(v2),u1=unit(v1),u2=unit(v2),dot=u1[0]*u2[0]+u1[1]*u2[1];if(Math.abs(dot)>1e-6)continue;const rr=Math.min(rt.r,l1*.45,l2*.45);if(Math.abs(rr-rt.r)>1e-6)errors.push('fillet limited '+rr+' at '+p1);const a=[p1[0]-u1[0]*rr,p1[1]-u1[1]*rr],b=[p1[0]+u2[0]*rr,p1[1]+u2[1]*rr],cross=u1[0]*u2[1]-u1[1]*u2[0];corners.push({i,a:a.map(r6),b:b.map(r6),angle:cross>0?90:-90});}}const prims=[];let prev=pts[0],ci=0;for(let i=1;i<n;i++){if(ci<corners.length&&corners[ci].i===i){const c=corners[ci];if(len(sub(c.a,prev))>1e-6)prims.push({kind:'line',a:prev,b:c.a});prims.push({kind:'arc',a:c.a,b:c.b,angle:c.angle});prev=c.b;ci++;}else{if(len(sub(pts[i],prev))>1e-6)prims.push({kind:'line',a:prev,b:pts[i]});prev=pts[i];}}return{...rt,prims};}
const compiled=routes.map(compile);if(errors.length)return{ok:false,stage:'precreate_assert',errors};
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(650);const cs=await eda.pcb_PrimitiveComponent.getAll();if(cs.length!==36||cs.some(c=>c.getState_Layer()!==1))throw new Error('expected36Top');
const oldL=await eda.pcb_PrimitiveLine.getAll(),oldA=await eda.pcb_PrimitiveArc.getAll(),oldV=await eda.pcb_PrimitiveVia.getAll();const own=o=>o.getState_Net()===NET;
const out={ok:false,removed:{lines:oldL.filter(own).length,arcs:oldA.filter(own).length,vias:oldV.filter(own).length},preserved:{lines:oldL.filter(o=>!own(o)).length,arcs:oldA.filter(o=>!own(o)).length,vias:oldV.filter(o=>!own(o)).length},vias:[],created:[],errors:[]};
for(const v of oldV.filter(own))await eda.pcb_PrimitiveVia.delete([v.getState_PrimitiveId()]);for(const l of oldL.filter(own))await eda.pcb_PrimitiveLine.delete([l.getState_PrimitiveId()]);for(const a of oldA.filter(own))await eda.pcb_PrimitiveArc.delete([a.getState_PrimitiveId()]);await sleep(800);
try{
 for(const v of vias){const o=await eda.pcb_PrimitiveVia.create(NET,v.x*MM,v.y*MM,.30*MM,.50*MM);out.vias.push({...v,id:o.getState_PrimitiveId()});await sleep(100);}
 for(const rt of compiled){const rec={layer:rt.layer,w:rt.w,lines:0,arcs:0,note:rt.note};for(const p of rt.prims){if(p.kind==='line'){const o=await eda.pcb_PrimitiveLine.create(NET,rt.layer,p.a[0]*MM,p.a[1]*MM,p.b[0]*MM,p.b[1]*MM,rt.w*MM,false);rec.lines++;}else{const o=await eda.pcb_PrimitiveArc.create(NET,rt.layer,p.a[0]*MM,p.a[1]*MM,p.b[0]*MM,p.b[1]*MM,p.angle,rt.w*MM,1,false);rec.arcs++;}await sleep(95);}out.created.push(rec);}
 await sleep(1600);out.counts={lines:(await eda.pcb_PrimitiveLine.getAll()).length,arcs:(await eda.pcb_PrimitiveArc.getAll()).length,vias:(await eda.pcb_PrimitiveVia.getAll()).length};out.saved=!!(await eda.pcb_Document.save());await sleep(800);out.ok=out.saved&&out.errors.length===0;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
