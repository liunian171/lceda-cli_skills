// 功能块标题：写入 + 统一样式（内容匹配，不依赖图元 id，可重复执行）
const P = __CLI__.args.projectId;
// 用名称定位（uuid 版 getCurrentSchematicInfo 在本 CLI 下返回 name=undefined，实测不可用）
const base = { projectId: P, schematicName: 'Schematic1', pageName: 'P1' };

// [x, y, 文本] —— 主标题蓝色 18 号，功能块标题橙色 14 号
const TEXTS = [
  [30, 795, 'Arduino UNO R3 最小系统板 · 原理图 | 本页由 AI Agent 通过 lceda-pro CLI 全程生成'],
  [166, 710, '1  USB-C 输入'],
  [226, 737, '2  CH340C USB-UART'],
  [18, 346, '3  5V / 3.3V 电源'],
  [913, 309, '4  UNO R3 排针'],
  [676, 583, '5  ATmega328P-AU 主控'],
  [483, 581, '6  复位 / 16MHz 晶振'],
  [302, 760, '7  MCU 去耦'],
  [339, 225, '8  状态指示'],
];
const MAIN = 'Arduino UNO R3';

// 先清掉已有文本，避免重复叠加
const old = await eda.sch_PrimitiveText.getAll();
for (const t of old) await eda.sch_PrimitiveText.delete(t.getState_PrimitiveId()).catch(() => null);

const out = { added: [], fail: [], styled: [] };
for (const [x, y, text] of TEXTS) {
  let r = await eda.sch_SourcePrimitiveText.add({ ...base, x, y, text });
  if (!r.ok) r = await eda.sch_SourcePrimitiveText.add({ ...base, x, y, content: text });
  out.added.push({ text: text.slice(0, 12), ok: !!r.ok, err: r.ok ? null : r.error });
}
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);

for (const t of await eda.sch_PrimitiveText.getAll()) {
  const c = t.getState_Content() || '';
  const isMain = c.indexOf(MAIN) === 0;
  const id = t.getState_PrimitiveId();
  await eda.sch_PrimitiveText.modify(id, isMain
    ? { textColor: '#1E90FF', fontSize: 18, bold: true }
    : { textColor: '#FFA500', fontSize: 14, bold: true });
  const g = await eda.sch_PrimitiveText.get(id);
  out.styled.push({ main: isMain, size: g.getState_FontSize(), color: g.getState_TextColor(), at: [g.getState_X(), g.getState_Y()] });
}
return out;
