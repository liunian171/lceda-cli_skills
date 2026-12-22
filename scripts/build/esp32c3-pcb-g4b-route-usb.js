const _t=await eda.dmt_EditorControl.openDocument('4945e25ee5f84cd8'); await eda.dmt_EditorControl.waitForDocumentReady(_t,20000); await eda.dmt_EditorControl.activateDocument(_t); await new Promise(r=>setTimeout(r,500));
﻿const MM=39.37007874; const W=0.2*MM; const VH=0.3*MM, VD=0.5*MM;
const oldL=await eda.pcb_PrimitiveLine.getAll(); const oldV=await eda.pcb_PrimitiveVia.getAll(); const oldA=await eda.pcb_PrimitiveArc.getAll();
if(oldL.length) await eda.pcb_PrimitiveLine.delete(oldL.map(x=>x.getState_PrimitiveId()));
if(oldV.length) await eda.pcb_PrimitiveVia.delete(oldV.map(x=>x.getState_PrimitiveId()));
if(oldA.length) await eda.pcb_PrimitiveArc.delete(oldA.map(x=>x.getState_PrimitiveId()));
await new Promise(r=>setTimeout(r,700));
const vias=[
 {net:'USB_DP_IN',x:13.449,y:7.1},{net:'USB_DM_IN',x:11.951,y:7.1},
 {net:'USB_DP_IN',x:24.8,y:42.697},{net:'USB_DM_IN',x:24.8,y:39.694},
 {net:'+5V',x:10.3,y:7.7},
 {net:'CC1',x:11.448,y:3.7},{net:'CC2',x:14.45,y:3.8}
];
const routes=[
 // straight helper routes (no fillet needed)
 {net:'USB_DP_IN',layer:1,pts:[[13.449,6.015],[13.449,7.1]],r:0},
 {net:'USB_DP_IN',layer:1,pts:[[24.8,42.697],[23.95,42.697]],r:0},
 {net:'USB_DM_IN',layer:1,pts:[[11.951,6.015],[11.951,7.1]],r:0},
 {net:'USB_DM_IN',layer:1,pts:[[24.8,39.694],[23.95,39.694]],r:0},
 {net:'USB_DM',layer:1,pts:[[23.95,41.201],[23.2,41.201],[23.2,40.449],[22.8,40.449],[22.8,41.201],[21.45,41.201]],r:0.15},
 // filleted routes
 {net:'USB_DP_IN',layer:1,pts:[[12.451,6.015],[12.451,6.9],[13.449,6.9]],r:0.2},
 {net:'USB_DP_IN',layer:2,pts:[[13.449,7.1],[22.5,7.1],[22.5,10.0],[21.477,10.0],[21.477,10.8],[22.5,10.8],[22.5,13.0],[21.477,13.0],[21.477,13.8],[22.5,13.8],[22.5,16.0],[21.477,16.0],[21.477,16.8],[22.5,16.8],[22.5,19.0],[21.477,19.0],[21.477,19.8],[22.5,19.8],[22.5,22.0],[21.477,22.0],[21.477,22.8],[22.5,22.8],[22.5,42.697],[24.8,42.697]],r:0.25},
 {net:'USB_DM_IN',layer:1,pts:[[11.951,6.015],[11.951,5.0],[12.949,5.0],[12.949,6.015]],r:0.2},
 {net:'USB_DM_IN',layer:2,pts:[[11.951,7.1],[11.951,2.9],[18.0,2.9],[18.0,4.4],[23.376,4.4],[23.376,39.694],[24.8,39.694]],r:0.32},
 {net:'USB_DP',layer:1,pts:[[23.95,44.204],[22.8,44.204],[22.8,42.7],[21.45,42.7]],r:0.3},
 {net:'CC1',layer:1,pts:[[11.45,6.015],[11.45,2.9],[6.299,2.9],[6.299,3.647]],r:0.25},
 {net:'CC2',layer:1,pts:[[14.45,6.015],[14.45,2.9],[19.101,2.9],[19.101,3.647]],r:0.25},
 // ESD D2/D3/D4 protection (L-104): local Bottom/Top protection connections
 {net:'USB_DP_IN',layer:2,pts:[[15.174,5.799],[15.174,7.1]],r:0},
 {net:'GND',layer:2,pts:[[15.824,5.799],[16.7,5.799]],r:0},
 {net:'USB_DM_IN',layer:2,pts:[[15.001,1.001],[15.001,2.9]],r:0},
 {net:'GND',layer:2,pts:[[15.649,1.001],[16.7,1.001]],r:0},
 {net:'+5V',layer:2,pts:[[9.224,6.9],[8.95,6.9],[8.95,7.7],[10.3,7.7]],r:0.15},
 {net:'+5V',layer:1,pts:[[10.3,7.7],[10.3,6.015]],r:0},
 {net:'GND',layer:2,pts:[[9.875,6.9],[9.875,5.9],[8.6,5.9]],r:0.15},
 // CC1/CC2 ESD D5/D6 (L-108)
 {net:'CC1',layer:2,pts:[[11.448,3.7],[11.448,2.5],[9.875,2.5],[9.875,1.8]],r:0.15},
 {net:'GND',layer:2,pts:[[10.525,1.8],[10.525,1.2],[8.6,1.2]],r:0.15},
 {net:'CC2',layer:2,pts:[[14.45,3.8],[15.675,3.8],[15.675,4.0]],r:0.15},
 {net:'GND',layer:2,pts:[[16.325,4.0],[16.7,4.0],[16.7,4.8]],r:0.15}
];
const out={vias:[],lines:[],arcs:[]};
for(const v of vias){try{const r=await eda.pcb_PrimitiveVia.create(v.net,v.x*MM,v.y*MM,VH,VD); out.vias.push({net:v.net,x:v.x,y:v.y,id:r.getState_PrimitiveId(),ok:true});}catch(e){out.vias.push({net:v.net,x:v.x,y:v.y,err:String(e)});}}
function sub(a,b){return [a[0]-b[0],a[1]-b[1]];}
function add(a,b){return [a[0]+b[0],a[1]+b[1]];}
function mul(a,k){return [a[0]*k,a[1]*k];}
function len(a){return Math.hypot(a[0],a[1]);}
function unit(a){const l=len(a);return [a[0]/l,a[1]/l];}
for(const rt of routes){
 const pts=rt.pts; const n=pts.length; const corners=[];
 if(n>=3&&rt.r>0){
  for(let i=1;i<n-1;i++){
   const p0=pts[i-1],p1=pts[i],p2=pts[i+1]; const v1=sub(p1,p0),v2=sub(p2,p1); const l1=len(v1),l2=len(v2); const u1=unit(v1),u2=unit(v2); const dot=u1[0]*u2[0]+u1[1]*u2[1];
   if(Math.abs(dot)>1e-6) continue; // only 90-degree orthogonal corners
   const r=Math.min(rt.r,l1*0.45,l2*0.45); const a=[p1[0]-u1[0]*r,p1[1]-u1[1]*r]; const b=[p1[0]+u2[0]*r,p1[1]+u2[1]*r];
   const cross=u1[0]*u2[1]-u1[1]*u2[0]; const angle=cross>0?90:-90; corners.push({i,a,b,angle,r});
  }
 }
 let prev=pts[0]; let ci=0;
 for(let i=1;i<n;i++){
  let next=pts[i];
  if(ci<corners.length&&corners[ci].i===i){const c=corners[ci];
   // straight prev -> c.a
   if(len(sub(c.a,prev))>1e-4) await eda.pcb_PrimitiveLine.create(rt.net,rt.layer,prev[0]*MM,prev[1]*MM,c.a[0]*MM,c.a[1]*MM,W,false), out.lines.push({net:rt.net,layer:rt.layer,a:prev,b:c.a});
   // arc c.a -> c.b
   try{const ar=await eda.pcb_PrimitiveArc.create(rt.net,rt.layer,c.a[0]*MM,c.a[1]*MM,c.b[0]*MM,c.b[1]*MM,c.angle,W,1,false); out.arcs.push({net:rt.net,layer:rt.layer,a:c.a,b:c.b,angle:c.angle,r:c.r,id:ar.getState_PrimitiveId(),ok:true});}catch(e){out.arcs.push({net:rt.net,layer:rt.layer,a:c.a,b:c.b,angle:c.angle,err:String(e)});}
   prev=c.b; ci++;
  } else {
   if(len(sub(next,prev))>1e-4) await eda.pcb_PrimitiveLine.create(rt.net,rt.layer,prev[0]*MM,prev[1]*MM,next[0]*MM,next[1]*MM,W,false), out.lines.push({net:rt.net,layer:rt.layer,a:prev,b:next});
   prev=next;
  }
 }
}
await new Promise(r=>setTimeout(r,1400)); out.saved=!!(await eda.pcb_Document.save()); await new Promise(r=>setTimeout(r,900)); out.lineCount=(await eda.pcb_PrimitiveLine.getAll()).length; out.viaCount=(await eda.pcb_PrimitiveVia.getAll()).length; out.arcCount=(await eda.pcb_PrimitiveArc.getAll()).length; out.ok=out.vias.every(v=>v.ok)&&out.arcs.every(a=>a.ok)&&out.saved; return out;


