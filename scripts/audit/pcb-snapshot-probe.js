/** 只读：导出 PCB 实际几何/可见丝印文本，供 pcb-preflight 使用（单位 mm）。 */
const MM = 0.0254;
const norm = (r) => ((Number(r || 0) % 360) + 360) % 360;
function padBox(p, comp) {
  const x = p.x * MM, y = p.y * MM;
  const s = p.pad || ['RECT', 0, 0];
  const type = String(s[0] || 'RECT').toUpperCase();
  let w, h;
  // LCEDA 4.1.140 getAllPinsByPrimitiveId() pad tuples have mixed units:
  //   RECT    = [type, width_mil, height_mil]
  //   ELLIPSE = [type, width_mm, height_mil]
  //   OVAL    = [type, width_mil, height_mil]   (verified on U1 TQFP OVAL pads)
  // Keep the raw-shape unit rules explicit; do not apply a single rule to
  // every "curved" pad.  U1.4 OVAL [17.7,65] is 0.4496mm x 1.651mm, whereas
  // J2.6 ELLIPSE [1.6,63] is 1.6mm x 1.6002mm.
  if (type === 'ELLIPSE') {
    w = Number(s[1] || 0); h = Number(s[2] || 0) * MM;
  } else {
    w = Number(s[1] || 0) * MM; h = Number(s[2] || 0) * MM;
  }
  const rot = Number(p.rotation !== undefined ? p.rotation : (p.rot || 0));
  if (norm(rot) % 180 === 90) { const t = w; w = h; h = t; }
  return [x - w / 2, y - h / 2, x + w / 2, y + h / 2];
}
const cs = await eda.pcb_PrimitiveComponent.getAll();
const components = {};
const byId = {};
for (const c of cs) {
  const ref = c.getState_Designator();
  const id = c.getState_PrimitiveId();
  byId[id] = ref;
  const pins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id);
  components[ref] = {
    x: +(c.getState_X() * MM).toFixed(4),
    y: +(c.getState_Y() * MM).toFixed(4),
    rot: norm(c.getState_Rotation()),
    layer: c.getState_Layer(),
    pads: (pins || []).map((p) => ({
      n: String(p.padNumber), net: p.net || '', layer: p.layer ?? null, bbox: padBox(p, c).map((v) => +v.toFixed(4)),
    })),
  };
}
const outlines = (await eda.pcb_PrimitivePolyline.getAll()).filter((p) => p.getState_Layer() === 11);
let board = { minX: 0, minY: 0, maxX: 25.4, maxY: 53.0 };
if (outlines.length === 1) {
  const s = outlines[0].getState_Polygon().getSource();
  if (s[0] === 'R') {
    const x = s[1] * MM, yTop = s[2] * MM, w = s[3] * MM, h = s[4] * MM;
    board = { minX: +x.toFixed(4), minY: +(yTop - h).toFixed(4), maxX: +(x + w).toFixed(4), maxY: +yTop.toFixed(4) };
  }
}
const allPads = await eda.pcb_PrimitivePad.getAll();
const holes = allPads.filter((p) => /^H[1-4]$/.test(String(p.getState_PadNumber()))).map((p) => {
  const h = p.getState_Hole();
  const d = Array.isArray(h) ? Number(h[1]) : (h && Number(h.diameter || h.size || h[1])) || 0;
  return { id: String(p.getState_PadNumber()), x: +(p.getState_X() * MM).toFixed(4), y: +(p.getState_Y() * MM).toFixed(4), diameter: +(d * MM).toFixed(4), metallization: !!p.getState_Metallization(), net: p.getState_Net() || '' };
});
const attrs = (await eda.pcb_PrimitiveAttribute.getAll()).map((a) => ({
  id: a.primitiveId, parent: a.parentPrimitiveId || null, ref: byId[a.parentPrimitiveId] || null,
  key: a.key, text: a.value == null ? '' : String(a.value),
  x: +(Number(a.x || 0) * MM).toFixed(4), y: +(Number(a.y || 0) * MM).toFixed(4),
  fontSize: +(Number(a.fontSize || 0) * MM).toFixed(4),
  alignMode: Number(a.alignMode || 3), rotation: norm(a.rotation), visible: a.valueVisible !== false,
  layer: a.layer || 3, rawParentId: a.parentPrimitiveId || null,
}));
const strings = (await eda.pcb_PrimitiveString.getAll()).map((s) => ({
  id: s.getState_PrimitiveId(), layer: s.getState_Layer(), text: s.getState_Text(),
  x: +(s.getState_X() * MM).toFixed(4), y: +(s.getState_Y() * MM).toFixed(4),
  fontSize: +(s.getState_FontSize() * MM).toFixed(4), alignMode: s.getState_AlignMode(),
  rotation: norm(s.getState_Rotation()), visible: true,
}));
return {
  schema: 'lceda-pcb-geometry-snapshot-v1', units: 'mm', source: 'eda-readback',
  projectUuid: (await eda.dmt_Project.getCurrentProjectInfo()).uuid,
  pcbUuid: '4945e25ee5f84cd8', layers: (await eda.pcb_Layer.getAllLayers()).filter((l) => l.type === 'SIGNAL' && l.layerStatus === 1).map((l) => l.name),
  board, components, holes,
  texts: attrs.filter((a) => a.visible).map((a) => ({ ...a, kind: 'attribute' })),
  hiddenAttrCount: attrs.filter((a) => !a.visible).length,
  strings,
  vias: [], solderMaskOpenings: [],
};
