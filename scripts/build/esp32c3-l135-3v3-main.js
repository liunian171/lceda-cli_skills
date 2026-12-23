/* L-135 +3V3 full network: bottom trunk x3.6/18.8 + explicit six vias, standard 0.30mm radii where geometry allows.
 * Preserves all other nets. Idempotent own net only.
 */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';const NET='+3V3';
const vias=[{x:0.706,y:39.600,tag:'R7.1 rail'},{x:2.600,y:43.500,tag:'upper-left join'},{x:7.950,y:29.000,tag:'U2.4'},{x:13.900,y:29.000,tag:'U2.2 extension'},{x:18.800,y:22.900,tag:'C2.1 join'},{x:23.950,y:45.200,tag:'R9.1'},{x:5.500,y:45.604,tag:'C6/U1.1 join'}];
const routes=[
 // top verified direct/short sections
 {layer:1,w:.30,r:0,pts:[[15.669,28.999],[17.851,29.251]],note:'U2.2 -> C4.1 HF decoupler short direct'},
 {layer:1,w:.25,r:0,pts:[[0.706,35.199],[0.706,36.701]],note:'R10.1-R8.1 pullup rail'},
 {layer:1,w:.25,r:0,pts:[[0.706,36.701],[0.706,38.801]],note:'R8.1-R7.1 pullup rail'},
 {layer:1,w:.25,r:0,pts:[[0.706,38.801],[0.706,39.600]],note:'R7.1 to viaA'},
 {layer:1,w:.25,r:0,pts:[[2.189,45.809],[3.950,45.700]],note:'C6.1 -> U1.1'},
 {layer:1,w:.25,r:0,pts:[[3.950,45.700],[5.500,45.604]],note:'U1.1 -> viaG near collinear extension'},
 {layer:1,w:.25,r:.25,pts:[[1.250,8.357],[1.250,13.269],[5.080,13.269]],note:'R5.1 -> J2.2 TH, fillet'},
 {layer:1,w:.25,r:0,pts:[[1.247,44.000],[2.600,43.500]],note:'C5.1 -> viaB'},
 {layer:1,w:.30,r:0,pts:[[9.731,28.999],[7.950,29.000]],note:'U2.4 -> viaC'},
 {layer:1,w:.25,r:0,pts:[[13.900,29.000],[15.669,28.999]],note:'viaH -> U2.2 continuation'},
 {layer:1,w:.25,r:0,pts:[[17.849,22.906],[18.800,22.900]],note:'C2.1 -> viaE after C2 x-aligned to17.85 with C1/C3/C4'},
 {layer:1,w:.25,r:0,pts:[[23.950,44.206],[23.950,45.200]],note:'R9.1 -> viaF'},
 // bottom trunk and branches
 {layer:2,w:.30,r:0,pts:[[7.950,29.000],[13.900,29.000]],note:'viaC -> viaH trunk'},
 {layer:2,w:.25,r:.25,pts:[[5.080,13.269],[3.600,13.269],[3.600,43.500],[2.600,43.500]],note:'J2.2 TH bottom escape left/up x3.6 to viaB'},
 {layer:2,w:.25,r:.25,pts:[[3.600,29.780],[7.950,29.780],[7.950,29.000]],note:'T from J2 trunk between J2.8/J2.9 to viaC'},
 {layer:2,w:.25,r:.30,pts:[[0.706,39.600],[0.706,43.500],[2.600,43.500]],note:'viaA down-left rail -> viaB'},
 {layer:2,w:.25,r:.30,pts:[[5.500,45.604],[2.600,45.604],[2.600,43.500]],note:'viaG -> viaB upper link'},
 {layer:2,w:.30,r:.30,pts:[[13.900,29.000],[13.900,22.900],[18.800,22.900]],note:'viaH down x13.9 then right to viaE'},
 {layer:2,w:.30,r:.30,pts:[[18.800,22.900],[18.800,45.200],[23.950,45.200]],note:'viaE up x18.8 to viaF (outside J3 pads)'},
];
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1]],len=a=>Math.hypot(a[0],a[1]),unit=a=>{const l=len(a);return[a[0]/l,a[1]/l]},r6=x=>Math.round(x*1e6)/1e6;const errors=[];
function compile(rt){const pts=rt.pts,n=pts.length,corners=[];if(![1,2].includes(rt.layer))errors.push('layer');if(!(rt.w>=.24&&rt.w<=2.54))errors.push('width '+rt.w);for(let i=1;i<n;i++){const d=sub(pts[i],pts[i-1]);if(len(d)<1e-6)errors.push('zero');if(Math.abs(d[0])>1e-9&&Math.abs(d[1])>1e-9&&!(n===2&&rt.r===0))errors.push('nonorth '+pts[i]);}if(n>=3&&rt.r>0){if(rt.r<.15-1e-9||rt.r>.5+1e-9)errors.push('radius');for(let i=1;i<n-1;i++){const p0=pts[i-1],p1=pts[i],p2=pts[i+1],v1=sub(p1,p0),v2=sub(p2,p1),l1=len(v1),l2=len(v2),u1=unit(v1),u2=unit(v2),dot=u1[0]*u2[0]+u1[1]*u2[1];if(Math.abs(dot)>1e-6)continue;const rr=Math.min(rt.r,l1*.45,l2*.45);if(Math.abs(rr-rt.r)>1e-6)errors.push('fillet limited '+rr+' at '+p1);const a=[p1[0]-u1[0]*rr,p1[1]-u1[1]*rr],b=[p1[0]+u2[0]*rr,p1[1]+u2[1]*rr],cross=u1[0]*u2[1]-u1[1]*u2[0];corners.push({i,a:a.map(r6),b:b.map(r6),angle:cross>0?90:-90});}}const prims=[];let prev=pts[0],ci=0;for(let i=1;i<n;i++){if(ci<corners.length&&corners[ci].i===i){const c=corners[ci];if(len(sub(c.a,prev))>1e-6)prims.push({kind:'line',a:prev,b:c.a});prims.push({kind:'arc',a:c.a,b:c.b,angle:c.angle});prev=c.b;ci++;}else{if(len(sub(pts[i],prev))>1e-6)prims.push({kind:'line',a:prev,b:pts[i]});prev=pts[i];}}return{...rt,prims};}
const compiled=routes.map(compile);if(errors.length)return{ok:false,stage:'precreate_assert',errors};
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(650);const cs=await eda.pcb_PrimitiveComponent.getAll();if(cs.length!==36||cs.some(c=>c.getState_Layer()!==1))throw new Error('expected36Top');
const oldL=await eda.pcb_PrimitiveLine.getAll(),oldA=await eda.pcb_PrimitiveArc.getAll(),oldV=await eda.pcb_PrimitiveVia.getAll();const own=o=>o.getState_Net()===NET;
const out={ok:false,removed:{lines:oldL.filter(own).length,arcs:oldA.filter(own).length,vias:oldV.filter(own).length},preserved:{lines:oldL.filter(o=>!own(o)).length,arcs:oldA.filter(o=>!own(o)).length,vias:oldV.filter(o=>!own(o)).length},vias:[],created:[],errors:[]};
for(const v of oldV.filter(own))await eda.pcb_PrimitiveVia.delete([v.getState_PrimitiveId()]);for(const l of oldL.filter(own))await eda.pcb_PrimitiveLine.delete([l.getState_PrimitiveId()]);for(const a of oldA.filter(own))await eda.pcb_PrimitiveArc.delete([a.getState_PrimitiveId()]);await sleep(800);
try{
 for(const v of vias){const o=await eda.pcb_PrimitiveVia.create(NET,v.x*MM,v.y*MM,.30*MM,.50*MM);out.vias.push({...v,id:o.getState_PrimitiveId()});await sleep(100);}
 for(const rt of compiled){const rec={layer:rt.layer,w:rt.w,lines:0,arcs:0,note:rt.note};for(const p of rt.prims){if(p.kind==='line'){const o=await eda.pcb_PrimitiveLine.create(NET,rt.layer,p.a[0]*MM,p.a[1]*MM,p.b[0]*MM,p.b[1]*MM,rt.w*MM,false);rec.lines++;}else{const o=await eda.pcb_PrimitiveArc.create(NET,rt.layer,p.a[0]*MM,p.a[1]*MM,p.b[0]*MM,p.b[1]*MM,p.angle,rt.w*MM,1,false);rec.arcs++;}await sleep(85);}out.created.push(rec);}
 await sleep(1700);out.counts={lines:(await eda.pcb_PrimitiveLine.getAll()).length,arcs:(await eda.pcb_PrimitiveArc.getAll()).length,vias:(await eda.pcb_PrimitiveVia.getAll()).length};out.saved=!!(await eda.pcb_Document.save());await sleep(900);out.ok=out.saved&&out.errors.length===0;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
