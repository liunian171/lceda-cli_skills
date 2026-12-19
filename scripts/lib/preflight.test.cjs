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

console.log('preflight.test.cjs: PASS');
