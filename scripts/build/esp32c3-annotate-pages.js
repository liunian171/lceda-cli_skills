/**
 * ESP32-C3 最小系统板：在真实工程上添加分区框、页/簇标题、设计说明与明细页文字。
 * 只创建矩形与文本，不改器件/导线/网络；逐页保存，末尾回读计数 + DRC。
 * 可重复执行：先删本工程页面上的旧文本/旧框，再重建。
 */
const PID = 'd800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { ok: false, steps: [], errors: [], pages: [] };
if (String((await eda.dmt_Project.getCurrentProjectInfo()).uuid) !== PID) throw new Error('PROJECT_MISMATCH');

const PAGES = [
  {
    tag: 'P1', uuid: '01e8a8f033fb9259', title: 'ESP32-C3 最小系统板 · P1  USB-C供电与LDO',
    boxes: [
      { id: 'c12', box: [20, 480, 790, 760], title: '1  5V→3.3V 稳压与去耦 · U2', xy: [28, 764] },
      { id: 'c11', box: [20, 60, 590, 455], title: '2  USB-C 输入与 CC 识别 · J1', xy: [28, 459] },
      { id: 'c13', box: [620, 60, 1130, 300], title: '3  3.3V 电源指示 · LED1', xy: [628, 304] },
    ],
    notes: [
      '设计说明（P1）',
      '1. USB-C 仅作 5V 输入与原生 USB 入口。',
      '2. CC1/CC2 各经 5.1kΩ 下拉到 GND。',
      '3. SBU1/SBU2 未用，已显式标记 NC。',
      '4. U2 输入/输出各 10µF + 100nF 去耦。',
      '5. D+/D− 经 22Ω 串阻接 U1 原生 USB。',
      '6. 电源与地用 Power/Ground 符号表示。',
    ],
    notesAt: [820, 730, 20],
  },
  {
    tag: 'P2', uuid: '88902fbb7c8eba23', title: 'ESP32-C3 最小系统板 · P2  主控与下载复位',
    boxes: [
      { id: 'c22', box: [20, 410, 660, 740], title: '4  复位、下载与 Strapping 上拉', xy: [28, 744] },
      { id: 'c21', box: [20, 15, 660, 380], title: '5  ESP32-C3-WROOM-02-N4 主控与去耦', xy: [28, 384] },
      { id: 'c23', box: [690, 60, 1130, 300], title: '6  原生 USB 串阻 · R3/R4', xy: [698, 304] },
    ],
    notes: [
      '设计说明（P2）',
      '1. U1 为 ESP32-C3-WROOM-02-N4（4MB Flash）。',
      '2. C5/C6 为 U1 的 3.3V 去耦，置于 U1 左侧、上端与 U1.1(3V3) 同高，同排 GND 居中。',
      '3. EN：R7 10kΩ 上拉、C7 1µF 对地（手册 §9）；RESET 拉低。',
      '4. SW1/SW2 为四脚内部短接按键（1–2、3–4）：走线接 2/4 脚，1/3 脚显式 NC。',
      '5. IO2/IO8 为 Strapping 引脚，各 10kΩ 上拉。',
      '6. 原生 USB：IO18=D−、IO19=D+，各串 22Ω。',
      '7. 天线净空与 PCB 布局待 PCB 阶段验证。',
    ],
    notesAt: [700, 730, 20],
  },
  {
    tag: 'P3', uuid: '394c8e9db00ce82c', title: 'ESP32-C3 最小系统板 · P3  扩展排针与指示',
    boxes: [
      { id: 'c33', box: [50, 430, 610, 660], title: '7  用户指示 LED（IO3）', xy: [58, 664] },
      { id: 'c31', box: [60, 70, 560, 390], title: '8  J2 扩展排针（1×10）', xy: [68, 394] },
      { id: 'c32', box: [650, 70, 1130, 390], title: '9  J3 扩展排针（1×8）', xy: [658, 394] },
    ],
    notes: [
      '排针定义与说明',
      'J2（1×10）：1=+5V，2=+3V3，3=GND，4=EN',
      '5=IO0，6=IO1，7=IO2，8=IO3，9=IO4，10=IO5',
      'J3（1×8）：1=GND，2=IO6，3=IO7，4=IO8',
      '5=IO9，6=IO10，7=RXD，8=TXD',
      '用户 LED2：IO3 高电平点亮，限流 R6=1kΩ。',
      'LED1 为 +3V3 电源指示灯（见 P1）。',
      'RXD/TXD 为 UART0 接口（3.3V 逻辑）。',
    ],
    notesAt: [700, 720, 20],
  },
];

async function activate(uuid) {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  if (!(await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000))) throw new Error('NOT_READY ' + uuid);
  await eda.dmt_EditorControl.activateDocument(tab);
  await sleep(750);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  if (!cur || String(cur.uuid) !== String(uuid)) throw new Error('NOT_ACTIVE ' + uuid);
}
async function addText(x, y, content, color, size, bold) {
  const r = await eda.sch_PrimitiveText.create(x, y, content, 0, color, null, size, bold, false, false, 3);
  const id = r && (r.primitiveId || r.id || (typeof r === 'string' ? r : null));
  if (!id) out.errors.push('TEXT_CREATE_FAILED ' + content);
  await sleep(55);
  return id ? String(id) : null;
}
async function addBox(b) {
  const w = Math.round((b[2] - b[0]) * 10) / 10, h = Math.round((b[3] - b[1]) * 10) / 10;
  const r = await eda.sch_PrimitiveRectangle.create(b[0], b[3], w, h, 6, 0, '#FFA500', 'none', 2, null, null);
  const id = r && (r.primitiveId || r.id || (typeof r === 'string' ? r : null));
  if (!id) out.errors.push('RECT_CREATE_FAILED ' + JSON.stringify(b));
  await sleep(60);
  return id ? String(id) : null;
}

try {
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(500);
  for (const p of PAGES) {
    await activate(p.uuid);
    // 清理本页旧的装饰文本/框（新工程，仅由本脚本创建；标题栏/器件不受影响）。
    const oldTexts = (await eda.sch_PrimitiveText.getAll()) || [];
    if (oldTexts.length) {
      await eda.sch_PrimitiveText.delete(oldTexts.map((t) => t.primitiveId));
      await sleep(450);
    }
    const oldRects = (await eda.sch_PrimitiveRectangle.getAll()) || [];
    if (oldRects.length) {
      await eda.sch_PrimitiveRectangle.delete(oldRects.map((r) => r.primitiveId));
      await sleep(350);
    }
    const rec = { tag: p.tag, uuid: p.uuid, boxes: [], title: null, notes: [] };
    // 先画框，后写文字，再保存。
    for (const b of p.boxes) {
      const id = await addBox(b.box);
      rec.boxes.push({ id, cluster: b.id, box: b.box });
      const tid = await addText(b.xy[0], b.xy[1], b.title, '#FFA500', 14, true);
      rec.notes.push({ role: 'clusterTitle', id: tid, text: b.title });
    }
    rec.title = await addText(30, 795, p.title, '#1E90FF', 18, true);
    const [nx, ny, step] = p.notesAt;
    for (let i = 0; i < p.notes.length; i++) {
      const isHead = i === 0;
      const id = await addText(nx, ny - i * step, p.notes[i], isHead ? '#1E90FF' : '#333333', isHead ? 14 : 13, isHead);
      rec.notes.push({ role: isHead ? 'notesTitle' : 'note', id, text: p.notes[i] });
    }
    out.pages.push(rec);
    const sv = await eda.sch_Document.save();
    out.steps.push({ k: 'save', page: p.tag, r: sv });
    if (sv !== true) out.errors.push('SAVE_FAILED ' + p.tag);
    await sleep(500);
  }

  // ---------------- P4 项目明细表 ----------------
  await activate('4476396133677876');
  const cur4 = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  if (cur4 && cur4.showTitleBlock !== true) await eda.dmt_Schematic.modifySchematicPageTitleBlock(true);
  let oldTexts4 = (await eda.sch_PrimitiveText.getAll()) || [];
  if (oldTexts4.length) { await eda.sch_PrimitiveText.delete(oldTexts4.map((t) => t.primitiveId)); await sleep(400); }
  // P4 专用页请保持无框，只放标题、说明和标题栏。
  const p4texts = [
    [30, 795, 'ESP32-C3 最小系统板 · P4  项目明细表', '#1E90FF', 18, true],
    [30, 752, '本页为全原理图唯一显示明细表的专用页；P1–P3 电路页已隐藏明细表，整页版心用于电路布局。', '#FFA500', 14, true],
    [35, 720, '设计明细', '#1E90FF', 16, true],
    [35, 690, '主控：ESP32-C3-WROOM-02-N4（C2934560），3.3V 供电，内置 4MB Flash 与 PCB 天线。', '#202020', 14, false],
    [35, 668, '供电：USB-C 5V → AMS1117-3.3（C2891839）→ 3.3V；输入/输出各 10µF + 100nF 去耦。', '#202020', 14, false],
    [35, 646, 'USB：Type-C 16P（C9900216560），CC1/CC2 各 5.1kΩ 下拉；D+/D− 各 22Ω 串阻。', '#202020', 14, false],
    [35, 624, '下载与复位：原生 USB（IO18=D−、IO19=D+）；RESET 拉低 EN；BOOT 拉低 IO9。', '#202020', 14, false],
    [35, 602, 'Strapping：IO2/IO8/IO9 各 10kΩ 上拉；EN 配 10kΩ 上拉 + 1µF 对地（手册 §9 推荐）。', '#202020', 14, false],
    [35, 580, '扩展：J2 1×10（+5V/+3V3/GND/EN/IO0–IO5）；J3 1×8（GND/IO6–IO10/RXD/TXD）。', '#202020', 14, false],
    [35, 558, '指示：LED1 绿色 3.3V 电源指示；LED2 红色 IO3 用户指示；限流电阻均为 1kΩ。', '#202020', 14, false],
    [35, 536, '未用与 NC：USB-C SBU1/SBU2、SW1/SW2 的 1/3 脚（开关内部 1–2、3–4 短接）显式 NC；2/4 脚接入 EN/IO9/GND。', '#202020', 14, false],
    [35, 514, '边界：本页仅对应原理图设计；PCB 布局布线、天线净空与制造文件尚未实施/验证。', '#202020', 14, false],
    [35, 492, '设计工具：嘉立创EDA专业版 4.1.128；通用簇级流水线 + 真实库器件实测落盘。', '#202020', 14, false],
  ];
  const rec4 = { tag: 'P4', uuid: '4476396133677876', title: null, notes: [] };
  for (const t of p4texts) {
    const id = await addText(t[0], t[1], t[2], t[3], t[4], t[5]);
    if (!rec4.title) rec4.title = id;
    rec4.notes.push({ id, text: t[2] });
  }
  out.pages.push(rec4);
  const sv4 = await eda.sch_Document.save();
  out.steps.push({ k: 'save', page: 'P4', r: sv4 });
  if (sv4 !== true) out.errors.push('SAVE_FAILED P4');

  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(1400);
  const drc = await eda.sch_Drc.check(true, false, true);
  out.drc = (drc || []).map((e) => ({ type: e.type, rule: e.rule }));
  out.ok = out.errors.length === 0 && out.drc.length === 0;
} catch (e) {
  out.errors.push(String((e && e.stack) || e));
  out.ok = false;
}
return out;
