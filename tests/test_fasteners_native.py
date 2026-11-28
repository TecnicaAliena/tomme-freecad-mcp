"""Round-trip integration checks in the isolated FreeCAD Python runtime."""

import json
import os
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]
PYTHON = Path.home() / "AppData/Local/Programs/FreeCAD 1.1/bin/python.exe"
FASTENERS = Path(os.environ.get("TOMME_FASTENERS_PATH", ROOT / "third_party/FreeCAD_FastenersWB"))
OUT = ROOT / "outputs/freecad-mcp-fasteners-20261028"


class NativeFastenersTests(unittest.TestCase):
    @unittest.skipUnless(PYTHON.is_file(), "bundled FreeCAD Python is unavailable")
    @unittest.skipUnless((FASTENERS / "FastenersCmd.py").is_file(), "Fasteners WB is not installed/configured")
    def test_native_proxy_live_link_reopen_and_rejections(self):
        OUT.mkdir(parents=True, exist_ok=True)
        native = OUT / "fasteners-bridge-roundtrip.FCStd"
        script = r'''
import json, os, sys
sys.path.insert(0, __ADDON_PATH__)
os.environ["TOMME_FASTENERS_PATH"] = __FASTENERS__
sys.path.insert(0, __FASTENERS__)
import FreeCAD as App, Part
from tomme_freecad_bridge.fasteners_ops import capabilities, catalog, mount_threaded_hole, mount_stack
doc=App.newDocument("NativeFasteners")
body=doc.addObject("PartDesign::Body", "Body")
blank=Part.makeBox(30,30,8)
bore=Part.makeCylinder(2.1,6,App.Vector(15,15,2))
target=body.newObject("PartDesign::Feature", "MeasuredHole")
target.Shape=blank.cut(bore)
doc.recompute()
cap=capabilities(); assert cap["available"] and cap["proxy_class"]=="FSScrewObject"
assert "DIN985" in cap["lock_nut_variants"]
assert cap["toothed_washer_variants"]==[], "catalog must not invent unsupported toothed washers"
cat=catalog("Screw", "ISO4017"); assert cat["count"]==1 and "M5" in cat["items"][0]["diameters"]
edge_name=next("Edge%d"%i for i,e in enumerate(target.Shape.Edges,1)
               if hasattr(e.Curve,"Radius") and abs(e.Curve.Radius-2.1)<1e-6 and abs(e.Curve.Center.z-8)<1e-6)
spec={"nominal_diameter_mm":5,"diameter":"M5","edge_name":edge_name,
      "screw_type":"ISO4762","washer_type":"ISO7089","screw_length_mm":6,
      "thread_designation":"M5x0.8","thread_pitch_mm":0.8}
result=mount_threaded_hole(doc.Name,body.Name,target.Name,spec)
assert result["valid"] and result["validation"]["native_fs_proxy"]
screw=doc.getObject(result["components"][0]["name"])
assert type(screw.Proxy).__name__=="FSScrewObject"
assert screw.BaseObject[0]==target and screw.BaseObject[1][0]==edge_name
assert result["measured_bore_depth_mm"]==6 and result["bottom_clearance_mm"]>0
assert result["screw_axial_overlap_with_bore_mm"]>=result["engagement_length_estimate_mm"]-0.1
doc.recompute(); v0=screw.Shape.Volume; x0=screw.Placement.Base.x
# Alter the linked source's coordinate location and verify the proxy follows.
moved=target.Shape.copy(); moved.translate(App.Vector(2,0,0)); target.Shape=moved; doc.recompute()
assert abs(screw.Shape.Volume-v0)<1e-7 and abs(screw.Placement.Base.x-x0-2)<1e-7
v0=screw.Shape.Volume; screw.Length="20"; doc.recompute(); v1=screw.Shape.Volume
assert screw.Shape.isValid() and abs(v1-v0)>1e-7
screw.Length="Custom"; screw.LengthCustom=6; doc.recompute()
# A separate through-hole exercises automatically measured grip and washer/nut placement.
stack_body=doc.addObject("PartDesign::Body", "StackBody")
stack_source=stack_body.newObject("PartDesign::Feature", "ThroughHole")
stack_source.Shape=Part.makeBox(30,30,8,App.Vector(50,0,0)).cut(Part.makeCylinder(2.75,8,App.Vector(65,15,0)))
doc.recompute()
stack_edge=next("Edge%d"%i for i,e in enumerate(stack_source.Shape.Edges,1)
                if hasattr(e.Curve,"Radius") and abs(e.Curve.Radius-2.75)<1e-6 and abs(e.Curve.Center.x-65)<1e-6 and abs(e.Curve.Center.z-8)<1e-6)
stack_spec={"nominal_diameter_mm":5,"diameter":"M5","edge_name":stack_edge,
            "screw_type":"ISO4017","washer_type":"ISO7089","nut_type":"DIN985",
            "screw_length_mm":20,"grip_length_mm":8}
stack_result=mount_stack(doc.Name,stack_body.Name,stack_source.Name,stack_spec)
assert stack_result["valid"] and sum(1 for item in stack_result["components"] if "name" in item)==4
assert stack_result["screw_axial_overlap_with_bore_mm"]>=7.9
assert set(stack_result["stack_offsets_mm"])=={"screw_offset_mm","washer_offset_mm","opposite_washer_offset_mm","nut_offset_mm"}
# Unsupported toothed washer and insufficient screw length must roll back all partially created FS proxies.
for bad_stack in (dict(stack_spec,washer_type="DIN6797"),dict(stack_spec,washer_type="DIN6319C"),
                  dict(stack_spec,screw_length_mm=10),
                  dict(stack_spec,locknut=True)):
    before={o.Name for o in doc.Objects}
    try: mount_stack(doc.Name,stack_body.Name,stack_source.Name,bad_stack,"RejectedStack")
    except ValueError: pass
    else: raise AssertionError("unsupported washer/short screw stack was accepted")
    assert {o.Name for o in doc.Objects}==before, "rejected stack left proxy objects behind"
# A transaction from another caller must block this operation without changing the document.
before={o.Name for o in doc.Objects}; doc.openTransaction("foreign owner")
try:
    try: mount_stack(doc.Name,stack_body.Name,stack_source.Name,stack_spec,"ConflictedStack")
    except Exception as exc: assert "transaction" in str(exc).lower()
    else: raise AssertionError("foreign open transaction was accepted")
    assert {o.Name for o in doc.Objects}==before
finally: doc.abortTransaction()
stack_names={item["name"] for item in stack_result["components"] if "name" in item}
doc.undo(); assert not any(doc.getObject(n) for n in stack_names), "undo did not remove stack"
doc.redo(); assert all(doc.getObject(n) for n in stack_names), "redo did not restore stack"
for bad in ({"nominal_diameter_mm":-5}, {"nominal_diameter_mm":5,"diameter":"M5","edge_name":"Edge999","screw_length_mm":16}):
    before={o.Name for o in doc.Objects}
    try: mount_threaded_hole(doc.Name,body.Name,target.Name,dict(bad,thread_designation="M5x0.8",thread_pitch_mm=0.8))
    except (ValueError,RuntimeError): pass
    else: raise AssertionError("negative/invalid fastener request accepted")
    assert {o.Name for o in doc.Objects}==before, "rejected operation left objects behind"
for missing in ({"nominal_diameter_mm":5,"diameter":"M5","screw_length_mm":16},):
    try: mount_threaded_hole(doc.Name,body.Name,target.Name,missing)
    except ValueError: pass
    else: raise AssertionError("thread designation was inferred")
for inconsistent in (dict(spec,thread_designation="M4x0.7"), dict(spec,diameter="M4")):
    before={o.Name for o in doc.Objects}
    try: mount_threaded_hole(doc.Name,body.Name,target.Name,inconsistent,"RejectedThread")
    except ValueError: pass
    else: raise AssertionError("inconsistent thread/diameter specification accepted")
    assert {o.Name for o in doc.Objects}==before
blind_before_save=doc.getObject("ThreadedFastenerScrew")
blind_before_save.Length="Custom"; blind_before_save.LengthCustom=6; doc.recompute()
doc.saveAs(__NATIVE__); App.closeDocument(doc.Name)
doc=App.openDocument(__NATIVE__); doc.recompute()
source=doc.getObject("MeasuredHole"); stack_source=doc.getObject("ThroughHole")
blind_screw=doc.getObject("ThreadedFastenerScrew")
stack_screw=doc.getObject("FastenerStackScrew"); stack_washer=doc.getObject("FastenerStackWasherA")
stack_nut=doc.getObject("FastenerStackNut")
assert blind_screw.Length=="Custom" and abs(blind_screw.LengthCustom.Value-6)<1e-7
assert type(blind_screw.Proxy).__name__=="FSScrewObject" and blind_screw.Shape.isValid()
assert type(stack_screw.Proxy).__name__=="FSScrewObject" and stack_screw.Shape.isValid()
assert type(stack_washer.Proxy).__name__=="FSScrewObject" and stack_washer.Shape.isValid()
assert type(stack_nut.Proxy).__name__=="FSScrewObject" and stack_nut.Type=="DIN985" and stack_nut.Shape.isValid()
assert blind_screw.BaseObject[0]==source and stack_screw.BaseObject[0]==stack_source
assert all(len(o.Shape.Solids)==1 for o in (blind_screw,stack_screw,stack_washer,stack_nut))
print(json.dumps({"capabilities":cap,"catalog_count":cat["count"],"mount":result,"stack":stack_result,
                  "edit_changed_volume_mm3":abs(v1-v0),"passed":True}))
App.closeDocument(doc.Name)
'''.replace("__ADDON_PATH__", repr(str(Path(__file__).resolve().parents[1] / "addon"))).replace("__FASTENERS__", repr(str(FASTENERS))).replace("__NATIVE__", repr(str(native)))
        env = os.environ.copy()
        proc = subprocess.run([str(PYTHON), "-I", "-c", script], capture_output=True,
                              text=True, timeout=180, env=env)
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)
        lines = [line for line in proc.stdout.splitlines() if line.startswith("{")]
        self.assertTrue(lines, proc.stdout)
        result = json.loads(lines[-1])
        self.assertTrue(result["passed"])
        (OUT / "native-fasteners-test.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
