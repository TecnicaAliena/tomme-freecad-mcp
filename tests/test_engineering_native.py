"""Contract and isolated-FreeCAD validation for engineering operations."""
import importlib
import inspect
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))


class EngineeringContractTests(unittest.TestCase):
    def setUp(self):
        self.patch = patch.dict(sys.modules, {"FreeCAD": Mock(), "FreeCADGui": Mock()})
        self.patch.start()
        sys.modules.pop("tomme_freecad_bridge.engineering_ops", None)
        self.ops = importlib.import_module("tomme_freecad_bridge.engineering_ops")

    def tearDown(self):
        sys.modules.pop("tomme_freecad_bridge.engineering_ops", None)
        self.patch.stop()

    def test_public_api_requires_explicit_engineering_inputs(self):
        params = inspect.signature(self.ops.create_static_analysis).parameters
        for required in ("fixed_references", "load_references", "force_direction",
                         "force_n", "youngs_modulus_pa", "poisson_ratio", "density_kg_m3"):
            self.assertIn(required, params)
        self.assertIn("dimensions", inspect.signature(self.ops.create_mechanical_drawing).parameters)

    def test_missing_document_rejected(self):
        self.ops.App.listDocuments.return_value = {}
        with self.assertRaisesRegex(ValueError, "Document is not open"):
            self.ops.generate_mesh("missing", "mesh")

    def test_static_analysis_rejects_bad_material_and_direction_before_mutation(self):
        arguments = ("missing", "Part", [["Part", "Face1"]], [["Part", "Face2"]], [0, 1, 0],
                     10.0, 210e9, 0.3, 7850.0, 2.0)
        with self.assertRaisesRegex(ValueError, "force_n"):
            self.ops.create_static_analysis(*arguments[:5], -1.0, *arguments[6:])
        with self.assertRaisesRegex(ValueError, "three-component"):
            self.ops.create_static_analysis(*arguments[:4], [0, 0], *arguments[5:])


FREECAD_PYTHON = Path.home() / "AppData/Local/Programs/FreeCAD 1.1/bin/python.exe"


@unittest.skipUnless(FREECAD_PYTHON.is_file(), "Isolated FreeCAD Python is unavailable")
class NativeCantileverTests(unittest.TestCase):
    def test_cantilever_mesh_solver_and_analytical_displacement(self):
        """Run real Gmsh + CalculiX and compare a cantilever tip to Euler-Bernoulli."""
        output_root = ROOT / "outputs" / "freecad-mcp-engineering-20261028"
        output_root.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix="freecad-mcp-engineering-20261028-"))
        native = directory / "cantilever.FCStd"
        script = r'''
import glob, json, os, sys, zipfile, shutil
sys.path.insert(0, __ADDON_PATH__)
import FreeCAD as App
from tomme_freecad_bridge.engineering_ops import create_static_analysis, generate_mesh, solve_static, inspect_static_results
save_events=[]
def checked_save(doc, path, initial=False):
    try:
        if initial: doc.saveAs(path)
        else: doc.save()
    except OSError as error:
        candidates=sorted(glob.glob(path+".*"), key=os.path.getmtime)
        complete=[p for p in candidates if zipfile.is_zipfile(p) and
                  "Document.xml" in zipfile.ZipFile(p).namelist() and
                  zipfile.ZipFile(p).testzip() is None]
        if not complete: raise
        archive=zipfile.ZipFile(complete[-1]); names=set(archive.namelist())
        xml=archive.read("Document.xml").decode("utf-8",errors="replace")
        shape_payloads={name for name in names if name.endswith((".brp",".unv"))}
        assert shape_payloads and all(os.path.basename(name) in xml for name in shape_payloads), shape_payloads
        shutil.copyfile(complete[-1],path)
        assert zipfile.ZipFile(path).testzip() is None
        save_events.append({"native_save_error":str(error),"fallback":"validated_zip_copy",
                            "payloads":sorted(shape_payloads)})
doc=App.newDocument("CantileverProof")
beam=doc.addObject("Part::Box", "Beam")
beam.Length=100.0; beam.Width=10.0; beam.Height=10.0
doc.recompute()
# Exact geometric subelements: clamp at x=0, transverse load at x=L.
fixed=[]; tip=[]
for i, face in enumerate(beam.Shape.Faces, 1):
    c=face.CenterOfMass
    if abs(c.x) < 1e-7 and abs(face.Area-100.0)<1e-6: fixed.append([beam.Name,"Face%d"%i])
    if abs(c.x-100.0)<1e-7 and abs(face.Area-100.0)<1e-6: tip.append([beam.Name,"Face%d"%i])
assert fixed and tip, (fixed,tip)
setup=create_static_analysis(doc.Name,beam.Name,fixed,tip,[0,1,0],10.0,210000000000.0,0.3,7850.0,5.0)
mesh_dir=os.path.join(WORK,"mesh-5"); os.mkdir(mesh_dir)
mesh=generate_mesh(doc.Name,setup["mesh_object"],"gmsh",mesh_dir,5.0)
doc.recompute(); checked_save(doc,NATIVE,True)
App.closeDocument(doc.Name)
doc=App.openDocument(NATIVE); doc.recompute()
results=[]
for size in (5.0,2.0,1.0):
    solve_dir=os.path.join(WORK,"solve-%g"%size)
    os.mkdir(solve_dir)
    if size != 5.0:
        mesh_dir=os.path.join(WORK,"mesh-%g"%size); os.mkdir(mesh_dir)
        mesh=generate_mesh(doc.Name,setup["mesh_object"],"gmsh",mesh_dir,size)
    assert mesh["nodes"]>0 and mesh["elements"]>0, mesh
    mesh_obj=doc.getObject(setup["mesh_object"])
    element_types=sorted(mesh_obj.FemMesh.getElementTypes())
    doc.recompute(); checked_save(doc,NATIVE)
    result=solve_static(doc.Name,"Analysis",solve_dir)
    doc.recompute()
    assert result["status"]=="completed", result
    obj=doc.getObject(result["displacement_object"])
    assert obj is not None and hasattr(obj,"DisplacementVectors")
    max_disp=result["max_displacement_mm"]
    deck=open(os.path.join(solve_dir,"FEMMesh.inp"),errors="ignore").read().splitlines()
    cload=next(i for i,line in enumerate(deck) if line.startswith("*CLOAD"))
    load_rows=[]
    for line in deck[cload+1:]:
        line=line.strip()
        if not line: break
        if line.startswith("**"): continue
        node,dof,value=line.split(",")[:3]
        if int(dof)==2: load_rows.append(float(value))
    force_total=sum(load_rows)
    assert abs(force_total-10.0)<1e-6, {"size_mm":size,"force_total_n":force_total}
    I=10.0*10.0**3/12.0
    analytic=10.0*100.0**3/(3.0*210000.0*I)
    results.append({"mesh_size_mm":size,"nodes":mesh["nodes"],"elements":mesh["elements"],
                    "element_types":element_types,"force_total_n":force_total,
                    "max_displacement_mm":max_disp,"analytical_displacement_mm":analytic,
                    "ratio":max_disp/analytic,"selected_time":result["selected_time"],
                    "result_displacements":result["result_displacements"],
                    "input_sha256":result["input_sha256"],"mesh_sha256":result["mesh_sha256"],"solver":result})
    print("MESH_RESULT",json.dumps(results[-1]))
    open(os.path.join(WORK,"results.json"),"w").write(json.dumps(results,indent=2))
    checked_save(doc,NATIVE)
relative_change=abs(results[2]["max_displacement_mm"]-results[1]["max_displacement_mm"])/results[2]["max_displacement_mm"]
assert relative_change < 0.10, {"fine_mesh_relative_change":relative_change,"results":results}
assert abs(results[-1]["ratio"]-1.0)<0.25, {"fine_mesh_analytical_ratio":results[-1]["ratio"],"results":results}
checked_save(doc,NATIVE); App.closeDocument(doc.Name)
doc=App.openDocument(NATIVE); doc.recompute()
assert doc.getObject("Analysis") is not None
current=inspect_static_results(doc.Name,"Analysis")
assert current["status"]=="current" and current["max_displacement_mm"]>0, current
force_obj=next(obj for obj in doc.getObject("Analysis").Group if obj.isDerivedFrom("Fem::ConstraintForce"))
original_force=force_obj.Force
force_obj.Force="20 N"; doc.recompute()
changed=inspect_static_results(doc.Name,"Analysis")
assert changed["status"]=="stale" and changed["max_displacement_mm"] is None, changed
assert "force_constraint" in changed["changed_inputs"], changed
force_obj.Force=original_force; doc.recompute()
restored=inspect_static_results(doc.Name,"Analysis")
assert restored["status"]=="current" and restored["max_displacement_mm"]>0, restored
selected_result=doc.getObject(restored["selected_result"])
selected_result.removeProperty("TommeInputSnapshotSha256")
unresolved=inspect_static_results(doc.Name,"Analysis")
assert unresolved["status"]=="unresolved" and unresolved["max_displacement_mm"] is None, unresolved
open(os.path.join(WORK,"result-inspection.json"),"w").write(json.dumps(
    {"after_reopen":current,"after_force_edit":changed,"after_force_restore":restored},indent=2))
print("FINAL_RESULT",json.dumps({"meshes":results,"fine_mesh_relative_change":relative_change,
                                "evidence_directory":WORK,"roundtrip":"validated_zip_copy" if save_events else "native_save",
                                "inspection_after_reopen":restored["status"],"force_edit":"stale_detected_and_restored",
                                "save_events":save_events}))
'''
        script_path = directory / "run.py"
        script_path.write_text(script.replace("__ADDON_PATH__", repr(str(Path(__file__).resolve().parents[1] / "addon"))).replace(
            "NATIVE", repr(str(native))).replace("WORK", repr(str(directory))))
        env = os.environ.copy()
        process = subprocess.run([str(FREECAD_PYTHON), "-I", str(script_path)], cwd=directory,
                                 env=env, text=True, capture_output=True, timeout=600)
        preserved = output_root / ("cantilever-" + directory.name.rsplit("-", 1)[-1])
        shutil.copytree(directory, preserved)
        (preserved / "process-output.txt").write_text(process.stdout + "\n--- STDERR ---\n" + process.stderr)
        self.assertEqual(process.returncode, 0, process.stdout + "\n" + process.stderr)
        self.assertRegex(process.stdout, r'"roundtrip": "(?:native_save|validated_zip_copy)"')

