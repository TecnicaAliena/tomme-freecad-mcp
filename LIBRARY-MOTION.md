# Library, bill of materials, and motion checks

## Persistent commercial library

`library_register_step` ingests a STEP file identified by manufacturer, part
number, configuration, internal ID, and revision. It keeps an original copy,
SHA-256 hash, technical metadata with declared provenance, and a FreeCAD
document with the imported structure. Before accepting a revision for
geometric reuse, it checks validity/BOP, saves, and reopens the document. If a
solid or compound fails the gates, it is still archived with status
`archived_geometry_needs_review` and `accepted=false`. Normal assembly
insertion rejects it. In particular, a commercial assembly with interference
or contact between solids may need review. A failed BOP check on the compound
is not turned into a pass just because its individual solids are valid. The
workflow does not reconstruct the commercial component's design history. The
imported solid is intentional for this application.

Each revision contains `originali/source.step` (or `.stp`), `model.FCStd`, and
`component.json`. An existing revision is never overwritten. `library_search`
searches local metadata, and `library_inspect` checks hashes. Specifications
missing from the catalog are not inferred from shape alone. Each supplied data
item must have `value`, `unit`, and `origin`; manufacturer-declared data must
also include `source`. Measurements from the import are kept separately. STEP
header units are not yet interpreted explicitly. Measurements returned by
FreeCAD are normalized to millimeters.

`library_insert_component` uses an App::Link to the exact revision. Save the
destination document first: FreeCAD requires a persistent owner for external
links. File hashes and the open master's geometry/metadata are checked before
insertion. An in-memory change to the master is not accepted as though it
belonged to the original revision.

The library does not yet download files automatically from supplier
configurators, infer orderable part numbers, provide previews, or manage
attachments/datasheets. Sources can be recorded in the data. Web acquisition
remains a separate step. To move the project, also preserve the library's
FCStd dependencies. An automatic bundle exporter that rewrites all links has
not yet been implemented.

## Unified occurrence-based bill of materials

`machine_bom(doc_name, root_name, output_path=None)` traverses the selected
subassembly. It counts each Link occurrence, not historical Body features. A
commercial component marked `MachineBOMAtomic` is one item even if its STEP
contains multiple solids. Purchased components are grouped by
ID/revision/configuration. Fasteners are grouped by standard, nominal size,
length, and material/finish/class attributes when present. Other parts are
identified by their source document and object. Missing classifications remain
explicit. Missing data is not replaced with data from a preferred supplier.

An unresolved Link or a physical component without geometry is reported as
`unresolved` and blocks CSV export of a complete BOM. The BOM is not equivalent
to a verified purchase order or welding/cutting list. Unsaved internal source
objects have provisional identities that must be stabilized before delivery.

## Collisions along a movement

`assembly_check_joint_sweep` varies a native joint's Offset1, solves the
assembly at each sample, and measures distances/intersections between
components in global coordinates, including nested and rotated assemblies. It
samples both endpoints and returns all intermediate cases, translation step,
and angular steps. Declared expected pairs remain in the report even when they
are not classified as unexpected interference.

The check restores the joint and component positions, then compares BRep
hashes of the source geometries. A solver or restoration error invalidates the
result. Position and Euler-angle interpolation are explicit. This is not
dynamic integration of motors or actuators, and it does not certify the absence
of collisions between samples. The joint reference offset is the driven
parameter. It must not be confused with the travel of a kinematic motor or
physical simulation of a free degree of freedom.

The native test uses a rotated and translated assembly. The path endpoints are
clear, while the middle sample intersects the obstacle by 8 mm³. The test also
checks a clear movement, rejections, and state restoration.
