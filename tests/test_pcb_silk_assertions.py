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

if __name__=='__main__': unittest.main()