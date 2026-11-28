"""Native TechDraw drawing and FEM setup helpers for the dedicated FreeCAD process.

All references are FreeCAD object names and B-rep subelement names.  These
helpers deliberately require the caller to provide engineering dimensions,
material constants and boundary references; they do not infer design intent.
"""
import math
import os
from pathlib import Path
import shutil
import subprocess
import hashlib
import json
from contextlib import contextmanager

import FreeCAD as App


def _document(doc_name):
    doc = App.listDocuments().get(doc_name)
    if doc is None:
        raise ValueError("Document is not open: " + str(doc_name))
    return doc


@contextmanager
def _engineering_transaction(doc, label):
    """Use bridge transactions in GUI; provide rollback for CLI integration tests."""
    from freecad_ai_bridge.transactions import document_transaction
    if App.GuiUp:
        with document_transaction(doc, label):
            yield
        return
    before = {obj.Name for obj in doc.Objects}
    try:
        yield
        doc.recompute()
    except Exception:
        for obj in list(doc.Objects):
            if obj.Name not in before:
                doc.removeObject(obj.Name)
        doc.recompute()
        raise


def _mesh_sha256(mesh):
    fem_mesh = mesh.FemMesh
    nodes = sorted((int(key), [round(float(v.x), 12), round(float(v.y), 12), round(float(v.z), 12)])
                   for key, v in fem_mesh.Nodes.items())
    elements = {}
    for category in ("Edges", "Faces", "Volumes"):
        ids = getattr(fem_mesh, category, {})
        if isinstance(ids, dict):
            elements[category] = sorted((int(key), list(fem_mesh.getElementNodes(key))) for key in ids.keys())
        else:
            elements[category] = repr(ids)
    payload = json.dumps({"nodes": nodes, "elements": elements}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _shape_sha256(shape):
    brep = shape.exportBrepToString()
    if not isinstance(brep, str) or not brep:
        raise RuntimeError("FreeCAD did not provide a BREP serialization for source provenance")
    return hashlib.sha256(brep.encode("utf-8")).hexdigest()


def _object_references(values):
    return [[obj.Name, str(sub)] for obj, sub in (values or [])]


def _analysis_input_snapshot(analysis):
    doc = analysis.Document
    if "TommeSourceObjectName" not in analysis.PropertiesList:
        raise ValueError("Analysis is missing source provenance")
    source = doc.getObject(analysis.TommeSourceObjectName)
    if source is None or not hasattr(source, "Shape") or source.Shape.isNull():
        raise ValueError("Analysis source object is missing or has a null Shape")
    material = next((obj for obj in analysis.Group if hasattr(obj, "Material")), None)
    fixed = next((obj for obj in analysis.Group if obj.isDerivedFrom("Fem::ConstraintFixed")), None)
    force = next((obj for obj in analysis.Group if obj.isDerivedFrom("Fem::ConstraintForce")), None)
    mesh = next((obj for obj in analysis.Group if "TommeMesher" in obj.PropertiesList), None)
    if material is None or fixed is None or force is None or mesh is None:
        raise ValueError("Analysis is missing material, constraints, or mesh definition")
    material_data = {str(key): str(value) for key, value in dict(material.Material).items()}
    direction = getattr(force, "DirectionVector", App.Vector(0, 0, 0))
    if not getattr(force, "Direction", None):
        raise ValueError("Force direction reference is missing")
    direction_reference = force.Direction
    direction_ref_data = ([direction_reference[0].Name, list(direction_reference[1])]
                          if isinstance(direction_reference, tuple) and direction_reference[0] else None)
    mesh_size_property = "CharacteristicLengthMax" if mesh.TommeMesher == "gmsh" else "MaxSize"
    snapshot = {
        "schema": "tomme-freecad-fem-input-v1",
        "source_object": source.Name,
        "source_brep_sha256": _shape_sha256(source.Shape),
        "mesh_object": mesh.Name,
        "mesh_sha256": _mesh_sha256(mesh),
        "mesh_backend": str(mesh.TommeMesher),
        "mesh_size": str(getattr(mesh, mesh_size_property)),
        "material_object": material.Name,
        "material": material_data,
        "fixed_constraint": {"object": fixed.Name, "references": _object_references(fixed.References)},
        "force_constraint": {"object": force.Name, "references": _object_references(force.References),
                             "force": str(force.Force),
                             "direction_vector": [round(float(direction.x), 12), round(float(direction.y), 12),
                                                  round(float(direction.z), 12)],
                             "direction_reference": direction_ref_data,
                             "reversed": bool(force.Reversed)},
        "solver": {"object": next((obj.Name for obj in analysis.Group if "TommeSolver" in obj.PropertiesList), None),
                   "analysis_type": str(next((obj.AnalysisType for obj in analysis.Group
                                              if "TommeSolver" in obj.PropertiesList), "unknown"))},
    }
    raw = json.dumps(snapshot, sort_keys=True, separators=(",", ":"))
    return snapshot, hashlib.sha256(raw.encode("utf-8")).hexdigest()


def capabilities():
    """Report installed native drawing and FEM dependencies without guessing."""
    result = {"freecad_version": ".".join(App.Version()[:3]),
              "techdraw_api_available": False, "fem_api_available": False,
              "gmsh_api_available": False, "gmsh_executable": None,
              "gmsh_version": None, "netgen_api_available": False,
              "netgen_runtime_verified": False, "calculix_api_available": False,
              "calculix_executable": None, "calculix_version": None}
    try:
        import TechDraw  # noqa: F401
        result["techdraw_api_available"] = True
    except ImportError:
        pass
    try:
        import Fem  # noqa: F401
        import ObjectsFem  # noqa: F401
        result["fem_api_available"] = True
        from femmesh import gmshtools  # noqa: F401
        result["gmsh_api_available"] = True
        try:
            from femmesh import netgentools  # noqa: F401
            result["netgen_api_available"] = True
        except ImportError:
            pass
        from femtools import ccxtools  # noqa: F401
    except ImportError:
        pass
    bin_dir = Path(App.__file__).resolve().parent
    gmsh = shutil.which("gmsh") or next((str(bin_dir / name) for name in ("gmsh.exe", "gmsh")
                                            if (bin_dir / name).is_file()), None)
    ccx = shutil.which("ccx") or next((str(bin_dir / name) for name in ("ccx.exe", "ccx")
                                         if (bin_dir / name).is_file()), None)
    result["gmsh_executable"] = gmsh
    result["calculix_executable"] = ccx
    for key, binary, args in (("gmsh_version", gmsh, ["-version"]),
                              ("calculix_version", ccx, ["-v"])):
        if binary:
            try:
                completed = subprocess.run([binary] + args, capture_output=True, text=True, timeout=8)
                lines = (completed.stdout + completed.stderr).strip().splitlines()
                result[key] = lines[-1] if lines else "no_version_output"
            except (OSError, subprocess.TimeoutExpired):
                result[key] = "unresolved"
    return result


def _create_mechanical_drawing(doc_name, source_name, template, *, dimensions,
                               bom_rows=None, title=None, name="MechanicalPage"):
    """Make a TechDraw sheet from explicit functional edge dimensions.

    ``dimensions`` entries contain ``kind`` (length/diameter/radius/angle),
    ``selections`` (explicit view edge references), and paper coordinates x/y.
    BOM rows are user-supplied strings rendered as a sheet annotation; no GD&T
    or tolerances are invented.
    """
    from freecad_ai_bridge import techdraw_ops as td
    doc = _document(doc_name)
    source = doc.getObject(source_name)
    if source is None or not hasattr(source, "Shape") or source.Shape.isNull() or not source.Shape.isValid():
        raise ValueError("A valid nonempty source Shape is required")
    if not isinstance(dimensions, list):
        raise ValueError("dimensions must be a list; pass [] to add dimensions in a later selection stage")
    if bom_rows is not None and (not isinstance(bom_rows, list) or any(
            not isinstance(row, str) or not row.strip() or len(row) > 512 for row in bom_rows)):
        raise ValueError("bom_rows must be a list of nonempty user-supplied strings")
    page = td.create_page(doc_name, template, name)
    # Native front, top and right projections; report convention only if the
    # active FreeCAD object exposes it, never infer a projection standard.
    group = td.create_projection_group(doc_name, page["name"], [source_name], [0, 0, 1], 145, 130, 1.0,
                                       name + "Views")
    front = next((v for v in group["views"] if v["name"].endswith("Front")), group["views"][0])
    for index, item in enumerate(dimensions):
        if not isinstance(item, dict) or set(item) - {"kind", "selections", "x", "y", "name"}:
            raise ValueError("Each dimension requires only kind, selections and paper x/y")
        td.create_dimension(doc_name, page["name"], item.get("kind"), item.get("selections"),
                            item.get("x"), item.get("y"), item.get("name", "FunctionalDimension" + str(index + 1)))
    notes = ["BOM (user supplied)"] + list(bom_rows or []) if bom_rows else []
    if title:
        editable = dict(doc.getObject(page["name"]).Template.EditableTexts)
        title_key = next((key for key in ("Title", "DrawingTitle", "Drawing title", "title") if key in editable), None)
        if title_key:
            td.set_layout(doc_name, page["name"], texts={title_key: str(title)})
        else:
            notes.insert(0, str(title))
    if notes:
        td.create_annotation(doc_name, page["name"], notes, 70, 65, 3.0, name + "Notes")
    doc.recompute()
    result = td.inspect_page(doc_name, page["name"])
    result["mechanical_drawing"] = True
    result["dimension_source"] = "explicit caller selections"
    result["title_block_title_key"] = title_key if title else None
    result["gdt"] = "not generated"
    result["bom_rows"] = list(bom_rows or [])
    result["front_view"] = front["name"]
    result["status"] = "ready" if dimensions else "awaiting_dimensions"
    group_obj = doc.getObject(group["name"])
    result["projection_convention"] = (str(group_obj.ProjectionType)
                                        if "ProjectionType" in group_obj.PropertiesList else "not_exposed")
    return result


def create_mechanical_drawing(doc_name, source_name, template, *, dimensions=None,
                              bom_rows=None, title=None, name="MechanicalPage"):
    """Transactional drawing starter; dimensions may be added after view selection."""
    doc = _document(doc_name)
    with _engineering_transaction(doc, "Create mechanical TechDraw sheet"):
        return _create_mechanical_drawing(doc_name, source_name, template,
                                          dimensions=[] if dimensions is None else dimensions,
                                          bom_rows=bom_rows, title=title, name=name)


def _create_static_analysis(doc_name, source_name, fixed_references, load_references, force_direction,
                            force_n, youngs_modulus_pa, poisson_ratio, density_kg_m3,
                            mesh_size_mm, mesher="gmsh", analysis_name="Analysis"):
    """Create a native static FEM Analysis with explicit material and supports.

    Constraint references are lists of exact ``(object_name, subelement)``
    pairs. This setup function never runs the solver; use solve_static() after
    meshing and reviewing the boundary conditions.
    """
    if mesher not in ("gmsh", "netgen"):
        raise ValueError("mesher must be gmsh or netgen")
    for label, value in (("force_n", force_n), ("youngs_modulus_pa", youngs_modulus_pa),
                         ("density_kg_m3", density_kg_m3), ("mesh_size_mm", mesh_size_mm)):
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(label + " must be finite and positive")
    if type(poisson_ratio) not in (int, float) or not math.isfinite(poisson_ratio) or not -1 < poisson_ratio < 0.5:
        raise ValueError("poisson_ratio must be between -1 and 0.5")
    if not isinstance(force_direction, (list, tuple)) or len(force_direction) != 3:
        raise ValueError("force_direction must be an explicit three-component vector")
    direction = App.Vector(*[float(x) for x in force_direction])
    if not all(math.isfinite(float(x)) for x in force_direction) or direction.Length <= 1e-12:
        raise ValueError("force_direction must be finite and nonzero")
    direction.normalize()
    doc = _document(doc_name)
    source = doc.getObject(source_name)
    if source is None or not hasattr(source, "Shape") or source.Shape.isNull() or not source.Shape.isValid():
        raise ValueError("A valid nonempty source Shape is required")
    try:
        issues = source.Shape.check(True)
    except Exception as exc:
        raise ValueError("BOP check unresolved for FEM source: " + str(exc)) from exc
    if issues:
        raise ValueError("BOP check failed for FEM source: " + "; ".join(map(str, issues)))
    def references(refs, label):
        if not isinstance(refs, list) or not refs:
            raise ValueError(label + " must contain exact object/subelement pairs")
        resolved = []
        for item in refs:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                raise ValueError(label + " entries must be [object_name, subelement]")
            obj = doc.getObject(item[0]); sub = item[1]
            if obj is None or obj is not source:
                raise ValueError(label + " must reference the specified source object")
            if not isinstance(sub, str) or not sub.startswith(("Face", "Edge", "Vertex")):
                raise ValueError("Unsupported FEM subelement reference")
            try:
                obj.Shape.getElement(sub)
            except Exception as exc:
                raise ValueError("Unknown FEM subelement reference: " + sub) from exc
            resolved.append((obj, sub))
        return resolved
    fixed = references(fixed_references, "fixed_references")
    loaded = references(load_references, "load_references")
    import Fem
    import ObjectsFem
    analysis = ObjectsFem.makeAnalysis(doc, analysis_name)
    analysis.addProperty("App::PropertyString", "TommeSourceObjectName", "TommeCAD")
    analysis.TommeSourceObjectName = source.Name
    solver = ObjectsFem.makeSolverCalculiXCcxTools(doc, "CalculiXCcxTools")
    solver.AnalysisType = "static"
    solver.addProperty("App::PropertyString", "TommeSolver", "TommeCAD")
    solver.TommeSolver = "CalculiX"
    analysis.addObject(solver)
    material = ObjectsFem.makeMaterialSolid(doc, "MechanicalMaterial")
    mat = material.Material
    mat["Name"] = "UserSpecifiedMaterial"
    # FreeCAD FEM's native structural unit convention uses N/mm^2.
    mat["YoungsModulus"] = "%.12g MPa" % (youngs_modulus_pa / 1e6)
    mat["PoissonRatio"] = "%.12g" % poisson_ratio
    mat["Density"] = "%.12g kg/m^3" % density_kg_m3
    material.Material = mat
    analysis.addObject(material)
    fixed_obj = ObjectsFem.makeConstraintFixed(doc, "ConstraintFixed")
    fixed_obj.References = fixed
    analysis.addObject(fixed_obj)
    force_obj = ObjectsFem.makeConstraintForce(doc, "ConstraintForce")
    force_obj.References = loaded
    force_obj.Force = "%.12g N" % force_n
    import Part
    direction_obj = doc.addObject("Part::Feature", "FEMForceDirection")
    direction_obj.Shape = Part.makeLine(App.Vector(0, 0, 0), direction)
    if direction_obj.ViewObject:
        direction_obj.ViewObject.Visibility = False
    force_obj.Direction = (direction_obj, ["Edge1"])
    force_obj.Reversed = False
    force_obj.addProperty("App::PropertyVector", "TommeForceDirection", "TommeCAD")
    force_obj.TommeForceDirection = direction
    analysis.addObject(force_obj)
    mesh = (ObjectsFem.makeMeshGmsh(doc, "FEMMesh") if mesher == "gmsh"
            else ObjectsFem.makeMeshNetgen(doc, "FEMMesh"))
    mesh.addProperty("App::PropertyString", "TommeMesher", "TommeCAD")
    mesh.TommeMesher = mesher
    analysis.addObject(mesh)
    mesh.Shape = source
    mesh_size_property = "CharacteristicLengthMax" if mesher == "gmsh" else "MaxSize"
    setattr(mesh, mesh_size_property, "%.12g mm" % mesh_size_mm)
    doc.recompute()
    return {"analysis": analysis.Name, "solver": solver.Name, "material": material.Name,
            "youngs_modulus_pa": float(youngs_modulus_pa), "poisson_ratio": float(poisson_ratio),
            "density_kg_m3": float(density_kg_m3), "force_n": float(force_n),
            "fixed_references": [[o.Name, s] for o, s in fixed],
            "load_references": [[o.Name, s] for o, s in loaded], "mesher": mesher,
            "force_direction": list(direction),
            "mesh_object": mesh.Name, "mesh_size_mm": float(mesh_size_mm),
            "source_bop_check": "passed",
            "mesh_status": "created; generate via native FEM mesher", "solver_status": "not_run"}


def create_static_analysis(doc_name, source_name, fixed_references, load_references, force_direction,
                           force_n, youngs_modulus_pa, poisson_ratio, density_kg_m3,
                           mesh_size_mm, mesher="gmsh", analysis_name="Analysis"):
    """Create FEM objects atomically; roll all additions back on setup errors."""
    for label, value in (("force_n", force_n), ("youngs_modulus_pa", youngs_modulus_pa),
                         ("density_kg_m3", density_kg_m3), ("mesh_size_mm", mesh_size_mm)):
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(label + " must be finite and positive")
    if type(poisson_ratio) not in (int, float) or not math.isfinite(poisson_ratio) or not -1 < poisson_ratio < 0.5:
        raise ValueError("poisson_ratio must be between -1 and 0.5")
    if not isinstance(force_direction, (list, tuple)) or len(force_direction) != 3:
        raise ValueError("force_direction must be an explicit three-component vector")
    if not all(type(x) in (int, float) and math.isfinite(x) for x in force_direction) or sum(x*x for x in force_direction) <= 1e-24:
        raise ValueError("force_direction must be finite and nonzero")
    doc = _document(doc_name)
    with _engineering_transaction(doc, "Create native FEM analysis"):
        return _create_static_analysis(doc_name, source_name, fixed_references, load_references,
                                       force_direction, force_n, youngs_modulus_pa, poisson_ratio,
                                       density_kg_m3, mesh_size_mm, mesher, analysis_name)


def _generate_mesh(doc_name, mesh_name, mesher="gmsh", working_dir=None, mesh_size_mm=None):
    """Generate a native mesh using installed Gmsh or Netgen in FreeCAD."""
    if mesher not in ("gmsh", "netgen"):
        raise ValueError("mesher must be gmsh or netgen")
    doc = _document(doc_name); mesh = doc.getObject(mesh_name)
    if mesh is None or not hasattr(mesh, "FemMesh") or "TommeMesher" not in mesh.PropertiesList:
        raise ValueError("mesh_name must identify a structured native FEM mesh created by this operation")
    if mesh.TommeMesher != mesher:
        raise ValueError("Gmsh requires a native Fem::FemMeshGmsh object")
    if working_dir is not None:
        path = Path(working_dir)
        if not path.is_absolute() or not path.is_dir():
            raise ValueError("working_dir must be an existing absolute directory")
        mesh.WorkingDirectory = str(path)
    mesh_size_property = "CharacteristicLengthMax" if mesher == "gmsh" else "MaxSize"
    if mesh_size_property not in mesh.PropertiesList:
        raise ValueError("Selected mesh backend has no supported maximum-size property")
    if mesh_size_mm is not None:
        if type(mesh_size_mm) not in (int, float) or not math.isfinite(mesh_size_mm) or mesh_size_mm <= 0:
            raise ValueError("mesh_size_mm must be finite and positive")
        setattr(mesh, mesh_size_property, "%.12g mm" % mesh_size_mm)
    analysis = mesh.getParentGroup()
    solver = next((o for o in analysis.Group if "TommeSolver" in o.PropertiesList and
                   o.TommeSolver == "CalculiX"), None) if analysis else None
    old_mesh_data = mesh.FemMesh
    old_size_value = getattr(mesh, mesh_size_property)
    old_mesh_digest = getattr(mesh, "TommeMeshSha256", "")
    doc.recompute()
    if mesher == "gmsh":
        from femmesh.gmshtools import GmshTools as Tool
    else:
        from femmesh.netgentools import NetgenTools as Tool
    tool = Tool(mesh)
    if working_dir is not None and mesher == "gmsh":
        # FreeCAD 1.1 GmshTools exposes an explicit working-dir argument but
        # its prepare() path does not pass the mesh object's WorkingDirectory.
        # Keep all generated artifacts in the caller-provided isolated folder.
        original_paths = tool.get_tmp_file_paths
        tool.get_tmp_file_paths = lambda *args, **kwargs: original_paths(str(Path(working_dir)), create=False)
    try:
        success = bool(tool.run(blocking=True))
    except Exception:
        mesh.FemMesh = old_mesh_data
        setattr(mesh, mesh_size_property, old_size_value)
        if "TommeMeshSha256" in mesh.PropertiesList:
            mesh.TommeMeshSha256 = old_mesh_digest
        doc.recompute()
        raise
    doc.recompute()
    count = len(mesh.FemMesh.Nodes)
    if not success or count == 0:
        mesh.FemMesh = old_mesh_data
        setattr(mesh, mesh_size_property, old_size_value)
        if "TommeMeshSha256" in mesh.PropertiesList:
            mesh.TommeMeshSha256 = old_mesh_digest
        doc.recompute()
        raise RuntimeError(mesher + " did not produce a nonempty FEM mesh")
    if solver:
        old_results = [o for o in analysis.Group if o.isDerivedFrom("Fem::FemResultObject")]
        old_mesh_names = [o.Mesh.Name for o in old_results if getattr(o, "Mesh", None)]
        for old_result in old_results:
            doc.removeObject(old_result.Name)
        for old_mesh_name in old_mesh_names:
            if doc.getObject(old_mesh_name):
                doc.removeObject(old_mesh_name)
    digest = _mesh_sha256(mesh)
    if "TommeMeshSha256" not in mesh.PropertiesList:
        mesh.addProperty("App::PropertyString", "TommeMeshSha256", "TommeCAD")
    mesh.TommeMeshSha256 = digest
    return {"mesh_object": mesh.Name, "mesher": mesher, "nodes": count,
            "elements": len(mesh.FemMesh.Faces) + len(mesh.FemMesh.Volumes),
            "element_types": sorted(mesh.FemMesh.getElementTypes()), "mesh_sha256": digest,
            "status": "generated"}


def generate_mesh(doc_name, mesh_name, mesher="gmsh", working_dir=None, mesh_size_mm=None):
    """Generate a mesh inside an owned FreeCAD document transaction."""
    doc = _document(doc_name)
    with _engineering_transaction(doc, "Generate native FEM mesh"):
        return _generate_mesh(doc_name, mesh_name, mesher, working_dir, mesh_size_mm)


def _solve_static(doc_name, analysis_name, working_dir=None):
    """Run CalculiX through FreeCAD's FEM solver toolchain and require results."""
    doc = _document(doc_name); analysis = doc.getObject(analysis_name)
    if analysis is None or analysis.TypeId != "Fem::FemAnalysis":
        raise ValueError("analysis_name must identify a native Fem::FemAnalysis")
    solver = next((o for o in analysis.Group if "TommeSolver" in o.PropertiesList and
                   o.TommeSolver == "CalculiX"), None)
    if solver is None:
        raise ValueError("Analysis has no CalculiX solver")
    if working_dir is not None:
        path = Path(working_dir)
        if not path.is_absolute() or not path.is_dir():
            raise ValueError("working_dir must be an existing absolute directory")
        solver.WorkingDir = str(path)
    doc.recompute()
    from femtools.ccxtools import FemToolsCcx
    tool = FemToolsCcx(analysis, solver)
    old_results = [o for o in analysis.Group if o.isDerivedFrom("Fem::FemResultObject")]
    old_result_names = {o.Name for o in old_results}
    for old_result in old_results:
        if "TommeStatus" not in old_result.PropertiesList:
            old_result.addProperty("App::PropertyString", "TommeStatus", "TommeCAD")
        old_result.TommeStatus = "stale_pending_new_solver_run"
    tool.update_objects()
    tool.setup_working_dir(str(Path(working_dir)) if working_dir is not None else None)
    prerequisites = tool.check_prerequisites()
    if prerequisites:
        raise RuntimeError("CalculiX prerequisites failed: " + prerequisites)
    input_snapshot, input_snapshot_digest = _analysis_input_snapshot(analysis)
    tool.write_inp_file()
    if not getattr(tool, "inp_file_name", "") or not Path(tool.inp_file_name).is_file():
        raise RuntimeError("CalculiX input deck was not written")
    return_code = tool.ccx_run()
    if return_code != 0:
        for old_result in old_results:
            old_result.TommeStatus = "stale_previous_result_solver_failed"
        return {"status": "failed", "reason": "CalculiX exit code %s" % return_code,
                "stdout": getattr(tool, "ccx_stdout", ""), "stderr": getattr(tool, "ccx_stderr", ""),
                "working_directory": tool.working_dir}
    tool.load_results()
    doc.recompute()
    results = [o for o in analysis.Group if o.Name not in old_result_names and
               o.isDerivedFrom("Fem::FemResultObject") and "DisplacementVectors" in o.PropertiesList]
    if not results:
        for old_result in old_results:
            old_result.TommeStatus = "stale_previous_result_native_import_failed"
        return {"status": "failed", "reason": "CalculiX completed without a native result object",
                "result_objects": [], "working_directory": tool.working_dir,
                "input_file": getattr(tool, "inp_file_name", ""),
                "stdout": getattr(tool, "ccx_stdout", ""), "stderr": getattr(tool, "ccx_stderr", ""),
                "files": sorted(os.listdir(tool.working_dir)) if os.path.isdir(tool.working_dir) else [],
                "analysis_members": [{"name": o.Name, "type": o.TypeId} for o in analysis.Group],
                "results_present": bool(getattr(tool, "results_present", False))}
    def result_time(obj):
        import re
        match = re.search(r"Time_([-+0-9.eE]+)_Results", obj.Name)
        return float(match.group(1)) if match else 1.0
    results.sort(key=result_time)
    selected = results[-1]
    input_digest = hashlib.sha256(Path(tool.inp_file_name).read_bytes()).hexdigest()
    mesh_digest = _mesh_sha256(tool.mesh)
    for result_obj in results:
        for prop in ("TommeInputSha256", "TommeMeshSha256", "TommeResultTime", "TommeInputSnapshotSha256",
                     "TommeInputSnapshotJson", "TommeSourceBrepSha256", "TommeWorkingDirectory"):
            if prop not in result_obj.PropertiesList:
                result_obj.addProperty("App::PropertyString", prop, "TommeCAD")
        result_obj.TommeInputSha256 = input_digest
        result_obj.TommeMeshSha256 = mesh_digest
        result_obj.TommeResultTime = "%.12g" % result_time(result_obj)
        result_obj.TommeInputSnapshotSha256 = input_snapshot_digest
        result_obj.TommeInputSnapshotJson = json.dumps(input_snapshot, sort_keys=True, separators=(",", ":"))
        result_obj.TommeSourceBrepSha256 = input_snapshot["source_brep_sha256"]
        result_obj.TommeWorkingDirectory = tool.working_dir
        if "TommeStatus" not in result_obj.PropertiesList:
            result_obj.addProperty("App::PropertyString", "TommeStatus", "TommeCAD")
        result_obj.TommeStatus = "current"
    old_mesh_names = [o.Mesh.Name for o in old_results if getattr(o, "Mesh", None)]
    for old_result in old_results:
        doc.removeObject(old_result.Name)
    for old_mesh_name in old_mesh_names:
        if doc.getObject(old_mesh_name):
            doc.removeObject(old_mesh_name)
    return {"status": "completed", "result_objects": [o.Name for o in results],
            "working_directory": str(getattr(tool, "working_dir", "")),
            "displacement_object": selected.Name, "selected_time": result_time(selected),
            "result_displacements": [{"object": obj.Name, "time": result_time(obj),
                                       "max_displacement_mm": max(obj.DisplacementLengths) if obj.DisplacementLengths else 0.0}
                                      for obj in results],
            "max_displacement_mm": float(max(selected.DisplacementLengths)) if selected.DisplacementLengths else 0.0,
            "input_sha256": input_digest, "mesh_sha256": mesh_digest}


def solve_static(doc_name, analysis_name, working_dir=None):
    """Run CalculiX and import results in an owned document transaction."""
    doc = _document(doc_name)
    with _engineering_transaction(doc, "Run CalculiX static analysis"):
        return _solve_static(doc_name, analysis_name, working_dir)


def inspect_static_results(doc_name, analysis_name):
    """Read native results and compare their recorded inputs with the live model.

    Cached displacement is returned as a valid result only when the source BREP,
    mesh, material, exact supports and force definition still match the snapshot
    used for the solver run.
    """
    doc = _document(doc_name)
    analysis = doc.getObject(analysis_name)
    if analysis is None or analysis.TypeId != "Fem::FemAnalysis":
        raise ValueError("analysis_name must identify a native Fem::FemAnalysis")
    results = [obj for obj in analysis.Group if obj.isDerivedFrom("Fem::FemResultObject") and
               "DisplacementLengths" in obj.PropertiesList]
    if not results:
        return {"status": "no_results", "analysis": analysis.Name, "results": []}
    try:
        current_snapshot, current_digest = _analysis_input_snapshot(analysis)
    except Exception as exc:
        return {"status": "unresolved", "analysis": analysis.Name, "reason": str(exc), "results": []}
    import re
    def time_value(obj):
        if "TommeResultTime" in obj.PropertiesList:
            try: return float(obj.TommeResultTime)
            except (TypeError, ValueError): pass
        match = re.search(r"Time_([-+0-9.eE]+)_Results", obj.Name)
        return float(match.group(1)) if match else 1.0
    results.sort(key=time_value)
    summaries = []
    stale_overall = False
    unresolved = False
    for result in results:
        required = ("TommeInputSnapshotSha256", "TommeInputSnapshotJson", "TommeInputSha256",
                    "TommeMeshSha256", "TommeSourceBrepSha256")
        if any(prop not in result.PropertiesList for prop in required):
            stale, state, changes = None, "unresolved", ["missing_input_provenance"]
            unresolved = True
        else:
            stored = json.loads(result.TommeInputSnapshotJson)
            stale = result.TommeInputSnapshotSha256 != current_digest
            changes = sorted(key for key in set(stored) | set(current_snapshot)
                             if stored.get(key) != current_snapshot.get(key))
            state = "stale" if stale else "current"
            stale_overall = stale_overall or stale
        maximum = float(max(result.DisplacementLengths)) if result.DisplacementLengths else 0.0
        summary = {"object": result.Name, "time": time_value(result), "status": state,
                   "stale": stale, "changed_inputs": changes,
                   "result_time": result.TommeResultTime if "TommeResultTime" in result.PropertiesList else None,
                   "input_sha256": result.TommeInputSha256 if "TommeInputSha256" in result.PropertiesList else None,
                   "mesh_sha256": result.TommeMeshSha256 if "TommeMeshSha256" in result.PropertiesList else None,
                   "source_brep_sha256": result.TommeSourceBrepSha256 if "TommeSourceBrepSha256" in result.PropertiesList else None,
                   "max_displacement_mm": maximum if state == "current" else None,
                   "cached_max_displacement_mm": maximum if state != "current" else None}
        summaries.append(summary)
    selected = summaries[-1]
    status = "unresolved" if unresolved else ("stale" if stale_overall else "current")
    return {"status": status, "analysis": analysis.Name,
            "selected_result": selected["object"], "selected_time": selected["time"],
            "max_displacement_mm": selected["max_displacement_mm"],
            "cached_max_displacement_mm": selected["cached_max_displacement_mm"],
            "stale": selected["stale"], "changed_inputs": selected["changed_inputs"],
            "current_input_snapshot_sha256": current_digest,
            "current_source_brep_sha256": current_snapshot["source_brep_sha256"],
            "results": summaries}
