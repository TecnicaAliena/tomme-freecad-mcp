"""Measured, native-Fasteners assembly helpers.

All coordinates in this module are document/world coordinates.  A joint is
only accepted when every supplied hole datum is measured and coaxial; callers
must provide an explicit hole list for patterns.
"""
import math
import json
import hashlib
import re

import FreeCAD as App

from tomme_freecad_bridge import fasteners_ops as _fast
from tomme_freecad_bridge.machine_common import _global_placement, _world_shape

ALIGN_TOL_MM = 0.05
AXIS_TOL = 1e-6


def _doc(name):
    doc = App.getDocument(name)
    if doc is None:
        raise ValueError("document not found: %s" % name)
    return doc


def _world_edge(feature, edge_name):
    local = _fast._hole_edge(feature, edge_name)
    edge_index = int(edge_name[4:]) - 1
    world = _world_shape(feature)
    if edge_index < 0 or edge_index >= len(world.Edges):
        raise ValueError("measured edge is absent from world-space shape")
    edge = world.Edges[edge_index]
    curve = edge.Curve
    if not hasattr(curve, "Radius") or not hasattr(curve, "Center") or not hasattr(curve, "Axis"):
        raise ValueError("selected world-space edge is not circular")
    return local, edge, float(curve.Radius), curve.Center, curve.Axis.normalize()


def _reject_complex_bore(shape, radius, center, axis, bore_span, tolerance=1e-5):
    """Reject coaxial stepped/counterbored or segmented non-simple cylinders."""
    lo, hi = bore_span
    for face in shape.Faces:
        surface = getattr(face, "Surface", None)
        if surface is None or not hasattr(surface, "Axis"):
            continue
        try:
            face_axis = surface.Axis.normalize()
            if abs(abs(face_axis.dot(axis))-1.0) > 1e-6:
                continue
        except Exception:
            continue
        coaxial_point = getattr(surface,"Center",None)
        if coaxial_point is None and hasattr(surface,"Apex"):
            coaxial_point = surface.Apex
        if coaxial_point is not None:
            radial = coaxial_point-center
            radial = radial-axis*radial.dot(axis)
            if radial.Length > tolerance:
                continue
        else:
            continue
        projections = [(v.Point-center).dot(axis) for v in face.Vertexes]
        if not projections:
            continue
        face_lo, face_hi = min(projections), max(projections)
        if hasattr(surface, "Apex") or "Cone" in type(surface).__name__:
            # A conical coaxial face at either end is a chamfer/countersink or
            # conical bottom, not the simple through-cylinder supported here.
            if face_hi >= lo-tolerance and face_lo <= hi+tolerance:
                raise ValueError("conical coaxial hole transition is unsupported")
        elif hasattr(surface, "Radius"):
            face_radius = float(surface.Radius)
            if abs(face_radius-radius) <= tolerance:
                continue
            if min(hi,face_hi) >= max(lo,face_lo)-tolerance:
                raise ValueError("coaxial stepped/counterbored hole is unsupported")


def _datum(doc, record):
    if not isinstance(record, dict):
        raise ValueError("each part datum must be an object")
    name, feature_name = record.get("object_name"), record.get("hole_feature_name")
    obj, feature = doc.getObject(name), doc.getObject(feature_name)
    if obj is None or feature is None:
        raise ValueError("part datum references a missing object or hole feature")
    if obj.TypeId == "App::Link" and feature != obj:
        raise ValueError("for an App::Link datum, hole_feature_name must identify the link itself so Fasteners follows its world-space edge")
    edge_name = record.get("edge_name")
    if not isinstance(edge_name, str) or not edge_name.startswith("Edge"):
        raise ValueError("each hole datum must name an explicit measured circular edge")
    # Find the selected circular edge on the local feature; transform its
    # measured center and axis using the owning object/link placement.
    _, edge, radius, wc, wa = _world_edge(feature, edge_name)
    world = _world_shape(obj)
    if not world.Vertexes:
        raise ValueError("part has no measurable world-space vertices")
    feature_world = _world_shape(feature)
    measured = _fast._bore_measure(type("ShapeView", (), {"Shape": feature_world})(), edge, radius, wc, wa)
    if measured["blind_bottom_measured"]:
        raise ValueError("blind hole bottom is unsupported; multipart joints require a measured through bore")
    _reject_complex_bore(feature_world, radius, wc, wa, measured["span_mm"])
    span_lo, span_hi = measured["span_mm"]
    endpoints = (wc + wa*span_lo, wc + wa*span_hi)
    return {"object": obj, "feature": feature, "edge": edge_name,
            "center": wc, "axis": wa, "radius": radius,
            "shape": world, "bore_depth": float(measured["depth_mm"]),
            "bore_endpoints": endpoints, "bore_span": measured["span_mm"]}


def inspect_joint(doc_name, parts, alignment_tolerance_mm=ALIGN_TOL_MM):
    """Measure co-axial datums and projected pack thickness; report unresolved."""
    doc = _doc(doc_name)
    if not isinstance(parts, list) or len(parts) < 2:
        raise ValueError("a through-joint needs at least two explicit part datums")
    tol = float(alignment_tolerance_mm)
    if not math.isfinite(tol) or tol <= 0:
        raise ValueError("alignment tolerance must be finite and positive")
    datums = [_datum(doc, row) for row in parts]
    ref = datums[0]
    for datum in datums:
        projections = [point.dot(ref["axis"]) for point in datum["bore_endpoints"]]
        datum["interval"] = (min(projections), max(projections))
    rejects = []
    for datum in datums[1:]:
        delta = datum["center"] - ref["center"]
        radial = (delta - ref["axis"] * delta.dot(ref["axis"])).Length
        if radial > tol:
            rejects.append({"object": datum["object"].Name, "reason": "hole centers are not coaxial", "radial_error_mm": radial})
        if abs(abs(ref["axis"].dot(datum["axis"])) - 1.0) > AXIS_TOL:
            rejects.append({"object": datum["object"].Name, "reason": "hole axes are not parallel"})
        if abs(ref["radius"] - datum["radius"]) > tol:
            rejects.append({"object": datum["object"].Name, "reason": "measured bore radii disagree", "radius_delta_mm": datum["radius"]-ref["radius"]})
        common = float(ref["shape"].common(datum["shape"]).Volume)
        if common > 1e-6:
            rejects.append({"object": datum["object"].Name, "reason": "part solids overlap", "common_volume_mm3": common})
    intervals = sorted((d["interval"], d["object"].Name) for d in datums)
    merged = []
    for (lo, hi), name in intervals:
        if merged and lo > merged[-1][1] + tol:
            rejects.append({"object": name, "reason": "unmeasured gap in axial part stack", "gap_mm": lo-merged[-1][1]})
        if merged and lo < merged[-1][1] - tol:
            rejects.append({"object": name, "reason": "axial part intervals overlap", "overlap_mm": merged[-1][1]-lo})
        if merged and lo <= merged[-1][1] + tol:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    result = {"valid": not rejects, "status": "measured" if not rejects else "rejected",
              "parts": [{"object_name": d["object"].Name, "hole_feature_name": d["feature"].Name,
                         "edge_name": d["edge"], "world_center_mm": [d["center"].x,d["center"].y,d["center"].z],
                         "world_axis": [d["axis"].x,d["axis"].y,d["axis"].z],
                         "bore_radius_mm": d["radius"], "measured_bore_depth_mm": d["bore_depth"],
                         "bore_endpoints_world_mm": [[p.x,p.y,p.z] for p in d["bore_endpoints"]],
                         "axial_interval_mm": list(d["interval"])} for d in datums],
              "pack_thickness_mm": (merged[-1][1]-merged[0][0]) if merged else 0.0,
              "alignment_tolerance_mm": tol, "rejects": rejects,
              "limitations": ["axial extent uses measured shape vertices; does not certify contact or manufacturing fit"]}
    return result


def _offset_rate(obj, direction, contact_end):
    doc = obj.Document
    interval = _component_interval(obj, direction)
    index = 0 if contact_end == "lo" else 1
    initial, start = float(obj.Offset.Value), interval[index]
    obj.Offset = initial+1.0
    doc.recompute()
    rate = _component_interval(obj, direction)[index]-start
    obj.Offset = initial
    doc.recompute()
    if abs(abs(rate)-1.0) > 1e-4:
        raise ValueError("Fasteners Offset is not aligned with measured joint axis for %s" % obj.Name)
    return rate


def _offset_at_plane(obj, plane, direction, contact_end, rate=None, recompute=True):
    """Position an upstream fastener by measuring how its Offset moves its B-rep."""
    doc = obj.Document
    initial = float(obj.Offset.Value)
    interval = _component_interval(obj, direction)
    index = 0 if contact_end == "lo" else 1
    start = interval[index]
    if abs(start-float(plane)) <= 1e-6:
        return initial
    if rate is None:
        obj.Offset = initial + 1.0
        doc.recompute()
        shifted = _component_interval(obj, direction)[index]
        rate = shifted - start
        obj.Offset = initial
        doc.recompute()
    if abs(abs(rate) - 1.0) > 1e-4:
        raise ValueError("Fasteners Offset is not aligned with measured joint axis for %s (measured %.9g mm/mm)" % (obj.Name, rate))
    obj.Offset = initial + (float(plane) - start) / rate
    if recompute:
        doc.recompute()
        if abs(_component_interval(obj, direction)[index]-plane) > 0.05:
            raise ValueError("native component could not reach measured contact plane")
    return float(obj.Offset.Value)


def _component_interval(obj, direction):
    shape = _world_shape(obj)
    values = [v.Point.dot(direction) for v in shape.Vertexes]
    if not values:
        raise ValueError("native fastener has no world-space vertices")
    return min(values), max(values)


def _add_to_parent(obj, parent):
    if parent is not None and hasattr(parent, "addObject"):
        parent.addObject(obj)


def _controller_fingerprint(obj):
    def brep_hash(shape):
        data = shape.exportBrepToString()
        if isinstance(data, str):
            data = data.encode("utf-8")
        return hashlib.sha256(data).hexdigest()
    sources = []
    for source, hole, edge in zip(obj.SourceLinks,obj.HoleFeatures,obj.EdgeNames):
        # The underlying B-rep hash catches local edits that preserve volume,
        # bounding box, face count, and selected hole datum. Ancestor rigid
        # transforms are excluded: they do not change pairwise BOP geometry.
        if source.isDerivedFrom("App::Link") and source.LinkedObject is not None:
            intrinsic = source.LinkedObject.Shape
        else:
            intrinsic = source.Shape
        placement = source.Placement
        sources.append((source.Name, brep_hash(intrinsic),
                        tuple(round(float(x),7) for x in (placement.Base.x,placement.Base.y,placement.Base.z,*placement.Rotation.Q))))
    members = []
    for member in obj.Members:
        values = [member.Name, str(getattr(member,"Type","")), str(getattr(member,"Diameter","")),
                  str(getattr(member,"Length","")),
                  round(float(member.Offset.Value),7), bool(getattr(member,"Invert",False)),
                  round(float(getattr(member,"OffsetAngle",App.Units.Quantity("0 deg")).Value),7) if hasattr(getattr(member,"OffsetAngle",None),"Value") else str(getattr(member,"OffsetAngle","")),
                  tuple(round(float(x),7) for x in (member.Placement.Base.x,member.Placement.Base.y,member.Placement.Base.z,*member.Placement.Rotation.Q)),
                  brep_hash(member.Shape)]
        if hasattr(member,"LengthCustom"):
            val = member.LengthCustom
            values.append(round(float(val.Value if hasattr(val,"Value") else val),7))
        members.append(values)
    return json.dumps((sources,members), separators=(",",":"), sort_keys=True)


class MultipartFastenerController:
    """Persistent recompute proxy for measured multipart stack endpoints."""
    def __init__(self, obj):
        obj.Proxy = self
        obj.addProperty("App::PropertyLinkList", "SourceLinks", "Assembly")
        obj.addProperty("App::PropertyLinkList", "HoleFeatures", "Assembly")
        obj.addProperty("App::PropertyLinkList", "Members", "Assembly")
        obj.addProperty("App::PropertyStringList", "EdgeNames", "Assembly")
        obj.addProperty("App::PropertyStringList", "Roles", "Assembly")
        obj.addProperty("App::PropertyVector", "Axis", "Assembly")
        obj.addProperty("App::PropertyLink", "AxisFrame", "Assembly")
        obj.addProperty("App::PropertyVector", "AxisLocal", "Assembly")
        obj.addProperty("App::PropertyFloatList", "OffsetRates", "Assembly")
        obj.addProperty("App::PropertyFloat", "ScrewWasherOffsetDelta", "Assembly")
        obj.addProperty("App::PropertyFloat", "NominalDiameterMM", "Assembly")
        obj.addProperty("App::PropertyFloat", "PackThicknessMM", "Assembly")
        obj.addProperty("App::PropertyString", "LastFingerprint", "Assembly")
        obj.addProperty("App::PropertyFloatList", "LastOffsets", "Assembly")
        obj.addProperty("App::PropertyBool", "Updating", "Assembly")
        obj.addProperty("App::PropertyString", "Status", "Assembly")
        obj.addProperty("App::PropertyString", "LastError", "Assembly")
        obj.Status = "initialized"
        obj.Label = "Multipart fastener: INITIALIZED"

    def onDocumentRestored(self, obj):
        obj.Proxy = self

    def execute(self, obj):
        if obj.Updating:
            return
        signature = None
        try:
            if len(obj.SourceLinks) < 2 or not (len(obj.SourceLinks) == len(obj.HoleFeatures) == len(obj.EdgeNames)):
                raise ValueError("controller datum lists are incomplete")
            if obj.AxisFrame is not None:
                rotation = _global_placement(obj.AxisFrame).Rotation
                axis = rotation.multVec(obj.AxisLocal).normalize()
                obj.Axis = axis
            else:
                axis = obj.Axis.normalize()
            signature = _controller_fingerprint(obj)
            current_offsets = [float(x.Offset.Value) for x in obj.Members]
            if signature == obj.LastFingerprint and len(current_offsets) == len(obj.LastOffsets) and all(abs(a-b)<1e-7 for a,b in zip(current_offsets,obj.LastOffsets)):
                return
            obj.Updating = True
            records = [{"object_name": s.Name, "hole_feature_name": h.Name, "edge_name": e}
                       for s,h,e in zip(obj.SourceLinks,obj.HoleFeatures,obj.EdgeNames)]
            live = inspect_joint(obj.Document.Name, records)
            if not live["valid"]:
                raise ValueError("live joint measurements rejected: %s" % live["rejects"])
            coords = [App.Vector(*point).dot(axis) for datum in live["parts"]
                      for point in datum["bore_endpoints_world_mm"]]
            lo, hi = min(coords), max(coords)
            for i, source in enumerate(obj.SourceLinks):
                for other in obj.SourceLinks[i+1:]:
                    overlap = float(_world_shape(source).common(_world_shape(other)).Volume)
                    if overlap > 1e-6:
                        raise ValueError("source parts overlap after edit: %s/%s (%.9g mm3)" % (source.Name,other.Name,overlap))
            members = dict(zip(obj.Roles, obj.Members))
            near, far, screw, nut = (members[k] for k in ("near_washer", "far_washer", "screw", "nut"))
            rates = list(obj.OffsetRates)
            if len(rates) != 3:
                raise ValueError("stored measured offset rates are missing")
            _offset_at_plane(near, lo, axis, "hi", rates[0], False)
            _offset_at_plane(far, hi, axis, "lo", rates[1], False)
            far_i = _component_interval(far, axis)
            _offset_at_plane(nut, hi + (far_i[1]-far_i[0]), axis, "lo", rates[2], False)
            screw.Offset = float(near.Offset.Value) + float(obj.ScrewWasherOffsetDelta)
            # FreeCAD may schedule this controller after the linked Fasteners
            # features in the current recompute pass. Rebuild each measured
            # FS proxy with its upstream execute() before validating the new
            # placements, so no stale cached B-rep can pass or remain visible.
            for member in (screw,near,far,nut):
                if type(member.Proxy).__name__ != "FSScrewObject":
                    raise ValueError("native Fasteners proxy is missing on %s" % member.Name)
                member.Proxy.execute(member)
            obj.Document.recompute()
            _fast._shape_report([screw,near,far,nut], [(screw.Name,nut.Name)])
            for source in obj.SourceLinks:
                source_shape = _world_shape(source)
                for member in (screw,near,far,nut):
                    overlap = float(_world_shape(member).common(source_shape).Volume)
                    if overlap > 1e-6:
                        ms, ss = _world_shape(member), source_shape
                        mi = (min(v.Point.dot(axis) for v in ms.Vertexes),max(v.Point.dot(axis) for v in ms.Vertexes))
                        si = (min(v.Point.dot(axis) for v in ss.Vertexes),max(v.Point.dot(axis) for v in ss.Vertexes))
                        raise ValueError("%s interferes with source %s (%.9g mm3; member=%s interval=%s, source=%s interval=%s, target_hi=%.6g, offsets=%s, axis=%s)" % (member.Name,source.Name,overlap,ms.BoundBox,mi,ss.BoundBox,si,hi,member.Offset,axis))
            gaps = {"near_washer_to_parts": min(float(_world_shape(near).distToShape(_world_shape(s))[0]) for s in obj.SourceLinks),
                    "far_washer_to_parts": min(float(_world_shape(far).distToShape(_world_shape(s))[0]) for s in obj.SourceLinks),
                    "screw_to_near_washer": float(_world_shape(screw).distToShape(_world_shape(near))[0]),
                    "nut_to_far_washer": float(_world_shape(nut).distToShape(_world_shape(far))[0])}
            if max(gaps.values()) > 0.1:
                raise ValueError("edited stack contact gap exceeds 0.1 mm: %s" % gaps)
            shanks = _fast._shank_spans(type("ShapeView", (), {"Shape": _world_shape(screw)})(),
                                         float(obj.NominalDiameterMM), App.Vector(0,0,0), axis)
            shank = sum(max(0,min(hi,b)-max(lo,a)) for a,b in shanks)
            if shank+0.1 < hi-lo:
                raise ValueError("edited pack exceeds measured screw shank engagement")
            for member in obj.Members:
                view = getattr(member, "ViewObject", None)
                if view is not None:
                    view.Visibility = True
            obj.Status = "valid"
            obj.LastError = ""
            obj.Label = "Multipart fastener: VALID"
            obj.PackThicknessMM = hi-lo
            obj.LastFingerprint = signature
            obj.LastOffsets = [float(x.Offset.Value) for x in obj.Members]
        except Exception as exc:
            reason = str(exc)
            obj.Status = "invalid" if ("measurements rejected" in reason or "interferes" in reason or "overlap" in reason) else "unresolved"
            obj.LastError = str(exc)
            obj.Label = "Multipart fastener: %s" % obj.Status.upper()
            if signature is not None:
                obj.LastFingerprint = signature
                obj.LastOffsets = [float(x.Offset.Value) for x in obj.Members]
            for member in obj.Members:
                view = getattr(member, "ViewObject", None)
                if view is not None:
                    view.Visibility = False
        finally:
            obj.Updating = False


def inspect_controller(doc_name, controller_name):
    """Refresh and report a persistent multipart controller's live state."""
    doc = _doc(doc_name)
    controller = doc.getObject(controller_name)
    if controller is None or type(getattr(controller, "Proxy", None)).__name__ != "MultipartFastenerController":
        raise ValueError("controller_name must identify a multipart fastener controller")
    controller.touch()
    controller.LastFingerprint = ""
    doc.recompute()
    return {"controller_name": controller.Name, "status": str(controller.Status), "label": str(controller.Label),
            "last_error": str(controller.LastError),
            "source_links": [x.Name for x in controller.SourceLinks],
            "fasteners": [{"name": x.Name, "type": str(x.Type),
                           "proxy_class": type(x.Proxy).__name__,
                           "offset_mm": float(x.Offset.Value),
                           "visible": bool(getattr(x.ViewObject, "Visibility", False)) if getattr(x,"ViewObject",None) is not None else False} for x in controller.Members]}


def _mount_one(doc, records, spec, name):
    if not isinstance(spec, dict):
        raise ValueError("spec must be an object")
    unknown = sorted(set(spec)-{"nominal_diameter_mm","diameter","screw_length_mm","screw_type","washer_type","nut_type"})
    if unknown:
        raise ValueError("unsupported multipart fastener spec keys: %s" % ", ".join(unknown))
    diameter = _fast._finite_positive(spec.get("nominal_diameter_mm"), "nominal_diameter_mm")
    dcode = spec.get("diameter")
    length = _fast._finite_positive(spec.get("screw_length_mm"), "screw_length_mm")
    screw_type, washer_type, nut_type = (spec.get("screw_type", "ISO4017"),
                                          spec.get("washer_type", "ISO7089"),
                                          spec.get("nut_type", "ISO4032"))
    cmd, base, maker = _fast._validated_type("Screw", screw_type)
    _fast._validated_type("Washer", washer_type)
    _fast._validated_type("Nut", nut_type)
    if dcode not in maker.Instance.GetAllDiams(screw_type):
        raise ValueError("diameter code is not available for the selected screw")
    metric = re.match(r"^[Mm](\d+(?:\.\d+)?)$", str(dcode))
    if metric and abs(float(metric.group(1))-diameter) > 1e-6:
        raise ValueError("diameter code and nominal_diameter_mm disagree")
    data = [_datum(doc, r) for r in records]
    anchor = data[0]["object"] if data[0]["object"].TypeId == "App::Link" else data[0]["feature"]
    parent = anchor.getParentGeoFeatureGroup() if hasattr(anchor, "getParentGeoFeatureGroup") else None
    edge_data = _fast._hole_edge(anchor, data[0]["edge"])
    bore = _fast._bore_measure(anchor, *edge_data[1:])
    direction = data[0]["axis"] * bore["inward_sign"]
    origin = data[0]["center"]
    all_coords = [(point-origin).dot(direction)
                  for d in data for point in d["bore_endpoints"]]
    grip = max(all_coords)-min(all_coords)
    lo, hi = min(point.dot(direction) for d in data for point in d["bore_endpoints"]), max(point.dot(direction) for d in data for point in d["bore_endpoints"])
    screw = _fast._component(doc, anchor, data[0]["edge"], "Screw", screw_type, dcode, length, 0, name+"Screw")
    screw.Invert = bore["inward_sign"] > 0
    near = _fast._component(doc, anchor, data[0]["edge"], "Washer", washer_type, dcode, None, 0, name+"WasherA")
    far = _fast._component(doc, anchor, data[0]["edge"], "Washer", washer_type, dcode, None, 0, name+"WasherB")
    nut = _fast._component(doc, anchor, data[0]["edge"], "Nut", nut_type, dcode, None, 0, name+"Nut")
    for component in (screw, near, far, nut):
        _add_to_parent(component, parent)
    doc.recompute()
    _offset_at_plane(near, lo, direction, "hi")
    _offset_at_plane(far, hi, direction, "lo")
    ni = _component_interval(near, direction)
    fi = _component_interval(far, direction)
    _offset_at_plane(nut, hi+(fi[1]-fi[0]), direction, "lo")
    screw.Offset = abs(ni[1]-ni[0])
    doc.recompute()
    screw_offset = _fast._resolve_contact_offset(screw, near)
    offset_rates = [_offset_rate(near, direction, "hi"), _offset_rate(far, direction, "lo"), _offset_rate(nut, direction, "lo")]
    ni2 = _component_interval(nut, direction)
    grip, washer_a, washer_b, nut_t = grip, ni[1]-ni[0], fi[1]-fi[0], ni2[1]-ni2[0]
    if length + 1e-6 < grip+washer_a+washer_b+nut_t:
        raise ValueError("screw is shorter than measured multipart grip plus washer/nut thickness")
    comps = [screw, near, far, nut]
    component_report = _fast._shape_report(comps, [(screw.Name, nut.Name)])
    for d in data:
        overlap = float(_world_shape(screw).common(d["shape"]).Volume)
        if overlap > 1e-6:
            raise ValueError("screw interferes with part %s (%.9g mm3)" % (d["object"].Name, overlap))
        for comp, label in ((near,"near washer"),(far,"far washer"),(nut,"nut")):
            overlap = float(_world_shape(comp).common(d["shape"]).Volume)
            if overlap > 1e-6:
                raise ValueError("%s interferes with part %s (%.9g mm3)" % (label,d["object"].Name,overlap))
    shanks = _fast._shank_spans(type("ShapeView", (), {"Shape": _world_shape(screw)})(), diameter, origin, direction)
    origin_projection = origin.dot(direction)
    shank = sum(max(0, min(hi-origin_projection, b)-max(lo-origin_projection, a)) for a,b in shanks)
    if shank + 0.1 < grip:
        raise ValueError("measured native shank does not span multipart grip (measured %.6g, required %.6g, spans=%s, axis=%s)" % (shank,grip,shanks,direction))
    gaps = {"screw_to_near_washer_mm": float(_world_shape(screw).distToShape(_world_shape(near))[0]),
            "nut_to_far_washer_mm": float(_world_shape(nut).distToShape(_world_shape(far))[0]),
            "near_washer_to_parts_mm": min(float(_world_shape(near).distToShape(d["shape"])[0]) for d in data),
            "far_washer_to_parts_mm": min(float(_world_shape(far).distToShape(d["shape"])[0]) for d in data)}
    if max(gaps.values()) > 0.1:
        raise ValueError("measured multipart contact gap exceeds 0.1 mm: %s; near=%s source=%s" % (gaps, _world_shape(near).BoundBox, data[0]["shape"].BoundBox))
    controller = doc.addObject("App::FeaturePython", name+"Controller")
    MultipartFastenerController(controller)
    controller.SourceLinks = [d["object"] for d in data]
    controller.HoleFeatures = [d["feature"] for d in data]
    controller.EdgeNames = [d["edge"] for d in data]
    controller.Members = comps
    controller.Roles = ["screw", "near_washer", "far_washer", "nut"]
    controller.Axis = direction
    if parent is not None:
        frame_rotation = _global_placement(parent).Rotation
        controller.AxisFrame = parent
        controller.AxisLocal = frame_rotation.inverted().multVec(direction).normalize()
    else:
        controller.AxisLocal = direction
    controller.OffsetRates = offset_rates
    controller.ScrewWasherOffsetDelta = float(screw.Offset.Value)-float(near.Offset.Value)
    controller.NominalDiameterMM = diameter
    doc.recompute()
    if controller.Status != "valid":
        raise ValueError("controller recompute unresolved: %s" % controller.LastError)
    return {"valid": True, "controller_name": controller.Name, "pack_thickness_mm": grip,
            "screw_offset_mm": screw_offset, "measured_shank_overlap_mm": shank,
            "contact_gaps_mm": gaps, "components": component_report,
            "component_names": [x.Name for x in comps],
            "native_proxy_classes": [type(x.Proxy).__name__ for x in comps]}


def mount_pattern(doc_name, joints, spec, name="FastenerPattern"):
    """Atomically mount upstream Fasteners objects at explicitly supplied joints."""
    if not isinstance(joints, list) or not joints:
        raise ValueError("joints must be a nonempty explicit list")
    doc = _doc(doc_name)
    reports = [inspect_joint(doc_name, group) for group in joints]
    for i, report in enumerate(reports):
        if not report["valid"]:
            raise ValueError("joint %d rejected: %s" % (i, report["rejects"]))
    from freecad_ai_bridge.transactions import document_transaction
    tx = document_transaction(doc, "Mount native multipart Fasteners pattern")
    tx.__enter__()
    try:
        results = [_mount_one(doc, group, spec, "%s%d" % (name, i+1)) for i, group in enumerate(joints)]
        doc.recompute()
        for i, left in enumerate(results):
            left_objects = [doc.getObject(n) for n in left["component_names"]]
            for right in results[i+1:]:
                right_objects = [doc.getObject(n) for n in right["component_names"]]
                for a in left_objects:
                    for b in right_objects:
                        overlap = float(a.Shape.common(b.Shape).Volume)
                        if overlap > 1e-6:
                            raise ValueError("pattern fastener collision %s/%s (%.9g mm3)" % (a.Name,b.Name,overlap))
    except Exception as exc:
        tx.__exit__(type(exc), exc, exc.__traceback__)
        raise
    tx.__exit__(None, None, None)
    return {"valid": all(r["valid"] for r in results), "status": "valid",
            "pattern_count": len(results), "joint_measurements": reports, "joints": results}

