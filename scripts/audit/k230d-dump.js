/**
 * k230d-dump.js —— 只读导出「立创·庐山派Lite-K230D-CanMV开发板_copy」16 页完整图元
 * 不改任何数据，仅 openDocument / activateDocument / getAll。
 * 用法：python scripts/audit/run_invoke.py --js scripts/audit/k230d-dump.js --out design/k230d/dump-all.json --session 70fd9791-e76d-48e5-956e-b67f781cb662 --timeout 300000 --quiet
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PID = 'c037499e554647fba12a601efb40204b';
const PAGES = [
  ['P01', 'eea0ff2ceb16a039'],
  ['P02', 'ab21c2fe198887b2'],
  ['P03', '5d7016337d6b6585'],
  ['P04', '57fe533fee6396b0'],
  ['P05', 'c4f95a584e798d2b'],
  ['P06', '3cfb219ec0abddbe'],
  ['P07', 'f036a010a58e4d41'],
  ['P08', 'fc0b7eac04da6ef7'],
  ['P09', '92dcd6164fbc711a'],
  ['P10', '1920a33e9bd06400'],
  ['P11', '689acf7fded1e31b'],
  ['P12', '6739078e5f8625ad'],
  ['P13', '323622aed82b2dcd'],
  ['P14', '069a9d3e73c9e6cd'],
  ['P15', 'de4efe6b754c961e'],
  ['P16', '8f399e6095d68c63'],
];
const safe = (f, d = null) => { try { const v = f(); return v === undefined || v === null ? d : v; } catch (e) { return d; } };
const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) {
    if (line.length && line.every((p) => p[2] === undefined)) {
      const out = [];
      for (let i = 0; i + 1 < line.length; i++) out.push([line[i][0], line[i][1], line[i + 1][0], line[i + 1][1]]);
      return out;
    }
    return line.map((p) => [p[0], p[1], p[2], p[3]]);
  }
  const out = [];
  for (let i = 0; i + 3 < line.length; i += 2) out.push([line[i], line[i + 1], line[i + 2], line[i + 3]]);
  return out;
};
const out = { projectId: PID, startedAt: new Date().toISOString(), pages: {} };
for (const [tag, uuid] of PAGES) {
  const o = {};
  try {
    const tab = uuid + '@' + PID;
    await eda.dmt_EditorControl.openDocument(uuid);
    await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => null);
    await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
    await sleep(1200);
    const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
    o.cur = cur ? { uuid: cur.uuid, name: cur.name } : null;
    if (!cur || cur.uuid !== uuid) throw new Error('NOT_ACTIVE:' + (cur && cur.name));

    const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
    o.comps = [];
    for (const c of cs) {
      const id = c.primitiveId ?? safe(() => c.getState_PrimitiveId());
      let ps = [];
      try { ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []; } catch (e) { o.pinErr = String(e).slice(0, 100); }
      o.comps.push({
        id,
        des: safe(() => c.getState_Designator(), c.designator ?? null),
        name: safe(() => c.getState_Name(), c.name ?? null),
        x: safe(() => c.getState_X(), c.x ?? null),
        y: safe(() => c.getState_Y(), c.y ?? null),
        rot: safe(() => c.getState_Rotation(), null),
        mirror: safe(() => c.getState_Mirror(), null),
        ctype: safe(() => c.getState_ComponentType(), null),
        net: safe(() => c.getState_Net(), c.net ?? null),
        sub: safe(() => c.getState_SubPartName(), null),
        bom: safe(() => c.getState_AddIntoBom(), null),
        pcb: safe(() => c.getState_AddIntoPcb(), null),
        mfr: safe(() => c.getState_Manufacturer(), null),
        mfrId: safe(() => c.getState_ManufacturerId(), null),
        sup: safe(() => c.getState_Supplier(), null),
        supId: safe(() => c.getState_SupplierId(), null),
        other: safe(() => c.getState_OtherProperty(), null),
        pins: ps.map((p) => ({
          n: String(safe(() => p.pinNumber, null) ?? safe(() => p.number, null) ?? safe(() => (p.getState_PinNumber ? p.getState_PinNumber() : null), '')),
          name: safe(() => p.pinName, null) ?? safe(() => p.name, null) ?? safe(() => (p.getState_PinName ? p.getState_PinName() : null), null),
          x: safe(() => p.x, null) ?? safe(() => (p.getState_X ? p.getState_X() : null), null),
          y: safe(() => p.y, null) ?? safe(() => (p.getState_Y ? p.getState_Y() : null), null),
          nc: safe(() => p.noConnected, null) === true || safe(() => (p.getState_NoConnected ? p.getState_NoConnected() : null), false) === true,
          ptype: safe(() => (p.getState_pinType ? p.getState_pinType() : null), null) ?? safe(() => (p.getState_PinType ? p.getState_PinType() : null), null),
          pshape: safe(() => (p.getState_PinShape ? p.getState_PinShape() : null), null),
        })),
      });
    }

    const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
    o.wires = ws.map((w) => {
      let ln = safe(() => w.line, null);
      if (ln == null) ln = safe(() => w.getState_Line(), null);
      return {
        id: w.primitiveId ?? safe(() => w.getState_PrimitiveId()),
        net: String(safe(() => w.net, '') || safe(() => w.getState_Net(), '') || ''),
        segs: toSegs(ln),
        lw: safe(() => (w.getState_LineWidth ? w.getState_LineWidth() : null), null),
        color: safe(() => (w.getState_Color ? w.getState_Color() : null), null),
      };
    });

    const bs = (await eda.sch_PrimitiveBus.getAll()) || [];
    o.buses = bs.map((b) => ({
      id: b.primitiveId,
      name: safe(() => (b.getState_BusName ? b.getState_BusName() : null), null) ?? safe(() => b.busName, null),
      segs: toSegs(safe(() => (b.getState_Line ? b.getState_Line() : null), null) ?? safe(() => b.line, null)),
    }));

    const compIds = new Set(o.comps.map((c) => c.id));
    const wireIds = new Set(o.wires.map((w) => w.id));
    const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
    o.attrs = attrs.map((a) => ({
      id: a.primitiveId,
      key: String(safe(() => a.key, '') || safe(() => a.getState_Key(), '') || ''),
      val: safe(() => a.value, null) ?? safe(() => a.getState_Value(), null),
      x: safe(() => a.x, null) ?? safe(() => a.getState_X(), null),
      y: safe(() => a.y, null) ?? safe(() => a.getState_Y(), null),
      rot: safe(() => a.rotation, null) ?? safe(() => a.getState_Rotation(), null),
      fs: safe(() => a.fontSize, null) ?? safe(() => a.getState_FontSize(), null),
      kvis: safe(() => a.keyVisible, null) ?? safe(() => (a.getState_KeyVisible ? a.getState_KeyVisible() : null), null),
      vvis: safe(() => a.valueVisible, null) ?? safe(() => (a.getState_ValueVisible ? a.getState_ValueVisible() : null), null),
      parent: safe(() => a.parentPrimitiveId, null) ?? safe(() => (a.getState_ParentPrimitiveId ? a.getState_ParentPrimitiveId() : null), null),
    }));
    o.attrIndex = {};
    for (const a of o.attrs) {
      const p = a.parent;
      a.parentKind = wireIds.has(p) ? 'wire' : (compIds.has(p) ? 'comp' : (p ? 'other' : 'none'));
      const k = a.parentKind;
      o.attrIndex[k] = (o.attrIndex[k] || 0) + 1;
    }

    const rs = (await eda.sch_PrimitiveRectangle.getAll()) || [];
    o.rects = rs.map((r) => ({
      id: r.primitiveId,
      x: safe(() => (r.getState_TopLeftX ? r.getState_TopLeftX() : null), null) ?? safe(() => r.x, null),
      y: safe(() => (r.getState_TopLeftY ? r.getState_TopLeftY() : null), null) ?? safe(() => r.y, null),
      w: safe(() => (r.getState_Width ? r.getState_Width() : null), null) ?? safe(() => r.width, null),
      h: safe(() => (r.getState_Height ? r.getState_Height() : null), null) ?? safe(() => r.height, null),
      fill: safe(() => (r.getState_FillColor ? r.getState_FillColor() : null), null),
      color: safe(() => (r.getState_Color ? r.getState_Color() : null), null),
      lw: safe(() => (r.getState_LineWidth ? r.getState_LineWidth() : null), null),
      fillStyle: safe(() => (r.getState_FillStyle ? r.getState_FillStyle() : null), null),
      bind: safe(() => (r.getState_BindSchematicPageUuid ? r.getState_BindSchematicPageUuid() : null), null),
    }));

    const ts = (await eda.sch_PrimitiveText.getAll()) || [];
    o.texts = ts.map((t) => ({
      id: t.primitiveId,
      content: String(safe(() => t.content, '') || safe(() => t.getState_Content(), '') || ''),
      x: safe(() => t.x, null) ?? safe(() => t.getState_X(), null),
      y: safe(() => t.y, null) ?? safe(() => t.getState_Y(), null),
      rot: safe(() => t.rotation, null) ?? safe(() => t.getState_Rotation(), null),
      fs: safe(() => t.fontSize, null) ?? safe(() => t.getState_FontSize(), null),
      bold: safe(() => t.bold, null) ?? safe(() => (t.getState_Bold ? t.getState_Bold() : null), null),
      color: safe(() => (t.getState_TextColor ? t.getState_TextColor() : null), null),
      align: safe(() => t.alignMode, null) ?? safe(() => (t.getState_AlignMode ? t.getState_AlignMode() : null), null),
    }));

    for (const [k, cls] of [['polygons', 'sch_PrimitivePolygon'], ['circles', 'sch_PrimitiveCircle'], ['arcs', 'sch_PrimitiveArc']]) {
      try { o[k] = (await eda[cls].getAll()) || []; } catch (e) { o[k + 'Err'] = String(e).slice(0, 100); }
    }
    o.counts = { comps: o.comps.length, wires: o.wires.length, buses: o.buses.length, attrs: o.attrs.length, rects: o.rects.length, texts: o.texts.length, polygons: (o.polygons || []).length, circles: (o.circles || []).length, arcs: (o.arcs || []).length };
  } catch (e) { o.err = String((e && e.stack) || e).slice(0, 400); }
  out.pages[tag] = o;
}
out.finishedAt = new Date().toISOString();
return out;
