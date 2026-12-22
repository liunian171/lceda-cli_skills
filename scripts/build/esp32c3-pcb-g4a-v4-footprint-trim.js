const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));
// Project-local passive footprint silk trim (G4a-v4 A-plan). Does NOT edit LCSC/system libraries.
// C0603/C0805/R0603 Top Silk (layerId=3) -> one tiny center tick only; other layers/pads unchanged.
const proj=await eda.dmt_Project.getCurrentProjectInfo(); const lib=proj.uuid;
const targets=[{uuid:'dace2a9172c13f3b',name:'C0603'},{uuid:'783226c6477c35c5',name:'C0805'},{uuid:'d6bf53cd12e701fd',name:'R0603'}];
const out=[];
for(const target of targets){
 let tab=null,err=null;
 try{
  tab=await eda.lib_Footprint.openInEditor(target.uuid,lib);
  const ready=tab?await eda.dmt_EditorControl.waitForDocumentReady(tab,20000):false;
  await sleep(700);
  const s=await eda.sys_FileManager.getDocumentSource();
  const lines=s.split(/\r?\n/).filter(l=>l.length>0);const o=[];let replaced=0,removed=0;
  for(const line of lines){
   const at=line.indexOf('||'); if(at<0){o.push(line);continue;}
   let h,b; try{h=JSON.parse(line.slice(0,at)); b=JSON.parse(line.slice(at+2).replace(/\|+\s*$/,''));}catch(e){o.push(line);continue;}
   if(h.type==='POLY'&&b.layerId===3){
    if(replaced===0){const nb={...b,width:6,path:[-4,0,'L',4,0]}; o.push(line.slice(0,at+2)+JSON.stringify(nb)+'|'); replaced++;} else removed++;
    continue;
   }
   o.push(line);
  }
  const next=o.join('\n')+(s.endsWith('\n')?'\n':'');
  const updated=await eda.lib_Footprint.updateDocumentSource(target.uuid,lib,next);
  await sleep(1200);
  const back=await eda.sys_FileManager.getDocumentSource();
  let poly3=0; for(const l of back.split(/\n/)){const i=l.indexOf('||'); if(i<0)continue; try{const h=JSON.parse(l.slice(0,i)); if(h.type==='POLY'&&JSON.parse(l.slice(i+2).replace(/\|+\s*$/,'')).layerId===3)poly3++;}catch(e){}}
  out.push({name:target.name,uuid:target.uuid,replaced,removed,updated,poly3});
 }catch(e){out.push({name:target.name,error:String(e)});}
 if(tab){try{await eda.dmt_EditorControl.closeDocument(tab);}catch(e){} await sleep(500);}
}
return {lib,out};
