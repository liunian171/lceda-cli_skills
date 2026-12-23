/* L-139 P1 completion: CC1/CC2 ESD branches via L3 (layerId16).
 * Preserve/recreate Top CC resistor legs from L-125.
 * CC1: D5.1 -> via(13.774,9.8) -> L3 -> via(6.35,2.9) on existing CC1 Top track.
 * CC2: D6.1 -> via(15.875,9.8) -> L3 -> via(19.0,2.9) on existing CC2 Top track.
 * Orthogonal rounded r.30 on L3, short straight Top stubs .20mm. Idempotent own nets CC1/CC2 only.
 */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';const NETS=['CC1','CC2'];
const vias=[{net:'CC1',x:13.774,y:9.800},{net:'CC1',x:6.350,y:2.900},{net:'CC2',x:15.875,y:9.800},{net:'CC2',x:19.000,y:2.900}];
const routes=[
 {net:'CC1',layer:1,w:.20,r:.25,pts:[[11.450,6.015],[11.450,2.900],[6.299,2.900],[6.299,3.647]],note:'L125 CC1 J1.A5->R1.1 Top leg retained'},
 {net:'CC2',layer:1,w:.20,r:.25,pts:[[14.450,6.015],[14.450,2.900],[19.101,2.900],[19.101,3.647]],note:'L125 CC2 J1.B5->R2.1 Top leg retained'},
 {net:'CC1',layer:1,w:.20,r:0,pts:[[13.774,8.801],[13.774,9.800]],note:'D5.1 short stub to via'},
 {net:'CC2',layer:1,w:.20,r:0,pts:[[15.875,8.801],[15.875,9.800]],note:'D6.1 short stub to via'},
 {net:'CC1',layer:16,w:.20,r:.30,pts:[[13.774,9.800],[13.774,13.000],[6.350,13.000],[6.350,2.900]],note:'L3 inner route D5 via up/west/down to bridge via on CC1 Top'},
 {net:'CC2',layer:16,w:.20,r:.30,pts:[[15.875,9.800],[15.875,13.000],[19.000,13.000],[19.000,2.900]],note:'L3 inner route D6 via up/east/down to bridge via on CC2 Top'},
];
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1]],len=a=>Math.hypot(a[0],a[1]),unit=a=>{const l=len(a);return[a[0]/l,a[1]/l]},r6=x=>Math.round(x*1e6)/1e6;const errors=[];
function compile(rt){const pts=rt.pts,n=pts.length,corners=[];if(!NETS.includes(rt.net)||![1,16].includes(rt.layer))errors.push('scope');if(rt.w<.17||rt.w>2.54)errors.push('width');for(let i=1;i<n;i++){const d=sub(pts[i],pts[i-1]);if(len(d)<1e-6)errors.push('zero '+rt.net);if(Math.abs(d[0])>1e-9&&Math.abs(d[1])>1e-9)errors.push('nonorth '+rt.net);}if(n>=3&&rt.r>0){if(rt.r<.15-1e-9||rt.r>.5+1e-9)errors.push('radius');for(let i=1;i<n-1;i++){const p0=pts[i-1],p1=pts[i],p2=pts[i+1],v1=sub(p1,p0),v2=sub(p2,p1),l1=len(v1),l2=len(v2),u1=unit(v1),u2=unit(v2),dot=u1[0]*u2[0]+u1[1]*u2[1];if(Math.abs(dot)>1e-6)continue;const rr=Math.min(rt.r,l1*.45,l2*.45);if(Math.abs(rr-rt.r)>1e-6)errors.push('fillet limited '+rr+' '+rt.net);const a=[p1[0]-u1[0]*rr,p1[1]-u1[1]*rr],b=[p1[0]+u2[0]*rr,p1[1]+u2[1]*rr],cross=u1[0]*u2[1]-u1[1]*u2[0];corners.push({i,a:a.map(r6),b:b.map(r6),angle:cross>0?90:-90});}}const prims=[];let prev=pts[0],ci=0;for(let i=1;i<n;i++){if(ci<corners.length&&corners[ci].i===i){const c=corners[ci];if(len(sub(c.a,prev))>1e-6)prims.push({kind:'line',a:prev,b:c.a});prims.push({kind:'arc',a:c.a,b:c.b,angle:c.angle});prev=c.b;ci++;}else{if(len(sub(pts[i],prev))>1e-6)prims.push({kind:'line',a:prev,b:pts[i]});prev=pts[i];}}return{...rt,prims};}
const compiled=routes.map(compile);if(errors.length)return{ok:false,stage:'precreate_assert',errors};
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(650);const cs=await eda.pcb_PrimitiveComponent.getAll();if(cs.length!==36||cs.some(c=>c.getState_Layer()!==1))throw new Error('expected36Top');
const oldL=await eda.pcb_PrimitiveLine.getAll(),oldA=await eda.pcb_PrimitiveArc.getAll(),oldV=await eda.pcb_PrimitiveVia.getAll();const own=o=>NETS.includes(o.getState_Net());
const out={ok:false,removed:{lines:oldL.filter(own).length,arcs:oldA.filter(own).length,vias:oldV.filter(own).length},preserved:{lines:oldL.filter(o=>!own(o)).length,arcs:oldA.filter(o=>!own(o)).length,vias:oldV.filter(o=>!own(o)).length},vias:[],created:[],errors:[]};
for(const v of oldV.filter(own))await eda.pcb_PrimitiveVia.delete([v.getState_PrimitiveId()]);for(const l of oldL.filter(own))await eda.pcb_PrimitiveLine.delete([l.getState_PrimitiveId()]);for(const a of oldA.filter(own))await eda.pcb_PrimitiveArc.delete([a.getState_PrimitiveId()]);await sleep(800);
try{
 for(const v of vias){const o=await eda.pcb_PrimitiveVia.create(v.net,v.x*MM,v.y*MM,.30*MM,.50*MM);out.vias.push({...v,id:o.getState_PrimitiveId()});await sleep(100);}
 for(const rt of compiled){const rec={net:rt.net,layer:rt.layer,w:rt.w,lines:0,arcs:0,note:rt.note};for(const p of rt.prims){if(p.kind==='line'){const o=await eda.pcb_PrimitiveLine.create(rt.net,rt.layer,p.a[0]*MM,p.a[1]*MM,p.b[0]*MM,p.b[1]*MM,rt.w*MM,false);rec.lines++;}else{const o=await eda.pcb_PrimitiveArc.create(rt.net,rt.layer,p.a[0]*MM,p.a[1]*MM,p.b[0]*MM,p.b[1]*MM,p.angle,rt.w*MM,1,false);rec.arcs++;}await sleep(95);}out.created.push(rec);}
 await sleep(1700);out.counts={lines:(await eda.pcb_PrimitiveLine.getAll()).length,arcs:(await eda.pcb_PrimitiveArc.getAll()).length,vias:(await eda.pcb_PrimitiveVia.getAll()).length};out.saved=!!(await eda.pcb_Document.save());await sleep(800);out.ok=out.saved&&out.errors.length===0;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
