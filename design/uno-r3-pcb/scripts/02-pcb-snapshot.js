/** Read-only normalized PCB snapshot for UNO R3 workcopy. Units mm/deg. */
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));
const MM=0.0254, args=(typeof __CLI__!=='undefined'&&__CLI__.args)||{};
const pi=await eda.dmt_Project.getCurrentProjectInfo();
if(args.projectId&&String(pi.uuid)!==String(args.projectId)) throw new Error('PROJECT_MISMATCH '+pi.uuid);
const pcbs=await eda.dmt_Pcb.getAllPcbsInfo();
const tab=await eda.dmt_EditorControl.openDocument(pcbs[0].uuid);
const ready=await eda.dmt_EditorControl.waitForDocumentReady(tab,30000);
const act=await eda.dmt_EditorControl.activateDocument(tab); await sleep(900);
const cur=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(cur.documentType!==3) throw new Error('NOT_ACTIVE_PCB');
const norm=(r)=>((Number(r||0)%360)+360)%360;
const pinBox=(p)=>{ const s=p.pad||['RECT',0,0]; const type=String(s[0]||'RECT').toUpperCase(); const w=Number(s[1]||0)*MM,h=Number(s[2]||0)*MM; let hw=w/2,hh=h/2; if(norm(p.rotation)%180===90){hw=h/2;hh=w/2;} const x=p.x*MM,y=p.y*MM; return {type,w:+w.toFixed(4),h:+h.toFixed(4),bbox:[+(x-hw).toFixed(4),+(y-hh).toFixed(4),+(x+hw).toFixed(4),+(y+hh).toFixed(4)]}; };
const cs=await eda.pcb_PrimitiveComponent.getAll(); const components={};
for(const c of cs){ const ref=c.getState_Designator(); const id=c.getState_PrimitiveId(); const pins=await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id); components[ref]={id,x:+(c.getState_X()*MM).toFixed(4),y:+(c.getState_Y()*MM).toFixed(4),rot:+norm(c.getState_Rotation()).toFixed(2),layer:c.getState_Layer(),pads:(pins||[]).map(p=>{const b=pinBox(p); return {n:String(p.padNumber),net:p.net||'',layer:p.layer,rotation:+norm(p.rotation).toFixed(2),x:+(p.x*MM).toFixed(4),y:+(p.y*MM).toFixed(4),shape:b.type,w:b.w,h:b.h,bbox:b.bbox,hole:p.hole?+Number(p.hole[1]*MM).toFixed(4):null,metallization:!!p.metallization};}).sort((a,b)=>a.n.localeCompare(b.n,undefined,{numeric:true}))}; }
const polys=await eda.pcb_PrimitivePolyline.getAll(); const boardPolys=polys.filter(p=>p.getState_Layer()===11);
const outlines=boardPolys.map(p=>{let s=null; try{s=p.getState_Polygon().getSource();}catch(e){} return {id:p.getState_PrimitiveId(),layer:p.getState_Layer(),width:p.getState_LineWidth(),src:s};});
const lines=(await eda.pcb_PrimitiveLine.getAll()).map(l=>({id:l.getState_PrimitiveId(),layer:l.getState_Layer(),net:l.getState_Net(),keys:Object.keys(l).slice(0,30)}));
const attrs=(await eda.pcb_PrimitiveAttribute.getAll()).map(a=>({id:a.primitiveId,parent:a.parentPrimitiveId,ref:cs.find(c=>c.getState_PrimitiveId()===a.parentPrimitiveId)?.getState_Designator()||null,key:a.key,text:a.value==null?'':String(a.value),x:+(Number(a.x||0)*MM).toFixed(4),y:+(Number(a.y||0)*MM).toFixed(4),fontSize:+(Number(a.fontSize||0)*MM).toFixed(4),visible:a.valueVisible!==false,layer:a.layer||3}));
const strings=(await eda.pcb_PrimitiveString.getAll()).map(s=>({id:s.getState_PrimitiveId(),layer:s.getState_Layer(),text:s.getState_Text(),x:+(s.getState_X()*MM).toFixed(4),y:+(s.getState_Y()*MM).toFixed(4),fontSize:+(s.getState_FontSize()*MM).toFixed(4),alignMode:s.getState_AlignMode(),rotation:+norm(s.getState_Rotation()).toFixed(2)}));
const layers=(await eda.pcb_Layer.getAllLayers()).filter(l=>l.type==='SIGNAL'&&l.layerStatus===1).map(l=>l.name);
const st=await eda.pcb_Layer.getStackup();
const allPads=await eda.pcb_PrimitivePad.getAll();
return {schema:'uno-pcb-snapshot/v1',ts:Date.now(),project:{uuid:pi.uuid,name:pi.friendlyName},pcb:{uuid:pcbs[0].uuid,name:pcbs[0].name,ready,activated:act},layers,stackup:{unit:st.unit,total:st.totalThickness,layerCount:(st.layers||[]).filter(l=>l.kind==='copper').length,layers:(st.layers||[]).map(l=>({id:l.layerId,name:l.layerName,kind:l.kind,thickness:+(Number(l.thickness||0)*MM).toFixed(4)}))},ruleConfig:await eda.pcb_Drc.getCurrentRuleConfigurationName(),components,counts:{components:cs.length,componentPads:Object.values(components).reduce((s,c)=>s+c.pads.length,0),allPrimitivePads:allPads.length,boardOutlines:boardPolys.length,lines:lines.length,attrs:attrs.length,visibleAttrs:attrs.filter(a=>a.visible).length,strings:strings.length},outlines,linesSample:lines.slice(0,2),attrs,strings};