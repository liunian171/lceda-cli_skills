// UNO R3 · 加功能块标题文本（Source 文本接口，样式由 EDA 内部决定）
const PID = '50890104b60a4ad58b9ec7504028c606';
const base = { projectId: PID, schematicName: 'Schematic1', pageName: 'P1' };
const TEXTS = [
  [40, 800, 'Arduino UNO R3 最小系统板 · 原理图（本页由 AI Agent 通过 lceda-pro CLI 生成）'],
  [60, 745, '① USB-C 输入'],
  [210, 690, '② CH340C USB-UART'],
  [60, 520, '③ 5V / 3.3V 电源'],
  [345, 600, '⑤ 复位 / 16MHz 晶振'],
  [345, 762, '⑧ MCU 去耦'],
  [345, 292, '⑥ 状态指示'],
  [560, 600, '④ ATmega328P-AU 主控'],
  [960, 792, '⑦ UNO R3 排针'],
];
const out = { tag: 'addText', ok: 0, fail: [], sample: null };
for (const [x, y, t] of TEXTS) {
  let r;
  try {
    r = await eda.sch_SourcePrimitiveText.add({ ...base, x, y, text: t });
    if (!r.ok && r.error && /PARAM/.test(r.error.code)) {
      r = await eda.sch_SourcePrimitiveText.add({ ...base, x, y, content: t });
    }
  } catch (e) { out.fail.push([t, 'THROW', String(e && e.message)]); continue; }
  if (r.ok) { out.ok++; if (!out.sample) out.sample = r.value; }
  else out.fail.push([t, r.error.code, r.error.message]);
}
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);
return out;
