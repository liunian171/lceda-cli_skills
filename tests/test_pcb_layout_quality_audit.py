import copy, importlib.util, json, unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
specmod=importlib.util.spec_from_file_location("pcb_layout_quality_audit",ROOT/"scripts/audit/pcb-layout-quality-audit.py")
mod=importlib.util.module_from_spec(specmod); specmod.loader.exec_module(mod)


def comp(ref,cx,cy,pads):
    return {"id":ref,"x":cx,"y":cy,"rot":0,"layer":1,"pads":pads}


def pad(n,net,cx,cy,w=1.0,h=1.0,layer=1):
    return {"n":n,"net":net,"x":cx,"y":cy,"w":w,"h":h,"layer":layer,"hole":None,"bbox":[cx-w/2,cy-h/2,cx+w/2,cy+h/2]}


def refstr(ref,cx,cy):
    return {"id":"s_"+ref,"layer":3,"text":ref,"x":cx,"y":cy,"fontSize":1.0,"alignMode":5,"rotation":0}


def good_fixture():
    comps={}
    # J2/J4 are equivalent 2-pin headers in this synthetic fixture, both centered at x=18.
    j2pads=[pad("1","",17.27,30),pad("2","",18.73,30)]
    j4pads=[pad("1","",17.27,8),pad("2","",18.73,8)]
    j6pads=[pad("1","D12",39.73,30),pad("2","",42.27,30)]
    comps["J1"]=comp("J1",4,21,[pad("1","",4,21)])
    comps["J2"]=comp("J2",18,30,j2pads)
    comps["J4"]=comp("J4",18,8,j4pads)
    comps["J6"]=comp("J6",41,30,j6pads)
    comps["U1"]=comp("U1",20,20,[pad("1","GND",20,20)])
    comps["R3"]=comp("R3",9.5,20,[pad("1","",9.5,20)])
    comps["R4"]=comp("R4",9.5,18,[pad("1","",9.5,18)])
    comps["C10"]=comp("C10",9.5,16,[pad("1","",9.5,16)])
    strings=[]
    for ref,c in comps.items():
        cx,cy=mod.comp_center(c)
        if ref in ("R3","R4","C10"):
            strings.append(refstr(ref,cx-3.0,cy))
        else:
            strings.append(refstr(ref,cx,cy+1.5 if ref!="J6" else cy+3.5))
    strings += [
        {"id":"lbl_D12","layer":3,"text":"D12","x":39.73,"y":31.7,"fontSize":1.0,"alignMode":5,"rotation":0},
        {"id":"lbl_GND","layer":3,"text":"GND","x":42.27,"y":31.7,"fontSize":1.0,"alignMode":5,"rotation":0},
    ]
    snap={"components":comps,"strings":strings}
    geo={"lines":[{"net":"GND","layer":1,"x1":20,"y1":20,"x2":22.5,"y2":20,"w":0.3}],
         "vias":[{"net":"GND","x":22.5,"y":20,"dia":0.6,"hole":0.3}]}
    order=[("J1","mechanical_io"),("J6","mechanical_io"),("J2","mechanical_io"),("J4","mechanical_io"),("U1","core_mcu"),("R3","indicator"),("R4","indicator"),("C10","indicator")]
    plan={"board":{"width":58.0,"height":42.0},
          "holes":[{"id":"H1","x":3.2,"y":3.2},{"id":"H2","x":54.8,"y":3.2},{"id":"H3","x":3.2,"y":38.8},{"id":"H4","x":54.8,"y":38.8}],
          "components":[{"ref":r,"placementOrder":i+1,"priorityClass":cl} for i,(r,cl) in enumerate(order)]}
    spec={"boardTarget":{"widthMm":58.0,"heightMm":42.0,"toleranceMm":0.05},
          "silk":{"minFontMm":1.0,"refMaxDistanceMm":3.0,"functionalLabelMaxDistanceMm":3.0},
          "mechanical":{"holeEdgeDistanceToleranceMm":0.05},
          "gndViaPolicy":{"enabled":True,"net":"GND","maxDirectViaDistanceMm":2.5},
          "symmetryGroups":[{"id":"usb_center","refs":["J1"],"axis":"y","toleranceMm":0.1}],
          "alignmentGroups":[{"id":"usb_cc_cluster","refs":["R3","R4","C10"],"axis":"x","toleranceMm":0.05}],
          "headerAlignmentGroups":[{"id":"same_count_headers","refs":["J2","J4"],"axis":"x","toleranceMm":0.05}],
          "placementOrder":{"classes":["mechanical_io","core_mcu","indicator"]},
          "functionalLabels":[{"ref":"J6","side":"top","labels":[{"pin":"1","text":"D12"},{"pin":"2","text":"GND"}]}]}
    fpr={"thresholds":{"min_clearance_mm":0.15,"green_clearance_mm":0.2},
         "cross_component_silk_pad":{"pairs_below_green":[]},
         "cross_component_silk_silk":{"owner_pairs":[]}}
    return geo,snap,plan,spec,fpr


class LayoutQualityAuditTest(unittest.TestCase):
    def setUp(self):
        self.geo,self.snap,self.plan,self.spec,self.fpr=good_fixture()

    def codes(self):
        r=mod.audit(self.geo,self.snap,self.plan,self.spec,self.fpr)
        return r,{e["code"] for e in r["errors"]}

    def test_baseline_good_fixture_passes(self):
        r,c=self.codes(); self.assertEqual(r["errors"],[]); self.assertTrue(r["ok"])

    def test_issue01_foreign_silk_over_or_near_pad(self):
        self.fpr["cross_component_silk_pad"]["pairs_below_green"]=[
            {"silkRef":"Y1","silkPrim":"e9","padRef":"C8","padPin":"1","net":"+5V","clearanceMm":0.0596},
            {"silkRef":"C8","silkPrim":"e8","padRef":"U1","padPin":"4","net":"+5V","clearanceMm":-0.012}]
        r,c=self.codes(); self.assertIn("LQ01_FOREIGN_SILK_TOO_CLOSE_TO_PAD",c); self.assertIn("LQ01_FOREIGN_SILK_OVERLAPS_PAD",c)

    def test_issue02_small_silk_font_is_error(self):
        self.snap["strings"][0]["fontSize"]=0.8
        r,c=self.codes(); self.assertIn("LQ02_SILK_FONT_BELOW_DEFAULT",c)
        e=next(e for e in r["errors"] if e["code"]=="LQ02_SILK_FONT_BELOW_DEFAULT"); self.assertEqual(e["detail"]["minMm"],1.0)

    def test_issue03_j6_missing_top_label(self):
        self.snap["strings"]=[s for s in self.snap["strings"] if s.get("id")!="lbl_D12"]
        r,c=self.codes(); self.assertIn("LQ03_TOP_FUNCTIONAL_LABEL_MISSING",c)
        e=next(e for e in r["errors"] if e["code"]=="LQ03_TOP_FUNCTIONAL_LABEL_MISSING"); self.assertEqual(e["detail"]["ref"],"J6"); self.assertEqual(e["detail"]["pin"],"1")

    def test_issue04_component_silk_silk_interference(self):
        self.fpr["cross_component_silk_silk"]["owner_pairs"]=[{"pair":["C12","U3"],"clearanceMm":-0.1524,"a":["C12","e9"],"b":["U3","e6"]}]
        r,c=self.codes(); self.assertIn("LQ04_SILK_SILK_OVERLAP",c)

    def test_issue05_reference_wrong_side_or_too_far(self):
        next(s for s in self.snap["strings"] if s["id"]=="s_J1")["layer"]=4
        r,c=self.codes(); self.assertIn("LQ05_REFERENCE_WRONG_SIDE",c)
        self.geo,self.snap,self.plan,self.spec,self.fpr=good_fixture()
        next(s for s in self.snap["strings"] if s["id"]=="s_R3")["x"]+=8
        r,c=self.codes(); self.assertIn("LQ05_REFERENCE_TOO_FAR",c)

    def test_issue06_usb_not_centered(self):
        p=self.snap["components"]["J1"]["pads"][0]
        p["y"]=30; p["bbox"]=[p["x"]-0.5,29.5,p["x"]+0.5,30.5]
        next(s for s in self.snap["strings"] if s["id"]=="s_J1")["y"]=31.5
        r,c=self.codes(); self.assertIn("LQ06_SYMMETRY_DEVIATION",c)

    def test_issue07_board_dimensions_and_area_target(self):
        self.plan["board"]={"width":68.58,"height":53.34}
        r,c=self.codes(); self.assertIn("LQ07_BOARD_WIDTH_NOT_TARGET",c); self.assertIn("LQ07_BOARD_HEIGHT_NOT_TARGET",c); self.assertIn("LQ07_BOARD_AREA_EXCEEDS_TARGET",c)

    def test_issue08_c10_not_aligned_with_r3_r4(self):
        p=self.snap["components"]["C10"]["pads"][0]; p["x"]+=0.5; p["bbox"]=[p["x"]-0.5,p["bbox"][1],p["x"]+0.5,p["bbox"][3]]
        next(s for s in self.snap["strings"] if s["id"]=="s_C10")["x"]+=0.5
        r,c=self.codes(); self.assertIn("LQ08_ALIGNMENT_GROUP_MISALIGNED",c)

    def test_issue09_gnd_pad_needs_its_own_direct_via(self):
        self.geo["vias"]=[]
        r,c=self.codes(); self.assertIn("LQ09_GND_PAD_NO_DIRECT_VIA",c)

    def test_issue10_hole_corner_margins_unequal(self):
        self.plan["holes"][0]["y"]=4.5
        r,c=self.codes(); self.assertIn("LQ10_MOUNTING_HOLE_EDGE_DISTANCE_UNEQUAL",c)

    def test_issue11_j2_j4_same_count_headers_must_align(self):
        for p in self.snap["components"]["J4"]["pads"]: p["x"]-=1; p["bbox"]=[p["x"]-0.5,p["bbox"][1],p["x"]+0.5,p["bbox"][3]]
        next(s for s in self.snap["strings"] if s["id"]=="s_J4")["x"]-=1
        r,c=self.codes(); self.assertIn("LQ11_EQUIVALENT_HEADERS_MISALIGNED",c)

    def test_issue12_placement_priority_must_be_declared_and_ordered(self):
        del self.plan["components"][2]["placementOrder"]
        r,c=self.codes(); self.assertIn("LQ12_PLACEMENT_PRIORITY_MISSING",c)
        self.geo,self.snap,self.plan,self.spec,self.fpr=good_fixture()
        # J1 mechanical_io placed after a later-class component is an inversion.
        self.plan["components"][0]["placementOrder"]=5; self.plan["components"][4]["placementOrder"]=1
        r,c=self.codes(); self.assertIn("LQ12_PRIORITY_ORDER_INVERSION",c)

    def test_issue14_routing_priority_must_be_declared_and_ordered(self):
        self.spec['routingPriority']={'required':True,'criticalNets':['USB_DP','USB_DN']}
        r,c=self.codes(); self.assertIn('LQ14_ROUTING_PRIORITY_MISSING',c)
        self.plan['routingOrder']=['D0','USB_DP','USB_DN']; self.plan['routingPriorityClass']={'USB_DP':'usb_diff','USB_DN':'usb_diff','D0':'gpio'}
        r,c=self.codes(); self.assertIn('LQ14_ROUTING_PRIORITY_INVERSION',c)
        self.plan['routingOrder']=['USB_DP','USB_DN','D0']
        r,c=self.codes(); self.assertNotIn('LQ14_ROUTING_PRIORITY_INVERSION',c); self.assertNotIn('LQ14_ROUTING_PRIORITY_MISSING',c)

    def test_issue14_routing_class_order_and_membership(self):
        self.spec['routingPriority']={'required':True,'classes':['usb_diff','power_rail','gpio'],'criticalNets':['USB_DP']}
        self.plan['routingOrder']=['USB_DP','+5V','D0']; self.plan['routingPriorityClass']={'USB_DP':'usb_diff','+5V':'power_rail','D0':'gpio'}
        r,c=self.codes(); self.assertNotIn('LQ14_ROUTING_PRIORITY_INVERSION',c); self.assertNotIn('LQ14_ROUTING_PRIORITY_CLASS_INVALID',c)
        self.plan['routingOrder']=['USB_DP','D0','+5V']
        r,c=self.codes(); self.assertIn('LQ14_ROUTING_PRIORITY_INVERSION',c)
        self.plan['routingPriorityClass']['D0']='unknown'
        r,c=self.codes(); self.assertIn('LQ14_ROUTING_PRIORITY_CLASS_INVALID',c)
        self.plan['routingOrder']=['USB_DP','USB_DP','D0']; self.plan['routingPriorityClass']['D0']='gpio'
        r,c=self.codes(); self.assertIn('LQ14_ROUTING_ORDER_DUPLICATE',c)

    def test_issue13_silk_must_be_planned_with_placement(self):
        self.spec['workflow']={'silkCoDesignRequired':True}
        r,c=self.codes(); self.assertIn('LQ13_SILK_PLACEMENT_NOT_CODESIGNED',c)
        self.plan['workflow']={'silkCoDesign':{'stage':'placement','plan':'silk-plan.json','status':'planned'}}
        r,c=self.codes(); self.assertNotIn('LQ13_SILK_PLACEMENT_NOT_CODESIGNED',c); self.assertEqual(r['errors'],[])

    def test_board_text_extents_collide_with_pad_or_text(self):
        next(s for s in self.snap["strings"] if s["id"]=="s_J1")["y"]=21.0
        r,c=self.codes(); self.assertIn("LQ04_BOARD_SILK_TEXT_OVERLAPS_PAD",c)
        self.geo,self.snap,self.plan,self.spec,self.fpr=good_fixture()
        next(s for s in self.snap["strings"] if s["id"]=="s_R4")["y"]=20.0
        r,c=self.codes(); self.assertIn("LQ04_BOARD_SILK_TEXT_OVERLAP",c)


if __name__=="__main__":
    unittest.main()
