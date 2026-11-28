# Upstream notice and historical record — English adaptation

This is our **English adaptation** of upstream `Notice.md`, condensed to retain provenance, license context, major technical milestones, and their qualifications. It is not a new upstream statement and does not update the historical status. The immutable source is [JakobThiessen/FreeCad_MCP_Server at `f1ca258fb1aa4cc60add294cf3b1090157073097`](https://github.com/JakobThiessen/FreeCad_MCP_Server/tree/f1ca258fb1aa4cc60add294cf3b1090157073097). The source repository is MIT-licensed; retain the upstream [LICENSE](../LICENSE) with redistributed upstream material. This adaptation does not replace that license or alter attribution.

## Recorded project state

The source documents a FreeCAD MCP bridge, Bridge API 0.11.0 and Python package 0.1.0 in the cited audit period. It records implementation and testing in stages, but repeatedly distinguishes technical checks from full roadmap or release acceptance. The following dates, versions, and test counts are historical claims from that snapshot, not independently updated status.

### Stage 12a — October 10, 2026

The snapshot reports 194 tools and checks on Windows GUI FreeCAD 1.1.1 Build 20260414 (native Python 3.11.14), with host Python 3.10.11 and MCP 1.27.1. It reports 55 host tests, 59 native regressions, and 30 MCP gates (15 per run), including normal mode with raw Python disabled and 113 negative checks per run.

Two fixes are described: `capture_view` preserves and restores camera state and activation for other documents; `assembly_create_joint` creates the native ViewProvider required to avoid a `redrawJointPlacements` error after reopening. Already-malformed saved joints were not migrated. The wheel contained the host package, not the add-on.

**Stage 12 was not complete.** Stages 12b (audit individual variants), 12c (add-on installation/update/restart and process-loss acceptance), and 12d (overall release acceptance) remained open. The standard installation was not changed. FEM was excluded; CAM and BIM were not enabled.

### Earlier staged work

- **Stages 11b/11c (October 9, 2026):** The source reports five Mesh tools and two exchange tools for STEP AP214/AP242, ASCII/binary STL, OBJ, and planar DXF/SVG. Tests covered bounded repair, conversion, round trips, loss warnings, and selected geometry and hierarchy properties. Results were static; the notice expressly disclaims universal healing and broad guarantees for per-face/link color palettes or other patch versions. This entry says Stage 12, CAM, BIM, and FEM had not started.
- **Stage 11a (October 9, 2026):** Five Draft tools covered eight element variants and parametric XYZ/polar arrays. The recorded checks were on FreeCAD 1.1.1 Build 20260414. This was not full Stage 11 acceptance: Mesh and extended exchange remained open, and 1.1.4 was not tested for 11a.
- **Stage 10b (October 9, 2026):** TechDraw drawing workflows, including A5 acceptance workflows, were reported checked separately on FreeCAD 1.1.1 Build 20260414 and 1.1.4 Build 20260928. The notice limits capability claims to those tested GUI patch versions and disclaims universal topology, drawing quality, and manufacturing guarantees.
- **Stage 10a (October 9, 2026):** Seven TechDraw tools for pages, templates, views, inspection, layout, and PDF/SVG export were a partial stage. The entry did not claim full Stage 10/A5 acceptance; later 10b entries report subsequent checks.
- **Earlier audit / security behavior:** Raw Python and XML-RPC `execute` were disabled by default. Developer opt-in via `FREECAD_MCP_ALLOW_RAW_PYTHON=1` was explicitly not a sandbox. Loopback had no authentication, so trusted local clients, documents, and paths remained necessary. The notice also describes queued jobs as process-local and running CAD work as not reliably cancellable.

These milestone descriptions are summaries. Exact gates, environment details, failed intermediate assumptions, and limitations belong to the original audit and handoff records at the pinned snapshot. In particular, the source documents a mistaken early expectation for `techdraw_scrub_edges` output that native tests disproved; that expectation was corrected and not counted as a successful result.

## License and provenance

The upstream repository identifies its license as MIT. Preserve the upstream copyright and permission notice from [LICENSE](../LICENSE) when redistributing covered material. This notice is an English-language derivative summary of upstream documentation, with the source identity and immutable snapshot linked above. It does not claim authorship of the upstream software or documentation.
