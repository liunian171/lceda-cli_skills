/* L-140 low-speed batch: LED_PWR, LED_USER short direct Top links; IO4 U1.3 -> via(19.6,42.7) -> L3 -> J2.9 TH.
 * Orthogonal rounded r.30 for L3 long route. Idempotent own three nets only.
 */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';const NETS=['LED_PWR','LED_USER','IO4'];
const vias=[{net:'IO4',x:2.500,y:42.700}];
const routes=[
 {net:'LED_PWR',layer:1,w:.20,r:0,pts:[[1.250,6.850],[2.766,6.850]],note:'R5.2-LED1.2 short direct Top 1.516mm'},
 {net:'LED_USER',layer:1,w:.20,r:0,pts:[[22.634,6.850],[24.150,6.850]],note:'LED2.1-R6.2 short direct Top 1.516mm'},
 {net:'IO4',layer:1,w:.20,r:0,pts:[[3.950,42.700],[2.500,42.700]],note:'U1.3 IO4 short west stub to via'},
 {net:'IO4',layer:16,w:.20,r:.30,pts:[[2.500,42.700],[3.200,42.700],[3.200,31.049],[5.080,31.049]],note:'L3 route shifts east x3.2 to clear new IO5/6/7 via field; down then east into J2.9 TH'},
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
