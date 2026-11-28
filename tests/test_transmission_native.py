"""Parametric native transmission geometry checks in isolated FreeCAD Python."""
import json
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
PYTHON = Path.home() / "AppData/Local/Programs/FreeCAD 1.1/bin/python.exe"
OUT = ROOT / "outputs/freecad-mcp-transmissions"


class NativeTransmissionTests(unittest.TestCase):
    @unittest.skipUnless(PYTHON.is_file(), "bundled FreeCAD Python is unavailable")
    def test_native_features_validation_and_rejections(self):
        OUT.mkdir(parents=True, exist_ok=True)
        native = OUT / "transmission-roundtrip.FCStd"
        script = r'''
import json, os, sys
sys.path.insert(0, __ADDON_PATH__)
import FreeCAD as App
from tomme_freecad_bridge.transmission_ops import create_shaft, create_pulley, create_sprocket_envelope, create_transmission_envelope, create_open_belt
doc=App.newDocument("TransmissionNative")
shaft=create_shaft(doc.Name,"Shaft",[{"length_mm":20,"diameter_mm":12},{"length_mm":15,"diameter_mm":8}])
merged=create_shaft(doc.Name,"MergedShaft",[{"length_mm":5,"diameter_mm":10},{"length_mm":7,"diameter_mm":10}])
pulley=create_pulley(doc.Name,"Pulley",40,10,8,"SPZ","catalog ref explicitly supplied",pitch_diameter_mm=36)
sprocket=create_sprocket_envelope(doc.Name,"Sprocket",40,36,8,10,20,"ISO 08B-1","catalog ref explicitly supplied")
env=create_transmission_envelope(doc.Name,"BeltEnvelope",[[0,0,0],[20,0,0],[20,30,0]],6,4,"catalog ref: section 6x4","static keep-out")
open_belt=create_open_belt(doc.Name,"OpenBelt",100,20,30,12,5,"catalog ref: belt section 12x5")
assert all(x["validation"]["bop"]=="passed" for x in (shaft,pulley,sprocket,env))
shaft_sketch=doc.getObject(shaft["profile"])
assert shaft_sketch.FullyConstrained and shaft_sketch.DoF==0 and shaft["parameters"]["solver_status"]>=0
assert len(merged["parameters"]["steps"])==1 and doc.getObject(merged["profile"]).FullyConstrained
assert abs(doc.getObject(shaft["object"]).Shape.Volume-(3.141592653589793/4)*(12**2*20+8**2*15))<1e-5
assert "no teeth" in doc.getObject(sprocket["object"]).TommeFamily
assert abs(env["path_length_mm"]-50)<1e-7
assert abs(open_belt["path_length_mm"]-open_belt["analytic_path_length_mm"])<1e-5
assert open_belt["validation"]["bop"]=="passed"
for f in (lambda:create_pulley(doc.Name,"Bad",10,10,10,"x"),
          lambda:create_transmission_envelope(doc.Name,"NoSource",[[0,0,0],[1,0,0]],2,2,""),
          lambda:create_sprocket_envelope(doc.Name,"BadSprocket",10,12,5,2,10,"ISO","ref")):
    try:f()
    except ValueError:pass
    else:raise AssertionError("invalid transmission input accepted")
pad=doc.getObject(pulley["object"]); volume=pad.Shape.Volume
pad.Length=12; doc.recompute(); assert abs(pad.Shape.Volume-volume)>1e-6 and pad.Shape.isValid()
section=doc.getObject(env["section"]); section_volume=doc.getObject(env["object"]).Shape.Volume
section.SectionWidth=8; doc.recompute()
assert abs(doc.getObject(env["object"]).Shape.Volume-section_volume)>1e-6
route=doc.getObject(env["path"]); route_points=list(route.PathPoints); path_length=route.PathLength.Value
route_points[2]=App.Vector(20,40,0); route.PathPoints=route_points; doc.recompute()
assert route.PathLength.Value>path_length and doc.getObject(env["object"]).Shape.isValid()
bp=doc.getObject(open_belt["path"]); bp_volume=doc.getObject(open_belt["object"]).Shape.Volume
bp.CenterDistance=110; doc.recompute()
assert doc.getObject(open_belt["object"]).Shape.isValid()
assert abs(bp.PathLength.Value-open_belt["analytic_path_length_mm"])>1e-6
theta=__import__("math").acos((bp.PitchRadius1.Value-bp.PitchRadius2.Value)/bp.CenterDistance.Value)
analytic=2*__import__("math").sqrt(bp.CenterDistance.Value**2-(bp.PitchRadius1.Value-bp.PitchRadius2.Value)**2)+bp.PitchRadius2.Value*2*theta+bp.PitchRadius1.Value*(2*__import__("math").pi-2*theta)
assert abs(doc.getObject(open_belt["object"]).AnalyticPitchPathLength.Value-analytic)<1e-5
assert "Initial input record" in doc.getObject(open_belt["object"]).DimensionRecord
assert abs(doc.getObject(open_belt["object"]).Shape.Volume-bp_volume)>1e-6
doc.recompute(); doc.saveAs(__NATIVE__); App.closeDocument(doc.Name)
doc=App.openDocument(__NATIVE__); doc.recompute()
assert doc.getObject(shaft["object"]).Shape.isValid()
shaft_sketch=doc.getObject(shaft["profile"])
assert shaft_sketch.FullyConstrained and shaft_sketch.DoF==0
shaft_sketch.StepDiameter1=14; shaft_sketch.StepLength2=17; doc.recompute()
expected_volume=(3.141592653589793/4)*(14**2*20+8**2*17)
assert abs(doc.getObject(shaft["object"]).Shape.Volume-expected_volume)<1e-5
assert shaft_sketch.FullyConstrained and shaft_sketch.DoF==0
assert doc.getObject(pulley["object"]).Shape.isValid()
assert doc.getObject(env["object"]).Shape.isValid()
assert doc.getObject(open_belt["object"]).Shape.isValid()
bp=doc.getObject(open_belt["path"]); bp.PitchRadius1=22; doc.recompute()
assert doc.getObject(open_belt["object"]).Shape.isValid()
reopened=doc.getObject(env["section"]); reopened_width=reopened.SectionWidth.Value
reopened.SectionWidth=reopened_width+1; doc.recompute()
assert doc.getObject(env["object"]).Shape.isValid()
assert abs(reopened.SectionWidth.Value-reopened_width-1)<1e-7
print(json.dumps({"passed":True,"shaft":shaft,"pulley":pulley,"sprocket":sprocket,"envelope":env}))
App.closeDocument(doc.Name)
'''.replace("__ADDON_PATH__", repr(str(Path(__file__).resolve().parents[1] / "addon"))).replace("__NATIVE__", repr(str(native)))
        proc = subprocess.run([str(PYTHON), "-I", "-c", script], capture_output=True,
                              text=True, timeout=180, env=os.environ.copy())
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)
        rows = [line for line in proc.stdout.splitlines() if line.startswith("{")]
        self.assertTrue(rows, proc.stdout)
        result = json.loads(rows[-1])
        self.assertTrue(result["passed"])


if __name__ == "__main__":
    unittest.main()
