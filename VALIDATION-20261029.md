# Machine Design Validation — October 29, 2026

Package version: 0.3.0. Full catalog: 232 tools, with no reduced profiles.

## Verified results

- Regression suite: 79 tests passed in 76.627 s. Log:
  `../outputs/freecad-mcp-unit-verified-20261029.log`.
- Full test over real MCP stdio transport and a dedicated FreeCAD GUI process:
  91 calls, successful. Report:
  `../outputs/freecad-mcp-phase2-verified-20261029/report.json`.
- The report records dedicated PID, commands, readiness, SHA256 implementation
  hashes, and responses for individual calls. No automation of the user's GUI
  and no free Python RPC.
- Isolated FreeCAD 1.1.4 runtime. Optional addons and provenance:
  `upstream/optional-addons-20261028.json`. Native dependencies are not
  included in the ZIP.

## Fasteners

Persistent controller for stacks across multiple parts and App::Link
instances; explicit patterns. Real Fasteners module hardware, measurement of
cylindrical hole spans, length/interference checks, and updates after thickness
or position changes. Tests with 3D transforms, remote feature unrelated to
clamp length, misalignment, rejections, and reopening. In the MCP test, two
M5 stacks with DIN985 nuts transition from a 10 mm to 12 mm stack and remain
valid after reopening.

This is not a preload calculation or tool-accessibility check. The pattern is
specified, not guessed. Hole references must be associative.

## Transmissions

Stepped shaft using a fully constrained sketch and native revolution; governing
dimensions and regeneration after reopening. Separate pulley and sprocket
envelopes, with pitch diameter distinct from outside diameter. An open path
around two wheels composed of external tangents and arcs, with a live parametric
sweep; center-distance change verified. Chains are represented as a declared
continuous envelope.

Actual teeth/grooves, keyways/keys, sizing, and tensioning remain. Do not present
the envelopes as manufacturing models of gears or sprockets.

## Machine management

Persistent catalog with original STEP, FCStd model, identity/revision/
configuration, documented technical data, and hashes. Revisions are immutable;
unacceptable geometries are archived separately but excluded from ordinary
reuse. Insertion through Link into a saved document. BOM by occurrence and
CSV, with rejection of tampered or unresolved dependencies. The test uses a
synthetic component explicitly labeled as such, not a real commercial part
number.

Sampled collisions along changes to a native joint frame, with solver and
state restoration. The test detects an intermediate collision of 8 mm3 with
free endpoints. Sampling does not certify continuous collision absence.
Automatic supplier acquisition, verification of orderable part numbers, and
a portable external-dependency package remain open.

## Drawings

Three native TechDraw views, dimensions from explicit projected references,
caller-supplied BOM annotation, PDF/SVG and FCStd save. Fixed hidden-process
export: scene initialization and active-view restoration. For SVG, only
namespace declarations actually present in the original template are restored,
without changing geometry.

PDF rendered and visually checked: views, 100 mm dimension, and notes are
legible on the sheet. The demonstration ISO title block retains placeholder
fields and is not an approved production drawing. Poppler reports warning
`No current point in closepath` on some paths from native PDF export; rendering
is complete, but PDF conformance is not certified. Systematic validation of
GD&T, roughness, welds, revisions, and complex drawings remains open.

## FEM

Linear isotropic static workflow: explicit material, constraints, directed
force, Gmsh and CalculiX 2.22, results import and save/reopen. Persistent
provenance for BRep geometry, mesh, material, constraints, and loads; modified
or unprovenanced results are not exposed as current.

Synthetic 100 x 10 x 10 mm cantilever, E=210 GPa, nu=0.3, density=7850 kg/m3,
transverse force 10 N. Euler-Bernoulli theoretical displacement 0.019047619 mm:

| Mesh size | Nodes | Displacement mm | Error vs. theory |
| --- | ---: | ---: | ---: |
| 5 mm | 198 | 0.011289155 | 40.73% |
| 2 mm | 1743 | 0.016767268 | 11.97% |
| 1 mm | 10620 | 0.018491286 | 2.92% |

The difference between the last two meshes is 9.32%: evidence limited to this
benchmark, not general convergence or structural certification. In the MCP
test, results remain current after reopening; changing 10 → 20 N makes the
state stale and the current value null; restoring 10 N makes it current again.
Netgen API is available but untested. Contact, nonlinear analysis, fatigue,
and modal analysis remain to be implemented/validated.

## Errors found and preserved

Intermediate reports remain in `../outputs/freecad-mcp-phase2-20261029-*` and
`../outputs/freecad-mcp-phase2-final-20261029`:

- Missing metadata in the MCP schema for a parameter: corrected.
- Fixture hole became blind after increasing thickness: correct controller
  rejection; sketch position made associative.
- Uninitialized PDF page and clipped annotation: corrected and visually verified.
- Native SVG omitted template namespace: corrected while preserving original URIs.
- Test expected save fallback even when native save succeeded: corrected.
- Test call used wrong parameter name `properties` instead of `values`: corrected.

The FEM CLI suite preserves and records any validated ZIP-copy fallback when
a Windows atomic rename fails. Native save succeeded in the MCP GUI test.

## Outputs to open

Folder `../outputs/freecad-mcp-phase2-verified-20261029/`:

- `FastenerAssemblyDemo.FCStd`: associative multi-part stack.
- `TransmissionDemo.FCStd`: envelope and parametric path.
- `LibraryMachine.FCStd`, `commercial-library/`, `machine-bom.csv`: keep the
  complete folder for the Links.
- `MotionDemo.FCStd`: assembly used in the collision test.
- `EngineeringDemo.FCStd`, `cantilever.pdf`, `cantilever.svg`, `fem/`:
  drawing and analysis.
- `report.json`: structured evidence.

These are synthetic tests with known dimensions. They are not a test on a
complete industrial machine or a new STEP recognition benchmark. MCP testing
does not use an LLM and does not measure the ability of a specific OpenCode
model.
