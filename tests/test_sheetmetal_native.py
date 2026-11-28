"""End-to-end checks against the project's isolated FreeCAD runtime."""

import json
import os
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]
PYTHON = Path.home() / "AppData/Local/Programs/FreeCAD 1.1/bin/python.exe"
SHEETMETAL = Path(os.environ.get("TOMME_SHEETMETAL_PATH", ROOT / "third_party/FreeCAD_SheetMetal"))
OUT = ROOT / "outputs/freecad-mcp-sheetmetal-20261020"


class NativeSheetMetalTests(unittest.TestCase):
    @unittest.skipUnless(PYTHON.is_file() and SHEETMETAL.is_dir(), "FreeCAD Python or SheetMetal is unavailable")
    def test_native_base_wall_rollback_and_reopen(self):
        OUT.mkdir(parents=True, exist_ok=True)
        native = OUT / "sheetmetal-bridge-roundtrip.FCStd"
        script = r'''
import json, os, sys
sys.path.insert(0, __ADDON_PATH__)
sys.path.insert(0, __SHEETMETAL_PATH__)
os.environ["TOMME_SHEETMETAL_PATH"] = __SHEETMETAL_PATH__
import FreeCAD as App
from tomme_freecad_bridge import capabilities, create_base, add_wall, inspect, unfold
doc=App.newDocument("BridgeSheetTest")
base=create_base(doc.Name, 32, 42, 2)
body=doc.getObject(base["body_name"]); pad=doc.getObject(base["base_name"])
sketch=doc.getObject(base["sketch_name"])
assert base["params_object_name"]==sketch.Name and base["thickness_property"]=="SheetThickness"
original_length=pad.Length.Value
sketch.SheetThickness=2.25; doc.recompute()
assert abs(pad.Length.Value-2.25)<1e-8 and pad.Shape.isValid()
sketch.SheetThickness=original_length; doc.recompute()
assert abs(pad.Length.Value-original_length)<1e-8 and pad.Shape.isValid()
edge=None
for i,e in enumerate(pad.Shape.Edges,1):
    if type(e.Curve).__name__ in ("Line", "LineSegment") and abs(e.Length-32)<1e-6:
        edge="Edge%d"%i; break
assert edge
before=len(doc.Objects)
try: add_wall(doc.Name, body.Name, pad.Name, edge, -1, 18)
except ValueError: pass
else: raise AssertionError("negative radius accepted")
assert len(doc.Objects)==before, "negative radius rollback changed document objects"
try: add_wall(doc.Name, body.Name, "Missing", edge, 1, 18)
except ValueError: pass
else: raise AssertionError("stale base accepted")
try: add_wall(doc.Name, body.Name, base["sketch_name"], edge, 1, 18)
except ValueError: pass
else: raise AssertionError("non-tip base accepted")
before_names={obj.Name for obj in doc.Objects}; prior_tip=body.Tip
# Force a failure after SMBendWall has attached its proxy, so rollback must
# remove the partially created object and restore the original Body Tip.
import SheetMetalCmd
real_bend=SheetMetalCmd.SMBendWall
def fail_after_proxy(feature, *args, **kwargs):
    real_bend(feature, *args, **kwargs)
    raise RuntimeError("injected failure after SMBendWall proxy creation")
SheetMetalCmd.SMBendWall=fail_after_proxy
try:
    try: add_wall(doc.Name, body.Name, pad.Name, edge, 1.5, 18)
    except RuntimeError: pass
    else: raise AssertionError("injected bend failure was not propagated")
finally:
    SheetMetalCmd.SMBendWall=real_bend
assert {obj.Name for obj in doc.Objects}==before_names and body.Tip==prior_tip, "injected SMBendWall failure did not restore objects and Tip"
other=App.newDocument("OtherSheetTest")
other_base=create_base(other.Name, 12, 16, 1, "OtherBase")
try: add_wall(doc.Name, other_base["body_name"], other_base["base_name"], edge, 1, 8)
except ValueError: pass
else: raise AssertionError("cross-document body accepted")
App.closeDocument(other.Name)
result=add_wall(doc.Name, body.Name, pad.Name, edge, 1.5, 18, 90)
assert result["proxy_class"]=="SMBendWall"
plane_faces=[(i,f) for i,f in enumerate(body.Shape.Faces,1) if type(f.Surface).__name__=="Plane"]
assert plane_faces
face_name="Face%d"%max(plane_faces,key=lambda item:item[1].Area)[0]
unfold_result=unfold(doc.Name,body.Name,face_name,0.4,"ansi")
assert unfold_result["proxy_class"]=="SMUnfold" and unfold_result["valid"]
unfold_names={obj.Name for obj in doc.Objects}
for bad_factor in (0, 1, -0.1, float("nan"), float("inf")):
    try: unfold(doc.Name,body.Name,face_name,bad_factor,"ansi")
    except ValueError: pass
    else: raise AssertionError("invalid K-factor accepted: %r"%bad_factor)
try: unfold(doc.Name,body.Name,face_name,0.4,"metric")
except ValueError: pass
else: raise AssertionError("unsupported K-factor standard accepted")
try: unfold(doc.Name,body.Name,"Face9999",0.4,"ansi")
except ValueError: pass
else: raise AssertionError("missing face accepted")
nonplanar=next(("Face%d"%i for i,f in enumerate(body.Shape.Faces,1)
                if type(f.Surface).__name__!="Plane"),None)
if nonplanar:
    try: unfold(doc.Name,body.Name,nonplanar,0.4,"ansi")
    except ValueError: pass
    else: raise AssertionError("nonplanar unfold face accepted")
assert {obj.Name for obj in doc.Objects}==unfold_names
report=inspect(doc.Name, body.Name)
assert report["valid"] and report["solid_count"]==1
doc.recompute(); doc.saveAs(NATIVE)
App.closeDocument(doc.Name)
doc=App.openDocument(NATIVE); doc.recompute()
body=doc.getObject(base["body_name"]); report=inspect(doc.Name, body.Name)
bend=doc.getObject(result["feature_name"])
assert report["valid"] and type(bend.Proxy).__name__=="SMBendWall"
unfold_feature=doc.getObject(unfold_result["feature_name"])
assert unfold_feature is not None and type(unfold_feature.Proxy).__name__=="SMUnfold"
assert unfold_feature.Shape.isValid() and len(unfold_feature.Shape.Solids)==1
u0=unfold_feature.Shape.copy(); bend.length=19; doc.recompute(); u1=unfold_feature.Shape.copy()
assert u1.isValid() and len(u1.Solids)==1 and (u0.cut(u1).Volume+u1.cut(u0).Volume)>1e-7
bend.length=18; doc.recompute()
pad=doc.getObject(base["base_name"]); sketch=doc.getObject(base["params_object_name"])
t0=pad.Length.Value; sketch.SheetThickness=t0*1.1; doc.recompute(); t1=pad.Length.Value
assert abs(t1-t0*1.1)<1e-8 and pad.Shape.isValid() and body.Shape.isValid()
sketch.SheetThickness=t0; doc.recompute()
assert abs(pad.Length.Value-t0)<1e-8 and pad.Shape.isValid() and body.Shape.isValid()
v1=body.Shape.Volume; bend.length=20; doc.recompute(); v2=body.Shape.Volume
assert body.Shape.isValid() and len(body.Shape.Solids)==1 and abs(v1-v2)>1e-7
print(json.dumps({"capabilities":capabilities(),"base":base,"wall":result,"unfold":unfold_result,"reopened":report,
                  "thickness_edit_changed_pad_length":abs(t1-t0),
                  "unfold_followed_source_edit":True,"edit_changed_volume":abs(v1-v2),"passed":True}))
App.closeDocument(doc.Name)
'''.replace("__ADDON_PATH__", repr(str(Path(__file__).resolve().parents[1] / "addon"))).replace("__SHEETMETAL_PATH__", repr(str(SHEETMETAL))).replace("NATIVE", repr(str(native)))
        proc = subprocess.run([str(PYTHON), "-I", "-c", script], capture_output=True,
                              text=True, timeout=120, env=os.environ.copy())
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)
        lines = [line for line in proc.stdout.splitlines() if line.startswith("{")]
        self.assertTrue(lines, proc.stdout)
        result = json.loads(lines[-1])
        self.assertTrue(result["passed"])
        (OUT / "native-sheetmetal-test.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
