# Fasteners and Harness Extension Validation — October 28, 2026

Environment: Windows, FreeCAD 1.1.4, bundled Python for CAD tests and a
separate Python 3.12 environment for the MCP server. Dedicated test GUI
processes, with no connection to the user's FreeCAD GUI. No LLM calls in the
deterministic tests and no use of execute_python through the gateway.

## Provenance and commands

External dependencies, not bundled in the package:

- Fasteners 0.5.67: `fddd07af422b7d3a69098b32333711c5eeae184c`.
- Cables 0.4.1: `9d682762bfb0e8b1e0d636fa5367a583e3e627fd`.
- Commits, repositories, licenses, and package.xml hashes are in
  `upstream/optional-addons-20261028.json`.

Commands from the freecad-mcp directory, using its host environment:

```text
.venv\Scripts\python.exe -m unittest discover -s tests
.venv\Scripts\python.exe tests\test_mcp_integration.py ..\outputs\freecad-mcp-release-validation-20261028
.venv\Scripts\python.exe tests\test_machine_mcp_integration.py ..\outputs\freecad-mcp-machine-validation-20261028-e
```

## Verified results

- Full suite: **70 tests passed**, none skipped in the configured local
  environment. The native test requires the respective external addons;
  an addon missing on another PC does not count as a passing test.
- Previous real regression: **64 MCP calls passed**. This test was run during
  integration with a catalog of 211 tools, before adding the dedicated BOP
  check.
- Real extension: **29 MCP calls passed**, final catalog **212 tools**.
  The report saves tool schemas, arguments, responses, dedicated process,
  and SHA-256 hashes of the host/bridge source used. A complete catalog does
  not demonstrate validation of every possible option of the 212 tools.

### Fasteners

- Native FSScrewObject objects with BaseObject linked to the part edge; a
  through-stack of screw/washer/washer/nut and a screw/washer installation
  on a blind hole declared threaded.
- Measurement of the hole, depth, and Fasteners feature thicknesses; checks
  for contacts, shank actually present in the hole, length, unwanted
  interferences, and consistent nominal dimensions. Assembly geometric
  tolerances: contact distance 0.1 mm, unwanted common volume 1e-6 mm³;
  these are not prescribed manufacturing tolerances.
- Native test with a DIN985 self-locking nut; MCP test with ISO4032.
  All four components in the MCP stack pass BOPCheck.
- Rejections: nonexistent edge, inconsistent diameters/threads, screw too
  short, unsupported washer, unknown keys, and an already-open transaction.
  Rollback, undo/redo, moving links, edit, and reopen were verified.
- In the smooth minor-diameter hole test, the simplified screw penetrates
  the minor diameter: outcome explicitly
  `unresolved_thread_geometry_disabled`. A validated helical fit is not
  claimed. Nominal engagement and bottom clearance are separate checks.

### Cables/harness

- WireFlex, ArchCable, ArchCableConnector, and CableTerminal are real
  workbench proxies. Connecting the route endpoint to the terminal through
  the upstream API, geometric BOM, edit, and save/reopen were verified.
- Outer diameter and insulation are consistent for a single-conductor
  section; the requested diameter governs the actual geometric parameter,
  not a descriptive field. Incompatible data are rejected.
- Mechanical envelope with explicit 10 mm radius and explicit zero stripping:
  one solid, valid, and **BOPCheck passed after reopening as well** in the MCP
  test. The native test also verifies 6 mm diameter, governing-dimension edit,
  and volume change.
- Minimum radius: partial comparison against measured arcs; unevaluated
  splines and transitions are not given curvature certification.
- Rejections of inconsistent points/sections/radii and rollback of source
  properties modified by the factory were verified.

## Preserved failures and open limits

Attempts `freecad-mcp-machine-validation-20261028-a`, `-b`, `-c`, and `-d`
remain in the outputs. They respectively identified test error handling,
upstream GUI transactions left open, cable BOP, and reading of undefined
curves. Code/contract errors were corrected.

The geometric cable limitation with stripping **remains open**: the model
with the upstream 8 mm default contains three individually valid/BOP-valid
solids, but the compound fails BOPCheck with SelfIntersect. Pairwise commons
have zero volume and unresolved topology: it has not been proven that this
is only harmless contact. The native test preserves this negative case too;
the successful envelope without stripping does not resolve it.

Still to integrate: toothed washers and uncatalogued anti-loosening systems;
automatic mounting across multiple parts/App::Link; automatic update of the
entire stack after thickness changes; conical bottoms and special seats;
harnesses/branches and multicore wiring, pin lists, and routing with
obstacles/motion. The initial harness BOM does not replace an electrical or
machine BOM. General coverage is in MACHINE-DESIGN.md.

## Outputs to inspect

Paths relative to the TommeCAD2 root:

- `outputs/freecad-mcp-machine-validation-20261028-e/MachineExtensions.FCStd`:
  parametric fixture, through-stack, and harness without stripping.
- `outputs/freecad-mcp-machine-validation-20261028-e/report.json`:
  real MCP test, gates, and source hashes.
- `outputs/freecad-mcp-fasteners-20261028/native-fasteners-test.json`:
  native test of the two installations, with DIN985 variant and separate results.
- `outputs/freecad-mcp-harness/harness-roundtrip.FCStd` and
  `outputs/freecad-mcp-harness/native-harness-test.json`: positive harness
  cases and failed stripping diagnostic. Not all objects in this diagnostic
  document are accepted candidates.

Open with the configured addons/versions, as recorded in the manifest.
File presence or a displayed cache does not replace the gates.
