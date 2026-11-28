# FreeCAD MCP landscape and release assessment

28 November 2026. Scope: public GitHub repositories discoverable via `freecad mcp in:name,description fork:false`, web searches for FreeCAD/MCP and specific workbenches, and the upstream FreeCAD addon documentation. The first 50 GitHub results include tutorials, clients, wrappers and experiments. The comparison below selects projects with relevant public implementation/documentation and includes separately discovered projects. Search indexing, private repositories and superseded names prevent an exhaustive census. Competitor coverage reflects published source documentation, without a common runtime benchmark.

| Project | Published coverage and comparison | License evidence |
| --- | --- | --- |
| [JakobThiessen](https://github.com/JakobThiessen/FreeCad_MCP_Server) | Direct upstream. 194 documented tools including sketching, parameters, native Assembly, TechDraw, Draft, Mesh, exchange, job/transaction machinery. FEM excluded by its project scope. Keep this attribution prominent. | MIT |
| [neka-nat](https://github.com/neka-nat/freecad-mcp) | Familiar installation via FreeCAD addon plus stdio proxy. Object operations, views and scripting. Simpler onboarding. | MIT |
| [contextform](https://github.com/contextform/freecad-mcp) | Broad CAD/inspection toolset and agent workflows. Secondary comparison for basic modelling, which we inherit from JakobThiessen. | Verify grant before reuse |
| [bonninr](https://github.com/bonninr/freecad_mcp) | GUI bridge with addon metadata, scene and geometry commands. | MIT |
| [lucygoodchild](https://github.com/lucygoodchild/freecad-mcp-server) | Commands for modelling and file operations. | No clear grant found in the material reviewed |
| [spkane Robust MCP](https://github.com/spkane/freecad-addon-robust-mcp-server) | 150+ tools documented, GUI and headless, macro/debugging workflow, parts library and a mature addon install path. Strong alternative for users who need headless operation or workbench development. | Apache-2.0 for code, retains MIT for earlier contributions, CC BY-SA 4.0 for icons |
| [bradsjm Embedded MCP](https://github.com/bradsjm/freecad-embedded-mcp) | In-process HTTP addon with native operations, user context, richer capture, and optional authenticated remote access. Lower setup overhead in FreeCAD and useful comparison for interaction and packaging. | MIT |
| [CREATeNG MCP Bridge](https://github.com/CREATeNG/freecad-mcp-bridge) | Lightweight in-app toggle and permission controls, with scripted access. Advantage for interactive setup and flexible expert workflows. | MIT |
| [sandraschi](https://github.com/sandraschi/freecad-mcp) | Headless/service workflows, installer, web dashboard, assemblies, CFD, BIM and FEM. Broader advertised simulation/deployment scope. | MIT |
| [abhinavpathak9873 CAD MCP](https://github.com/abhinavpathak9873/cad_mcp) | Closest engineering comparison: mates, simple fasteners, folder library, BOM, drawings, Gmsh/CalculiX and interference. Its README describes plain shapes and stateless subprocesses. TommeCAD adds live native features in the tested cases, associative clamp stacks, revisioned components and sampled native joint motion. | MIT |
| [tspspi](https://github.com/tspspi/mcpFreeCAD) | Optional Fasteners, Gears, Curves and A2plus tooling; stdio or authenticated HTTP. Workbench integrations and fasteners therefore already exist elsewhere. | See repository LICENSE.md |
| [yonosoft](https://github.com/yonosoft/freecad-mcp) | Embedded workbench and strict per-operation validation. Another example of structured workflows without generic execution as the core design. | LGPL-2.1-or-later |
| [pitbuild](https://github.com/pitbuild/freecad-mcp-headless) | Headless inspection, measurement, rendering and exchange. Better design fit for document conversion without a desktop session. | MIT |
| [gotree94](https://github.com/gotree94/FreeCAD-Opencode-MCP) | Direct OpenCode-named comparator. OpenCode support alone is no basis for differentiation. | No grant asserted here |
| [dcc-mcp](https://github.com/dcc-mcp/dcc-mcp-freecad) | Typed parametric modelling, exchange, FEM review and advertised native FreeCAD CI on Linux. Relevant comparator for read-back verification and portability. | MIT |
| [ATOI-Ming](https://github.com/ATOI-Ming/FreeCAD-MCP) | FreeCAD panel for macro, document and view workflows. | MIT |
| [proximile](https://github.com/proximile/FreeCAD-MCP) | Headless Docker and vision-assisted workflows. | MIT |
| [blwfish](https://github.com/blwfish/freecad-mcp) | FreeCAD modelling toolset. | LGPL-2.1 (GitHub classification) |
| [GadatheGod](https://github.com/GadatheGod/freecad-mcp-pro) | Advertises parametric modelling and FEM automation. Treat coverage as claimed by the project. | MIT |
| [phoenixwing-org](https://github.com/phoenixwing-org/phoenix-freecad-tools) | FreeCAD tooling and MCP integration. | Apache-2.0 |

## Capability and evidence map

`TOOL-CATALOG.md` inventories each of the 232 public tools, its description and schema-required inputs. Counts are unique names returned by the server. Tool counts across competitors depend on how granular or generic their operations are. Registration is distinct from functional testing.

| Area | TommeCAD capability | Evidence and gaps |
| --- | --- | --- |
| CAD foundation | Document/property editing, parameter expressions, subelement selection, measurement, sketches/constraints, Part, PartDesign, Draft, Mesh, exchange and native Assembly. Batch, job and transaction support. | Direct upstream is the main contributor here. Use contract tests and documented CAD workflows. A 232-tool catalog increases the schema surface that a client may load. No measured model selection or latency advantage. |
| Sheet metal | Native base and flange, inspect and unfold with explicit K-factor. | Native feature/reopen checks. Advanced forming, relief/orlo variants, full production nesting and CAM are outside the tested workflow. |
| Mechanical fasteners | Native Fasteners objects, threaded-hole workflows, explicit repeating clamp stacks across linked occurrences, associative grip update and diagnostics. | Native and MCP regressions. Measured example updates from 10 to 12 mm. Pattern detection, preload, tool access and some washer types remain open. |
| Harness | Paths, cables, connectors, routing inspection, quantities and geometry validation using Cables. | Native examples and known compound BOP limitations in HARNESS.md. Pin-to-pin validation, branched harness and dynamic carriers remain open. |
| Transmission | Stepped shaft from constrained sketch; belt/chain path and envelope; pulley/sprocket envelopes. | Native tests and live center-distance edit. ISO/RPP/AT tables, guides, keys/keyways, groove and tooth geometry remain open. |
| Library, BOM and movement | Immutable STEP/FCStd revisions with hashes, actual occurrences as Links, integrity-checked CSV; native joint solves at requested pose samples. | 2 linked copies group into one BOM line; 8 mm³ collision found at intermediate state and original placements restored. Supplier download and continuous collision detection remain open. |
| Drawing and FEM | Native TechDraw views and dimensions, BOM annotation, SVG/PDF. Single-solid linear static Gmsh/CalculiX; saved result provenance. | Measured PDF/export, solver result within 2.92% of beam theory for one benchmark, and changed load marks cached result stale. Advanced GD&T, contact and nonlinear analysis remain open. |
| Environment | Windows CMD setup and OpenCode stdio, separate FreeCAD process and structured RPC. | Deployment validated on Windows/FreeCAD 1.1.4. No equivalent macOS/Linux release, no authenticated remote service, and isolated GUI required. |

The publishable niche is programmable machine-design workflows that leave editable native FreeCAD objects and include reproducible checks. List the verified workflows and their boundaries. A claim of fastest, largest or best overall would require comparative runtime and agent benchmarks.

## License and distribution

Retain MIT for TommeCAD and the MIT-derived code. Keep JakobThiessen's copyright and the full upstream license and notices. Competitor licenses inform this choice and give no rights to their code beyond their respective grants. FreeCAD, SheetMetal, Fasteners, Cables, Gmsh and CalculiX are separately installed runtimes/workbenches. The repository and release ZIP include the integration code and dependency documentation, without shipping those runtimes. Reassess obligations before copying their source or bundling their binaries. This is a release policy, not a legal opinion.

## FreeCAD extension feasibility

Feasible and useful as a companion for people who want to discover and update the bridge inside FreeCAD. A full modelling workbench is unnecessary for the existing tool surface. A small launcher/status component could show the active port, versions and optional workbenches and start or stop the dedicated bridge on explicit action. Keep the MCP host and pinned SDK in their separate Python 3.12 environment, with an OpenCode configuration generated for the local installation. The existing Windows ZIP and CMDs provide that host setup today.

Prototype the companion with `package.xml` using the current [FreeCAD Addon Academy](https://freecad.github.io/Addon-Academy/Guides/Publishing/Indexed). Test installation, update, restart and uninstall through a custom repository on a fresh profile, including a missing host and missing optional workbenches. Prefer explicit start and loopback-only transport. The present loopback bridge has no per-client authentication and is intended for trusted local tools. Review permissions and lifecycle before offering operation in the user's regular live design session. Submit to the [FreeCAD addon index](https://github.com/FreeCAD/Addons) after this test. The 0.3 series portable package is already a useful GitHub release on its own.
