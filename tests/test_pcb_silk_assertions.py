import importlib.util, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('t',ROOT/'tests/test_pcb_layout_quality_audit.py')
t=importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
mod=t.mod

class Silk15AssertionTest(unittest.TestCase):
    def setUp(self):
        self.geo,self.snap,self.plan,self.spec,self.fpr=t.good_fixture()
        self.spec['silk'].update({'maxFontMm':2.2,'alignmentTolMm':0.12,'interactionComponents':['J6'],'classification':{
            'reference':{'directionDeg':0,'fontSizeMm':1.0,'alignmentTolMm':0.12},
            'user':{'side':'top','directionDeg':0,'classes':{'pin':{'fontSizeMm':1.0}},
                    'entries':[{'ref':'J6','pin':'1','text':'D12','cls':'pin'},{'ref':'J6','pin':'2','text':'GND','cls':'pin'}]}}})
    def codes(self):
        r=mod.audit(self.geo,self.snap,self.plan,self.spec,self.fpr)
        return r,{e['code'] for e in r['errors']}
    def test_reference_must_center_or_align(self):
        r,c=self.codes(); self.assertEqual(r['errors'],[])
        next(s for s in self.snap['strings'] if s['id']=='s_J2')['x']=18.9
        r,c=self.codes(); self.assertIn('LQ15_REFERENCE_SILK_NOT_ALIGNED_OR_CENTERED',c)
    def test_user_silk_direction_font_missing(self):
        r,c=self.codes(); self.assertEqual(r['errors'],[])
        d12=next(s for s in self.snap['strings'] if s['text']=='D12')
        d12['rotation']=90; d12['fontSize']=0.8
        r,c=self.codes(); self.assertIn('LQ15_USER_SILK_DIRECTION_INCONSISTENT',c); self.assertIn('LQ15_USER_SILK_FONT_SIZE_MISMATCH',c)
        self.snap['strings']=[s for s in self.snap['strings'] if s['text']!='GND']
        r,c=self.codes(); self.assertIn('LQ15_USER_SILK_MISSING',c)
    def test_font_ceiling_and_footprint_silk_overlap(self):
        next(s for s in self.snap['strings'] if s['id']=='s_J1')['fontSize']=2.5
        r,c=self.codes(); self.assertIn('LQ15_SILK_FONT_ABOVE_MAX',c)
        self.setUp()
        self.fpr['silkSegments']=[{'ref':'U1','prim':'e1','w':0.2,'a':[19.5,21.5],'b':[20.5,21.5]}]
        r,c=self.codes(); self.assertIn('LQ15_SILK_TEXT_OVERLAPS_FOOTPRINT_SILK',c)
    def test_interaction_component_coverage_and_unclassified(self):
        self.spec['silk']['interactionComponents'].append('U1')
        r,c=self.codes(); self.assertIn('LQ15_INTERACTION_COMPONENT_NO_USER_SILK',c)
        self.setUp()
        self.snap['strings'].append({'id':'x','layer':3,'text':'HELLO','x':50,'y':20,'fontSize':1.0,'alignMode':5,'rotation':0})
        r,c=self.codes(); self.assertIn('LQ15_SILK_STRING_UNCLASSIFIED',c)
    def test_mixed_pin_count_header_row_alignment(self):
        for p in self.snap['components']['J6']['pads']: p['y']+=0.30; p['bbox'][1]+=0.30; p['bbox'][3]+=0.30
        self.spec['alignmentGroups'].append({'id':'top_row_mixed','refs':['J2','J6'],'axis':'y','toleranceMm':0.05})
        r,c=self.codes(); self.assertIn('LQ08_ALIGNMENT_GROUP_MISALIGNED',c)
        self.assertNotIn('LQ11_HEADER_GROUP_NOT_EQUIVALENT',c)

    def _with_bottom_testpoint(self):
        """Add a bottom TP1 whose reference is explicitly allowed on Top.

        TP1 pad: bottom SMD layer 2, 2.0x1.0 mm at (20,2).  Its user label is
        bottom layer 4.  The top reference sits at y=40 = H - 2 (mirrored), so
        the existing LQ15 backside-projection check can validate it.
        """
        tp_pad = {'n': '1', 'net': '+5V', 'x': 20.0, 'y': 2.0, 'w': 2.0, 'h': 1.0,
                  'layer': 2, 'hole': None, 'bbox': [19.0, 1.5, 21.0, 2.5]}
        self.snap['components']['TP1'] = {'id': 'TP1', 'x': 20.0, 'y': 2.0, 'rot': 0, 'layer': 2, 'pads': [tp_pad]}
        self.plan['components'].append({'ref': 'TP1', 'placementOrder': len(self.plan['components']) + 1,
                                        'priorityClass': 'indicator'})
        self.spec['silk']['interactionComponents'].append('TP1')
        self.spec['silk']['classification']['reference']['backsideAllowedRefs'] = ['TP1']
        self.spec['silk']['classification']['user']['classes']['test_point'] = {
            'fontSizeMm': 1.0, 'side': 'bottom', 'directionDeg': 0}
        self.spec['silk']['classification']['user']['entries'].append(
            {'ref': 'TP1', 'text': '+5V', 'cls': 'test_point'})
        self.snap['strings'].append(
            {'id': 'ref_TP1', 'layer': 3, 'text': 'TP1', 'x': 20.0, 'y': 40.0,
             'fontSize': 1.0, 'alignMode': 5, 'rotation': 0})
        self.snap['strings'].append(
            {'id': 'usr_TP1', 'layer': 4, 'text': '+5V', 'x': 20.0, 'y': 4.0,
             'fontSize': 1.0, 'alignMode': 5, 'rotation': 0})

    def test_bottom_user_group_and_named_backside_reference(self):
        self._with_bottom_testpoint()
        r, c = self.codes()
        self.assertEqual(r['errors'], [], r['errors'])

    def test_bottom_smd_pad_is_an_exposed_pad_for_bottom_silk(self):
        self._with_bottom_testpoint()
        next(s for s in self.snap['strings'] if s['id'] == 'usr_TP1')['y'] = 2.0
        r, c = self.codes()
        self.assertIn('LQ04_BOARD_SILK_TEXT_OVERLAPS_PAD', c)
        hit = next(e for e in r['errors'] if e['code'] == 'LQ04_BOARD_SILK_TEXT_OVERLAPS_PAD')
        self.assertEqual(hit['detail']['padRef'], 'TP1')
        self.assertEqual(hit['detail']['layer'], 4)

    def test_lq16_board_silk_outside_board_npth_and_edge_margin(self):
        # outside board
        j1 = next(s for s in self.snap['strings'] if s['id'] == 's_J1')
        j1['x'] = 57.8
        r, c = self.codes()
        self.assertIn('LQ16_BOARD_SILK_OUTSIDE_BOARD', c)
        # NPTH hole at the text bbox center
        self.setUp()
        self.snap['holes'] = [{'id': 'HX', 'x': 4.0, 'y': 22.5, 'diameter': 0.5}]
        r, c = self.codes()
        self.assertIn('LQ16_BOARD_SILK_OVER_NPTH_HOLE', c)
        e = next(x for x in r['errors'] if x['code'] == 'LQ16_BOARD_SILK_OVER_NPTH_HOLE')
        self.assertEqual(e['detail']['hole'], 'HX')
        # opt-in edge margin
        self.setUp()
        self.spec['silk']['clearance'] = {'minBoardMarginMm': 5.0}
        r, c = self.codes()
        self.assertIn('LQ16_BOARD_SILK_TOO_CLOSE_TO_BOARD_EDGE', c)

    def test_lq16_via_and_body_are_advisory_then_strict(self):
        # via under J1 reference text
        self.geo['vias'].append({'net': 'GND', 'x': 4.0, 'y': 22.5, 'dia': 0.5, 'hole': 0.3})
        r, c = self.codes()
        self.assertTrue(r['ok'])
        self.assertNotIn('LQ16_BOARD_SILK_OVER_VIA', c)
        self.assertTrue(any(w['code'] == 'LQ16_BOARD_SILK_OVER_VIA' for w in r['warnings']))
        self.spec['silk']['clearance'] = {'forbidViaOverlap': True}
        r, c = self.codes()
        self.assertIn('LQ16_BOARD_SILK_OVER_VIA', c)
        self.assertFalse(r['ok'])
        # a foreign component pin-hull covering the string
        self.setUp()
        pad = {'n': '1', 'net': '', 'x': 4.0, 'y': 22.5, 'w': 2.0, 'h': 2.0, 'layer': 1, 'hole': None,
               'bbox': [3.0, 21.5, 5.0, 23.5]}
        self.snap['components']['U9'] = {'id': 'U9', 'x': 4.0, 'y': 22.5, 'rot': 0, 'layer': 1, 'pads': [pad]}
        r, c = self.codes()
        self.assertTrue(any(w['code'] == 'LQ16_BOARD_SILK_INSIDE_COMPONENT_BODY' for w in r['warnings']))
        self.spec['silk']['clearance'] = {'forbidComponentBodyOverlap': True}
        r, c = self.codes()
        self.assertIn('LQ16_BOARD_SILK_INSIDE_COMPONENT_BODY', c)

if __name__=='__main__': unittest.main()
