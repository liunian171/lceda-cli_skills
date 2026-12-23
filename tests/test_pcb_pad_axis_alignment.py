import json,tempfile,subprocess,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];SCRIPT=ROOT/"scripts/audit/pcb-pad-axis-alignment-audit.py"
def pad(n,net,cx,cy,w=.4,h=.4,layer=1):return {"n":n,"net":net,"layer":layer,"bbox":[cx-w/2,cy-h/2,cx+w/2,cy+h/2]}
def comp(x,y,rot,pads):return {"x":x,"y":y,"rotation":rot,"pads":pads}
class PadAlignmentAuditTest(unittest.TestCase):
 def run_audit(self,snap,args=()):
  with tempfile.TemporaryDirectory() as d:
   sp=Path(d)/"s.json";op=Path(d)/"o.json";sp.write_text(json.dumps({"value":snap}),encoding="utf-8")
   r=subprocess.run([sys.executable,str(SCRIPT),str(sp),str(op),*args],capture_output=True,text=True)
   return r.returncode,json.loads(op.read_text(encoding="utf-8"))
 def test_near_axis_same_orientation_candidate(self):
  snap={"components":{"A":comp(1,1,180,[pad("1","VIN",2,1)]),"B":comp(2,1,180,[pad("1","VIN",2.9,3)])}}
  rc,o=self.run_audit(snap);self.assertEqual(rc,0);self.assertEqual(len(o["candidates"]),1);self.assertEqual(o["candidates"][0]["code"],"PAD_NEAR_AXIS_ALIGN_CANDIDATE");self.assertEqual(o["candidates"][0]["axis"],"x")
 def test_opposite_orientation_excluded(self):
  snap={"components":{"A":comp(1,1,0,[pad("1","VIN",2,1)]),"B":comp(2,1,180,[pad("1","VIN",2.3,3)])}}
  rc,o=self.run_audit(snap);self.assertEqual(rc,0);self.assertEqual(o["candidates"],[]);self.assertEqual(o["different_net_near_pairs"],0)
 def test_expected_alignment_pass_and_break(self):
  snap={"components":{"A":comp(13.9,21.9,180,[pad("1","+5V",15.535,21.9)]),"B":comp(13.9,24.35,180,[pad("1","+5V",15.535,24.35)])}}
  rc,o=self.run_audit(snap,("--expect","A:B:x"));self.assertEqual(rc,0);self.assertEqual(o["broken_expected"],[])
  snap["components"]["B"]["x"]=14.0;rc,o=self.run_audit(snap,("--expect","A:B:x"));self.assertEqual(rc,1);self.assertEqual(o["broken_expected"][0]["code"],"PAD_EXPECTED_AXIS_ALIGNMENT_BROKEN")
if __name__=="__main__":unittest.main()
