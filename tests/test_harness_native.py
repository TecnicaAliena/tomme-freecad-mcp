"""Native Cables workbench integration checks in the isolated FreeCAD Python."""
import json
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
PYTHON = Path.home() / "AppData/Local/Programs/FreeCAD 1.1/bin/python.exe"
CABLES = Path(os.environ.get("TOMME_CABLES_PATH", ROOT / "third_party/Cables"))
OUT = ROOT / "outputs/freecad-mcp-harness"


class NativeHarnessTests(unittest.TestCase):
    @unittest.skipUnless(PYTHON.is_file() and (CABLES / "freecad/cables").is_dir(),
                         "FreeCAD Python or Cables workbench checkout is unavailable")
    def test_parametric_roundtrip_edit_and_rejections(self):
        OUT.mkdir(parents=True, exist_ok=True)
        native = OUT / "harness-roundtrip.FCStd"
        script = r'''
import json, os, sys
sys.path.insert(0, __ADDON_PATH__)
os.environ["TOMME_CABLES_PATH"] = __CABLES_PATH__
import FreeCAD as App
from tomme_freecad_bridge.harness_ops import capabilities, create_path, create_cable, create_connector, create_terminal, inspect, bom, attach_path_end
capabilities()
caps=capabilities()
assert caps["version"]=="0.4.1" and caps["commit"]=="9d682762bfb0e8b1e0d636fa5367a583e3e627fd", caps
doc=App.newDocument("HarnessNativeTest")
path=create_path(doc.Name, [[0,0,0],[35,0,0],[35,35,0]], "Route")
assert path["proxy_class"]=="WireFlex" and path["valid"] and abs(path["length_mm"]-70)<1e-5
path_obj=doc.getObject(path["object_name"]); path_points=list(path_obj.Points)
path_shape_length_before=path_obj.Shape.Length
path_points[2]=App.Vector(40,35,0); path_obj.Points=path_points; doc.recompute()
assert path_obj.Shape.isValid() and path_obj.Shape.Length>path_shape_length_before, (path_shape_length_before,path_obj.Shape.Length,path_obj.Points)
cable=create_cable(doc.Name,path["object_name"],1.5,"Harness", outer_diameter_mm=6.0,
                   bend_radius_mm=10.0,stripped_wire_length_mm=0.0)
assert cable["proxy_class"]=="ArchCable" and cable["valid"] and abs(cable["conductor_gauge_mm2"]-1.5)<1e-8, cable
assert abs(cable["actual_diameter_mm"]-6.0)<1e-7 and abs(cable["shape_bbox_mm"][2]-6.0)<1e-5, cable
assert abs(cable["actual_base_wire_fillet_radius_mm"]-10.0)<1e-7, cable
assert cable["bop_check"]["solid_count"]==1 and cable["bop_check"]["whole_shape"]["status"]=="passed", cable
assert cable["bop_check"]["per_solid"] and cable["bop_check"]["per_solid"][0]["status"]=="passed", cable
try: create_cable(doc.Name,path["object_name"],1.5,"ConflictingCable",insulation_thickness_mm=0.8,outer_diameter_mm=6.0)
except ValueError: pass
else: raise AssertionError("inconsistent insulation and outer diameter accepted")
failure_path=create_path(doc.Name,[[100,0,0],[115,0,0],[115,15,0]],"FailureRoute")
failure_obj=doc.getObject(failure_path["object_name"]); failure_obj.FilletRadius=1.0; doc.recompute()
source_radius_before=failure_obj.FilletRadius.Value
try: create_cable(doc.Name,failure_obj.Name,1.0,"RejectedCable",minimum_bend_radius_mm=2.0)
except ValueError: pass
else: raise AssertionError("below-minimum bend radius accepted")
assert abs(failure_obj.FilletRadius.Value-source_radius_before)<1e-9, "failed Cables factory mutated source path"
connector=create_connector(doc.Name,2,1.5,1.0,8.0,"Connector")
assert connector["proxy_class"]=="ArchCableConnector" and connector["valid"], connector
stripped_path=create_path(doc.Name,[[100,0,0],[135,0,0],[135,35,0]],"StrippedRoute")
stripped=create_cable(doc.Name,stripped_path["object_name"],1.5,"StrippedHarness",
                      outer_diameter_mm=6.0,bend_radius_mm=10.0)
assert stripped["actual_stripped_wire_length_mm"]==8.0 and stripped["bop_check"]["solid_count"]==3, stripped
assert stripped["bop_check"]["whole_shape"]["status"]=="failed", stripped
assert all(item["status"]=="passed" for item in stripped["bop_check"]["per_solid"]), stripped
assert all(item.get("intersection_volume_mm3",0.0)<=1e-7
           for item in stripped["bop_check"]["pairwise_intersections"]), stripped
terminal=create_terminal(doc.Name,"T1"); doc.recompute()
conn=attach_path_end(doc.Name,path["object_name"],terminal["object_name"],"start")
assert conn["connected_wires"], conn
assert bom(doc.Name)["count"]==3, bom(doc.Name)
for args in [([[0,0,0]],), ([[0,0,0],[float('nan'),0,0]],)]:
    try: create_path(doc.Name,args[0])
    except (ValueError,TypeError): pass
    else: raise AssertionError("invalid path accepted")
for bad in (0,-1,float('nan'),float('inf')):
    try: create_cable(doc.Name,path["object_name"],bad)
    except ValueError: pass
    else: raise AssertionError("invalid conductor gauge accepted")
try: create_path(doc.Name,[[0,0,0],[1,0,0]],path_type="Bezier")
except ValueError: pass
else: raise AssertionError("unsupported path type accepted")
doc.recompute(); doc.saveAs(NATIVE)
App.closeDocument(doc.Name)
doc=App.openDocument(NATIVE); doc.recompute()
again=inspect(doc.Name,cable["object_name"])
assert again["proxy_class"]=="ArchCable" and again["valid"]
assert type(doc.getObject(path["object_name"]).Proxy).__name__=="WireFlex", [(o.Name,type(getattr(o,"Proxy",None)).__name__) for o in doc.Objects]
assert type(doc.getObject(terminal["object_name"]).Proxy).__name__=="CableTerminal", [(o.Name,type(getattr(o,"Proxy",None)).__name__) for o in doc.Objects]
reopened_cable=doc.getObject(cable["object_name"])
volume_before=reopened_cable.Shape.Volume
reopened_cable.InsulationThickness=2.5; doc.recompute()
edited=inspect(doc.Name,cable["object_name"])
assert abs(edited["diameter_mm"]-(2*(1.5/3.141592653589793)**0.5+5.0))<1e-7
assert reopened_cable.Shape.isValid() and abs(reopened_cable.Shape.Volume-volume_before)>1e-7
print(json.dumps({"capabilities":capabilities(),"path":path,"cable":cable,"stripped_cable":stripped,"connector":connector,
                  "connection":conn,"roundtrip":again,"edit_diameter_mm":edited["diameter_mm"],
                  "passed":True}))
App.closeDocument(doc.Name)
'''.replace("__ADDON_PATH__", repr(str(Path(__file__).resolve().parents[1] / "addon"))).replace("__CABLES_PATH__", repr(str(CABLES))).replace("NATIVE", repr(str(native)))
        env = os.environ.copy()
        env["TOMME_CABLES_PATH"] = str(CABLES)
        proc = subprocess.run([str(PYTHON), "-I", "-c", script], capture_output=True,
                              text=True, timeout=180, env=env)
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)
        lines = [line for line in proc.stdout.splitlines() if line.startswith("{")]
        self.assertTrue(lines, proc.stdout)
        result = json.loads(lines[-1])
        self.assertTrue(result["passed"])
        (OUT / "native-harness-test.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
