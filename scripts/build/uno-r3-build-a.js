// 自动生成：UNO R3 最小系统板 · A 段（放置 30 个器件）
const PID = '50890104b60a4ad58b9ec7504028c606';
const base = { projectId: PID, schematicName: 'Schematic1', pageName: 'P1' };
const COMPS = [{"ref": "J1", "lcsc": "C9900216560", "x": 110, "y": 640}, {"ref": "U2", "lcsc": "C84681", "x": 300, "y": 640}, {"ref": "R1", "lcsc": "C23345", "x": 300, "y": 520}, {"ref": "R2", "lcsc": "C23345", "x": 300, "y": 470}, {"ref": "R3", "lcsc": "C23186", "x": 300, "y": 420}, {"ref": "R4", "lcsc": "C23186", "x": 300, "y": 370}, {"ref": "D1", "lcsc": "C9900014631", "x": 160, "y": 470}, {"ref": "U3", "lcsc": "C2891839", "x": 180, "y": 300}, {"ref": "C6", "lcsc": "C2922480", "x": 180, "y": 240}, {"ref": "C7", "lcsc": "C2922480", "x": 180, "y": 190}, {"ref": "C1", "lcsc": "C1591", "x": 450, "y": 770}, {"ref": "C2", "lcsc": "C1591", "x": 450, "y": 720}, {"ref": "C8", "lcsc": "C1591", "x": 450, "y": 670}, {"ref": "C9", "lcsc": "C1591", "x": 450, "y": 620}, {"ref": "Y1", "lcsc": "C2449895", "x": 450, "y": 565}, {"ref": "C3", "lcsc": "C105620", "x": 450, "y": 515}, {"ref": "C4", "lcsc": "C105620", "x": 450, "y": 465}, {"ref": "R5", "lcsc": "C25804", "x": 450, "y": 415}, {"ref": "C5", "lcsc": "C1591", "x": 450, "y": 365}, {"ref": "SW1", "lcsc": "C318884", "x": 450, "y": 300}, {"ref": "LED1", "lcsc": "C12624", "x": 450, "y": 220}, {"ref": "R6", "lcsc": "C21190", "x": 450, "y": 170}, {"ref": "LED2", "lcsc": "C2287", "x": 450, "y": 120}, {"ref": "R7", "lcsc": "C21190", "x": 450, "y": 70}, {"ref": "U1", "lcsc": "C14877", "x": 760, "y": 470}, {"ref": "J2", "lcsc": "C492407", "x": 1050, "y": 700}, {"ref": "J3", "lcsc": "C492405", "x": 1050, "y": 540}, {"ref": "J4", "lcsc": "C492407", "x": 1050, "y": 400}, {"ref": "J5", "lcsc": "C492409", "x": 1050, "y": 250}, {"ref": "J6", "lcsc": "C41355731", "x": 920, "y": 760}];
const out = { tag: 'buildA', ok: [], fail: [] };
for (const c of COMPS) {
  try {
    const dev = await eda.lib_Device.getByLcscIds(c.lcsc);
    if (!dev) { out.fail.push([c.ref, 'DEV_NULL']); continue; }
    const r = await eda.sch_SourcePrimitiveComponent.add({
      ...base, libraryUuid: dev.libraryUuid, name: dev.name,
      x: c.x, y: c.y, designator: c.ref, rotation: 0, mirror: false,
    });
    if (r.ok) out.ok.push({ ref: c.ref, id: r.value.primitiveId, name: dev.name });
    else out.fail.push([c.ref, r.error.code, r.error.message]);
  } catch (e) { out.fail.push([c.ref, 'THROW', String(e && e.message)]); }
}
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);
out.count = (await eda.sch_PrimitiveComponent.getAll()).length;
return out;
