# MCP Coverage for Automatic Machine Mechanical Design

Assessment dated October 28, 2026. Inventory is derived from local code;
registration, workbench integration, and validation of a real case are treated
separately. No workbench is excluded from the catalog by profile.

## Functions available before this extension

- Sketcher: geometry, slots, fillets, external references, geometric and
  dimensional constraints, constraint editing, and solver inspection.
- PartDesign/Part: pads, pockets, including threaded holes, revolutions,
  sweeps/lofts, chamfers/fillets, patterns, datums, booleans, and geometric
  checks.
- Assembly: App::Link components, grounding, fixed/revolute/cylindrical/
  slider/ball joints, solver/inspection, and static interference checks.
- SheetMetal: flat base, native SMBendWall, inspection, and official SMUnfold.
- Draft and TechDraw: elements/arrays, pages, projections, sections, details,
  dimensions, annotations, and export. These commands exist but do not amount
  to a complete automatically validated drawing workflow.
- Documents, dependencies, spreadsheet/expressions, import/export, and external
  Python API using the same MCP bridge.

Previous release checks are described in VALIDATION.md; do not automatically
extend their results to the new tools.

## Fasteners: required integration

Selected backend: [Fasteners Workbench](https://github.com/shaise/FreeCAD_FastenersWB).
The addon creates parametric objects and can link their position and orientation
to a circular edge, with offset and inversion. Do not replace these objects
with hand-drawn screw solids.

Dedicated gateway commands registered:

- `fasteners_capabilities`: actual workbench availability.
- `fasteners_catalog`: workbench standards and options, mounting contract.
- `fasteners_mount_stack`: screw, head-side washer, nut-side washer, and nut.
- `fasteners_mount_threaded_hole`: screw and washer on a threaded hole.

Select types actually supported by the catalog, including self-locking nuts
and toothed/safety washers where available. A type not present must be reported
as unavailable; do not silently substitute another. In the verified Fasteners
0.5.67 checkout, self-locking nuts include DIN985 and various ISO series;
DIN6797, DIN6798, and DIN127 are not registered. Toothed washers and wedge-lock
systems therefore require further integration with manufacturer data/models;
they are not already implemented. A washer represented in CAD does not certify
anti-loosening effectiveness. Strength, preload/torque, nut reuse, and surface
compatibility specifications require component and joint data.

Check references, nominal dimensions, length, clamped stack, useful thread
engagement, and hole bottom. Keep geometric interferences, intended contacts,
simplified threads, and joint verification separate. Do not select a
diameter/thread based only on visual similarity.

## Electrical harness

Selected backend: [Cables](https://github.com/sargo-devel/Cables), supporting
WireFlex paths, parametric cables, and connectors/terminals. Upstream declares
alpha status: versions and roundtrip must be verified, not assumed. Code
license: LGPLv3; upstream model libraries: CC BY 4.0.

The `harness` domain is for physical wiring: path, envelope, length, attachment
points, and BOM. It is not a complete electrical CAD system. It does not
automatically determine conductor cross-sections, protection, EMC, pinout,
regulatory separation, or machine compliance.

First level: creation/inspection of native paths and cables, custom geometric
connectors, and BOM. Conductor cross-section, actual cable diameter, minimum
radii, endpoints, and extra lengths must be explicit when required. Expose
and correct any workbench defaults; do not present them as manufacturer
specifications.

## Gaps in a complete machine workflow

| Area | Current coverage | To complete and validate |
|---|---|---|
| Fasteners | Multi-part stacks on instances, explicit patterns, associative update, and BOM | Automatic pattern recognition, preload, and tool access |
| Harness | Cables extension in this revision | Persistent pin-to-pin connections, branched harnesses, cable clamps, ducts, cable carriers, obstacle routing, minimum radii and assembly motion, wire lists and cut lengths |
| Welded fabrication | Geometry achievable with Part/PartDesign | Dedicated profiles/tubes, cutting/joints, weld beads and symbols, cut list, and post-weld machining |
| SheetMetal | Base, bent walls, and unfold | Bend along line, junction, relief, hems and workbench variants; multi-thickness handling for separate components; production DXF and shop parameters |
| Assembly/kinematics | Native joints, static collisions, and sampled motion with restoration | Transmission relations, cams, sequences/strokes, continuous collisions and full envelopes, configurations, and singularity analysis |
| Transmissions | Parametric stepped shafts, pulley/sprocket envelopes, tangent paths for belts/chains | Keyways/keys, dedicated bearings, actual teeth/grooves, sizing/tensioning |
| Commercial library | Persistent STEP/FCStd catalog with revision, metadata, hashes, and Link reuse | Automatic supplier acquisition, orderable part-number checks, and portable dependency delivery |
| BOMs | Machine BOM by occurrence, commercial parts and fasteners grouped, CSV with integrity gate | Complete manufacturing classification and dependency delivery |
| Drawings | Three native views, explicit dimensions, BOM annotation, verified PDF/SVG export | Verified workflows for geometric tolerances, fits, roughness, welds, drilling/threads, title blocks/revisions; avoid automatic dimensions without functional meaning |
| Mechanical verification | Measurements, BOP/volume/interference available | Traced calculations for joints, shafts, guides, and transmissions; masses/inertias with documented materials; tolerance stack-up |
| FEM | Linear isotropic static, Gmsh/CalculiX, result provenance checks | Contact, nonlinear analysis, fatigue, and modal analysis |
| Cross-cutting reliability | GUI queue, RPC allowlist, rollback for various operations | Provenance/versions for all addons, multi-object undo/redo, portable external dependencies, error and reopen tests for every new feature |

These are implementation or validation gaps, not deliberately hidden features.
Revision 0.3 addresses fasteners, transmissions, machine management, and
drawings/FEM; remaining limits are listed in the table.

## Installing addons in the isolated process

External addons are not bundled in the ZIP or silently installed in the user's
FreeCAD profile. Install them through Addon Manager or prepare local checkouts
of the verified versions. Configure the package:

```text
python configure_addons.py --fasteners "C:\percorso\Fasteners" --cables "C:\percorso\Cables"
```

The local file `config/addons.json` records the paths; it is not distributed.
Alternatively, `TOMME_FASTENERS_PATH` and `TOMME_CABLES_PATH` are available.
Bootstrap also looks for conventional installations in AppData/FreeCAD/Mod.
After configuration, restart only the bridge's dedicated instance. Python/CAD
dependencies remain in the isolated FreeCAD environment.

Actual test outcomes for this extension must be recorded in the validation
report along with addon commits and demonstration files.
