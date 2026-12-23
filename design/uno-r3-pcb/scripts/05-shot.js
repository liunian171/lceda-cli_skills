const sleep=(ms)=>new Promise(r=>setTimeout(r,ms)); const out={};
const pi=await eda.dmt_Project.getCurrentProjectInfo(); if(!String(pi.uuid).startsWith('a5dd')) throw new Error('NOT_COPY');
const pcbs=await eda.dmt_Pcb.getAllPcbsInfo(); const tab=await eda.dmt_EditorControl.openDocument(pcbs[0].uuid); out.ready=await eda.dmt_EditorControl.waitForDocumentReady(tab,30000); out.act=await eda.dmt_EditorControl.activateDocument(tab); await sleep(800);
try{out.zoom=await eda.dmt_EditorControl.zoomToRegion(-120,2820,2300,-120,tab);}catch(e){out.zoomErr=String(e).slice(0,200);} await sleep(1800);
const blob=await eda.dmt_EditorControl.getCurrentRenderedAreaImage(tab); out.blobSize=blob&&blob.size; out.mime=blob&&blob.type;
out.b64=await new Promise((res,rej)=>{const r=new FileReader();r.onload=()=>res(String(r.result).split(',')[1]||'');r.onerror=rej;r.readAsDataURL(blob);});
out.width=out.height=null; try{const bmp=await createImageBitmap(blob); out.width=bmp.width;out.height=bmp.height;}catch(e){out.bmpErr=String(e).slice(0,150);}
return out;