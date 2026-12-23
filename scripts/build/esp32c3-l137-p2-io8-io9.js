/* L-137 P2: complete IO8 & IO9.
 * IO8: U1.7-R8.2 local retained, U1.7 horizontal Top extension to viaH8(19.8,36.7) under module interior,
 *      Bottom east to x21.98 corridor, south to J3.5(20.32,20.889), r.25.
 * IO9: U1.8-R10.2 local retained, U1.8 Top extension to viaH9(19.8,35.199);
 *      Bottom x21.60 corridor -> J3.6; separate SW2.2 Top->viaSW(18.95,13.5) Bottom -> gap y22.15 -> J3.6.
 * Preserves all other nets. Idempotent own nets only. Width .20mm.
 */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';const NETS=['IO8','IO9'];
const vias=[{net:'IO8',x:19.800,y:36.700,tag:'IO8 U1.7 extension'},{net:'IO9',x:19.800,y:35.199,tag:'IO9 U1.8 extension'},{net:'IO9',x:18.950,y:13.500,tag:'IO9 SW2.2 local via'}];
const routes=[
 {net:'IO8',layer:1,w:.20,r:0,pts:[[2.212,36.701],[3.950,36.700]],note:'R8.2-U1.7 local direct retained'},
 {net:'IO8',layer:1,w:.20,r:0,pts:[[3.950,36.700],[19.800,36.700]],note:'U1.7 collinear east extension to viaH8'},
 {net:'IO8',layer:2,w:.20,r:.25,pts:[[19.800,36.700],[21.980,36.700],[21.980,20.889],[20.320,20.889]],note:'Bottom via east, south x21.98, west into J3.5'},
 {net:'IO9',layer:1,w:.20,r:0,pts:[[2.212,35.199],[3.950,35.199]],note:'R10.2-U1.8 local direct retained'},
 {net:'IO9',layer:1,w:.20,r:0,pts:[[3.950,35.199],[19.800,35.199]],note:'U1.8 collinear east extension to viaH9'},
 {net:'IO9',layer:2,w:.20,r:.15,pts:[[19.800,35.199],[21.600,35.199],[21.600,23.429],[20.320,23.429]],note:'Bottom via east x21.60, south, west into J3.6 with r.15 safe corner'},
 {net:'IO9',layer:1,w:.20,r:0,pts:[[17.899,13.500],[18.950,13.500]],note:'SW2.2 IO9 east short 1.051mm to local via'},
 {net:'IO9',layer:2,w:.20,r:.15,pts:[[18.950,13.500],[18.950,22.150],[20.800,22.150],[20.800,23.429]],note:'Bottom from viaSW north x18.95, east through J3.5/J3.6 gap y22.15, up x20.8 into same-net J3.6 TH and T-merges into interior of main horizontal line'},
];
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1]],len=a=>Math.hypot(a[0],a[1]),unit=a=>{const l=len(a);return[a[0]/l,a[1]/l]},r6=x=>Math.round(x*1e6)/1e6;const errors=[];
function compile(rt){const pts=rt.pts,n=pts.length,corners=[];if(!NETS.includes(rt.net)||![1,2].includes(rt.layer))errors.push('scope');if(rt.w<.19||rt.w>2.54)errors.push('width');for(let i=1;i<n;i++){const d=sub(pts[i],pts[i-1]);if(len(d)<1e-6)errors.push('zero '+rt.net);if(Math.abs(d[0])>1e-9&&Math.abs(d[1])>1e-9&&!(n===2&&rt.r===0))errors.push('nonorth '+rt.net);}if(n>=3&&rt.r>0){if(rt.r<.15-1e-9||rt.r>.5+1e-9)errors.push('radius');for(let i=1;i<n-1;i++){const p0=pts[i-1],p1=pts[i],p2=pts[i+1],v1=sub(p1,p0),v2=sub(p2,p1),l1=len(v1),l2=len(v2),u1=unit(v1),u2=unit(v2),dot=u1[0]*u2[0]+u1[1]*u2[1];if(Math.abs(dot)>1e-6)continue;const rr=Math.min(rt.r,l1*.45,l2*.45);if(Math.abs(rr-rt.r)>1e-6)errors.push('fillet limited '+rr+' '+rt.net);const a=[p1[0]-u1[0]*rr,p1[1]-u1[1]*rr],b=[p1[0]+u2[0]*rr,p1[1]+u2[1]*rr],cross=u1[0]*u2[1]-u1[1]*u2[0];corners.push({i,a:a.map(r6),b:b.map(r6),angle:cross>0?90:-90});}}const prims=[];let prev=pts[0],ci=0;for(let i=1;i<n;i++){if(ci<corners.length&&corners[ci].i===i){const c=corners[ci];if(len(sub(c.a,prev))>1e-6)prims.push({kind:'line',a:prev,b:c.a});prims.push({kind:'arc',a:c.a,b:c.b,angle:c.angle});prev=c.b;ci++;}else{if(len(sub(pts[i],prev))>1e-6)prims.push({kind:'line',a:prev,b:pts[i]});prev=pts[i];}}return{...rt,prims};}
const compiled=routes.map(compile);if(errors.length)return{ok:false,stage:'precreate_assert',errors};
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(650);const cs=await eda.pcb_PrimitiveComponent.getAll();if(cs.length!==36||cs.some(c=>c.getState_Layer()!==1))throw new Error('expected36Top');
const oldL=await eda.pcb_PrimitiveLine.getAll(),oldA=await eda.pcb_PrimitiveArc.getAll(),oldV=await eda.pcb_PrimitiveVia.getAll();const own=o=>NETS.includes(o.getState_Net());
const out={ok:false,removed:{lines:oldL.filter(own).length,arcs:oldA.filter(own).length,vias:oldV.filter(own).length},preserved:{lines:oldL.filter(o=>!own(o)).length,arcs:oldA.filter(o=>!own(o)).length,vias:oldV.filter(o=>!own(o)).length},vias:[],created:[],errors:[]};
for(const v of oldV.filter(own))await eda.pcb_PrimitiveVia.delete([v.getState_PrimitiveId()]);for(const l of oldL.filter(own))await eda.pcb_PrimitiveLine.delete([l.getState_PrimitiveId()]);for(const a of oldA.filter(own))await eda.pcb_PrimitiveArc.delete([a.getState_PrimitiveId()]);await sleep(800);
try{
 for(const v of vias){const o=await eda.pcb_PrimitiveVia.create(v.net,v.x*MM,v.y*MM,.30*MM,.50*MM);out.vias.push({...v,id:o.getState_PrimitiveId()});await sleep(100);}
 for(const rt of compiled){const rec={net:rt.net,layer:rt.layer,w:rt.w,lines:0,arcs:0,note:rt.note};for(const p of rt.prims){if(p.kind==='line'){const o=await eda.pcb_PrimitiveLine.create(rt.net,rt.layer,p.a[0]*MM,p.a[1]*MM,p.b[0]*MM,p.b[1]*MM,rt.w*MM,false);rec.lines++;}else{const o=await eda.pcb_PrimitiveArc.create(rt.net,rt.layer,p.a[0]*MM,p.a[1]*MM,p.b[0]*MM,p.b[1]*MM,p.angle,rt.w*MM,1,false);rec.arcs++;}await sleep(90);}out.created.push(rec);}
 await sleep(1700);out.counts={lines:(await eda.pcb_PrimitiveLine.getAll()).length,arcs:(await eda.pcb_PrimitiveArc.getAll()).length,vias:(await eda.pcb_PrimitiveVia.getAll()).length};out.saved=!!(await eda.pcb_Document.save());await sleep(900);out.ok=out.saved&&out.errors.length===0;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
