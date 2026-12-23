const sleep=(ms)=>new Promise(r=>setTimeout(r,ms)); const pi=await eda.dmt_Project.getCurrentProjectInfo();
if(!String(pi.uuid).startsWith('a5dd')) throw new Error('NOT_COPY');
const pcbs=await eda.dmt_Pcb.getAllPcbsInfo(); const tab=await eda.dmt_EditorControl.openDocument(pcbs[0].uuid); await eda.dmt_EditorControl.waitForDocumentReady(tab,30000); await eda.dmt_EditorControl.activateDocument(tab); await sleep(800);
let checkRet=null,checkErr=null; try{checkRet=await eda.pcb_Drc.check(true,false,true);}catch(e){checkErr=String(e);} await sleep(2000);
let res=null; try{res=await eda.pcb_Drc.getDrcResult();}catch(e){res={error:String(e)};}
return {checkRet:typeof checkRet==='object'?JSON.stringify(checkRet).slice(0,300):checkRet,checkErr,res};