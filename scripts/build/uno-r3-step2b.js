// UNO R3 · 步骤2b：正确激活图页 + 用 MPN 精确检索并回看 attributes
const out = { tag: 'uno-step2b' };
const PAGE_UUID = __CLI__.args.pageUuid;

try {
  const tabId = await eda.dmt_EditorControl.openDocument(PAGE_UUID);
  const ready = await eda.dmt_EditorControl.waitForDocumentReady(PAGE_UUID, 20000);
  out.open = { tabId, ready };
} catch (e) { out.openErr = String(e && e.message); }

try {
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.curPage = { name: cur && cur.name, uuid: cur && cur.uuid };
} catch (e) { out.curPageErr = String(e && e.message); }

try {
  const comps = await eda.sch_PrimitiveComponent.getAll();
  out.compCount = comps.length;
  out.comps = comps.map(c => ({ id: c.getState_PrimitiveId(), name: c.getState_Name(), des: c.getState_Designator(), x: c.getState_X(), y: c.getState_Y() }));
} catch (e) { out.compErr = String(e && e.message); }

const mpns = [
  'CL10B104KB8NNNC', '0603WAF1002T5E', '0603WAF1001T5E', 'CL21A106KAYNNNE',
  'CC0603JRNPO9BN220', 'ATMEGA328P-AU', 'CH340C', 'AMS1117-3.3',
  'X322516MSB4SI', 'SS14', 'TS-1187A-B-A-B', 'KT-0603G',
];
const groups = await eda.lib_Device.batchSearchDevices({ queries: mpns.map(wd => ({ wd, limit: 3 })) });
out.search = groups.map(g => ({
  wd: g.wd,
  total: g.total,
  hits: (g.devices || []).map(d => {
    const a = d.attributes || {};
    const pick = {};
    for (const k of Object.keys(a)) {
      const v = a[k];
      if (typeof v === 'string' || typeof v === 'number') pick[k] = String(v).slice(0, 48);
    }
    return { uuid: d.uuid, title: d.displayTitle, fp: d.footprint && d.footprint.displayTitle, attrs: pick };
  }),
}));
return out;
