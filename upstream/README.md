# FreeCAD MCP Server — English Reference Adaptation

This file is an **English adaptation** of the upstream project README. The immutable source snapshot is [JakobThiessen/FreeCad_MCP_Server at `f1ca258fb1aa4cc60add294cf3b1090157073097`](https://github.com/JakobThiessen/FreeCad_MCP_Server/tree/f1ca258fb1aa4cc60add294cf3b1090157073097). This summary preserves the source's stated capabilities, qualifications, and historical status; consult that snapshot for the complete original documentation and source context. The upstream project is MIT-licensed; see the repository's [LICENSE](../LICENSE).

## Project

The project connects Claude and other AI assistants to a running FreeCAD instance through MCP. Its Python MCP server communicates over local XML-RPC with a FreeCAD workbench add-on, which queues operations onto FreeCAD's GUI thread. The documented tool set grew to 194 tools across documents, selection and measurement, Sketcher, Part, PartDesign, native Assembly, TechDraw, Draft, Mesh, and file exchange. It does not implement every FreeCAD workbench or feature.

The source README records staged development: structured contracts and safe document operations; revision-checked geometric selection and measurements; sketch editing and constraints; native PartDesign features; static Part-shape operations; process-local jobs; native Assembly joints and static collision checks; then TechDraw, Draft, Mesh, and exchange work. Some generated shapes are static and do not recompute parametrically from later source edits. Refer to the source snapshot's contracts, coverage matrix, and audit for operation-level conditions.

## Safety and normal operation

- Free Python execution is disabled by default, including direct RPC `execute`. `execute_python` remains registered for compatibility but is not a CAD workaround. Structured tools use an allowlist and the GUI queue.
- Developer mode requires setting `FREECAD_MCP_ALLOW_RAW_PYTHON=1` in the FreeCAD process environment before starting the bridge. This grants code execution with FreeCAD's process privileges; it is **not a sandbox**.
- The XML-RPC listener is loopback-only and has no authentication. Use only trusted local clients and documents; do not expose or forward the port.
- File open, save, and export operations may read or overwrite local files. Check paths before calling them.
- Add-on and host package should be updated together, followed by an MCP process restart and capability/path verification. Installation is not automatic.

## Installation outline (as documented upstream)

1. Copy `freecad_addon` to FreeCAD's `Mod` directory. On Windows, confirm the actual user data path with `FreeCAD.getUserAppDataDir()`; versioned paths vary by FreeCAD release.
2. In the cloned repository, create and activate a Python virtual environment, then run `pip install -e .`.
3. Configure the MCP server in Claude Desktop or use the included VS Code `.vscode/mcp.json`. Set `PYTHONPATH` to the repository's `src` directory, or point to the virtual environment's Python executable.
4. Start FreeCAD with the add-on loaded, then connect using the MCP `connect` tool.

These are reference instructions from the upstream snapshot, not a guarantee for every operating system or FreeCAD version. See upstream documentation for platform-specific commands and current requirements.

## Translated prompt examples

> “Create a 20 × 20 × 20 mm cube with a 2 mm fillet on every edge.”

The documented workflow connects, creates a document and PartDesign body, creates an XY sketch and rectangle, pads it 20 mm, fillets the twelve pad edges, and captures an isometric view.

## Scope and qualifications

- FreeCAD must be running for GUI updates; this is not a headless workflow.
- Edge and face names can change after recompute (the topological naming problem). Revision-checked selections should be reacquired after mutations.
- Assembly support requires FreeCAD 1.1. Exact degrees of freedom are reported only for a fully connected, acyclic joint tree with exactly one grounded component. Motion is discrete and collision checking static; there is no dynamics or safety guarantee.
- PartDesign loft and sweep operations create solids; `solid=False` is explicitly rejected. Several Part construction, offset, and repair results are static derivations. Repair has a stated tolerance limit and is not a universal healing guarantee.
- TechDraw and other capability flags are version-sensitive. A tested patch version is not evidence for all versions or all model variants.
- FEM is excluded; CAM and BIM are not enabled.

## Historical status recorded in the snapshot

The README's status notes are dated and must not be read as current upstream status. Its October 10, 2026 entry reports Stage 12a checked on FreeCAD 1.1.1 (Build 20260414): 55 host tests, 59 native regressions, and 30 MCP gates across two runs, with raw Python disabled. Stages 12b–12d remained open: variant audit, add-on installation/update and process-loss acceptance, and overall release acceptance. The note explicitly says Stage 12 was not complete. Earlier entries describe their own stage-specific checks and limits; passing a stage did not establish complete roadmap or release acceptance.

The source also reports that its tested environment was Windows GUI FreeCAD, not Linux, macOS, headless mode, older versions, or a future FreeCAD 2.x runtime. Temporary test reports were not a permanent release archive. These qualifications are part of the historical record.
