"""Structured operations backed by the native FreeCAD Fasteners workbench.

The workbench remains an external dependency.  This module does not synthesize
fastener geometry: every component is an upstream FS proxy object and is linked
to a measured circular edge in its source feature.
"""

import math
import os
import re
import sys
from pathlib import Path

import FreeCAD as App
import Part

PINNED_UPSTREAM_COMMIT = "fddd07af422b7d3a69098b32333711c5eeae184c"


def _load_addon():
    addon_path = os.environ.get("TOMME_FASTENERS_PATH")
    if addon_path and addon_path not in sys.path:
        sys.path.insert(0, addon_path)
    try:
        import FastenersCmd
        import FastenerBase
        import ScrewMaker
        return FastenersCmd, FastenerBase, ScrewMaker, None
    except Exception as exc:
        return None, None, None, str(exc)


def capabilities():
    """Report registered upstream types and special variants from live tables."""
    cmd, base, maker, error = _load_addon()
    path = os.environ.get("TOMME_FASTENERS_PATH")
    if cmd is None:
        return {"available": False, "addon_path": path, "proxy_class": None,
                "catalog_count": 0, "nut_variants": [], "washer_variants": [],
                "error": error}
    table = maker.screwTables
    from tomme_freecad_bridge.addon_paths import _identity
    identity = _identity(Path(cmd.__file__).resolve().parent)
    nuts = sorted(t for t, row in table.items() if row[0] == "Nut")
    washers = sorted(t for t, row in table.items() if row[0] == "Washer")
    lock_nuts = sorted(t for t in nuts if any(x in t.upper() for x in ("985", "7040", "7041", "7043", "7044", "10511", "10512", "10513", "7719", "7720", "12125", "12126")))
    toothed = sorted(t for t in washers if any(x in t.upper() for x in ("6797", "6798", "DIN127", "DIN137")))
    mountable_washers = sorted(t for t in washers if table[t][1] == "makeWasher")
    return {"available": True, "addon_path": path, "proxy_class": "FSScrewObject",
            "upstream_repository": "https://github.com/shaise/FreeCAD_FastenersWB",
            "upstream_commit": identity['commit'], "version": identity['version'],
            "package_xml_sha256": identity['package_xml_sha256'],
            "validated_upstream_commit": PINNED_UPSTREAM_COMMIT,
            "catalog_count": len(table), "catalog_source": "ScrewMaker.screwTables + FastenersCmd.FSScrewCommandTable",
            "nut_variants": nuts, "washer_variants": washers,
            "mountable_washer_variants": mountable_washers,
            "spherical_washers_not_mounted": sorted(t for t in washers if table[t][1] == "makeSphericalWasher"),
            "lock_nut_variants": lock_nuts, "toothed_washer_variants": toothed,
            "threaded_hole_support": "measured circular edge; thread designation is caller supplied",
            "thread_geometry_default": False, "anti_loosen_performance": "not assessed",
            "blind_bore_bottom_support": "planar circular end face measured; conical/unresolved bottoms rejected",
            "mount_spec_schema": {
                "required": ["nominal_diameter_mm", "diameter", "screw_length_mm"],
                "required_when_ambiguous": ["edge_name"],
                "stack_required": ["screw_type", "washer_type", "nut_type", "grip_length_mm"],
                "threaded_hole_required": ["thread_designation", "thread_pitch_mm"],
                "optional": ["screw_type", "washer_type", "nut_type", "screw_offset_mm",
                             "washer_offset_mm", "opposite_washer_offset_mm", "nut_offset_mm"],
                "units": "lengths and datum offsets in mm",
                "offset_datum": "selected circular EdgeN center plane, signed along its measured axis",
                "note": "nominal screw diameter and measured bore diameter are reported separately; default washer/nut offsets derive from measured feature thicknesses"
            }, "error": None}


def catalog(family=None, type_name=None):
    """Return available catalog types and supported diameter/length options."""
    cmd, base, maker, error = _load_addon()
    if cmd is None:
        raise RuntimeError("Fasteners workbench is unavailable: %s" % error)
    table = maker.screwTables
    records = []
    for kind in sorted(table):
        fam = table[kind][0]
        if family and fam.lower() != str(family).lower():
            continue
        if type_name and kind != type_name:
            continue
        try:
            diams = list(maker.Instance.GetAllDiams(kind))
        except Exception:
            diams = []
        options = {}
        for d in diams:
            if d != "Auto":
                try:
                    options[d] = list(maker.Instance.GetAllLengths(kind, d, False))
                except Exception:
                    options[d] = []
        records.append({"type": kind, "family": fam,
                        "parameters": sorted(cmd.FSGetParams(kind)),
                        "diameters": diams, "lengths_by_diameter": options})
    caps = capabilities()
    return {"source": "shaise/FreeCAD_FastenersWB live tables", "count": len(records), "items": records,
            "upstream_commit": caps.get('upstream_commit'),
            "validated_upstream_commit": PINNED_UPSTREAM_COMMIT,
            "mount_spec_schema": caps.get("mount_spec_schema"),
            "special_options": {"lock_nuts": sorted(t for t in table if table[t][0] == "Nut" and
                              any(x in t.upper() for x in ("985", "7040", "7041", "7043", "7044", "10511", "10512", "10513", "7719", "7720", "12125", "12126"))),
                              "toothed_anti_loosen_washers": sorted(t for t in table if table[t][0] == "Washer" and
                              any(x in t.upper() for x in ("6797", "6798", "DIN127", "DIN137"))),
                              "mountable_washer_variants": sorted(t for t in table if table[t][0] == "Washer" and table[t][1] == "makeWasher")},
            "example_threaded_hole_spec": {"nominal_diameter_mm": 5, "diameter": "M5",
                "screw_type": "ISO4017", "washer_type": "ISO7089", "screw_length_mm": 16,
                "edge_name": "Edge13", "thread_designation": "M5x0.8", "thread_pitch_mm": 0.8},
            "example_stack_spec": {"nominal_diameter_mm": 5, "diameter": "M5",
                "screw_type": "ISO4017", "washer_type": "ISO7089", "nut_type": "DIN985",
                "screw_length_mm": 20, "grip_length_mm": 8, "edge_name": "Edge13"}}


def _doc(name):
    if not isinstance(name, str) or not name:
        raise ValueError("doc_name must identify an open document")
    doc = App.getDocument(name)
    if doc is None:
        raise ValueError("document not found: %s" % name)
    return doc


def _finite_positive(value, label):
    if isinstance(value, bool):
        raise ValueError("%s must be finite and positive" % label)
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("%s must be finite and positive" % label)
    return value


def _finite_offset(value, label):
    if isinstance(value, bool):
        raise ValueError("%s must be finite" % label)
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("%s must be finite" % label)
    return value


def _hole_edge(target, edge_name=None, diameter_mm=None):
    """Select an existing circular edge and return its measured geometry."""
    if target is None or not hasattr(target, "Shape") or target.Shape.isNull():
        raise ValueError("hole_feature_name must identify an object with a nonempty Shape")
    candidates = []
    for i, edge in enumerate(target.Shape.Edges, 1):
        curve = getattr(edge, "Curve", None)
        if curve is None or not hasattr(curve, "Radius") or not hasattr(curve, "Center"):
            continue
        radius = float(curve.Radius)
        if radius <= 0:
            continue
        name = "Edge%d" % i
        if edge_name is not None and name != edge_name:
            continue
        if diameter_mm is not None and abs(2.0 * radius - diameter_mm) > 0.25:
            continue
        candidates.append((name, edge, radius, curve.Center, curve.Axis))
    if not candidates:
        raise ValueError("no measured circular edge matches edge_name/diameter_mm")
    # Do not guess when the feature contains multiple holes. An explicit edge is
    # mandatory unless a unique diameter match exists.
    unique = {(round(c[2], 7), round(c[3].x, 7), round(c[3].y, 7), round(c[3].z, 7)) for c in candidates}
    if edge_name is None and len(unique) != 1:
        raise ValueError("ambiguous circular edges; specify spec.edge_name")
    candidates.sort(key=lambda c: c[0])
    return candidates[0]


def _bore_measure(target, edge, radius, center, axis):
    """Find the cylinder sharing the selected circle and measure its span."""
    axis = axis.normalize()
    matches = []
    for face in target.Shape.Faces:
        surface = getattr(face, "Surface", None)
        if surface is None or not hasattr(surface, "Radius") or not hasattr(surface, "Axis"):
            continue
        if abs(float(surface.Radius) - radius) > 1e-5:
            continue
        face_axis = surface.Axis.normalize()
        if abs(abs(face_axis.dot(axis)) - 1.0) > 1e-6:
            continue
        radial = center - surface.Center
        radial = radial - face_axis * radial.dot(face_axis)
        if radial.Length > 1e-5:
            continue
        points = [vertex.Point for vertex in face.Vertexes]
        projections = [(point - center).dot(axis) for point in points]
        if len(projections) >= 2 and max(projections) - min(projections) > 1e-5:
            matches.append((min(projections), max(projections)))
    if len(matches) != 1:
        raise ValueError("selected circular edge does not identify exactly one cylindrical bore face")
    lo, hi = matches[0]
    if abs(lo) <= 1e-5:
        inward = 1.0
        far_coord = hi
    elif abs(hi) <= 1e-5:
        inward = -1.0
        far_coord = lo
    else:
        raise ValueError("selected circular edge is not at a measured bore endpoint")
    cap_area = math.pi * radius * radius
    blind_bottom = False
    for face in target.Shape.Faces:
        surface = getattr(face, "Surface", None)
        if surface is None or not hasattr(surface, "Axis"):
            continue
        try:
            if abs(abs(surface.Axis.normalize().dot(axis)) - 1.0) > 1e-6:
                continue
        except Exception:
            continue
        projections = [(vertex.Point - center).dot(axis) for vertex in face.Vertexes]
        if projections and all(abs(p - far_coord) <= 1e-5 for p in projections) and abs(face.Area - cap_area) <= max(1e-5, cap_area * 1e-5):
            blind_bottom = True
            break
    return {"depth_mm": hi - lo, "inward_sign": inward, "span_mm": [lo, hi],
            "blind_bottom_measured": blind_bottom}


def _axial_interval(obj, origin, axis):
    if not obj.Shape.Vertexes:
        raise ValueError("native fastener shape has no measurable vertices")
    values = [(vertex.Point - origin).dot(axis) for vertex in obj.Shape.Vertexes]
    return min(values), max(values)


def _shank_spans(obj, nominal_diameter, origin, axis, tolerance=1e-4):
    """Measure axial spans of native cylindrical faces at the nominal shank radius."""
    spans = []
    axis = axis.normalize()
    for face in obj.Shape.Faces:
        surface = getattr(face, "Surface", None)
        if surface is None or not hasattr(surface, "Radius") or not hasattr(surface, "Axis"):
            continue
        if abs(float(surface.Radius) - nominal_diameter * 0.5) > tolerance:
            continue
        if abs(abs(surface.Axis.normalize().dot(axis)) - 1.0) > 1e-6:
            continue
        projections = [(vertex.Point - origin).dot(axis) for vertex in face.Vertexes]
        if len(projections) >= 2 and max(projections) - min(projections) > tolerance:
            spans.append([min(projections), max(projections)])
    # Merge adjoining cylindrical faces from the same shaft.
    merged = []
    for lo, hi in sorted(spans):
        if merged and lo <= merged[-1][1] + tolerance:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    return merged


def _target_thread_metadata(target, designation, pitch_mm, diameter_mm):
    report = {"source": "caller", "threaded_property": None,
              "thread_size_property": None, "thread_pitch_property": None}
    if hasattr(target, "Threaded"):
        report["threaded_property"] = bool(target.Threaded)
        if not report["threaded_property"]:
            raise ValueError("target feature Threaded property is false")
        report["source"] = "target properties + caller designation"
    for prop, key in (("ThreadSize", "thread_size_property"), ("ThreadPitch", "thread_pitch_property")):
        if not hasattr(target, prop):
            continue
        raw = getattr(target, prop)
        value = float(raw.Value) if hasattr(raw, "Value") else raw
        report[key] = str(value)
        if prop == "ThreadSize":
            match = re.match(r"^[Mm](\d+(?:\.\d+)?)", str(value))
            if match and abs(float(match.group(1)) - diameter_mm) > 1e-6:
                raise ValueError("target ThreadSize conflicts with nominal_diameter_mm")
        elif isinstance(value, (float, int)) and abs(float(value) - pitch_mm) > 1e-6:
            raise ValueError("target ThreadPitch conflicts with thread_pitch_mm")
        report["source"] = "target properties + caller designation"
    return report


def _align_face_to_plane(obj, desired_plane, exterior_sign, origin, axis):
    lo, hi = _axial_interval(obj, origin, axis)
    contact = lo if exterior_sign > 0 else hi
    offset = float(desired_plane - contact)
    obj.Offset = offset
    obj.Document.recompute()
    return offset


def _resolve_contact_offset(moving, fixed, max_travel_mm=20.0):
    """Translate along the measured attachment axis to remove component overlap.

    The search uses upstream B-rep common volume, not assumed head or washer
    dimensions. It finds the closest clear position on the outward side.
    """
    doc = moving.Document
    initial = float(moving.Offset.Value)
    if float(moving.Shape.common(fixed.Shape).Volume) <= 1e-6:
        return initial
    colliding = initial
    clear = None
    step = 0.1
    steps = int(max_travel_mm / step)
    for i in range(1, steps + 1):
        candidate = initial + step * i
        moving.Offset = candidate
        doc.recompute()
        if float(moving.Shape.common(fixed.Shape).Volume) <= 1e-6:
            clear = candidate
            break
    if clear is None:
        raise ValueError("could not resolve screw/washer interference within %.3g mm outward travel" % max_travel_mm)
    # Bisect the collision boundary; higher offset is outward and clear.
    for _ in range(24):
        midpoint = (clear + colliding) * 0.5
        moving.Offset = midpoint
        doc.recompute()
        if float(moving.Shape.common(fixed.Shape).Volume) <= 1e-6:
            clear = midpoint
        else:
            colliding = midpoint
    moving.Offset = clear
    doc.recompute()
    return float(moving.Offset.Value)


def _validated_type(family, kind):
    cmd, base, maker, error = _load_addon()
    if cmd is None:
        raise RuntimeError("Fasteners workbench is unavailable: %s" % error)
    if kind not in maker.screwTables or maker.screwTables[kind][0].lower() != family.lower():
        raise ValueError("catalog type %r is not a registered %s" % (kind, family))
    if family.lower() == "washer" and maker.screwTables[kind][1] != "makeWasher":
        raise ValueError("washer type %r is catalogued but not supported by the flat stack mount operation" % kind)
    return cmd, base, maker


def _component(doc, target, edge_name, family, kind, diameter, length=None,
               offset_mm=0.0, name="Fastener"):
    cmd, base, maker = _validated_type(family, kind)
    params = cmd.FSGetParams(kind)
    diameters = list(maker.Instance.GetAllDiams(kind))
    if diameter not in diameters:
        raise ValueError("diameter %r is not available for %s" % (diameter, kind))
    if "Length" in params:
        lengths = list(maker.Instance.GetAllLengths(kind, diameter, "LengthCustom" in params))
        if length is not None and str(length) not in lengths:
            try:
                length_num = float(length)
            except Exception:
                length_num = None
            if length_num is None or "LengthCustom" not in params:
                raise ValueError("length %r is not available for %s/%s" % (length, kind, diameter))
    obj = doc.addObject("Part::FeaturePython", name)
    # BaseObject links the fastener to the source edge.  Upstream FS execute()
    # recomputes the actual shape and placement from this live link.
    cmd.FSScrewObject(obj, kind, (target, (edge_name,)))
    obj.Type = kind
    obj.Diameter = diameter
    # Fasteners rebuilds the Length enumeration when Diameter changes.
    doc.recompute()
    if hasattr(obj, "Length") and length is not None:
        if isinstance(obj.Length, str):
            requested = str(length)
            if requested in lengths:
                obj.Length = requested
            else:
                try:
                    numeric = float(length)
                    match = next((item for item in lengths if item != "Custom" and
                                  abs(float(base.LenStr2Num(item)) - numeric) <= 1e-7), None)
                except Exception:
                    match = None
                if match is not None:
                    obj.Length = match
                elif "Custom" in lengths and hasattr(obj, "LengthCustom"):
                    obj.Length = "Custom"
                    obj.LengthCustom = float(length)
                else:
                    raise ValueError("length %r does not map to a supported Fasteners catalog value" % length)
        else:
            obj.Length = float(length)
    if hasattr(obj, "Thread"):
        obj.Thread = False
    if hasattr(obj, "Offset"):
        obj.Offset = float(offset_mm)
    doc.recompute()
    if obj.Proxy is None or type(obj.Proxy).__name__ != "FSScrewObject":
        raise ValueError("native FS proxy was not installed")
    return obj


def _shape_report(objects, expected_engagement_pairs=()):
    report = []
    for obj in objects:
        shape = obj.Shape
        if shape.isNull() or not shape.isValid() or len(shape.Solids) != 1:
            raise ValueError("native fastener %s failed one-solid shape validation" % obj.Name)
        report.append({"name": obj.Name, "type": obj.Type, "diameter": str(obj.Diameter),
                       "volume_mm3": float(shape.Volume), "solid_count": len(shape.Solids),
                       "valid": bool(shape.isValid()), "proxy_class": type(obj.Proxy).__name__})
    # Component intersections greater than modeling tolerance indicate a bad stack.
    # Touching faces have zero volume and are accepted.
    for i, left in enumerate(objects):
        for right in objects[i + 1:]:
            overlap = float(left.Shape.common(right.Shape).Volume)
            if (left.Name, right.Name) in expected_engagement_pairs or (right.Name, left.Name) in expected_engagement_pairs:
                report.append({"expected_engagement_pair": [left.Name, right.Name],
                               "common_volume_mm3": overlap, "interpretation": "screw/nut thread engagement; not treated as clearance collision"})
                continue
            if overlap > 1e-6:
                lb, rb = left.Shape.BoundBox, right.Shape.BoundBox
                raise ValueError("fastener collision between %s and %s (%.9g mm3; z=[%.6g,%.6g]/[%.6g,%.6g], offsets=%s/%s, invert=%s/%s)" %
                                 (left.Name, right.Name, overlap, lb.ZMin, lb.ZMax, rb.ZMin, rb.ZMax,
                                  getattr(left, "Offset", None), getattr(right, "Offset", None),
                                  getattr(left, "Invert", None), getattr(right, "Invert", None)))
    return report


def _mount(doc_name, body_name, hole_feature_name, spec, mode, name):
    if not isinstance(spec, dict):
        raise ValueError("spec must be a JSON object")
    allowed = {"nominal_diameter_mm", "diameter", "screw_length_mm", "edge_name",
               "screw_type", "washer_type", "screw_offset_mm", "washer_offset_mm"}
    if mode == "stack":
        allowed.update({"nut_type", "grip_length_mm", "opposite_washer_offset_mm", "nut_offset_mm"})
    else:
        allowed.update({"thread_designation", "thread_pitch_mm"})
    unknown = sorted(set(spec) - allowed)
    if unknown:
        raise ValueError("unsupported spec keys: %s" % ", ".join(unknown))
    missing = sorted({"nominal_diameter_mm", "diameter", "screw_length_mm"} - set(spec))
    if missing:
        raise ValueError("missing required spec keys: %s" % ", ".join(missing))
    doc = _doc(doc_name)
    body = doc.getObject(body_name)
    target = doc.getObject(hole_feature_name)
    if body is None or body.TypeId != "PartDesign::Body":
        raise ValueError("body_name must identify a PartDesign Body")
    if target is None or target.Document != doc or target not in body.Group:
        raise ValueError("hole feature must belong to body_name in doc_name")
    if body.Tip != target:
        raise ValueError("hole_feature_name must identify the current PartDesign Body Tip")
    diameter = _finite_positive(spec.get("nominal_diameter_mm"), "nominal_diameter_mm")
    edge_name, edge, measured_r, center, axis = _hole_edge(target, spec.get("edge_name"))
    bore = _bore_measure(target, edge, measured_r, center, axis)
    washer_type = spec.get("washer_type", "ISO7089")
    screw_type = spec.get("screw_type", "ISO4017")
    nut_type = spec.get("nut_type", "ISO4032")
    length = spec.get("screw_length_mm")
    if length is None:
        raise ValueError("screw_length_mm is required")
    length = _finite_positive(length, "screw_length_mm")
    dcode = spec.get("diameter", "M%.6g" % diameter)
    if mode != "stack":
        if not spec.get("thread_designation"):
            raise ValueError("thread_designation is required; thread intent is not inferred")
        pitch = _finite_positive(spec.get("thread_pitch_mm"), "thread_pitch_mm")
        metric_thread = re.match(r"^[Mm](\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)$", str(spec["thread_designation"]))
        if not metric_thread:
            raise ValueError("thread_designation must use explicit metric M<diameter>x<pitch> notation")
        if abs(float(metric_thread.group(1)) - diameter) > 1e-6 or abs(float(metric_thread.group(2)) - pitch) > 1e-6:
            raise ValueError("thread_designation and thread_pitch_mm disagree with nominal size")
        thread_metadata = _target_thread_metadata(target, str(spec["thread_designation"]), pitch, diameter)
    # Nominal fastener size and measured hole diameter are kept separate: a
    # clearance hole and a tapped minor diameter are both legitimate, and must
    # never be silently equated. Selection of a multi-hole feature is explicit.
    cmd, base, maker = _validated_type("Screw", screw_type)
    if dcode not in maker.Instance.GetAllDiams(screw_type):
        raise ValueError("diameter code is absent from the Fasteners catalog")
    metric_code = re.match(r"^[Mm](\d+(?:\.\d+)?)$", str(dcode))
    if metric_code and abs(float(metric_code.group(1)) - diameter) > 1e-6:
        raise ValueError("diameter code %s disagrees with nominal_diameter_mm %.6g" % (dcode, diameter))
    # Washers/nuts have no screw-length input; source washer thickness is taken
    # from the upstream shape after generation, never assumed in advance.
    placements = {}
    offset_keys = ["screw_offset_mm", "washer_offset_mm"]
    if mode == "stack":
        offset_keys.extend(["opposite_washer_offset_mm", "nut_offset_mm"])
        grip_length = _finite_positive(spec.get("grip_length_mm"), "grip_length_mm")
        if abs(grip_length - bore["depth_mm"]) > 0.1:
            raise ValueError("grip_length_mm must match the measured cylindrical bore depth within 0.1 mm")
    else:
        if not spec.get("thread_designation"):
            raise ValueError("thread_designation is required; thread intent is not inferred")
        pitch = _finite_positive(spec.get("thread_pitch_mm"), "thread_pitch_mm")
        if not bore["blind_bottom_measured"]:
            raise ValueError("threaded-hole bottom clearance is unresolved: only a planar circular blind-hole end is supported")
    if mode == "stack" and bore["blind_bottom_measured"]:
        raise ValueError("a nut-and-two-washer stack requires a measured through-hole, not a blind bore")
    for key in offset_keys:
        if key in spec:
            _finite_offset(spec[key], key)
    from freecad_ai_bridge.transactions import document_transaction
    transaction = document_transaction(doc, "Mount native Fasteners stack")
    transaction.__enter__()
    try:
        screw = _component(doc, target, edge_name, "Screw", screw_type, dcode, length,
                           spec.get("screw_offset_mm", 0.0), name + "Screw")
        # Fasteners' generated screw runs from its head datum opposite the
        # attachment axis. Orient that generated axis toward measured material.
        screw.Invert = bore["inward_sign"] > 0
        doc.recompute()
        components = [screw]
        if mode == "stack":
            _validated_type("Washer", washer_type)
            washer1 = _component(doc, target, edge_name, "Washer", washer_type, dcode, None,
                                 0.0, name + "WasherA")
            washer2 = _component(doc, target, edge_name, "Washer", washer_type, dcode, None,
                                 0.0, name + "WasherB")
            _validated_type("Nut", nut_type)
            nut = _component(doc, target, edge_name, "Nut", nut_type, dcode, None,
                             0.0, name + "Nut")
            inward = bore["inward_sign"]
            top_plane = 0.0
            far_plane = inward * bore["depth_mm"]
            offsets = {
                "washer_offset_mm": spec.get("washer_offset_mm", _align_face_to_plane(
                    washer1, top_plane, -inward, center, axis)),
                "opposite_washer_offset_mm": spec.get("opposite_washer_offset_mm", _align_face_to_plane(
                    washer2, far_plane, inward, center, axis)),
            }
            washer1.Offset = float(offsets["washer_offset_mm"])
            washer2.Offset = float(offsets["opposite_washer_offset_mm"])
            doc.recompute()
            washer_far = _axial_interval(washer2, center, axis)
            nut_face_target = washer_far[1] if inward > 0 else washer_far[0]
            nut_interval = _axial_interval(nut, center, axis)
            nut_contact = nut_interval[0] if inward > 0 else nut_interval[1]
            offsets["nut_offset_mm"] = spec.get("nut_offset_mm", nut_face_target - nut_contact)
            nut.Offset = float(offsets["nut_offset_mm"])
            doc.recompute()
            top_t = abs(_axial_interval(washer1, center, axis)[1] - _axial_interval(washer1, center, axis)[0])
            far_t = abs(_axial_interval(washer2, center, axis)[1] - _axial_interval(washer2, center, axis)[0])
            nut_t = abs(_axial_interval(nut, center, axis)[1] - _axial_interval(nut, center, axis)[0])
            screw.Offset = float(spec.get("screw_offset_mm", top_t))
            doc.recompute()
            offsets["screw_offset_mm"] = _resolve_contact_offset(screw, washer1)
            min_length = grip_length + top_t + far_t + nut_t
            if length + 1e-6 < min_length:
                raise ValueError("screw_length_mm %.6g is shorter than measured grip + washers + nut (%.6g mm)" % (length, min_length))
            offset_keys = ["screw_offset_mm", "washer_offset_mm", "opposite_washer_offset_mm", "nut_offset_mm"]
            placements = offsets
            components.extend((washer1, washer2, nut))
        else:
            _validated_type("Washer", washer_type)
            washer = _component(doc, target, edge_name, "Washer", washer_type, dcode, None,
                                0.0, name + "Washer")
            washer_offset = spec.get("washer_offset_mm", _align_face_to_plane(
                washer, 0.0, -bore["inward_sign"], center, axis))
            washer.Offset = float(washer_offset)
            doc.recompute()
            washer_t = abs(_axial_interval(washer, center, axis)[1] - _axial_interval(washer, center, axis)[0])
            screw.Offset = float(spec.get("screw_offset_mm", washer_t))
            doc.recompute()
            screw_offset = _resolve_contact_offset(screw, washer)
            engagement = length - washer_t
            bottom_clearance = bore["depth_mm"] - engagement
            if engagement < 0:
                raise ValueError("screw length is shorter than measured washer thickness")
            if bottom_clearance < -0.1:
                raise ValueError("screw exceeds measured blind-hole depth by %.6g mm" % (-bottom_clearance))
            components.append(washer)
            offset_keys = ["screw_offset_mm", "washer_offset_mm"]
            placements = {"washer_offset_mm": float(washer_offset),
                          "screw_offset_mm": screw_offset}
        doc.recompute()
        expected_pairs = [(screw.Name, components[-1].Name)] if mode == "stack" else []
        component_report = _shape_report(components, expected_pairs)
        body_overlap = float(screw.Shape.common(target.Shape).Volume)
        if mode == "stack" and body_overlap > 1e-6:
            raise ValueError("screw/part interference %.9g mm3 exceeds the measured through-hole" % body_overlap)
        screw_span = _axial_interval(screw, center, axis)
        bore_overlap_axial = max(0.0, min(screw_span[1], bore["span_mm"][1]) -
                                 max(screw_span[0], bore["span_mm"][0]))
        shank_spans = _shank_spans(screw, diameter, center, axis)
        shank_overlap = sum(max(0.0, min(span[1], bore["span_mm"][1]) -
                                max(span[0], bore["span_mm"][0])) for span in shank_spans)
        required_shank_overlap = grip_length if mode == "stack" else engagement
        if not shank_spans or shank_overlap + 0.1 < required_shank_overlap:
            raise ValueError("native screw shank does not span the required measured grip/engagement; measured %.6g mm, required %.6g mm" %
                             (shank_overlap, required_shank_overlap))
        contact_gaps = {}
        if mode == "stack":
            contact_gaps = {
                "top_washer_to_source_mm": float(washer1.Shape.distToShape(target.Shape)[0]),
                "opposite_washer_to_source_mm": float(washer2.Shape.distToShape(target.Shape)[0]),
                "screw_to_top_washer_mm": float(screw.Shape.distToShape(washer1.Shape)[0]),
                "nut_to_opposite_washer_mm": float(nut.Shape.distToShape(washer2.Shape)[0]),
            }
            nut_span = _axial_interval(nut, center, axis)
            shank_nut_overlap = sum(max(0.0, min(span[1], nut_span[1]) - max(span[0], nut_span[0]))
                                    for span in shank_spans)
            if shank_nut_overlap <= 1e-3:
                raise ValueError("measured screw shank does not reach the catalog nut")
            if any(gap > 0.1 for gap in contact_gaps.values()):
                raise ValueError("stack contact gap exceeds 0.1 mm: %s" % contact_gaps)
        else:
            contact_gaps = {"washer_to_source_mm": float(washer.Shape.distToShape(target.Shape)[0]),
                            "screw_to_washer_mm": float(screw.Shape.distToShape(washer.Shape)[0])}
            if any(gap > 0.1 for gap in contact_gaps.values()):
                raise ValueError("screw/washer contact gap exceeds 0.1 mm: %s" % contact_gaps)
        result = {"body_name": body.Name, "source_feature_name": target.Name,
                "source_edge": edge_name, "measured_hole_diameter_mm": 2.0 * measured_r,
                "nominal_diameter_mm": diameter, "center_mm": [center.x, center.y, center.z],
                "axis": [axis.x, axis.y, axis.z], "mode": mode,
                "measured_bore_depth_mm": bore["depth_mm"],
                "thread_pitch_mm": pitch if mode != "stack" else None,
                "engagement_length_estimate_mm": engagement if mode != "stack" else None,
                "bottom_clearance_mm": bottom_clearance if mode != "stack" else None,
                "fastener_length_check": min_length if mode == "stack" else "screw_length - measured washer thickness",
                "screw_body_common_volume_mm3": body_overlap,
                "screw_axial_span_from_edge_mm": [screw_span[0], screw_span[1]],
                "screw_axial_overlap_with_bore_mm": bore_overlap_axial,
                "measured_nominal_shank_spans_mm": shank_spans,
                "measured_shank_overlap_with_bore_mm": shank_overlap,
                "thread_metadata": thread_metadata if mode != "stack" else None,
                "contact_gaps_mm": contact_gaps,
                "measured_shank_to_nut_overlap_mm": shank_nut_overlap if mode == "stack" else None,
                "body_fit_status": ("clear" if body_overlap <= 1e-6 else
                                    "unresolved_thread_geometry_disabled" if mode != "stack" else "interference"),
                "stack_offsets_mm": {key: float(placements.get(key, spec.get(key, 0.0))) for key in offset_keys},
                "components": component_report, "valid": True,
                "validation": {"native_fs_proxy": True, "live_base_link": True,
                               "single_valid_solid_each": True, "pairwise_overlap_mm3_max": 1e-6}}
    except Exception as exc:
        transaction.__exit__(type(exc), exc, exc.__traceback__)
        raise
    transaction.__exit__(None, None, None)
    return result


def mount_stack(doc_name, body_name, hole_feature_name, spec, name="FastenerStack"):
    """Mount a screw, two washers, and a catalog nut as separate native FS objects."""
    return _mount(doc_name, body_name, hole_feature_name, spec, "stack", name)


def mount_threaded_hole(doc_name, body_name, hole_feature_name, spec, name="ThreadedFastener"):
    """Mount a screw and washer on a caller-designated threaded hole."""
    if not isinstance(spec, dict) or not spec.get("thread_designation"):
        raise ValueError("thread_designation is required; this API does not infer thread intent")
    result = _mount(doc_name, body_name, hole_feature_name, spec, "threaded_hole", name)
    result["thread_designation"] = str(spec["thread_designation"])
    result["thread_geometry_generated"] = False
    return result
