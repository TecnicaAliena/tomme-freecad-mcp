# Assemblies with the Fasteners Workbench

The backend is the external Fasteners 0.5.67 addon. Its commit and provenance
are recorded in `upstream/optional-addons-20261028.json`. It is not included in
the ZIP. Configure it with `configure_addons.py` as described in
MACHINE-DESIGN.md.

## MCP commands

1. `fasteners_capabilities`: actual availability, types, and special options.
2. `fasteners_catalog(family, type_name)`: available standards, diameters, and
   lengths, with specification examples. Filters are optional. Avoid
   downloading the entire catalog when inspecting a single standard.
3. `fasteners_mount_stack`: screw, washer, washer, and nut as distinct native
   Fasteners objects linked to the part's reference edge.
4. `fasteners_mount_threaded_hole`: screw and washer in a hole declared to be
   threaded, with explicit diameter/pitch and a bottom-clearance check.

Example test stack specification. This is not a mandatory company selection:

```json
{
  "nominal_diameter_mm": 5,
  "diameter": "M5",
  "screw_type": "ISO4017",
  "washer_type": "ISO7089",
  "nut_type": "DIN985",
  "screw_length_mm": 20,
  "grip_length_mm": 8,
  "edge_name": "EdgeN"
}
```

Replace `EdgeN` with a circular edge actually queried using
`list_subelements`. It is not a valid identifier in the example. Also pass the
exact `doc_name`, `body_name`, and `hole_feature_name`. The feature must belong
to the specified Body and represent supported current geometry. The hole
diameter is measured and distinguished from the screw's nominal diameter.

For a threaded hole, provide explicit `thread_designation` and
`thread_pitch_mm` in addition to the screw, washer, diameter, and length. The
verified native case is a blind, flat-bottomed hole with a smooth minor-diameter
bore. The screw model has simplified threads. Penetration into the minor
diameter remains `unresolved_thread_geometry_disabled`; the result does not
claim absence of interference or correct helical engagement.

## Checks and limitations

- Standard offsets are derived from hole depth and the measured thicknesses of
  the washers and nut created by the addon. The LLM is not asked to invent
  coordinates for each stack component.
- Check available length, contacts, and actual passage of the shank through the
  hole. The command rejects inconsistent or unsupported specifications,
  screws that are too short, and transactions that are already open. Rollback
  and undo/redo are tested.
- The first mounting workflow supports one Body and one measurable cylindrical
  hole. Automatic reconstruction of a compound stack from multiple parts or
  `App::Link` objects in an assembly, conical seats, and arbitrary stacks is
  not yet implemented.
- The Fasteners link to the edge is live. Stack offsets are calculated at
  mounting time. After changing thickness, type, or length, reassess the
  mounting. There is no controller yet to rebuild the entire stack
  automatically. EdgeN references can change after topological edits and must
  be selected and checked again.
- DIN985 is verified in the test as a real self-locking nut. For other variants,
  query the catalog and validate the case. Flat washers using the
  `makeWasher` factory are supported. Spherical washers require a different
  seating algorithm and are rejected rather than flattened.
- DIN6797/6798 and DIN127 are missing from this checkout's catalog. They are
  not aliases for ISO7089. Commercial options and the distinction between
  toothed washers and wedge-locking systems are documented in
  LOCKING-WASHERS.md. Integration remains to be implemented using verified
  geometry and manufacturer data.
- `machine_check_geometry` separately runs validity and BOPCheck on the
  component. These results do not attest to preload, strength, or loosening
  resistance of the connection.
