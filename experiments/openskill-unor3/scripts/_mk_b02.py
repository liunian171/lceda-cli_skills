# -*- coding: utf-8 -*-
import io, sys
src = 'scripts/b01_build.js'
dst = 'scripts/b02_build.js'
s = io.open(src, encoding='utf-8').read()

def rep(old, new, cnt=1):
    global s
    c = s.count(old)
    if c != cnt:
        print('WARN count', c, 'for', old[:70].encode('unicode_escape').decode())
    s = s.replace(old, new)

# ---------------- parts ----------------
rep("{ dev: 'C100N', x: 90, y: 685, rot: 90, des: 'C1', name: '0.1uF', d: [102, 685, 'L'], n: [102, 675, 'L'] },",
    "{ dev: 'C100N', x: 95, y: 685, rot: 90, des: 'C1', name: '0.1uF', d: [107, 685, 'L'], n: [107, 675, 'L'] },")
rep("{ dev: 'C10U', x: 240, y: 685, rot: 90, des: 'C2', name: '10uF/25V', d: [231, 685, 'R'], n: [231, 675, 'R'] },",
    "{ dev: 'C10U', x: 235, y: 685, rot: 90, des: 'C2', name: '10uF/25V', d: [226, 685, 'R'], n: [226, 675, 'R'] },")
rep("{ dev: 'C100N', x: 280, y: 685, rot: 90, des: 'C3', name: '0.1uF', d: [292, 685, 'L'], n: [292, 675, 'L'] },",
    "{ dev: 'C100N', x: 280, y: 685, rot: 90, des: 'C3', name: '0.1uF', d: [268, 685, 'R'], n: [268, 675, 'R'] },")
rep("des: 'LED1', name: 'Green', d: [163, 540, 'L'], n: [163, 508, 'L'] },",
    "des: 'LED1', name: 'Green', d: [163, 540, 'L'], n: [163, 497, 'L'] },")
rep("des: 'LED2', name: 'Red', d: [353, 540, 'L'], n: [353, 508, 'L'] },",
    "des: 'LED2', name: 'Red', d: [353, 540, 'L'], n: [353, 497, 'L'] },")
rep("{ dev: 'C100N', x: 300, y: 355, rot: 90, des: 'C12', name: '0.1uF', d: [312, 355, 'L'], n: [312, 345, 'L'] },",
    "{ dev: 'C100N', x: 310, y: 355, rot: 90, des: 'C12', name: '0.1uF', d: [322, 355, 'L'], n: [322, 345, 'L'] },")
rep("{ dev: 'R10K', x: 340, y: 265, rot: 270, des: 'R3', name: '10K', d: [352, 265, 'L'], n: [352, 255, 'L'] },",
    "{ dev: 'R10K', x: 345, y: 265, rot: 270, des: 'R3', name: '10K', d: [332, 265, 'R'], n: [332, 255, 'R'] },")
rep("{ dev: 'SW', x: 340, y: 190, rot: 0, des: 'SW1', name: 'RESET', d: [326, 204, 'L'], n: [326, 174, 'L'] },",
    "{ dev: 'SW', x: 345, y: 190, rot: 0, des: 'SW1', name: 'RESET', d: [331, 204, 'L'], n: [331, 174, 'L'] },")
rep("{ dev: 'HDR8', x: 555, y: 340, rot: 0, des: 'J1', name: 'D0-D7', d: [545, 388, 'L'], n: [545, 378, 'L'] },",
    "{ dev: 'HDR8', x: 575, y: 340, rot: 0, des: 'J1', name: 'D0-D7', d: [563, 404, 'L'], n: [563, 392, 'L'] },")
rep("{ dev: 'HDR6', x: 675, y: 340, rot: 0, des: 'J2', name: 'D8-D13', d: [665, 378, 'L'], n: [665, 368, 'L'] },",
    "{ dev: 'HDR6', x: 700, y: 340, rot: 0, des: 'J2', name: 'D8-D13', d: [688, 394, 'L'], n: [688, 382, 'L'] },")
rep("{ dev: 'HDR6', x: 790, y: 340, rot: 0, des: 'J3', name: 'A0-A5', d: [780, 378, 'L'], n: [780, 368, 'L'] },",
    "{ dev: 'HDR6', x: 825, y: 340, rot: 0, des: 'J3', name: 'A0-A5', d: [813, 394, 'L'], n: [813, 382, 'L'] },")
rep("{ dev: 'HDR8', x: 905, y: 340, rot: 0, des: 'J4', name: 'POWER', d: [895, 388, 'L'], n: [895, 378, 'L'] },",
    "{ dev: 'HDR8', x: 950, y: 340, rot: 0, des: 'J4', name: 'POWER', d: [938, 404, 'L'], n: [938, 392, 'L'] },")
rep("{ dev: 'HDR6', x: 1025, y: 340, rot: 0, des: 'J5', name: 'ICSP', d: [1015, 378, 'L'], n: [1015, 368, 'L'] },",
    "{ dev: 'HDR6', x: 1075, y: 340, rot: 0, des: 'J5', name: 'ICSP', d: [1063, 394, 'L'], n: [1063, 382, 'L'] },")

# ---------------- Box A wires ----------------
rep("seg(80, 705, 90, 705, true); seg(90, 705, 100, 705, true);",
    "seg(70, 705, 95, 705, true); seg(95, 705, 100, 705, true);")
rep("seg(200, 705, 240, 705, true); seg(240, 705, 265, 705, true); seg(265, 705, 280, 705, true); seg(280, 705, 295, 705, true);",
    "seg(200, 705, 235, 705, true); seg(235, 705, 265, 705, true); seg(265, 705, 280, 705, true); seg(280, 705, 295, 705, true);")
rep("seg(90, 665, 150, 665, false); seg(150, 665, 240, 665, false); seg(240, 665, 280, 665, false);",
    "seg(95, 665, 150, 665, false); seg(150, 665, 235, 665, false); seg(235, 665, 280, 665, false);")

# ---------------- Box B wires ----------------
rep("seg(540, 640, 600, 640, false);                                                            // crystal gnd rail",
    "seg(510, 640, 540, 640, false); seg(540, 640, 600, 640, false);                           // crystal gnd rail")
rep("seg(550, 640, 550, 625, false);                                                            // crystal gnd flag stub",
    "seg(520, 640, 520, 625, false);                                                            // crystal gnd flag stub")
rep("""seg(790, 655, 680, 655, true); seg(680, 655, 680, 630, true); seg(680, 630, 500, 630, true);
seg(520, 630, 520, 570, true);
seg(500, 630, 500, 650, true);
seg(790, 645, 690, 645, true); seg(690, 645, 680, 645, true);
seg(690, 645, 690, 595, true); seg(690, 595, 580, 595, true); seg(580, 595, 580, 570, true);""",
"""seg(790, 655, 675, 655, true);
seg(675, 655, 675, 590, true); seg(675, 590, 520, 590, true); seg(520, 590, 485, 590, true);
seg(520, 590, 520, 570, true);
seg(485, 590, 485, 650, true);
seg(790, 645, 690, 645, true); seg(690, 645, 675, 645, true);
seg(690, 645, 690, 575, true); seg(690, 575, 580, 575, true); seg(580, 575, 580, 570, true);""")

# ---------------- Box C wires ----------------
rep("seg(240, 375, 270, 375, true); seg(270, 375, 300, 375, true); seg(270, 375, 270, 395, true);",
    "seg(240, 375, 270, 375, true); seg(270, 375, 310, 375, true); seg(270, 375, 270, 395, true);")
rep("seg(300, 335, 300, 320, false);", "seg(310, 335, 310, 320, false);")
rep("seg(240, 345, 255, 345, false);  // DTR port", "seg(240, 345, 250, 345, false);  // DTR port")
rep("""seg(340, 305, 340, 285, true);
path([[370, 190], [370, 225], [340, 225], [340, 245]], false);
path([[380, 240], [370, 240], [370, 225]], false);
seg(380, 280, 380, 300, false);
seg(300, 225, 340, 225, false);
seg(310, 190, 285, 190, false);""",
"""seg(345, 305, 345, 285, true);
path([[375, 190], [375, 225], [345, 225], [345, 245]], false);
path([[380, 240], [375, 240], [375, 225]], false);
seg(380, 280, 380, 295, false);
seg(300, 225, 345, 225, false);
seg(315, 190, 285, 190, false);""")

# ---------------- Box D wires ----------------
rep("""for (let k = 0; k < 8; k++) seg(535, 375 - 10 * k, 500, 375 - 10 * k, false);   // J1
for (let k = 0; k < 6; k++) seg(655, 365 - 10 * k, 620, 365 - 10 * k, false);   // J2
for (let k = 0; k < 6; k++) seg(770, 365 - 10 * k, 735, 365 - 10 * k, false);   // J3
seg(885, 375, 850, 375, false); // J4.1 IOREF
seg(885, 365, 850, 365, false); // J4.2 NRST
seg(885, 355, 850, 355, true);  // J4.3 3V3
seg(885, 345, 850, 345, true);  // J4.4 5V
seg(885, 335, 850, 335, false); // J4.5 GND
seg(885, 325, 850, 325, false); // J4.6 GND
seg(885, 315, 850, 315, true);  // J4.7 VIN
seg(885, 305, 850, 305, false); // J4.8 NC
seg(1005, 365, 970, 365, false); // J5.1 D12
seg(1005, 355, 970, 355, true);  // J5.2 5V
seg(1005, 345, 970, 345, false); // J5.3 D13
seg(1005, 335, 970, 335, false); // J5.4 D11
seg(1005, 325, 970, 325, false); // J5.5 NRST
seg(1005, 315, 970, 315, false); // J5.6 GND""",
"""for (let k = 0; k < 8; k++) seg(555, 375 - 10 * k, 520, 375 - 10 * k, false);   // J1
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
seg(1055, 315, 1040, 315, false); seg(1040, 315, 1040, 290, false); // J5.6 GND""")

# ---------------- flags ----------------
rep("['Power', '5V', 500, 650], ['Ground', 'GND', 550, 625], ['Ground', 'GND', 700, 510],",
    "['Power', '5V', 485, 650], ['Ground', 'GND', 520, 625], ['Ground', 'GND', 700, 510],")
rep("['Ground', 'GND', 80, 265], ['Ground', 'GND', 120, 405], ['Ground', 'GND', 150, 185], ['Ground', 'GND', 300, 320],",
    "['Ground', 'GND', 80, 265], ['Ground', 'GND', 120, 405], ['Ground', 'GND', 150, 185], ['Ground', 'GND', 310, 320],")
rep("['Ground', 'GND', 285, 190], ['Power', '5V', 270, 395], ['Power', '5V', 340, 305],",
    "['Ground', 'GND', 285, 190], ['Power', '5V', 270, 395], ['Power', '5V', 345, 305],")
rep("FLAGS.push(['Ground', 'GND', 850, 335, 270], ['Ground', 'GND', 850, 325, 270], ['Ground', 'GND', 970, 315, 270]);",
    "FLAGS.push(['Ground', 'GND', 880, 290], ['Ground', 'GND', 1040, 290]);")

# ---------------- ports ----------------
a = s.index('const PORTS = [')
b = s.index('// Box B right ports')
new_ports = """const PORTS = [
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
"""
s = s[:a] + new_ports + s[b:]
io.open(dst, 'w', encoding='utf-8', newline='\n').write(s)
print('written', len(s))
