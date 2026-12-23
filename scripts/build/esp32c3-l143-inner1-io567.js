/* L-143 remaining left-side module IO on Inner1 L2 (layerId15): IO5, IO6, IO7.
 * IO5: U1.4 Top diagonal short -> via(2.5,41.45) -> L2 east y41.45 to x21.8, south to J3.2 TH from right.
 * IO6: U1.5 Top diagonal short -> via(1.5,39.52) -> L2 x1.5 down, gap J2.2/J2.3 y14.54, x18 up, J3.3 TH from left.
 * IO7: U1.6 Top diagonal short -> via(1.9,37.8) -> L2 x1.9 down, gap J2.3/J2.4 y17.08, x18 up, J3.4 TH from left.
 * All through-hole pads accessible on inner layers; r.30 fillets, width .20mm. Idempotent own nets only.
 */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';const NETS=['IO5','IO6','IO7'];
const vias=[{net:'IO5',x:2.500,y:41.450},{net:'IO6',x:5.400,y:39.700},{net:'IO7',x:2.100,y:37.800}];
const routes=[
 {net:'IO5',layer:1,w:.20,r:0,pts:[[3.950,41.201],[2.500,41.450]],note:'U1.4 short direct west-south to viaIO5, 1.474mm'},
 {net:'IO5',layer:15,w:.20,r:.30,pts:[[2.500,41.450],[22.400,41.450],[22.400,13.269],[20.320,13.269]],note:'Inner1 L2 east/right-side lane x22.4 down -> J3.2 TH from right'},
 {net:'IO6',layer:1,w:.20,r:0,pts:[[3.950,39.700],[5.400,39.700]],note:'U1.5 short direct east to viaIO6 1.45mm, clear of EN'},
 {net:'IO6',layer:15,w:.20,r:.30,pts:[[5.400,39.700],[21.800,39.700],[21.800,15.809],[20.320,15.809]],note:'Inner1 L2 east lane x21.8 down -> J3.3 TH from right'},
 {net:'IO7',layer:1,w:.20,r:0,pts:[[3.950,38.199],[2.100,37.800]],note:'U1.6 short direct west-south to viaIO7, 1.895mm'},
 {net:'IO7',layer:15,w:.20,r:.30,pts:[[2.100,37.800],[2.100,17.080],[18.000,17.080],[18.000,18.349],[20.320,18.349]],note:'Inner1 L2 left lane x2.1 through J2 gap y17.08 -> J3.4 TH from left'},
];
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1]],len=a=>Math.hypot(a[0],a[1]),unit=a=>{const l=len(a);return[a[0]/l,a[1]/l]},r6=x=>Math.round(x*1e6)/1e6;const errors=[];
function compile(rt){const pts=rt.pts,n=pts.length,corners=[];if(!NETS.includes(rt.net)||![1,15].includes(rt.layer))errors.push('scope');if(rt.w<.17||rt.w>2.54)errors.push('width');for(let i=1;i<n;i++){const d=sub(pts[i],pts[i-1]);if(len(d)<1e-6)errors.push('zero '+rt.net);if(Math.abs(d[0])>1e-9&&Math.abs(d[1])>1e-9&&!(n===2&&rt.r===0))errors.push('nonorth '+rt.net);}if(n>=3&&rt.r>0){if(rt.r<.15-1e-9||rt.r>.5+1e-9)errors.push('radius');for(let i=1;i<n-1;i++){const p0=pts[i-1],p1=pts[i],p2=pts[i+1],v1=sub(p1,p0),v2=sub(p2,p1),l1=len(v1),l2=len(v2),u1=unit(v1),u2=unit(v2),dot=u1[0]*u2[0]+u1[1]*u2[1];if(Math.abs(dot)>1e-6)continue;const rr=Math.min(rt.r,l1*.45,l2*.45);if(Math.abs(rr-rt.r)>1e-6)errors.push('fillet limited '+rr+' '+rt.net+' at '+p1);const a=[p1[0]-u1[0]*rr,p1[1]-u1[1]*rr],b=[p1[0]+u2[0]*rr,p1[1]+u2[1]*rr],cross=u1[0]*u2[1]-u1[1]*u2[0];corners.push({i,a:a.map(r6),b:b.map(r6),angle:cross>0?90:-90});}}const prims=[];let prev=pts[0],ci=0;for(let i=1;i<n;i++){if(ci<corners.length&&corners[ci].i===i){const c=corners[ci];if(len(sub(c.a,prev))>1e-6)prims.push({kind:'line',a:prev,b:c.a});prims.push({kind:'arc',a:c.a,b:c.b,angle:c.angle});prev=c.b;ci++;}else{if(len(sub(pts[i],prev))>1e-6)prims.push({kind:'line',a:prev,b:pts[i]});prev=pts[i];}}return{...rt,prims};}
const compiled=routes.map(compile);if(errors.length)return{ok:false,stage:'precreate_assert',errors};
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(650);const cs=await eda.pcb_PrimitiveComponent.getAll();if(cs.length!==36||cs.some(c=>c.getState_Layer()!==1))throw new Error('expected36Top');
const oldL=await eda.pcb_PrimitiveLine.getAll(),oldA=await eda.pcb_PrimitiveArc.getAll(),oldV=await eda.pcb_PrimitiveVia.getAll();const own=o=>NETS.includes(o.getState_Net());
const out={ok:false,removed:{lines:oldL.filter(own).length,arcs:oldA.filter(own).length,vias:oldV.filter(own).length},preserved:{lines:oldL.filter(o=>!own(o)).length,arcs:oldA.filter(o=>!own(o)).length,vias:oldV.filter(o=>!own(o)).length},vias:[],created:[],errors:[]};
for(const v of oldV.filter(own))await eda.pcb_PrimitiveVia.delete([v.getState_PrimitiveId()]);for(const l of oldL.filter(own))await eda.pcb_PrimitiveLine.delete([l.getState_PrimitiveId()]);for(const a of oldA.filter(own))await eda.pcb_PrimitiveArc.delete([a.getState_PrimitiveId()]);await sleep(800);
try{
 for(const v of vias){const o=await eda.pcb_PrimitiveVia.create(v.net,v.x*MM,v.y*MM,.30*MM,.50*MM);out.vias.push({...v,id:o.getState_PrimitiveId()});await sleep(100);}
 for(const rt of compiled){const rec={net:rt.net,layer:rt.layer,w:rt.w,lines:0,arcs:0,note:rt.note};for(const p of rt.prims){if(p.kind==='line'){const o=await eda.pcb_PrimitiveLine.create(rt.net,rt.layer,p.a[0]*MM,p.a[1]*MM,p.b[0]*MM,p.b[1]*MM,rt.w*MM,false);rec.lines++;}else{const o=await eda.pcb_PrimitiveArc.create(rt.net,rt.layer,p.a[0]*MM,p.a[1]*MM,p.b[0]*MM,p.b[1]*MM,p.angle,rt.w*MM,1,false);rec.arcs++;}await sleep(100);}out.created.push(rec);}
 await sleep(1700);out.counts={lines:(await eda.pcb_PrimitiveLine.getAll()).length,arcs:(await eda.pcb_PrimitiveArc.getAll()).length,vias:(await eda.pcb_PrimitiveVia.getAll()).length};out.saved=!!(await eda.pcb_Document.save());await sleep(800);out.ok=out.saved&&out.errors.length===0;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
