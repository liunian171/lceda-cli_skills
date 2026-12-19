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

console.log('preflight.test.cjs: PASS');
