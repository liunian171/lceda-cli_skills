/* L-154 local GND stitching vias at pad edges for 8 isolated GND pads after 4-layer pours. */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';
const vias=[
 {x:1.300,y:41.070,note:'shared local GND via for adjacent C7.2/C5.2: +0.026mm edge overlap into C5.2 bottom (exact tangent zero-overlap missed connectivity) and overlaps C7.2 copper corner'},
 {x:0.706,y:45.130,note:'C6.2 bottom edge overlap; x=0.706 aligns with +3V3 viaA x=0.706 (L-159 via row alignment)'},
 {x:17.980,y:30.350,note:'EXCEPTION inside C3.2 pad right edge: left tangent hits L3 IO3 x17.0; right tangent hits IO10 x18.5/Bottom+3V3; above hits C3.1 +5V; below hits C4.1 +3V3'},
 {x:5.199,y:33.701,note:'U1.9 right pad OUTSIDE tangent (.25 from x=4.949)'},
 {x:12.560,y:37.799,note:'U1.19 EPAD bottom-left cell OUTSIDE tangent below pad bottom y=38.049'},
 {x:13.660,y:37.799,note:'U1.19 EPAD bottom-middle cell OUTSIDE tangent below pad bottom y=38.049'},
 {x:14.760,y:37.799,note:'U1.19 EPAD bottom-right cell OUTSIDE tangent below pad bottom y=38.049'},
];
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(800);
const out={ok:false,created:[],errors:[]};try{
 for(const v of await eda.pcb_PrimitiveVia.getAll()){if(v.getState_Net()==='GND')await eda.pcb_PrimitiveVia.delete([v.getState_PrimitiveId()]);}
 for(const l of await eda.pcb_PrimitiveLine.getAll()){if(l.getState_Net()==='GND')await eda.pcb_PrimitiveLine.delete([l.getState_PrimitiveId()]);}
 await sleep(700);
 for(const v of vias){const o=await eda.pcb_PrimitiveVia.create('GND',v.x*MM,v.y*MM,.30*MM,.50*MM);out.created.push({...v,id:o.getState_PrimitiveId()});await sleep(180);}
 out.tracks=[];for(const x of [12.56,13.66,14.76]){const o=await eda.pcb_PrimitiveLine.create('GND',1,x*MM,38.400*MM,x*MM,40.599*MM,.20*MM,false);out.tracks.push({id:o.getState_PrimitiveId(),x,y1:38.4,y2:40.599});await sleep(220);}
 await sleep(600);out.saved1=!!(await eda.pcb_Document.save());await sleep(1300);
 const r=await eda.pcb_PrimitivePour.rebuildAllCopperRegions();out.rebuiltLen=r&&r.length;await sleep(9000);
 out.poured=(await eda.pcb_PrimitivePoured.getAll()).length;out.saved=!!(await eda.pcb_Document.save());await sleep(1500);out.ok=out.saved;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
