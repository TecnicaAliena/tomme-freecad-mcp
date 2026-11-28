# Multipart fastener assembly

`tomme_freecad_bridge.fastener_assembly_ops.inspect_joint(doc_name, parts)`
measures explicit circular-hole edge datums in world space, including linked
objects, and reports coaxiality, radius agreement, cylindrical bore spans, and
the measured pack extent. Pack thickness comes from the measured bore
cylinders, not the overall part bounds. Only simple cylindrical through-holes
are supported; blind, segmented, counterbored, and conical transitions are
rejected. `mount_pattern(doc_name, joints, spec)` requires an explicit list of
hole groups and validates each group before creating objects.

`mount_pattern(doc_name, joints, spec, name)` creates a native catalog screw,
two washers, and a nut for each explicit hole group. Each group must contain at
least two co-axial hole datums. Components use upstream `FSScrewObject` proxies
and attach to the first measured circular edge. The operation checks measured
pack extent, shank overlap, component collisions, contact gaps and screw length.
The entire pattern is transactional: a rejected joint removes objects created
for earlier joints in the same request.

The API takes measured object/feature/edge names; locations are never generated
from a pattern guess:

```python
joints = [[
    {"object_name": "LinkPlateA", "hole_feature_name": "LinkPlateA", "edge_name": "Edge12"},
    {"object_name": "LinkPlateB", "hole_feature_name": "LinkPlateB", "edge_name": "Edge12"},
]]
spec = {
    "nominal_diameter_mm": 5,
    "diameter": "M5",
    "screw_length_mm": 30,
    "screw_type": "ISO4017",
    "washer_type": "ISO7089",
    "nut_type": "DIN985",
}
result = mount_pattern("AssemblyDoc", joints, spec)
state = inspect_controller("AssemblyDoc", result["joints"][0]["controller_name"])
```

For an `App::Link`, both names point to the link occurrence so the native
Fasteners attachment follows that exact instance. For non-link objects,
`object_name` names the part occurrence while `hole_feature_name` names its
measured hole feature. The controller reports `valid`, `invalid`, or
`unresolved`; inspect it to retrieve the current error and offsets.

Each mounted group has a persistent `MultipartFastenerController` with links to
the source occurrences, hole features, edges, and native fastener members. On
recompute it remeasures the world-space stack, rejects changed alignment or
part overlap, and adjusts component offsets to the new measured endpoints.
Controllers are saved with the document and their proxy is restored on reopen.
No custom fastener solids are created.

The measured bore span is a geometric grip estimate; it does not infer thread
engagement, material, or manufacturing fit. A valid coaxial report alone does
not prove that the parts are touching or that a screw length is suitable.
