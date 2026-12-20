const assert = require('node:assert/strict');
const pfApi = require('./preflight.js');

// pass case: a small branching tree with a Power flag
{
  const pf = pfApi.createPreflight();
  const groups = [
    { key: 'VCC', net: 'VCC', segs: [[0, 0, 40, 0], [40, 0, 40, 20]] },
    { key: 'GND', net: 'GND', segs: [[0, 20, 20, 20], [20, 20, 20, 20]] },
  ];
  pf.assertWireGroups([groups[0]]);
  assert.equal(pf.errors.length, 0);
}

// grid / diagonal / zero / duplicate
{
  const pf = pfApi.createPreflight();
  pf.assertWireGroups([{ key: 'bad', net: 'N', segs: [[0, 0, 2, 0], [0, 0, 10, 10], [10, 10, 10, 10], [0, 0, 2, 0]] }]);
  const rules = pf.errors.map((e) => e.rule);
  assert(rules.includes('SEG_OFF_GRID'));
  assert(rules.includes('SEG_DIAGONAL'));
  assert(rules.includes('SEG_ZERO_LENGTH'));
  assert(rules.includes('SEG_DUPLICATE'));
}

// conflict / coincidence / flags / orientations
{
  const pf = pfApi.createPreflight();
  pf.assertWireConflicts([{ key: 'new', net: 'N', segs: [[0, 0, 30, 0]] }], [[10, 0, 20, 0]]);
  assert(pf.errors.some((e) => e.rule === 'WIRE_OVERLAP_EXISTING'));
  const pf2 = pfApi.createPreflight();
  pf2.assertCoincidence([{ x: 0, y: 0, label: 'p1' }, { x: 0, y: 0, label: 'p2' }], [{ x: 5, y: 5, text: 'A' }, { x: 5, y: 5, text: 'B' }]);
  assert.equal(pf2.errors.filter((e) => e.rule.endsWith('_COINCIDENT')).length, 2);
  const pf3 = pfApi.createPreflight();
  pf3.assertGridPoints([[0, 0], [3, 5]]);
  assert.equal(pf3.errors.length, 1);
  pf3.assertOrientations([{ des: 'C5', kind: 'cap', rot: 0 }, { des: 'R5', kind: 'resistor', rot: 90 }]);
  assert.equal(pf3.errors.length, 3);
  const pf4 = pfApi.createPreflight();
  pf4.assertSymbols([{ key: 'P', type: 'Power', x: 0, y: 0, rot: 0, net: 'VCC' }], [{ x: 0, y: 0 }], [{ x: 0, y: 0 }]);
  assert(pf4.errors.some((e) => e.rule === 'FLAG_PIN_COINCIDES_COMPONENT_PIN'));
  const pf5 = pfApi.createPreflight();
  pf5.assertColumn([{ x: 100, y: 0 }, { x: 100, y: 10 }], 10);
  assert.equal(pf5.errors.length, 0);
}

// ---------------------------------------------------------------------------
// L-077 additions — helper to collect rule codes
// ---------------------------------------------------------------------------
const rulesOf = (pf) => pf.errors.map((e) => e.rule);
const warnRulesOf = (pf) => pf.warnings.map((w) => w.rule);

// ⑩ netflag body direction vs incoming wire (Power rot0 body +y, Ground rot0 body -y, Ground rot180 +y)
{
  // Body-direction helper (world y grows upward; R_ccw rotations)
  assert.deepEqual(pfApi.flagBodyDir('Power', 0), [0, 1]);
  assert.deepEqual(pfApi.flagBodyDir('Power', 180), [0, -1]);
  assert.deepEqual(pfApi.flagBodyDir('Ground', 0), [0, -1]);
  assert.deepEqual(pfApi.flagBodyDir('Ground', 180), [0, 1]);
  assert.deepEqual(pfApi.flagBodyDir('Ground', 90), [1, 0]);

  const flags = [
    { key: 'P0', type: 'Power', net: 'VCC', x: 0, y: 0, rot: 0 },      // body +y
    { key: 'P180', type: 'Power', net: 'VCC', x: 100, y: 0, rot: 180 }, // body -y
    { key: 'G0', type: 'Ground', net: 'GND', x: 200, y: 0, rot: 0 },   // body -y
    { key: 'G180', type: 'Ground', net: 'GND', x: 300, y: 0, rot: 180 }, // body +y
  ];
  // good: wire approaches from the side opposite to the body
  const good = pfApi.createPreflight();
  good.assertFlagDirections(flags, [
    { key: 'wP0', net: 'VCC', segs: [[0, -20, 0, 0]] },       // from below -> Power rot0 OK
    { key: 'wP180', net: 'VCC', segs: [[100, 20, 100, 0]] },  // from above -> Power rot180 OK
    { key: 'wG0', net: 'GND', segs: [[200, 20, 200, 0]] },    // from above -> Ground rot0 OK
    { key: 'wG180', net: 'GND', segs: [[300, -20, 300, 0]] }, // from below -> Ground rot180 OK
  ]);
  assert.deepEqual(rulesOf(good), []);

  // negative: vertical wire on the body side -> FLAG_BODY_OVERLAPS_WIRE for each
  const bad = pfApi.createPreflight();
  bad.assertFlagDirections(flags, [
    { key: 'bP0', net: 'VCC', segs: [[0, 20, 0, 0]] },         // above, body +y -> bad
    { key: 'bP180', net: 'VCC', segs: [[100, -20, 100, 0]] },  // below, body -y -> bad
    { key: 'bG0', net: 'GND', segs: [[200, -20, 200, 0]] },    // below, body -y -> bad
    { key: 'bG180', net: 'GND', segs: [[300, 20, 300, 0]] },   // above, body +y -> bad
  ]);
  assert.equal(rulesOf(bad).filter((r) => r === 'FLAG_BODY_OVERLAPS_WIRE').length, 4, JSON.stringify(rulesOf(bad)));

  // horizontal incoming wire with vertical body (rot0/180) is NOT flagged
  const horiz = pfApi.createPreflight();
  horiz.assertFlagDirections(flags, [
    { key: 'hP0', net: 'VCC', segs: [[0, 0, -20, 0]] },
    { key: 'hP0b', net: 'VCC', segs: [[0, 0, 20, 0]] },
    { key: 'hG0', net: 'GND', segs: [[200, 0, 220, 0]] },
  ]);
  assert.deepEqual(rulesOf(horiz), []);

  // multi-segment group meeting the anchor: ANY segment entering the body half-plane is flagged
  const multi = pfApi.createPreflight();
  multi.assertFlagDirections([{ key: 'G0', type: 'Ground', net: 'GND', x: 200, y: 0, rot: 0 }], [
    { key: 'wm', net: 'GND', segs: [[200, 20, 200, 0], [200, 0, 180, 0], [200, 0, 200, -20]] },
  ]);
  assert.equal(rulesOf(multi).filter((r) => r === 'FLAG_BODY_OVERLAPS_WIRE').length, 1);
  assert.equal(multi.errors[0].detail.incomingFrom.y, -20);

  // rot90 rotates the body horizontally: Ground rot90 body +x; horizontal wire from +x overlaps, from -x is fine
  const rot90 = pfApi.createPreflight();
  rot90.assertFlagDirections([{ key: 'G90', type: 'Ground', net: 'GND', x: 200, y: 0, rot: 90 }], [
    { key: 'right', net: 'GND', segs: [[200, 0, 220, 0]] },
    { key: 'left', net: 'GND', segs: [[200, 0, 180, 0]] },
  ]);
  assert.equal(rulesOf(rot90).filter((r) => r === 'FLAG_BODY_OVERLAPS_WIRE').length, 1);
  assert.equal(rot90.errors[0].detail.wire, 'right');

  // backward compatibility: 3-argument assertSymbols keeps old behaviour (no direction check)
  const compat = pfApi.createPreflight();
  compat.assertSymbols([{ key: 'P0', type: 'Power', net: 'VCC', x: 0, y: 0, rot: 0 }], [{ x: 0, y: 0 }], []);
  assert.deepEqual(rulesOf(compat), []);
  // 4-argument assertSymbols enables the direction check
  const strict = pfApi.createPreflight();
  strict.assertSymbols([{ key: 'P0', type: 'Power', net: 'VCC', x: 0, y: 0, rot: 0 }], [{ x: 0, y: 0 }], [], [{ key: 'w', net: 'VCC', segs: [[0, 20, 0, 0]] }]);
  assert(rulesOf(strict).includes('FLAG_BODY_OVERLAPS_WIRE'));
}

// (b) a single wire segment may not directly connect two different pins of the same component
{
  const comps = [
    { ref: 'R1', worldPins: [{ n: '1', x: 0, y: 0 }, { n: '2', x: 20, y: 0 }] },
    { ref: 'R2', worldPins: [{ n: '1', x: 40, y: 0 }, { n: '2', x: 60, y: 0 }] },
  ];
  const bad = pfApi.createPreflight();
  bad.assertSameComponentPinSegments([{ key: 'w', net: 'N', segs: [[0, 0, 20, 0]] }], comps);
  assert(rulesOf(bad).includes('SAME_COMPONENT_PIN_SHORT'));
  assert.deepEqual(bad.errors[0].detail.pins, ['1', '2']);
  // reversed endpoint order is still a direct same-component pin segment
  const badRev = pfApi.createPreflight();
  badRev.assertSameComponentPinSegments([{ key: 'w', net: 'N', segs: [[20, 0, 0, 0]] }], comps);
  assert(rulesOf(badRev).includes('SAME_COMPONENT_PIN_SHORT'));
  // different components are fine (R1.2 -> R2.1)
  const ok = pfApi.createPreflight();
  ok.assertSameComponentPinSegments([{ key: 'w', net: 'N', segs: [[20, 0, 40, 0]] }], comps);
  assert.deepEqual(rulesOf(ok), []);
  // a bridge through an off-pin node uses two segments and is NOT a direct same-component pin segment
  const bridge = pfApi.createPreflight();
  bridge.assertSameComponentPinSegments([{ key: 'w', net: 'N', segs: [[0, 0, 10, 0], [10, 0, 20, 0]] }], comps);
  assert.deepEqual(rulesOf(bridge), []);
}

// (c) capacitor polarity from worldPins + nets (not rotation alone)
{
  const nets = [
    { name: '+5V', members: ['C1.1'] },
    { name: 'GND', members: ['C1.2'] },
  ];
  const okCap = pfApi.createPreflight();
  okCap.assertCapPolarity([
    { ref: 'C1', kind: 'cap', rotation: 270, worldPins: [{ n: '1', x: 100, y: 120 }, { n: '2', x: 100, y: 80 }] },
  ], nets);
  assert.deepEqual(rulesOf(okCap), []);

  // rot270 label but world pins reversed -> still caught (worldPins + nets decide)
  const badCap = pfApi.createPreflight();
  badCap.assertCapPolarity([
    { ref: 'C1', kind: 'cap', rotation: 270, worldPins: [{ n: '1', x: 100, y: 80 }, { n: '2', x: 100, y: 120 }] },
  ], nets);
  assert(rulesOf(badCap).includes('CAP_POLARITY_REVERSED'));

  // same network but a flat pin->net map also works
  const flat = pfApi.createPreflight();
  flat.assertCapPolarity([
    { ref: 'C1', kind: 'cap', rotation: 90, worldPins: [{ n: '1', x: 100, y: 80 }, { n: '2', x: 100, y: 120 }] },
  ], { 'C1.1': '+5V', 'C1.2': 'GND' });
  assert(rulesOf(flat).includes('CAP_POLARITY_REVERSED'));

  // horizontal world pins with a ground-class net -> CAP_NOT_VERTICAL (and same y is also reversed)
  const horiz = pfApi.createPreflight();
  horiz.assertCapPolarity([
    { ref: 'C2', kind: 'cap', rotation: 0, worldPins: [{ n: '1', x: 80, y: 120 }, { n: '2', x: 120, y: 120 }] },
  ], [{ name: '+3V3', members: ['C2.1'] }, { name: 'GND', members: ['C2.2'] }]);
  assert(rulesOf(horiz).includes('CAP_NOT_VERTICAL'));
  assert(rulesOf(horiz).includes('CAP_POLARITY_REVERSED'));

  // explicit groundNets can classify a non-GND-named rail; non-ground pin must still be above
  const custom = pfApi.createPreflight();
  custom.assertCapPolarity([
    { ref: 'C3', kind: 'cap', rotation: 270, worldPins: [{ n: '1', x: 50, y: 40 }, { n: '2', x: 50, y: 80 }] },
  ], [{ name: 'VCC', members: ['C3.1'] }, { name: 'VEE', members: ['C3.2'] }], ['VEE']);
  assert(rulesOf(custom).includes('CAP_POLARITY_REVERSED'));

  // both pins ground, or pin not in any net (e.g. NC) -> not a polarity violation
  const skip = pfApi.createPreflight();
  skip.assertCapPolarity([
    { ref: 'C4', kind: 'cap', rotation: 90, worldPins: [{ n: '1', x: 10, y: 20 }, { n: '2', x: 10, y: 60 }] },
    { ref: 'C5', kind: 'cap', rotation: 90, worldPins: [{ n: '1', x: 30, y: 20 }, { n: '2', x: 30, y: 60 }] },
    { ref: 'R9', kind: 'resistor', rotation: 90, worldPins: [{ n: '1', x: 50, y: 20 }, { n: '2', x: 50, y: 60 }] },
  ], [{ name: 'GND', members: ['C4.1', 'C4.2', 'C5.1', 'R9.1'] }, { name: 'SIG', members: ['R9.2'] }]);
  assert.deepEqual(rulesOf(skip), []);
}

// (d) internal-short metadata + explicit NC pins
{
  const sw = {
    ref: 'SW1', kind: 'switch',
    internalConnectedPins: [['1', '2'], ['3', '4']],
    worldPins: [{ n: '1', x: 0, y: 0 }, { n: '2', x: 10, y: 0 }, { n: '3', x: 0, y: 20 }, { n: '4', x: 10, y: 20 }],
  };
  const goodNets = [{ name: 'EN', members: ['SW1.1'] }, { name: 'GND', members: ['SW1.3'] }];
  const nc = ['SW1.2', 'SW1.4'];
  const ok = pfApi.createPreflight();
  ok.assertNcPins([sw], goodNets, nc, []);
  ok.assertInternalShortPins([sw], goodNets, nc, []);
  assert.deepEqual(rulesOf(ok), []);

  // two pins of the same internal group both in nets -> INTERNAL_SHORT_MULTIPLE_CONNECTED
  const twoInNet = pfApi.createPreflight();
  twoInNet.assertInternalShortPins([sw], [{ name: 'EN', members: ['SW1.1', 'SW1.2'] }, { name: 'GND', members: ['SW1.3'] }], ['SW1.4'], []);
  assert(rulesOf(twoInNet).includes('INTERNAL_SHORT_MULTIPLE_CONNECTED'));

  // remaining internal pin not in nets and not NC -> INTERNAL_SHORT_PIN_NOT_NC
  const notNc = pfApi.createPreflight();
  notNc.assertInternalShortPins([sw], goodNets, ['SW1.2'], []);
  assert(rulesOf(notNc).includes('INTERNAL_SHORT_PIN_NOT_NC'));
  assert(notNc.errors.some((e) => e.rule === 'INTERNAL_SHORT_PIN_NOT_NC' && e.detail.pin === 'SW1.4'));

  // NC pin also listed in nets -> NC_PIN_IN_NET
  const ncInNet = pfApi.createPreflight();
  ncInNet.assertNcPins([sw], [{ name: 'GND', members: ['SW1.4'] }], ['SW1.4'], []);
  assert(rulesOf(ncInNet).includes('NC_PIN_IN_NET'));

  // NC pin touched by a wire endpoint -> NC_PIN_ON_WIRE
  const ncWire = pfApi.createPreflight();
  ncWire.assertNcPins([sw], goodNets, nc, [{ key: 'w', net: 'EN', segs: [[10, 0, 10, 20]] }]);
  assert(rulesOf(ncWire).includes('NC_PIN_ON_WIRE'));

  // a single wire group touching both SW1.1 and SW1.2 (same internal group) -> INTERNAL_SHORT_SAME_WIRE_GROUP
  const sameWire = pfApi.createPreflight();
  sameWire.assertInternalShortPins([sw], goodNets, nc, [{ key: 'w', net: 'EN', segs: [[0, 0, 10, 0]] }]);
  assert(rulesOf(sameWire).includes('INTERNAL_SHORT_SAME_WIRE_GROUP'));

  // unknown / duplicate NC entries
  const badNc = pfApi.createPreflight();
  badNc.assertNcPins([sw], goodNets, ['SW1.9', 'SW1.2', 'SW1.2'], []);
  assert(rulesOf(badNc).includes('NC_UNKNOWN_PIN'));
  assert(rulesOf(badNc).includes('NC_PIN_DUPLICATE'));
}

// (e) single pin + single netflag: dogleg error, short stub error, multi-pin multi-segment note warning
{
  const comps = [
    { ref: 'R1', worldPins: [{ n: '1', x: 0, y: 20 }, { n: '2', x: 0, y: 40 }] },
    { ref: 'R2', worldPins: [{ n: '1', x: 100, y: 20 }, { n: '2', x: 100, y: 40 }] },
    { ref: 'R3', worldPins: [{ n: '1', x: 200, y: 20 }] },
    { ref: 'R4', worldPins: [{ n: '1', x: 300, y: 20 }] },
  ];
  const flags = [
    { key: 'f_p', type: 'Power', net: 'VCC', x: 0, y: 0, rot: 180 },
    { key: 'f_short', type: 'Power', net: 'VCC', x: 100, y: 10, rot: 180 },
    { key: 'f_bent', type: 'Power', net: 'VCC', x: 220, y: 0, rot: 180 },
    { key: 'f_multi', type: 'Power', net: 'VCC', x: 320, y: 0, rot: 0 },
  ];
  // straight single segment from pin (0,20) down to flag (0,0), length 20 -> OK
  const ok = pfApi.createPreflight();
  ok.assertFlagStubs([flags[0]], [{ key: 'w_ok', net: 'VCC', segs: [[0, 20, 0, 0]] }], comps);
  assert.deepEqual(rulesOf(ok), []);
  // short 10-unit stub -> FLAG_STUB_TOO_SHORT
  const shortStub = pfApi.createPreflight();
  shortStub.assertFlagStubs([flags[1]], [{ key: 'w_short', net: 'VCC', segs: [[100, 20, 100, 10]] }], comps);
  assert(rulesOf(shortStub).includes('FLAG_STUB_TOO_SHORT'));
  // bent single pin + single flag -> FLAG_UNNECESSARY_DOGLEG (error)
  const dogleg = pfApi.createPreflight();
  dogleg.assertFlagStubs([flags[2]], [{ key: 'w_bent', net: 'VCC', segs: [[200, 20, 200, 10], [200, 10, 220, 10], [220, 10, 220, 0]] }], comps);
  assert(rulesOf(dogleg).includes('FLAG_UNNECESSARY_DOGLEG'));
  // even a note cannot excuse a single-pin/single-flag dogleg
  const doglegNote = pfApi.createPreflight();
  doglegNote.assertFlagStubs([flags[2]], [{ key: 'w_bent', net: 'VCC', note: '避障: 器件本体', segs: [[200, 20, 200, 10], [200, 10, 220, 10], [220, 10, 220, 0]] }], comps);
  assert(rulesOf(doglegNote).includes('FLAG_UNNECESSARY_DOGLEG'));
  // multi-pin tree with multiple segments: missing note -> warning DOGLEG_NOTE_MISSING (not an error)
  // connected multi-pin tree: R3.1(200,20) + R4.1(300,20) -> (320,20) -> flag(320,0)
  const multiTree = { key: 'w_multi', net: 'VCC', segs: [[200, 20, 300, 20], [300, 20, 320, 20], [320, 20, 320, 0]] };
  const warnMissing = pfApi.createPreflight();
  warnMissing.assertFlagStubs([flags[3]], [multiTree], comps);
  assert.deepEqual(rulesOf(warnMissing), []);
  assert(warnRulesOf(warnMissing).includes('DOGLEG_NOTE_MISSING'));
  const warnWeak = pfApi.createPreflight();
  warnWeak.assertFlagStubs([flags[3]], [{ ...multiTree, note: '对齐' }], comps);
  assert.deepEqual(rulesOf(warnWeak), []);
  assert(warnRulesOf(warnWeak).includes('DOGLEG_NOTE_WEAK'));
  const noted = pfApi.createPreflight();
  noted.assertFlagStubs([flags[3]], [{ ...multiTree, note: 'rule15-①: multi-pin same-net tree' }], comps);
  assert.deepEqual(rulesOf(noted), []);
  assert.deepEqual(warnRulesOf(noted), []);
}

// ---------------------------------------------------------------------------
// L-079 additions — ⑯ label clearance / ⑰ cap GND row centering /
//                   ⑱ decoupling cap side / ⑲ internal-short representative proximity
// ---------------------------------------------------------------------------
{
  // ⑯ label text box (default font 10, width 4.6/char, anchor left-bottom; rot 0 only)
  const ledFixture = [
    { ref: 'R6', kind: 'resistor', worldPins: [{ n: '1', x: 220, y: 560 }, { n: '2', x: 260, y: 560 }] },
    { ref: 'LED2', kind: 'led', worldPins: [{ n: '1', x: 320, y: 560 }, { n: '2', x: 360, y: 560 }] },
  ];
  // good: label at the far end of the 40-unit stub, clear of both parts
  const clear = pfApi.createPreflight();
  clear.assertLabelClearance([{ net: 'IO3', x: 160, y: 560 }], ledFixture);
  assert.deepEqual(rulesOf(clear), []);
  // bad: LED_USER at wire midpoint (290,560): 8 chars * 4.6 = 36.8 wide -> reaches x=326.8, covers LED2.1 (320,560)
  const covering = pfApi.createPreflight();
  covering.assertLabelClearance([{ net: 'LED_USER', x: 290, y: 560 }], ledFixture);
  assert(rulesOf(covering).includes('LABEL_TEXT_OVERLAPS_PIN'), JSON.stringify(rulesOf(covering)));
  assert(rulesOf(covering).includes('LABEL_TEXT_OVERLAPS_COMPONENT'), JSON.stringify(rulesOf(covering)));
  assert.equal(covering.errors.find((e) => e.rule === 'LABEL_TEXT_OVERLAPS_PIN').detail.pin, 'LED2.1');
  // two labels whose boxes overlap -> LABEL_TEXT_OVERLAPS_LABEL
  const twoLabels = pfApi.createPreflight();
  twoLabels.assertLabelClearance([{ net: 'AAAA', x: 0, y: 0 }, { net: 'BBBB', x: 10, y: 5 }], []);
  assert(rulesOf(twoLabels).includes('LABEL_TEXT_OVERLAPS_LABEL'));
  // labels stacked exactly 10 apart (same column) only touch at the box border -> no error
  const stacked = pfApi.createPreflight();
  stacked.assertLabelClearance([{ net: 'AA', x: 0, y: 0 }, { net: 'BB', x: 0, y: 10 }], []);
  assert.deepEqual(rulesOf(stacked), []);
  // rotated labels are not modelled (pixel/render check instead) -> skipped, no crash
  const rot = pfApi.createPreflight();
  rot.assertLabelClearance([{ net: 'LED_USER', x: 290, y: 560, rot: 90 }], ledFixture);
  assert.deepEqual(rulesOf(rot), []);
}

{
  // ⑰ capacitor ground row: flag must be at the horizontal midpoint, all node segments on that row
  const caps = [
    { ref: 'C1', kind: 'cap', worldPins: [{ n: '1', x: 220, y: 590 }, { n: '2', x: 220, y: 550 }] },
    { ref: 'C3', kind: 'cap', worldPins: [{ n: '1', x: 260, y: 590 }, { n: '2', x: 260, y: 550 }] },
    { ref: 'C2', kind: 'cap', worldPins: [{ n: '1', x: 600, y: 600 }, { n: '2', x: 600, y: 560 }] },
    { ref: 'C4', kind: 'cap', worldPins: [{ n: '1', x: 640, y: 600 }, { n: '2', x: 640, y: 560 }] },
    { ref: 'C7', kind: 'cap', worldPins: [{ n: '1', x: 380, y: 510 }, { n: '2', x: 380, y: 470 }] },
  ];
  // good: C1/C3 row split at the midpoint (240,550) where Ground sits
  const goodRow = pfApi.createPreflight();
  goodRow.assertCapGroundRow(
    [{ key: 'f_in_gnd', type: 'Ground', net: 'GND', x: 240, y: 550, rot: 0 }],
    [{ key: 'g_in_gnd', net: 'GND', segs: [[220, 550, 240, 550], [240, 550, 260, 550]] }], caps);
  assert.deepEqual(rulesOf(goodRow), []);
  // bad: flag at the left end (190,550) -> not centered
  const sideFlag = pfApi.createPreflight();
  sideFlag.assertCapGroundRow(
    [{ key: 'f_in_gnd', type: 'Ground', net: 'GND', x: 190, y: 550, rot: 0 }],
    [{ key: 'g_in_gnd', net: 'GND', segs: [[220, 550, 260, 550], [220, 550, 190, 550]] }], caps);
  assert(rulesOf(sideFlag).includes('CAP_GND_FLAG_NOT_CENTERED'), JSON.stringify(rulesOf(sideFlag)));
  assert.equal(sideFlag.errors.find((e) => e.rule === 'CAP_GND_FLAG_NOT_CENTERED').detail.expected.x, 240);
  // bad: output pair with a detour down/right to the flag -> both dogleg & not centered
  const detour = pfApi.createPreflight();
  detour.assertCapGroundRow(
    [{ key: 'f_out_gnd', type: 'Ground', net: 'GND', x: 740, y: 530, rot: 0 }],
    [{ key: 'g_out_gnd', net: 'GND', segs: [[600, 560, 640, 560], [640, 560, 700, 560], [700, 560, 700, 530], [700, 530, 740, 530]] }], caps);
  assert(rulesOf(detour).includes('CAP_GND_NODE_DOGLEG'), JSON.stringify(rulesOf(detour)));
  assert(rulesOf(detour).includes('CAP_GND_FLAG_NOT_CENTERED'));
  // single capacitor to its own ground flag is not a shared row -> no error
  const single = pfApi.createPreflight();
  single.assertCapGroundRow(
    [{ key: 'f_c7_gnd', type: 'Ground', net: 'GND', x: 380, y: 450, rot: 0 }],
    [{ key: 'g_c7_gnd', net: 'GND', segs: [[380, 470, 380, 450]] }], caps);
  assert.deepEqual(rulesOf(single), []);
}

{
  // ⑱ decoupling cap side: the cap must sit on the side of the chip where its power pin is
  const chipU2 = { ref: 'U2', worldPins: [{ n: '1', x: 370, y: 610 }, { n: '2', x: 370, y: 600 }, { n: '3', x: 370, y: 590 }, { n: '4', x: 480, y: 600 }] };
  const capRight = { ref: 'C2', kind: 'cap', x: 600, y: 580, worldPins: [{ n: '1', x: 600, y: 600 }, { n: '2', x: 600, y: 560 }] };
  const capRightNets = [{ name: '+3V3', members: ['U2.2', 'U2.4', 'C2.1'] }, { name: 'GND', members: ['C2.2'] }];
  const pwrFlags = [{ type: 'Power', net: '+3V3' }];
  const okSide = pfApi.createPreflight();
  okSide.assertDecouplingCapSide([chipU2, capRight], capRightNets, pwrFlags);
  assert.deepEqual(rulesOf(okSide), []);
  // L-079 real case: U1.1 (+3V3) is on the left edge; C5 hangs below U1 -> wrong side
  const chipU1 = { ref: 'U1', worldPins: [{ n: '1', x: 280, y: 285 }, { n: '2', x: 280, y: 275 }, { n: '9', x: 280, y: 205 }, { n: '19', x: 360, y: 295 }] };
  const capBelow = { ref: 'C5', kind: 'cap', x: 300, y: 120, worldPins: [{ n: '1', x: 300, y: 140 }, { n: '2', x: 300, y: 100 }] };
  const u1Nets = [{ name: '+3V3', members: ['U1.1', 'C5.1'] }, { name: 'GND', members: ['U1.9', 'C5.2'] }];
  const wrongSide = pfApi.createPreflight();
  wrongSide.assertDecouplingCapSide([chipU1, capBelow], u1Nets, pwrFlags);
  assert(rulesOf(wrongSide).includes('DECOUPLING_CAP_WRONG_SIDE'), JSON.stringify(rulesOf(wrongSide)));
  assert.deepEqual(wrongSide.errors[0].detail.requiredSides, ['left']);
  // same cap moved to the left of U1 -> passes
  const capLeft = { ref: 'C5', kind: 'cap', x: 220, y: 265, worldPins: [{ n: '1', x: 220, y: 285 }, { n: '2', x: 220, y: 245 }] };
  const leftOk = pfApi.createPreflight();
  leftOk.assertDecouplingCapSide([chipU1, capLeft], [{ name: '+3V3', members: ['U1.1', 'C5.1'] }, { name: 'GND', members: ['C5.2'] }], pwrFlags);
  assert.deepEqual(rulesOf(leftOk), []);
}

{
  // ⑲ internal-short representative must be the pin nearest to the rest of its net
  const sw1 = {
    ref: 'SW1', kind: '', internalConnectedPins: [['1', '2'], ['3', '4']],
    worldPins: [{ n: '1', x: 120, y: 590 }, { n: '2', x: 160, y: 590 }, { n: '3', x: 120, y: 560 }, { n: '4', x: 160, y: 560 }],
  };
  const r7 = { ref: 'R7', worldPins: [{ n: '2', x: 300, y: 520 }] };
  const c7 = { ref: 'C7', worldPins: [{ n: '1', x: 380, y: 510 }, { n: '2', x: 470, y: 470 }] };
  const sw2 = {
    ref: 'SW2', internalConnectedPins: [['1', '2'], ['3', '4']],
    worldPins: [{ n: '1', x: 120, y: 690 }, { n: '2', x: 160, y: 690 }, { n: '3', x: 120, y: 660 }, { n: '4', x: 160, y: 660 }],
  };
  // connected pin 1 (far from R7/C7 centroid) while pin 2 is nearer -> error
  const wrongRep = pfApi.createPreflight();
  wrongRep.assertInternalShortRepresentative(
    [sw1, r7, c7, sw2],
    [{ name: 'EN', members: ['SW1.1', 'R7.2', 'C7.1'] }, { name: 'GND', members: ['SW1.3', 'C7.2', 'SW2.3'] }]);
  const repRules = rulesOf(wrongRep);
  assert(repRules.includes('INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST'), JSON.stringify(repRules));
  assert.equal(wrongRep.errors.find((e) => e.rule === 'INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST').detail.connected, 'SW1.1');
  assert.equal(wrongRep.errors.filter((e) => e.rule === 'INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST').length, 3, 'SW1.1 (EN), SW1.3 (GND) and SW2.3 (GND) are left-side pins far from rest-of-net centroid');
  // connected pins 2 / 4 (right-side pins, facing rest of net) -> passes
  const rightRep = pfApi.createPreflight();
  rightRep.assertInternalShortRepresentative(
    [sw1, r7, c7, sw2],
    [{ name: 'EN', members: ['SW1.2', 'R7.2', 'C7.1'] }, { name: 'GND', members: ['SW1.4', 'C7.2', 'SW2.4'] }]);
  assert.deepEqual(rulesOf(rightRep), []);
}

{
  // ⑳ component Designator/Name must inherit default font (fontSize null); wire NET attrs ignored
  const ok = pfApi.createPreflight();
  ok.assertDefaultFont([
    { primitiveId: 'a1', key: 'Designator', value: 'C1', fontSize: null },
    { primitiveId: 'a2', key: 'Name', value: '={Value}', fontSize: null },
    { primitiveId: 'a3', key: 'NET', value: 'GND', fontSize: null },
  ]);
  assert.deepEqual(rulesOf(ok), []);
  const bad = pfApi.createPreflight();
  bad.assertDefaultFont([{ primitiveId: 'a4', key: 'Designator', value: 'C1', fontSize: 6.75 }]);
  assert(rulesOf(bad).includes('ATTR_FONT_NOT_DEFAULT'));
  assert.equal(bad.errors[0].detail.fontSize, 6.75);
  const badName = pfApi.createPreflight();
  badName.assertDefaultFont([{ primitiveId: 'a5', key: 'Name', value: '={Value}', fontSize: 6.75 }], { scope: 'KEEP' });
  assert.equal(badName.errors[0].detail.scope, 'KEEP');
}

{
  // ㉑ sibling switch nets: approach side must face rest of net and label sides must agree
  const comps = [
    { ref: 'SW1', internalConnectedPins: [['1', '2'], ['3', '4']], worldPins: [{ n: '1', x: 120, y: 590 }, { n: '2', x: 160, y: 590 }, { n: '3', x: 120, y: 560 }, { n: '4', x: 160, y: 560 }] },
    { ref: 'SW2', internalConnectedPins: [['1', '2'], ['3', '4']], worldPins: [{ n: '1', x: 120, y: 690 }, { n: '2', x: 160, y: 690 }, { n: '3', x: 120, y: 660 }, { n: '4', x: 160, y: 660 }] },
    { ref: 'R7', worldPins: [{ n: '2', x: 300, y: 520 }] },
    { ref: 'C7', worldPins: [{ n: '1', x: 380, y: 510 }] },
    { ref: 'R10', worldPins: [{ n: '2', x: 300, y: 640 }] },
  ];
  const nets = [{ name: 'EN', members: ['SW1.1', 'R7.2', 'C7.1'] }, { name: 'IO9', members: ['SW2.1', 'R10.2'] }];
  const badGroups = [
    { key: 'g_en', net: 'EN', segs: [[300, 520, 330, 520], [330, 520, 380, 520], [330, 520, 330, 610], [330, 610, 100, 610], [100, 610, 100, 590], [100, 590, 120, 590]] },
    { key: 'g_io9_boot', net: 'IO9', segs: [[300, 640, 330, 640], [330, 640, 360, 640], [330, 640, 330, 710], [330, 710, 100, 710], [100, 710, 100, 690], [100, 690, 120, 690]] },
  ];
  const badLabels = [{ net: 'EN', wire: 'g_en', x: 310, y: 510 }, { net: 'IO9', wire: 'g_io9_boot', x: 360, y: 640 }];
  const bad = pfApi.createPreflight();
  bad.assertSwitchNetStyle(badGroups, badLabels, comps, nets);
  const badRules = rulesOf(bad);
  assert(badRules.includes('SWITCH_NET_APPROACH_AGAINST_NET'), JSON.stringify(badRules));
  assert(badRules.includes('SWITCH_NET_LABEL_SIDE_INCONSISTENT'), JSON.stringify(badRules));

  const goodComps = JSON.parse(JSON.stringify(comps));
  const goodNets = [{ name: 'EN', members: ['SW1.2', 'R7.2', 'C7.1'] }, { name: 'IO9', members: ['SW2.2', 'R10.2'] }];
  const goodGroups = [
    { key: 'g_en', net: 'EN', segs: [[300, 520, 330, 520], [330, 520, 380, 520], [330, 520, 330, 590], [330, 590, 160, 590]] },
    { key: 'g_io9_boot', net: 'IO9', segs: [[300, 640, 330, 640], [330, 640, 360, 640], [330, 640, 330, 690], [330, 690, 160, 690]] },
  ];
  const goodLabels = [{ net: 'EN', wire: 'g_en', x: 380, y: 520 }, { net: 'IO9', wire: 'g_io9_boot', x: 360, y: 640 }];
  const good = pfApi.createPreflight();
  good.assertSwitchNetStyle(goodGroups, goodLabels, goodComps, goodNets);
  assert.deepEqual(rulesOf(good), []);
}

console.log('preflight.test.cjs: PASS');
