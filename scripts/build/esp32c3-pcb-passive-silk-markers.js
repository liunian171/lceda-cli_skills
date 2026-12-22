// Project-local passive silk marker profile for ESP32-C3 board (G4a-v4/v5).
// Does NOT modify LCSC/system libraries: opens each project-library footprint copy,
// rewrites only Top Silkscreen (layerId=3) POLY body, saves via updateDocumentSource, then reads back.
// Shape rule: capacitor = vertical bar perpendicular to pad axis; resistor = horizontal bar along pad axis.
// Length grows with package: 0603 -> 16 mil, 0805 -> 20 mil; width 3 mil / 4 mil.
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));
const PROFILE=[
 {uuid:'dace2a9172c13f3b',name:'C0603',kind:'cap',width:3,path:[0,-8,'L',0,8],expectLenMil:16},
 {uuid:'783226c6477c35c5',name:'C0805',kind:'cap',width:4,path:[0,-10,'L',0,10],expectLenMil:20},
 {uuid:'d6bf53cd12e701fd',name:'R0603',kind:'res',width:3,path:[-8,0,'L',8,0],expectLenMil:16}
];
const proj=await eda.dmt_Project.getCurrentProjectInfo(); const lib=proj.uuid; const out=[];
for(const t of PROFILE){
 let tab=null;
 try{
  tab=await eda.lib_Footprint.openInEditor(t.uuid,lib);
  const ready=tab?await eda.dmt_EditorControl.waitForDocumentReady(tab,20000):false;
  if(!ready)throw new Error('FOOTPRINT_EDITOR_NOT_READY');
  await sleep(600);
  const s=await eda.sys_FileManager.getDocumentSource();
  const lines=s.split(/\r?\n/);
  let base=null, targetIdx=-1;
  for(let j=0;j<lines.length;j++){
   const at=lines[j].indexOf('||'); if(at<0)continue;
   let h,b=null; try{h=JSON.parse(lines[j].slice(0,at)); const raw=lines[j].slice(at+2).replace(/\|+\s*$/,''); if(raw.trim())b=JSON.parse(raw);}catch(e){continue;}
   if(h.type==='POLY'&&b&&b.layerId===3){ if(!base){base=b;targetIdx=j;} }
  }
  if(!base||targetIdx<0)throw new Error('NO_TOP_SILK_POLY');
  const nb={...base,width:t.width,path:t.path};
  lines[targetIdx]=lines[targetIdx].slice(0,lines[targetIdx].indexOf('||')+2)+JSON.stringify(nb)+'|';
  const next=lines.join('\n');
  const updated=await eda.lib_Footprint.updateDocumentSource(t.uuid,lib,next);
  await sleep(1000);
  const back=await eda.sys_FileManager.getDocumentSource(); let markers=[];
  for(const l of back.split(/\n/)){const i=l.indexOf('||');if(i<0)continue;try{const h=JSON.parse(l.slice(0,i));const raw=l.slice(i+2).replace(/\|+\s*$/,'');if(h.type==='POLY'&&raw.trim()){const b=JSON.parse(raw);if(b.layerId===3)markers.push({width:b.width,path:b.path});}}catch(e){}}
  const m=markers[0]; let lenMil=null; if(m&&m.path.length>=4){const a=m.path; lenMil=Math.abs(a[3]-a[0])+Math.abs(a[4]-a[1]);}
  out.push({name:t.name,uuid:t.uuid,updated,markers,expectLenMil:t.expectLenMil,lenMil,ok:!!updated&&markers.length===1&&lenMil===t.expectLenMil});
 }catch(e){out.push({name:t.name,error:String(e)});}
 if(tab){try{await eda.dmt_EditorControl.closeDocument(tab);}catch(e){} await sleep(400);}
}
return {ok:out.every(x=>x.ok),profile:out};
