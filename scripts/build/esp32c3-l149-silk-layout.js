/* L-149 silkscreen layout: Top Silk(3) important assembly info only; Bottom Silk(4) secondary title/revision.
 * All text uses default stroke font, lineWidth 6, alignMode CENTER(5). Bottom text mirrored for reading from bottom.
 * Replaces prior L148 strings on silk layers only; no copper/component edits.
 */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));const MM=39.37007874;const PCB='4945e25ee5f84cd8';
const t=await eda.dmt_EditorControl.openDocument(PCB);await eda.dmt_EditorControl.waitForDocumentReady(t,18000);await eda.dmt_EditorControl.activateDocument(t);await sleep(700);
const out={ok:false,removed:[],created:[],readback:[],errors:[]};
const labels=[
 // Top Silk: exposed outer bands beside headers, vertically centred on each pad row.
 // J2 names at x=1.55 lie left of the header plastic body; J3 names at x=23.45 lie right of it.
 {layer:3,text:'USB-C',x:12.700,y:7.920,size:32},                 // exposed gap above J1 body / below D2-D6, above DP/DM vias y7.1
 {layer:3,text:'5V',x:1.550,y:10.729,size:60},   {layer:3,text:'3V3',x:1.550,y:13.269,size:60},
 {layer:3,text:'GND',x:1.550,y:15.809,size:60},  {layer:3,text:'EN',x:1.550,y:18.349,size:60},
 {layer:3,text:'IO0',x:1.550,y:20.889,size:60},  {layer:3,text:'IO1',x:1.550,y:23.429,size:60},
 {layer:3,text:'IO2',x:1.550,y:25.969,size:60},  {layer:3,text:'IO3',x:1.550,y:28.509,size:60},
 {layer:3,text:'IO4',x:1.550,y:31.049,size:60},
 {layer:3,text:'GND',x:23.450,y:10.729,size:60},{layer:3,text:'IO5',x:23.450,y:13.269,size:60},
 {layer:3,text:'IO6',x:23.450,y:15.809,size:60},{layer:3,text:'IO7',x:23.450,y:18.349,size:60},
 {layer:3,text:'IO8',x:23.450,y:20.889,size:60},{layer:3,text:'IO9',x:23.450,y:23.429,size:60},
 {layer:3,text:'IO10',x:23.420,y:25.969,size:60},{layer:3,text:'RXD',x:23.450,y:28.509,size:60},
 {layer:3,text:'TXD',x:23.450,y:31.049,size:60},
 // Component reference designators on exposed top-side gaps (stroke font 18-24)
 {layer:3,text:'J1',x:14.650,y:7.650,size:24},
 {layer:3,text:'U1',x:12.700,y:32.650,size:28}, {layer:3,text:'U2',x:12.700,y:25.560,size:28},
 {layer:3,text:'J2',x:5.080,y:32.450,size:24}, {layer:3,text:'J3',x:20.320,y:32.450,size:24},
 {layer:3,text:'SW1',x:10.000,y:20.550,size:24}, {layer:3,text:'SW2',x:16.050,y:20.550,size:24},
 {layer:3,text:'LED1',x:3.520,y:5.850,size:24}, {layer:3,text:'LED2',x:21.890,y:5.850,size:24},
 {layer:3,text:'R1',x:5.400,y:2.650,size:20}, {layer:3,text:'R2',x:20.000,y:2.650,size:20},
 {layer:3,text:'R3',x:22.930,y:40.450,size:20}, {layer:3,text:'R4',x:22.930,y:37.450,size:20},
 {layer:3,text:'R9',x:24.920,y:43.450,size:20},
 {layer:3,text:'C1',x:16.550,y:24.521,size:20}, {layer:3,text:'C2',x:16.550,y:21.300,size:20},
 {layer:3,text:'C3',x:16.700,y:30.150,size:20}, {layer:3,text:'C4',x:16.650,y:27.851,size:20},
 {layer:3,text:'C8',x:11.250,y:12.000,size:20}, {layer:3,text:'C9',x:14.200,y:12.000,size:20},
 // Dense small components: reference designators on Bottom Silk, centered on each component axis.
 {layer:4,text:'C5',x:1.250,y:43.000,size:20,mirror:false}, {layer:4,text:'C6',x:1.490,y:45.810,size:20,mirror:false},
 {layer:4,text:'C7',x:1.510,y:40.300,size:20,mirror:false},
 {layer:4,text:'R5',x:1.250,y:7.604,size:20,mirror:false}, {layer:4,text:'R6',x:24.150,y:7.604,size:20,mirror:false},
 {layer:4,text:'R7',x:1.460,y:38.800,size:20,mirror:false}, {layer:4,text:'R8',x:1.460,y:36.700,size:20,mirror:false},
 {layer:4,text:'R10',x:1.460,y:35.199,size:20,mirror:false}, {layer:4,text:'F1',x:8.800,y:24.350,size:20,mirror:false},
 {layer:4,text:'D2',x:7.800,y:8.800,size:20,mirror:false}, {layer:4,text:'D3',x:9.900,y:8.800,size:20,mirror:false},
 {layer:4,text:'D4',x:12.000,y:8.800,size:20,mirror:false}, {layer:4,text:'D5',x:14.100,y:8.800,size:20,mirror:false},
 {layer:4,text:'D6',x:16.200,y:8.800,size:20,mirror:false}, {layer:4,text:'D7',x:13.900,y:24.350,size:20,mirror:false},
 {layer:4,text:'D8',x:13.900,y:21.900,size:20,mirror:false},
 // Bottom silk secondary title/revision, moved to free upper bottom-side area away from refs/vias/TH pads.
 {layer:4,text:'ESP32-C3 MIN SYS V1.0',x:13.000,y:43.500,size:40,mirror:false},
 {layer:4,text:'REV 1.0  2026-12',x:12.900,y:41.500,size:28,mirror:false},
];
try{
 // remove previous board silk strings only (layers 3 and 4)
 const old=(await eda.pcb_PrimitiveString.getAll()).filter(s=>[3,4].includes(s.getState_Layer()));
 for(const s of old){out.removed.push({text:s.getState_Text(),layer:s.getState_Layer()});await eda.pcb_PrimitiveString.delete([s.getState_PrimitiveId()]);await sleep(110);}
 await sleep(700);
 for(const l of labels){const lw=Math.max(3,Math.round(l.size*0.15));const o=await eda.pcb_PrimitiveString.create(l.layer,l.x*MM,l.y*MM,l.text,'default',l.size,lw,5,0,false,0,false,false);out.created.push({text:l.text,layer:l.layer,x:l.x,y:l.y,size:l.size,lineWidth:lw});await sleep(140);}
 await sleep(1200);
 out.readback=(await eda.pcb_PrimitiveString.getAll()).map(v=>({text:v.getState_Text(),layer:v.getState_Layer(),x:+(v.getState_X()/MM).toFixed(3),y:+(v.getState_Y()/MM).toFixed(3),size:v.getState_FontSize(),lineWidth:v.getState_LineWidth(),align:v.getState_AlignMode(),mirror:v.getState_Mirror(),visible:v.getState_Visible?.()}));
 out.saved=!!(await eda.pcb_Document.save());await sleep(1000);out.ok=out.saved&&out.readback.length===labels.length;return out;
}catch(e){out.errors.push(String(e&&e.stack||e));return out;}
