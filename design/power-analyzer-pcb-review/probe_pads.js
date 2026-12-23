// Read-only: dump actual placed pad geometry (mm) from the disposable copy.
const MM = 0.0254;
const norm = (r) => ((Number(r || 0) % 360) + 360) % 360;
const out = { components: [], pads: [], errors: [] };
try {
  const cs = await eda.pcb_PrimitiveComponent.getAll();
  for (const c of cs) {
    const ref = c.getState_Designator();
    const id = c.getState_PrimitiveId();
    out.components.push({
      ref, x: c.getState_X() * MM, y: c.getState_Y() * MM,
      rot: norm(c.getState_Rotation()), layer: c.getState_Layer(),
    });
    let pins = [];
    try { pins = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []; }
    catch (e) { out.errors.push(ref + ': ' + String(e)); continue; }
    for (const p of pins) {
      out.pads.push({
        ref, n: String(p.padNumber), net: p.net || '',
        x: p.x * MM, y: p.y * MM,
        shape: p.pad || null,
        rotation: norm(p.rotation !== undefined ? p.rotation : p.rot || 0),
        layer: p.layer ?? null,
        hole: p.hole ?? null,
      });
    }
  }
} catch (e) { out.errors.push(String(e)); }
return out;
