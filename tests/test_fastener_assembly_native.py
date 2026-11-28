"""Integration checks for measured multipart fastener assembly operations."""
import json
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
PYTHON = Path.home() / "AppData/Local/Programs/FreeCAD 1.1/bin/python.exe"
FASTENERS = Path(os.environ.get("TOMME_FASTENERS_PATH", ROOT / "third_party/FreeCAD_FastenersWB"))


class FastenerAssemblyTests(unittest.TestCase):
    @unittest.skipUnless(PYTHON.is_file() and (FASTENERS / "FastenersCmd.py").is_file(),
                         "Isolated FreeCAD Python or Fasteners Workbench is unavailable")
    def test_world_space_joint_measurement_and_rejection_after_reopen(self):
        native = ROOT / "outputs" / "fasteners-assembly-roundtrip.FCStd"
        native.parent.mkdir(parents=True, exist_ok=True)
        script = r'''
import os,sys,json
sys.path.insert(0, __ADDON_PATH__)
os.environ["TOMME_FASTENERS_PATH"] = __FASTENERS__
sys.path.insert(0,__FASTENERS__)
import FreeCAD as App, Part
from tomme_freecad_bridge.fastener_assembly_ops import inspect_joint,inspect_controller,mount_pattern
from tomme_freecad_bridge.machine_common import _world_shape
d=App.newDocument("Joint")
parts=[]
for i,z in enumerate((0,8)):
 b=d.addObject("PartDesign::Body","Body%d"%i)
 f=b.newObject("PartDesign::Feature","Hole%d"%i)
 f.Shape=Part.makeBox(30,30,8,App.Vector(0,0,z)).cut(Part.makeCylinder(2.75,8,App.Vector(15,15,z)))
 if i==1: f.Shape=f.Shape.fuse(Part.makeBox(10,10,40,App.Vector(60,0,z)))
 d.recompute()
 # Use explicit measured circular endpoint on the top face.
 e=next("Edge%d"%j for j,x in enumerate(f.Shape.Edges,1) if hasattr(x.Curve,"Radius") and abs(x.Curve.Radius-2.75)<1e-7 and abs(x.Curve.Center.z-(z+8))<1e-7)
 parts.append({"object_name":b.Name,"hole_feature_name":f.Name,"edge_name":e})
r=inspect_joint(d.Name,parts)
assert r["valid"] and abs(r["pack_thickness_mm"]-16)<1e-6, r
assert abs(max(p["axial_interval_mm"][1] for p in r["parts"])-min(p["axial_interval_mm"][0] for p in r["parts"])-16)<1e-6
blind_body=d.addObject("PartDesign::Body","BlindBody")
blind=blind_body.newObject("PartDesign::Feature","BlindHole")
blind.Shape=Part.makeBox(30,30,8).cut(Part.makeCylinder(2.75,4,App.Vector(15,15,4)))
d.recompute()
blind_edge=next("Edge%d"%j for j,x in enumerate(blind.Shape.Edges,1) if hasattr(x.Curve,"Radius") and abs(x.Curve.Radius-2.75)<1e-7 and abs(x.Curve.Center.z-8)<1e-7)
try: inspect_joint(d.Name,[parts[0],{"object_name":blind_body.Name,"hole_feature_name":blind.Name,"edge_name":blind_edge}])
except ValueError as exc: assert "blind" in str(exc).lower()
else: raise AssertionError("blind hole accepted as a through joint")
cone_body=d.addObject("PartDesign::Body","ConicalBlindBody")
cone=cone_body.newObject("PartDesign::Feature","ConicalBlindHole")
cutter=Part.makeCylinder(2.75,2.5,App.Vector(15,15,5.5)).fuse(Part.makeCone(0,2.75,1,App.Vector(15,15,4.5)))
cone.Shape=Part.makeBox(30,30,8).cut(cutter)
d.recompute()
cone_edge=next("Edge%d"%j for j,x in enumerate(cone.Shape.Edges,1) if hasattr(x.Curve,"Radius") and abs(x.Curve.Radius-2.75)<1e-7 and abs(x.Curve.Center.z-8)<1e-7)
try: inspect_joint(d.Name,[parts[0],{"object_name":cone_body.Name,"hole_feature_name":cone.Name,"edge_name":cone_edge}])
except ValueError as exc: assert "conical" in str(exc).lower()
else: raise AssertionError("conically bottomed blind hole accepted as a through bore")
step_body=d.addObject("PartDesign::Body","CounterboreBody")
step=step_body.newObject("PartDesign::Feature","CounterboreHole")
step.Shape=Part.makeBox(30,30,8).cut(Part.makeCylinder(2.75,8,App.Vector(15,15,0))).cut(Part.makeCylinder(4,2,App.Vector(15,15,6)))
d.recompute()
step_edge=next("Edge%d"%j for j,x in enumerate(step.Shape.Edges,1) if hasattr(x.Curve,"Radius") and abs(x.Curve.Radius-2.75)<1e-7 and abs(x.Curve.Center.z)<1e-7)
try: inspect_joint(d.Name,[parts[0],{"object_name":step_body.Name,"hole_feature_name":step.Name,"edge_name":step_edge}])
except ValueError as exc: assert "counterbore" in str(exc).lower() or "coaxial" in str(exc).lower()
else: raise AssertionError("counterbored hole accepted as simple through bore")
link=d.addObject("App::Link","MovedLink"); link.setLink(d.getObject("Body1")); link.Placement.Base=App.Vector(1,0,0); d.recompute()
bad=[parts[0],{"object_name":link.Name,"hole_feature_name":link.Name,"edge_name":parts[1]["edge_name"]}]
assert not inspect_joint(d.Name,bad)["valid"]
group=[]
assembly=d.addObject("App::Part","JointAssembly")
rotation=App.Rotation(App.Vector(1,0,0),32).multiply(App.Rotation(App.Vector(0,1,0),47)).multiply(App.Rotation(App.Vector(0,0,1),61))
assembly.Placement=App.Placement(App.Vector(100,20,0),rotation)
for i,z in enumerate((0,8)):
 f=d.getObject("Hole%d"%i); b=d.addObject("App::Link","JointLink%d"%i); b.setLink(f); assembly.addObject(b); d.recompute()
 e=next("Edge%d"%j for j,x in enumerate(f.Shape.Edges,1) if hasattr(x.Curve,"Radius") and abs(x.Curve.Radius-2.75)<1e-7 and abs(x.Curve.Center.z-z)<1e-7)
 group.append({"object_name":b.Name,"hole_feature_name":b.Name,"edge_name":e})
group2=[]
for i,z in enumerate((0,8)):
 f=d.getObject("Hole%d"%i); b=d.addObject("App::Link","PatternLink%d"%i); b.setLink(f); b.Placement.Base=App.Vector(50,0,0); assembly.addObject(b); d.recompute()
 e=next("Edge%d"%j for j,x in enumerate(f.Shape.Edges,1) if hasattr(x.Curve,"Radius") and abs(x.Curve.Radius-2.75)<1e-7 and abs(x.Curve.Center.z-z)<1e-7)
 group2.append({"object_name":b.Name,"hole_feature_name":b.Name,"edge_name":e})
spec={"nominal_diameter_mm":5,"diameter":"M5","screw_type":"ISO4017","washer_type":"ISO7089","nut_type":"DIN985","screw_length_mm":30}
mounted=mount_pattern(d.Name,[group,group2],spec)
assert mounted["valid"] and mounted["pattern_count"]==2 and mounted["joints"][0]["native_proxy_classes"]==["FSScrewObject"]*4
before={o.Name for o in d.Objects}
try: mount_pattern(d.Name,[group],dict(spec,screw_length_mm=20),"RejectedPattern")
except ValueError: pass
else: raise AssertionError("short multipart fastener accepted")
assert {o.Name for o in d.Objects}==before, "failed pattern left partial Fasteners objects"
try: mount_pattern(d.Name,[group,group],spec,"CollisionPattern")
except ValueError: pass
else: raise AssertionError("colliding second pattern joint was accepted")
assert {o.Name for o in d.Objects}==before, "second-joint collision left partial Fasteners objects"
controller=d.getObject(mounted["joints"][0]["controller_name"])
assert controller.Status=="valid"
fastener=d.getObject("FastenerPattern1Screw")
initial_x=_world_shape(fastener).BoundBox.XMin
assembly.Placement.Base.x += 10
d.recompute(); d.recompute()
assert controller.Status=="valid" and abs(_world_shape(fastener).BoundBox.XMin-initial_x-10)<1e-5
far=d.getObject("FastenerPattern1WasherB")
old_offset=float(far.Offset.Value)
d.getObject("Hole0").Shape=Part.makeBox(30,30,9,App.Vector(0,0,0)).cut(Part.makeCylinder(2.75,9,App.Vector(15,15,0)))
d.getObject("Hole1").Shape=Part.makeBox(30,30,8,App.Vector(0,0,9)).cut(Part.makeCylinder(2.75,8,App.Vector(15,15,9))).fuse(Part.makeBox(10,10,40,App.Vector(60,0,9)))
d.recompute(); d.recompute()
assert controller.Status=="valid" and abs(controller.Members[2].Offset.Value-old_offset)>0.5, (controller.Status,controller.LastError,old_offset,[float(x.Offset.Value) for x in controller.Members])
controller_name=controller.Name
d.saveAs(__NATIVE__); App.closeDocument(d.Name)
d=App.openDocument(__NATIVE__); d.recompute(); d.recompute()
controller=d.getObject(controller_name)
assert controller.Status=="valid" and type(controller.Proxy).__name__=="MultipartFastenerController"
bad_link=d.getObject("JointLink1"); bad_link.Placement.Base.y += 1
d.recompute(); d.recompute()
state=inspect_controller(d.Name,controller_name)
assert state["status"]=="invalid" and "coaxial" in state["last_error"] and state["label"].endswith("INVALID")
assert not any(item["visible"] for item in state["fasteners"]), "unresolved assembly left stale fasteners visible"
d.save(); App.closeDocument(d.Name)
d=App.openDocument(__NATIVE__); d.recompute(); d.recompute()
state=inspect_controller(d.Name,controller_name)
assert state["status"]=="invalid" and "coaxial" in state["last_error"], state
print(json.dumps({"valid_pack":r["pack_thickness_mm"],"link_rejected":True}))
App.closeDocument(d.Name)
'''.replace("__ADDON_PATH__", repr(str(Path(__file__).resolve().parents[1] / "addon"))).replace(
            "__FASTENERS__", repr(str(FASTENERS))).replace("__NATIVE__", repr(str(native)))
        proc = subprocess.run([str(PYTHON), "-I", "-c", script], capture_output=True,
                              text=True, timeout=300, env=os.environ.copy())
        self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)
        self.assertTrue(any(x.startswith("{") for x in proc.stdout.splitlines()), proc.stdout)


if __name__ == "__main__":
    unittest.main()
