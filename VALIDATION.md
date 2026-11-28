# Qualification of the First Integration — October 20, 2026

## Provenance and scope

Base: JakobThiessen/FreeCad_MCP_Server, commit
`f1ca258fb1aa4cc60add294cf3b1090157073097`, MIT. Core host and bridge were copied
with their license and attributions into `upstream/`; Tomme integration
components are separate. No merging of twelve servers or copying of
implementations with unverified licenses. Full snapshot comparison:
`../research/FREECAD-MCP-CONFRONTO-20261020.md`.

The catalog exposes 199 structured tools: 193 from core (the core's unrestricted
Python executor is not exposed), five SheetMetal tools, and one Tomme catalog.
There are no domain filters, reduced profiles, or exclusions of already
implemented CAD tools. The count does not demonstrate complete coverage of
every FreeCAD API or testing of every parameter combination.

SheetMetal creates real SMBendWall and SMUnfold features. A flat base uses
native Sketcher + Pad; thickness is governed by a sketch property and an
expression on the Pad. This avoids the dependency cycle that arises when the
Pad is linked to a property on its containing Body.

## Current evidence

- Setup.ps1 was run: local environment, MCP SDK 1.30.0, host package installed,
  and opencode.local.json generated. The script now checks native command exit
  codes and does not report success after a failed pip command.
- 59 automated tests passed in the final suite: contracts/bridge/core,
  full-catalog selection, and Python client; the suite also includes a real
  SheetMetal test in an isolated FreeCAD subprocess.
- Native SheetMetal test: fully constrained base, SMBendWall, proxy and solids,
  live governing properties, thickness and length change/restore,
  save/reopen, SMUnfold development updating after a body modification,
  rejection of incompatible parameters, faces, and references, and rollback
  of an injected error after proxy creation with Tip restored.
- End-to-end test: real MCP stdio → XML-RPC on a separate port → GUI queue →
  FreeCAD 1.1.4. Full catalog, new documents, sketch DoF=0 without Block,
  analytical volume, dimension edit, undo/redo, three components and two
  Fixed plus Grounded joints, DoF=0, solver restoring a perturbed position,
  no interference in the three pairs, sheet metal base/bend/unfold, rejections
  without mutations, STEP export, FCStd reopened with live proxies, and
  assembly resolved again.
- The real OpenCode CLI showed `tomme-freecad connected`. No remote OpenCode
  model was called for this check.

Final reports in the host repository (not included in the portable ZIP):

- `outputs/freecad-mcp-tests-release-20261020.log`
- `outputs/freecad-mcp-sheetmetal-20261020/native-sheetmetal-test.json`
- `outputs/freecad-mcp-release-validation-20261020/report.json`

MCP reports contain exposed schemas, arguments, responses, timings, gates,
dedicated process identification, and hashes of the modules used. Test
processes are closed only through the PID created by the test; the user's GUI
and documents are not used.

## Corrections and remaining limits

The qualification corrected: bootstrap macro root, inclusion of core in the
installable Python package, initially independent/cyclic thickness dimension,
Tip restoration after rollback, K-factor convention schema, and missing
descriptions/units in two MCP parameters. Logs from failed attempts remain in
their respective test outputs.

Testing of every variant of the 199 tools is not complete. Additional
SheetMetal functions (fold, relief, junction, and others) remain to be
integrated; they are not hidden by a profile. Draft and TechDraw are in the
core catalog, but have not yet received a new extensive end-to-end test in
this project. FEM is a future, low-priority phase, as requested. Deployment
on a locked-down machine, different versions, or rollback of file operations
has not been validated; a client timeout does not guarantee cancellation of
an already-running CAD operation. Loopback is neither authentication nor a
sandbox.

A portable package does not prove installation on a second PC: acceptance
tests must also be run on the demonstration machine. The unrestricted agentic
workflow depends on the configured LLM and is not equated with the deterministic
tests recorded here.
