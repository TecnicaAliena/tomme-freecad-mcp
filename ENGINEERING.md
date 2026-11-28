# Engineering drawings and FEM

This package now exposes high-level drawing/FEM operations in
`addon/tomme_freecad_bridge/engineering_ops.py`. They execute in the isolated
FreeCAD 1.1.4 process. Host Python must not import FreeCAD or OCC modules.

## TechDraw mechanical sheet

`create_mechanical_drawing` builds a native `TechDraw::DrawPage`, native
front/top/right projection group, and edge-referenced dimensions through
`freecad_ai_bridge.techdraw_ops`. Every dimension requires a caller-provided
projected selection and paper position; the workflow does not infer functional
dimensions or create GD&T. Optional BOM rows are caller-authored text on the
sheet. A title is placed in the template title field only when the selected SVG
template exposes a known editable title key; otherwise it is rendered as a
note. Projection convention is reported only when the installed native object
exposes it; the workflow does not assert first-angle or third-angle. Export
remains the existing native TechDraw PDF/SVG operation.

## Static FEM workflow

1. `create_static_analysis` creates a native `Fem::FemAnalysis`, CalculiX
   static solver, material, fixed constraint, force constraint and native
   Gmsh or Netgen mesh object.
2. Provide exact object/subelement references for supports and loaded regions,
   a nonzero XYZ force direction, force in N, Young's modulus in Pa, Poisson
   ratio, density in kg/m³, and target mesh size in mm. The force direction is
   represented by a hidden native line in the document so CalculiX receives
   the specified vector. The material modulus is converted from Pa to MPa
   (N/mm²) for FreeCAD FEM's millimetre model convention.
3. `generate_mesh` executes the selected native mesher. Gmsh's working folder
   must be an existing absolute writable path; the operation routes FreeCAD's
   `GmshTools` temporary files there because FreeCAD 1.1's `prepare()` does not
   forward the mesh object's working-directory property.
4. `solve_static` runs FreeCAD FEM's CalculiX input writer, solver and FRD
   result importer. A successful return requires a native result object. It
   selects the latest native result time and stores result time, solver input
   SHA-256, mesh SHA-256, source BREP SHA-256 and a canonical snapshot of
   material, supports, force direction/magnitude, mesh settings and solver.
5. `inspect_static_results` recomputes that snapshot without rerunning the
   solver. It reports results as `current` only while the source BREP, mesh,
   material and boundary conditions match. Changed inputs mark cached values
   `stale`, set the valid displacement field to null and expose the old value
   separately as cached data.

Every failure remains visible as an exception or a `failed` solver result.
Passing `isValid()` or obtaining a solver result is not a structural
certification. Mesh convergence, singularities, contact, buckling, fatigue,
loads, safety factors and suitability for manufacture require separate
engineering review. Peak stress at an ideal fixed edge may be singular and
must not be presented as a certified stress limit.

## Reproducible cantilever evidence

`tests/test_engineering_native.py` runs a real isolated FreeCAD Python process,
meshes a 100 × 10 × 10 mm solid cantilever with Gmsh at 5, 2 and 1 mm, saves
and reopens the FCStd, runs CalculiX 2.22 at each refinement, imports native
FRD results and compares the maximum displacement with Euler–Bernoulli theory.
The benchmark uses `E = 210 GPa`,
`ν = 0.30`, `ρ = 7850 kg/m³`, and a 10 N transverse end-face load. For
`I = b h³ / 12`, the ideal beam estimate is
`δ = F L³ / (3 E I) = 0.01905 mm`. The writer's summed transverse nodal load
is checked against 10 N. The 5 mm mesh has 198 nodes and gives 0.011289 mm;
the 2 mm mesh has 1,743 nodes and gives 0.016767 mm; the 1 mm mesh has 10,620
nodes and gives 0.018491 mm. The fine result is within 2.92% of beam theory
and differs 9.33% from the 2 mm result. This is limited evidence for this
benchmark, not general convergence or structural certification. The test
checks solver exit, element and node counts, load conservation, input and mesh
hashes, imported result time, and a saved-document reopen. In the CLI-only
FreeCAD test runtime, `saveAs` can fail its Windows atomic rename after writing
a valid FCStd temporary ZIP; the test records that error, verifies the complete
archive and required geometry/mesh payloads, copies it to the target path, and
reopens it. The dedicated FreeCAD GUI E2E separately verified native document
save/reopen; the CLI fallback remains specifically for this isolated test
runtime. Gmsh has been exercised end to end. Netgen's API and mesh object are
present in this FreeCAD installation but have not been run through a benchmark.

## Runtime and license notes

Validation runtime: FreeCAD `1.1.4`, build revision
`4fd3bf320d9566a27e60069fc8387448aaa3a094`; FEM workbench and Gmsh are shipped
with that FreeCAD installation. CalculiX reports version `2.22`; its executable
is shipped in the same `bin` directory. The runtime versions and binary
locations were inspected locally; no external runtime download was needed.

FreeCAD and its FEM workbench are distributed under LGPL-2.1-or-later. Gmsh is
distributed under GPL-2.0-or-later; CalculiX is distributed under GPL-2.0-or-
later. Check the notices accompanying the exact installed binaries before
redistribution. This package does not bundle or redistribute those runtimes.
