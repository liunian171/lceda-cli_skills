/**
 * uno-v10-annotate.js —— UNO R3 完善 v10 · 注释/使用说明（零网表改动）
 *
 * P1：USB 保护链注释、TX/RX 绿灯含义；
 * P2：C12/C7 说明；
 * P3：把 J7 OLED 注释挪到无重叠区域 (300,140)；
 * P4：新增「使用说明」标题与 11 条要点（供电/VIN 5V 级/排母引脚/ICSP/I2C OLED/测试点/安全边界）。
 * 幂等：按内容前缀检测，已存在则跳过/只修正位置。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PROJECT_DEFAULT = '06510fed4095edb453cb41b70b00c1d1f09f67e935ab59a5028c7c84fcdfd881';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'uno-v10-annotate', pages: {}, errors: [] };
const err = (code, detail) => out.errors.push({ code, detail: String(detail) });
const PAGES = {
  P1: { uuid: '1ea7c759aced6d86', name: 'USB输入与串口' },
  P2: { uuid: '0603b73e03590200', name: '电源与复位指示' },
  P3: { uuid: '602cb164be67eaef', name: '主控晶振排针' },
  P4: { uuid: '0fd386047b36706a', name: '项目明细表' },
};
const TEXTS = {
  P1: [
    { prefix: 'USB 保护：', aliases: ['USB 供电保护：'], x: 50, y: 738, size: 11, bold: false, color: '#1E90FF', content: 'USB 保护：F1 500mA PTC → U5 LM66100 → +5V；C10 100nF、D2 USBLC6-2SC6 ESD' },
    { prefix: 'TX/RX 状态灯（绿色）', x: 690, y: 660, size: 11, bold: false, color: '#1E90FF', content: 'TX/RX 状态灯（绿色）：LED3=TX→D0，LED4=RX→D1；低电平点亮，串联 1kΩ' },
  ],
  P2: [
    { prefix: 'C12 10µF：', x: 35, y: 740, size: 11, bold: false, color: '#1E90FF', content: 'C12 10µF：+5V 输入储能；C7 10µF：+3V3 输出' },
  ],
  P4: [
    { prefix: '使用说明', x: 30, y: 710, size: 15, bold: true, color: '#1E90FF', content: '使用说明（User Guide）' },
    { prefix: '1. 供电：', x: 30, y: 682, size: 12, bold: false, color: '#FFA500', content: '1. 供电：USB-C 5V；或 VIN 外部 5V 级稳压电源（仅 ≤5.5V，禁止接 7–12V / 电池组）。' },
    { prefix: 'VIN 经 D1', x: 30, y: 656, size: 12, bold: false, color: '#FFA500', content: 'VIN 经 D1 SS14 防反接/防倒灌到 +5V；USB 经 F1 500mA PTC + U5 LM66100（CE=VOUT）到 +5V。' },
    { prefix: '2. +5V 引脚为双向电源口', x: 30, y: 630, size: 12, bold: false, color: '#FFA500', content: '2. +5V 引脚为双向电源口：外部向 +5V 灌电时，禁止同时接 USB 或 VIN；+3V3 由 U3 AMS1117-3.3 输出，重载需评估散热。' },
    { prefix: '3. 指示：', x: 30, y: 604, size: 12, bold: false, color: '#FFA500', content: '3. 指示：LED1=电源 +5V（绿）；LED2=D13（黄）；LED3=TX→D0（绿）；LED4=RX→D1（绿）；TX/RX 低电平点亮。' },
    { prefix: '4. 下载/复位：', x: 30, y: 578, size: 12, bold: false, color: '#FFA500', content: '4. 下载/复位：SW1 手动复位；DTR 经 C5 100nF 自动复位；RESET 有 R5 10kΩ 上拉、C13 100nF 滤波、D3 1N4148WS 钳位。' },
    { prefix: '5. 编程：', x: 30, y: 552, size: 12, bold: false, color: '#FFA500', content: '5. 编程：USB 虚拟串口（CH340C，D0/D1）；或 J6 ICSP 2×3 排针：1 MISO(D12) / 2 +5V / 3 SCK(D13) / 4 MOSI(D11) / 5 RESET / 6 GND。' },
    { prefix: '6. J2（1×8 排母）', x: 30, y: 526, size: 12, bold: false, color: '#FFA500', content: '6. J2（1×8 排母）：1 +5V · 2 +5V · 3 RESET · 4 +3V3 · 5 +5V · 6 GND · 7 GND · 8 VIN（1 脚 NC）。' },
    { prefix: '7. J3（1×6 排母）', x: 30, y: 500, size: 12, bold: false, color: '#FFA500', content: '7. J3（1×6 排母）：A0–A5；J4（1×8 排母）：D0–D7；J5（1×10 排母）：D8,D9,D10,D11,D12,D13,GND,AREF,A4,A5。' },
    { prefix: '8. J7（1×4 排母）', x: 30, y: 474, size: 12, bold: false, color: '#FFA500', content: '8. J7（1×4 排母）I2C OLED：1 GND · 2 +5V · 3 SCL=A5 · 4 SDA=A4；R10/R11 4.7kΩ 上拉到 +5V（OLED 模块须支持 5V 供电）。' },
    { prefix: '9. 测试点：', x: 30, y: 448, size: 12, bold: false, color: '#FFA500', content: '9. 测试点：TP1 +5V · TP2 RESET · TP3 +3V3 · TP4 D0/TX · TP5 GND · TP6 D1/RX。' },
    { prefix: '10. 安全边界：', x: 30, y: 422, size: 12, bold: false, color: '#FFA500', content: '10. 安全边界：D2 USBLC6-2SC6 保护 VBUS/D+/D−；F1 为 500mA PTC 粗保护，非精确限流；VIN 为非受控 5V 输入，请勿超压/反接。' },
    { prefix: '11. 接口形式：', x: 30, y: 396, size: 12, bold: false, color: '#FFA500', content: '11. 接口形式：J2–J5、J7 为排母；J6 ICSP 为排针；原理图级校核，未做样机/EMC/热验证（详见 design/uno-improve/README.md）。' },
  ],
};

try {
  const pi = await eda.dmt_Project.getCurrentProjectInfo().catch(() => null);
  const PROJECT = args.projectId || (pi && pi.uuid) || PROJECT_DEFAULT;
  out.projectId = String(PROJECT);
  async function activate(tag) {
    const P = PAGES[tag]; const TAB = P.uuid + '@' + PROJECT;
    await eda.dmt_EditorControl.openDocument(P.uuid).catch(() => null);
    await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch(() => null);
    let cur = null;
    for (let k = 0; k < 16; k++) {
      await eda.dmt_EditorControl.activateDocument(TAB).catch(() => null);
      await eda.dmt_EditorControl.waitForDocumentReady(TAB, 15000).catch(() => null);
      await sleep(800);
      cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
      if (cur && cur.uuid === P.uuid) break;
      await eda.dmt_EditorControl.openDocument(P.uuid).catch(() => null);
    }
    if (!cur || cur.uuid !== P.uuid) throw new Error('NOT_ACTIVE_PAGE ' + tag + ' ' + JSON.stringify(cur && cur.name));
  }
  for (const tag of ['P1', 'P2', 'P3', 'P4']) {
    await activate(tag);
    const beforeTexts = (await eda.sch_PrimitiveText.getAll()) || [];
    const rec = { created: [], updated: [], skipped: [], before: beforeTexts.map((t) => String(t.content || '').slice(0, 40)) };
    if (tag === 'P3') {
      // reposition J7 OLED note to the verified clear spot (300,140)
      const t = beforeTexts.find((x) => String(x.content || '').startsWith('J7 I2C OLED 排母'));
      if (t && (Number(t.x) !== 300 || Number(t.y) !== 140)) {
        let r = null; try { r = await eda.sch_PrimitiveText.modify(t.primitiveId, { x: 300, y: 140, content: String(t.content) }); } catch (e) { err('P3_NOTE_MOVE_THROW', String(e).slice(0, 150)); }
        rec.updated.push({ id: t.primitiveId, ret: r && r.ok !== false ? 'ok' : JSON.stringify(r).slice(0, 120) });
        await sleep(500);
      } else rec.skipped.push('J7 note already at (300,140) or missing');
    }
    for (const t of TEXTS[tag] || []) {
      const exist = beforeTexts.find((x) => {
        const c = String(x.content || '');
        return c.startsWith(t.prefix) || (t.aliases || []).some((a) => c.startsWith(a));
      });
      if (exist) {
        if (String(exist.content) !== t.content || Number(exist.x) !== t.x || Number(exist.y) !== t.y) {
          let r = null; try { r = await eda.sch_PrimitiveText.modify(exist.primitiveId, { x: t.x, y: t.y, content: t.content }); } catch (e) { err('TEXT_UPDATE_THROW', `${tag} ${t.prefix} ${String(e).slice(0, 150)}`); }
          rec.updated.push({ id: exist.primitiveId, prefix: t.prefix, ret: r && r.ok !== false ? 'ok' : JSON.stringify(r).slice(0, 120) });
          await sleep(400);
        } else rec.skipped.push(t.prefix);
        continue;
      }
      let r = null, e = null;
      try { r = await eda.sch_PrimitiveText.create(t.x, t.y, t.content, 0, t.color, null, t.size, !!t.bold, false, false, 3); } catch (er) { e = String(er).slice(0, 180); }
      const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
      if (e || !id) err('TEXT_CREATE_FAILED', `${tag} ${t.prefix} ${e || JSON.stringify(r).slice(0, 120)}`);
      else rec.created.push({ id, prefix: t.prefix });
      await sleep(350);
    }
    await sleep(700);
    const afterTexts = (await eda.sch_PrimitiveText.getAll()) || [];
    rec.afterCount = afterTexts.length;
    rec.after = afterTexts.map((t) => ({ id: t.primitiveId, content: String(t.content || ''), x: t.x, y: t.y }));
    out.pages[tag] = rec;
  }
  // save all pages again (explicit)
  out.saves = [];
  for (const tag of ['P1', 'P2', 'P3', 'P4']) {
    await activate(tag);
    const sv = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 150));
    out.saves.push({ tag, save: sv });
    if (sv !== true) err('SAVE_FAILED', `${tag} ${sv}`);
    await sleep(500);
  }
  // verify P4 texts present
  await activate('P4');
  const ts4 = (await eda.sch_PrimitiveText.getAll()) || [];
  out.p4TextCount = ts4.length;
  out.p4HasGuide = ts4.some((t) => String(t.content || '').startsWith('使用说明'));
  if (!out.p4HasGuide) err('P4_GUIDE_MISSING', '使用说明 heading not found after create');
  out.ok = out.errors.length === 0;
} catch (e) { out.fatal = String((e && e.stack) || e).slice(0, 1000); out.ok = false; }
return out;
