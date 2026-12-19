// Full build: Arduino UNO R3 minimal system schematic per lceda-sch-rules
// All coordinates in API space (0.01 inch, Y up). All values multiples of 5.
const out = { steps: [], errors: [] };
const step = (s) => { out.steps.push(s); };

// ---------- 1. resolve devices ----------
const Q = {
  MCU:   ['ATMEGA328P-PU', 'ATMEGA328P-PU'],
  XTAL16:['E49A16E00000DE10C0', 'E49A16E00000DE10C0'],
  XTAL12:['RB120001338', 'RB120001338'],
  C22P:  ['CL10C220JB8NNNC', 'CL10C220JB8NNNC'],
  C100N: ['CL10B104KB8NNNC', 'CL10B104KB8NNNC'],
  C10U:  ['CL21A106KAYNNNE_C15850', 'CL21A106KAYNNNE_C15850'],
  R1K:   ['0603WAF1001T5E', '0603WAF1001T5E'],
  R10K:  ['0603WAF1002T5E', '0603WAF1002T5E'],
  LED_R: ['KT-0603R', 'KT-0603R'],
  LED_G: ['KT-0603G', 'KT-0603G'],
  CH340G:['CH340G', 'CH340G'],
  L7805: ['L7805CV_C519074', 'L7805CV_C519074'],
  AMS:   ['AMS1117-3.3V(LX)', 'AMS1117-3.3V(LX)'],
  HDR6:  ['PZ254V-11-06P', 'PZ254V-11-06P'],
  HDR8:  ['PZ254V-11-08P', 'PZ254V-11-08P'],
  SW:    ['轻触开关,6*6*5塑头,260G,行程0.25mm,直插中2脚', '轻触开关,6*6*5塑头,260G,行程0.25mm,直插中2脚'],
};
const DEV = {};
for (const k of Object.keys(Q)) {
  try {
    const res = await eda.lib_Device.search(Q[k][0]) || [];
    const hit = res.find(d => d.name === Q[k][1]);
    if (!hit) { out.errors.push('device not found: ' + k); }
    else DEV[k] = hit;
  } catch (e) { out.errors.push('device search err ' + k + ': ' + String(e)); }
}
if (out.errors.length) return out;

// ---------- 2. cleanup old primitives (keep A4 frame at 0,0 rot 0) ----------
try {
  const allC = await eda.sch_PrimitiveComponent.getAll();
  const delC = allC.filter(c => !(c.getState_X() === 0 && c.getState_Y() === 0 && c.getState_Rotation() === 0)).map(c => c.getState_PrimitiveId());
  if (delC.length) await eda.sch_PrimitiveComponent.delete(delC);
  for (const [nm, api] of [['wire', eda.sch_PrimitiveWire], ['rect', eda.sch_PrimitiveRectangle], ['text', eda.sch_PrimitiveText]]) {
    try {
      const all = await api.getAll();
      const ids = all.map(x => x.getState_PrimitiveId());
      if (ids.length) await api.delete(ids);
    } catch (e) { out.errors.push('cleanup ' + nm + ': ' + String(e)); }
  }
  step('cleanup done, deleted comps=' + delC.length);
} catch (e) { out.errors.push('cleanup: ' + String(e)); return out; }
await new Promise(r => setTimeout(r, 300));

// ---------- 3. boxes & titles ----------
const boxes = [
  [35, 440, 470, 785],
  [455, 1140, 470, 785],
  [35, 440, 80, 455],
  [455, 1140, 230, 455],
];
const titles = [
  '1. 电源与指示 (L7805 + AMS1117-3.3)',
  '2. 主控模块 (ATmega328P-PU + 16MHz)',
  '3. 串口与复位 (CH340G + 12MHz)',
  '4. 接口排针 (D0-D13 / A0-A5 / POWER / ICSP)',
];
for (let i = 0; i < boxes.length; i++) {
  const [x1, x2, y1, y2] = boxes[i];
  await eda.sch_PrimitiveRectangle.create(x1, y2, x2 - x1, y2 - y1, 6, 0, '#4A7EBB', 'none', 1, 1, null, null);
  await eda.sch_PrimitiveText.create(x1 + 12, y2 - 18, titles[i], 0, '#1F4E79', null, 12, true, false, false, 3);
}
step('boxes+titles done');

// ---------- 4. parts ----------
// al: 'L' left-middle(2), 'R' right-middle(8)
const AL = { L: 2, R: 8 };
const parts = [
  // ===== Box A: power & indicator =====
  { dev: 'L7805', x: 150, y: 705, rot: 0, des: 'U3', name: 'L7805CV', d: [115, 738, 'L'], n: [112, 650, 'L'] },
  { dev: 'AMS', x: 360, y: 640, rot: 0, des: 'U4', name: 'AMS1117-3.3', d: [320, 672, 'L'], n: [320, 608, 'L'] },
  { dev: 'C100N', x: 95, y: 685, rot: 90, des: 'C1', name: '0.1uF', d: [107, 685, 'L'], n: [107, 675, 'L'] },
  { dev: 'C10U', x: 235, y: 685, rot: 90, des: 'C2', name: '10uF/25V', d: [226, 685, 'R'], n: [226, 675, 'R'] },
  { dev: 'C100N', x: 280, y: 685, rot: 90, des: 'C3', name: '0.1uF', d: [268, 685, 'R'], n: [268, 675, 'R'] },
  { dev: 'C10U', x: 410, y: 600, rot: 90, des: 'C4', name: '10uF/25V', d: [398, 600, 'R'], n: [398, 590, 'R'] },
  { dev: 'R1K', x: 120, y: 525, rot: 0, des: 'R1', name: '1K', d: [108, 540, 'L'], n: [108, 508, 'L'] },
  { dev: 'LED_G', x: 175, y: 525, rot: 180, des: 'LED1', name: 'Green', d: [163, 540, 'L'], n: [163, 497, 'L'] },
  { dev: 'R1K', x: 310, y: 525, rot: 0, des: 'R2', name: '1K', d: [298, 540, 'L'], n: [298, 508, 'L'] },
  { dev: 'LED_R', x: 365, y: 525, rot: 180, des: 'LED2', name: 'Red', d: [353, 540, 'L'], n: [353, 497, 'L'] },
  // ===== Box B: MCU core =====
  { dev: 'MCU', x: 870, y: 640, rot: 0, des: 'U1', name: 'ATmega328P-PU', d: [810, 757, 'L'], n: [810, 520, 'L'] },
  { dev: 'XTAL16', x: 590, y: 720, rot: 0, des: 'Y1', name: '16MHz', d: [578, 738, 'L'], n: [578, 700, 'L'] },
  { dev: 'C22P', x: 540, y: 670, rot: 90, des: 'C5', name: '22pF', d: [552, 670, 'L'], n: [552, 660, 'L'] },
  { dev: 'C22P', x: 600, y: 660, rot: 90, des: 'C6', name: '22pF', d: [612, 660, 'L'], n: [612, 650, 'L'] },
  { dev: 'C100N', x: 520, y: 550, rot: 90, des: 'C7', name: '0.1uF', d: [532, 550, 'L'], n: [532, 540, 'L'] },
  { dev: 'C100N', x: 580, y: 550, rot: 90, des: 'C8', name: '0.1uF', d: [592, 550, 'L'], n: [592, 540, 'L'] },
  { dev: 'C100N', x: 640, y: 550, rot: 90, des: 'C9', name: '0.1uF', d: [652, 550, 'L'], n: [652, 540, 'L'] },
  // ===== Box C: USB-UART + reset =====
  { dev: 'CH340G', x: 200, y: 340, rot: 0, des: 'U2', name: 'CH340G', d: [175, 398, 'L'], n: [205, 283, 'L'] },
  { dev: 'XTAL12', x: 150, y: 270, rot: 0, des: 'Y2', name: '12MHz', d: [138, 285, 'L'], n: [138, 250, 'L'] },
  { dev: 'C22P', x: 100, y: 235, rot: 90, des: 'C10', name: '22pF', d: [112, 235, 'L'], n: [112, 225, 'L'] },
  { dev: 'C22P', x: 200, y: 235, rot: 90, des: 'C11', name: '22pF', d: [212, 235, 'L'], n: [212, 225, 'L'] },
  { dev: 'C100N', x: 310, y: 355, rot: 90, des: 'C12', name: '0.1uF', d: [322, 355, 'L'], n: [322, 345, 'L'] },
  { dev: 'C100N', x: 80, y: 300, rot: 90, des: 'C13', name: '0.1uF', d: [92, 300, 'L'], n: [92, 290, 'L'] },
  { dev: 'C100N', x: 380, y: 260, rot: 270, des: 'C14', name: '0.1uF', d: [392, 260, 'L'], n: [392, 250, 'L'] },
  { dev: 'R10K', x: 345, y: 265, rot: 270, des: 'R3', name: '10K', d: [332, 265, 'R'], n: [332, 255, 'R'] },
  { dev: 'SW', x: 345, y: 190, rot: 0, des: 'SW1', name: 'RESET', d: [331, 204, 'L'], n: [331, 174, 'L'] },
  // ===== Box D: headers =====
  { dev: 'HDR8', x: 575, y: 340, rot: 0, des: 'J1', name: 'D0-D7', d: [563, 404, 'L'], n: [563, 392, 'L'] },
  { dev: 'HDR6', x: 700, y: 340, rot: 0, des: 'J2', name: 'D8-D13', d: [688, 394, 'L'], n: [688, 382, 'L'] },
  { dev: 'HDR6', x: 825, y: 340, rot: 0, des: 'J3', name: 'A0-A5', d: [813, 394, 'L'], n: [813, 382, 'L'] },
  { dev: 'HDR8', x: 950, y: 340, rot: 0, des: 'J4', name: 'POWER', d: [938, 404, 'L'], n: [938, 392, 'L'] },
  { dev: 'HDR6', x: 1075, y: 340, rot: 0, des: 'J5', name: 'ICSP', d: [1063, 394, 'L'], n: [1063, 382, 'L'] },
];

const compId = {};
for (const p of parts) {
  try {
    const c = await eda.sch_PrimitiveComponent.create(DEV[p.dev], p.x, p.y, undefined, p.rot, false, true, true);
    if (!c) { out.errors.push('create null: ' + p.des); continue; }
    compId[p.des] = c.getState_PrimitiveId();
  } catch (e) { out.errors.push('create ' + p.des + ': ' + String(e)); }
}
step('parts created: ' + Object.keys(compId).length);

// ---------- 5. wires ----------
// each: [x1,y1,x2,y2,pwr]
const W = [];
const seg = (x1, y1, x2, y2, pwr) => { if (x1 % 5 || y1 % 5 || x2 % 5 || y2 % 5) out.errors.push('off-grid seg ' + [x1, y1, x2, y2]); W.push([x1, y1, x2, y2, pwr ? 1 : 0]); };
const path = (pts, pwr) => { for (let i = 0; i + 1 < pts.length; i++) seg(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], pwr); };

// ===== Box A wires =====
// VIN input
seg(70, 705, 95, 705, true); seg(95, 705, 100, 705, true);
// 5V rail from L7805 OUT (200,705)
seg(200, 705, 235, 705, true); seg(235, 705, 265, 705, true); seg(265, 705, 280, 705, true); seg(280, 705, 295, 705, true);
seg(265, 705, 265, 720, true);            // 5V flag stub
seg(295, 705, 295, 630, true); seg(295, 630, 310, 630, true);   // to AMS VIN
// GND rail under L7805 caps
seg(95, 665, 150, 665, false); seg(150, 665, 235, 665, false); seg(235, 665, 280, 665, false);
seg(210, 665, 210, 645, false);           // GND flag stub
// AMS GND to top-right flag
seg(310, 645, 310, 690, false); seg(310, 690, 360, 690, false);
// 3V3 out
seg(410, 640, 410, 660, true); seg(410, 640, 410, 620, true);
seg(410, 580, 410, 560, false);
// PWR LED branch
seg(75, 525, 100, 525, true);
seg(140, 525, 155, 525, false);
seg(195, 525, 215, 525, false);
// D13 LED branch
seg(270, 525, 290, 525, false);
seg(330, 525, 345, 525, false);
seg(385, 525, 405, 525, false);

// ===== Box B wires =====
// left ports
seg(790, 735, 725, 735, false); seg(790, 715, 725, 715, false); seg(790, 705, 725, 705, false);
// 16MHz crystal
path([[790, 685], [670, 685], [670, 750], [510, 750], [510, 720], [570, 720]], false); // XTAL1
path([[790, 675], [660, 675], [660, 720], [610, 720]], false);                            // XTAL2
path([[510, 720], [510, 690], [540, 690]], false);                                        // C5 top
seg(660, 680, 600, 680, false);                                                            // C6 top
seg(540, 650, 540, 640, false);
seg(510, 640, 540, 640, false); seg(540, 640, 600, 640, false);                           // crystal gnd rail
seg(520, 640, 520, 625, false);                                                            // crystal gnd flag stub
// VCC / AVCC (5V net, red)
seg(790, 655, 675, 655, true);
seg(675, 655, 675, 590, true); seg(675, 590, 520, 590, true); seg(520, 590, 485, 590, true);
seg(520, 590, 520, 570, true);
seg(485, 590, 485, 650, true);
seg(790, 645, 690, 645, true); seg(690, 645, 675, 645, true);
seg(690, 645, 690, 575, true); seg(690, 575, 580, 575, true); seg(580, 575, 580, 570, true);
// AREF
seg(790, 635, 700, 635, false); seg(700, 635, 700, 570, false); seg(700, 570, 640, 570, false);
// GND pins + decoupling rail
seg(790, 575, 770, 575, false); seg(770, 575, 770, 530, false);
seg(790, 555, 770, 555, false);
seg(520, 530, 580, 530, false); seg(580, 530, 640, 530, false); seg(640, 530, 770, 530, false);
seg(700, 530, 700, 510, false);

// right ports
const RPorts = [
  [735, 'A0'], [725, 'A1'], [715, 'A2'], [705, 'A3'], [695, 'A4'], [685, 'A5'],
  [665, 'D2'], [655, 'D3'], [645, 'D4'], [635, 'D5'], [625, 'D6'], [615, 'D7'],
  [595, 'D8'], [585, 'D9'], [575, 'D10'], [565, 'D11'], [555, 'D12'], [545, 'D13'],
];
for (const [y, net] of RPorts) seg(950, y, 1015, y, false);

// ===== Box C wires =====
seg(160, 365, 140, 365, false);  // TXD -> D0
seg(160, 355, 140, 355, false);  // RXD -> D1
seg(160, 335, 140, 335, false);  // UD+ -> USB_DP
seg(160, 325, 140, 325, false);  // UD- -> USB_DM
path([[160, 345], [80, 345], [80, 320]], false);  // V3 -> C13
seg(80, 280, 80, 265, false);    // C13 -> GND
path([[160, 375], [160, 405], [120, 405]], false); // GND pin -> flag
path([[160, 315], [110, 315], [110, 270], [130, 270]], false); // XI -> Y2.1
path([[160, 305], [190, 305], [190, 270], [170, 270]], false); // XO -> Y2.2
path([[100, 255], [100, 270], [110, 270]], false);  // C10 top
path([[200, 255], [200, 270], [190, 270]], false);  // C11 top
seg(100, 215, 100, 200, false); seg(200, 215, 200, 200, false); seg(100, 200, 200, 200, false);
seg(150, 200, 150, 185, false);
// CH340 VCC
seg(240, 375, 270, 375, true); seg(270, 375, 310, 375, true); seg(270, 375, 270, 395, true);
seg(310, 335, 310, 320, false);
seg(240, 345, 250, 345, false);  // DTR port
// reset circuit
seg(345, 305, 345, 285, true);
path([[375, 190], [375, 225], [345, 225], [345, 245]], false);
path([[380, 240], [375, 240], [375, 225]], false);
seg(380, 280, 380, 295, false);
seg(300, 225, 345, 225, false);
seg(315, 190, 285, 190, false);

// ===== Box D wires =====
for (let k = 0; k < 8; k++) seg(555, 375 - 10 * k, 520, 375 - 10 * k, false);   // J1
for (let k = 0; k < 6; k++) seg(680, 365 - 10 * k, 645, 365 - 10 * k, false);   // J2
for (let k = 0; k < 6; k++) seg(805, 365 - 10 * k, 770, 365 - 10 * k, false);   // J3
seg(930, 375, 895, 375, false); // J4.1 IOREF
seg(930, 365, 895, 365, false); // J4.2 NRST
seg(930, 355, 895, 355, true);  // J4.3 3V3
seg(930, 345, 895, 345, true);  // J4.4 5V
seg(930, 335, 880, 335, false); seg(930, 325, 880, 325, false); // J4.5/6 GND
seg(880, 335, 880, 325, false); seg(880, 325, 880, 290, false); // GND collector
seg(930, 315, 895, 315, true);  // J4.7 VIN
seg(930, 305, 895, 305, false); // J4.8 NC
seg(1055, 365, 1020, 365, false); // J5.1 D12
seg(1055, 355, 1020, 355, true);  // J5.2 5V
seg(1055, 345, 1020, 345, false); // J5.3 D13
seg(1055, 335, 1020, 335, false); // J5.4 D11
seg(1055, 325, 1020, 325, false); // J5.5 NRST
seg(1055, 315, 1040, 315, false); seg(1040, 315, 1040, 290, false); // J5.6 GND

let wOK = 0;
for (const [x1, y1, x2, y2, pwr] of W) {
  try {
    const w = await eda.sch_PrimitiveWire.create([[x1, y1, x2, y2]], null, pwr ? '#D90000' : null, pwr ? 2 : null, null);
    if (w) wOK++; else out.errors.push('wire null ' + [x1, y1, x2, y2]);
  } catch (e) { out.errors.push('wire ' + [x1, y1, x2, y2] + ': ' + String(e).slice(0, 80)); }
}
step('wires created: ' + wOK + '/' + W.length);

// ---------- 6. net flags & ports ----------
const FLAGS = [
  // Box A
  ['Power', '5V', 265, 720], ['Ground', 'GND', 210, 645], ['Ground', 'GND', 360, 690], ['Power', '3V3', 410, 660],
  ['Ground', 'GND', 410, 560], ['Power', '5V', 75, 525], ['Ground', 'GND', 215, 525], ['Ground', 'GND', 405, 525],
  // Box B
  ['Power', '5V', 485, 650], ['Ground', 'GND', 520, 625], ['Ground', 'GND', 700, 510],
  // Box C
  ['Ground', 'GND', 80, 265], ['Ground', 'GND', 120, 405], ['Ground', 'GND', 150, 185], ['Ground', 'GND', 310, 320],
  ['Ground', 'GND', 285, 190], ['Power', '5V', 270, 395], ['Power', '5V', 345, 305],
];
// Box D sideways ground flags (dense header pins)
FLAGS.push(['Ground', 'GND', 880, 290], ['Ground', 'GND', 1040, 290]);

let fOK = 0;
for (const f of FLAGS) {
  try {
    const c = await eda.sch_PrimitiveComponent.createNetFlag(f[0], f[1], f[2], f[3], f[4] || 0, false);
    if (c) fOK++; else out.errors.push('flag null ' + f);
  } catch (e) { out.errors.push('flag ' + f + ': ' + String(e).slice(0, 80)); }
}
const PORTS = [
  // Box A
  ['BI', 'VIN', 70, 705, 180], ['BI', 'D13', 270, 525, 180],
  // Box B left
  ['BI', 'NRST', 725, 735, 180], ['BI', 'D0', 725, 715, 180], ['BI', 'D1', 725, 705, 180],
  // Box C
  ['BI', 'D0', 140, 365, 180], ['BI', 'D1', 140, 355, 180], ['BI', 'USB_DP', 140, 335, 180], ['BI', 'USB_DM', 140, 325, 180],
  ['BI', 'DTR', 250, 345, 0], ['BI', 'NRST', 300, 225, 180], ['BI', 'DTR', 380, 295, 0],
  // Box D J1
  ['BI', 'D0', 520, 375, 180], ['BI', 'D1', 520, 365, 180], ['BI', 'D2', 520, 355, 180], ['BI', 'D3', 520, 345, 180],
  ['BI', 'D4', 520, 335, 180], ['BI', 'D5', 520, 325, 180], ['BI', 'D6', 520, 315, 180], ['BI', 'D7', 520, 305, 180],
  // J2
  ['BI', 'D8', 645, 365, 180], ['BI', 'D9', 645, 355, 180], ['BI', 'D10', 645, 345, 180], ['BI', 'D11', 645, 335, 180],
  ['BI', 'D12', 645, 325, 180], ['BI', 'D13', 645, 315, 180],
  // J3
  ['BI', 'A0', 770, 365, 180], ['BI', 'A1', 770, 355, 180], ['BI', 'A2', 770, 345, 180], ['BI', 'A3', 770, 335, 180],
  ['BI', 'A4', 770, 325, 180], ['BI', 'A5', 770, 315, 180],
  // J4
  ['BI', 'IOREF', 895, 375, 180], ['BI', 'NRST', 895, 365, 180], ['BI', '3V3', 895, 355, 180], ['BI', '5V', 895, 345, 180],
  ['BI', 'VIN', 895, 315, 180], ['BI', 'NC', 895, 305, 180],
  // J5
  ['BI', 'D12', 1020, 365, 180], ['BI', '5V', 1020, 355, 180], ['BI', 'D13', 1020, 345, 180], ['BI', 'D11', 1020, 335, 180],
  ['BI', 'NRST', 1020, 325, 180],
];
// Box B right ports
for (const [y, net] of RPorts) PORTS.push(['BI', net, 1015, y, 0]);

let pOK = 0;
for (const p of PORTS) {
  try {
    const c = await eda.sch_PrimitiveComponent.createNetPort(p[0], p[1], p[2], p[3], p[4], false);
    if (c) pOK++; else out.errors.push('port null ' + p);
  } catch (e) { out.errors.push('port ' + p + ': ' + String(e).slice(0, 80)); }
}
step('flags=' + fOK + '/' + FLAGS.length + ' ports=' + pOK + '/' + PORTS.length);

await new Promise(r => setTimeout(r, 600));

// ---------- 7. attributes: designator / name text + positions ----------
let attrs = [];
try { attrs = await eda.sch_PrimitiveAttribute.getAll(); } catch (e) { out.errors.push('getAll attrs: ' + String(e)); }
const byParent = {};
for (const a of attrs) {
  let pid = null; try { pid = a.getState_ParentPrimitiveId(); } catch (e) {}
  if (!pid) continue;
  (byParent[pid] = byParent[pid] || []).push(a);
}
let modOK = 0, modErr = 0;
for (const p of parts) {
  const id = compId[p.des];
  if (!id) continue;
  const list = byParent[id] || [];
  const dA = list.find(a => a.getState_Key() === 'Designator');
  const nA = list.find(a => a.getState_Key() === 'Name');
  if (!dA || !nA) { out.errors.push(p.des + ' missing Designator/Name attr'); continue; }
  try {
    await eda.sch_PrimitiveAttribute.modify(dA.getState_PrimitiveId(), { value: p.des, valueVisible: true, keyVisible: false, x: p.d[0], y: p.d[1], rotation: 0, alignMode: AL[p.d[2]] });
    modOK++;
  } catch (e) { modErr++; out.errors.push(p.des + ' D modify: ' + String(e).slice(0, 100)); }
  try {
    await eda.sch_PrimitiveAttribute.modify(nA.getState_PrimitiveId(), { value: p.name, valueVisible: true, keyVisible: false, x: p.n[0], y: p.n[1], rotation: 0, alignMode: AL[p.n[2]] });
    modOK++;
  } catch (e) { modErr++; out.errors.push(p.des + ' N modify: ' + String(e).slice(0, 100)); }
  // hide any other visible attrs
  for (const a of list) {
    const k = a.getState_Key();
    if (k === 'Designator' || k === 'Name') continue;
    let vv = false; try { vv = a.getState_ValueVisible(); } catch (e) {}
    if (vv === true) {
      try { await eda.sch_PrimitiveAttribute.modify(a.getState_PrimitiveId(), { valueVisible: false, keyVisible: false }); } catch (e) {}
    }
  }
}
step('attr modify ok=' + modOK + ' err=' + modErr);

await new Promise(r => setTimeout(r, 800));
// ---------- 8. summary readback ----------
try {
  const allC = await eda.sch_PrimitiveComponent.getAll();
  out.counts = { components: allC.length };
  try { out.counts.wires = (await eda.sch_PrimitiveWire.getAll()).length; } catch (e) {}
  try { out.counts.rects = (await eda.sch_PrimitiveRectangle.getAll()).length; } catch (e) {}
  try { out.counts.texts = (await eda.sch_PrimitiveText.getAll()).length; } catch (e) {}
  const desList = allC.map(c => { try { return c.getState_Designator && c.getState_Designator(); } catch (e) { return null; } }).filter(x => x);
  out.counts.designators = desList.length;
  out.badDesignators = desList.filter(d => /\?/.test(String(d)));
  const aa = await eda.sch_PrimitiveAttribute.getAll();
  const vis = {};
  for (const a of aa) {
    let vv = false, k = null; try { vv = a.getState_ValueVisible(); k = a.getState_Key(); } catch (e) {}
    if (vv === true) vis[k] = (vis[k] || 0) + 1;
  }
  out.visibleAttrKeys = vis;
} catch (e) { out.errors.push('summary: ' + String(e)); }
return out;
