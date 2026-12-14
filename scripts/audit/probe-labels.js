// 侦察：网络标签（属性图元）的锚点 / 对齐 / 字号，以及符号图形的可测几何
// 目的：判断「文字占位」能不能算出来，还是只能靠渲染像素
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};

const safe = (fn, dflt = null) => { try { return fn(); } catch (e) { return dflt; } };

// 1) 全部属性图元 —— 注意：sch_PrimitiveAttribute 是前端画布类，getAll() 不收参数（传了返回空）
const attrs = await eda.sch_PrimitiveAttribute.getAll();

const rows = attrs.map((a) => ({
  id: a.primitiveId,
  key: a.key,
  value: a.value,
  x: a.x, y: a.y,
  rotation: safe(() => a.getState_Rotation()),
  fontName: safe(() => a.getState_FontName()),
  fontSize: safe(() => a.getState_FontSize()),
  alignMode: safe(() => a.getState_AlignMode()),
  bold: safe(() => a.getState_Bold()),
  parent: a.parentPrimitiveId || null,
  rawKeys: Object.keys(a).slice(0, 40),
}));

// 2) 器件：位号 + 坐标 + 是否带宽高
const comps = (await eda.sch_PrimitiveComponent.getAll()).map((c) => ({
  id: c.primitiveId,
  des: safe(() => c.getState_Designator()),
  x: safe(() => c.getState_X(), c.x),
  y: safe(() => c.getState_Y(), c.y),
  rotation: safe(() => c.getState_Rotation(), c.rotation),
  rawKeys: Object.keys(c).slice(0, 40),
}));

// 3) 符号图形：能不能按 parent 归属到器件 → 拼出器件实际占位
const shapes = {};
for (const cls of ['Rectangle', 'Line', 'Circle', 'Arc', 'Polyline', 'Polygon']) {
  const key = 'sch_Primitive' + cls;
  if (!eda[key]) { shapes[cls] = { missing: true }; continue; }
  shapes[cls] = await (async () => {
    try {
      const arr = await eda[key].getAll();
      return {
        count: Array.isArray(arr) ? arr.length : -1,
        withParent: Array.isArray(arr) ? arr.filter((x) => x.parentPrimitiveId).length : -1,
        sample: Array.isArray(arr) ? arr.slice(0, 3) : String(arr).slice(0, 200),
      };
    } catch (e) { return { err: String(e).slice(0, 150) }; }
  })();
}

return {
  project: args.projectId || null,
  attrCount: attrs.length,
  nameAttrs: rows.filter((r) => r.key === 'Name' || r.key === 'Global Net Name'),
  compCount: comps.length,
  comps,
  shapes,
};
