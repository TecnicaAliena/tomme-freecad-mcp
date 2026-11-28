"""Parametric transmission primitives for FreeCAD.

These operations create nominal geometry only. They do not size components or
certify a belt/chain/product fit. All dimensions are millimetres.
"""
import math
from functools import wraps

import FreeCAD as App
import Part
import Sketcher


def _doc(name):
    if not isinstance(name, str) or not name:
        raise ValueError("doc_name must identify an open document")
    doc = App.getDocument(name)
    if doc is None:
        raise ValueError("document not found: %s" % name)
    return doc


def _positive(value, label):
    if isinstance(value, bool):
        raise ValueError("%s must be finite and positive" % label)
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError("%s must be finite and positive" % label)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("%s must be finite and positive" % label)
    return value


def _name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("name must be a non-empty string")
    return value.strip()


def _transactional(fn):
    @wraps(fn)
    def wrapped(doc_name, *args, **kwargs):
        doc = _doc(doc_name)
        if getattr(doc, "HasPendingTransaction", False) or App.getActiveTransaction():
            raise RuntimeError("cannot create a transmission inside another transaction")
        from freecad_ai_bridge.transactions import document_transaction
        with document_transaction(doc, "Tomme %s" % fn.__name__):
            return fn(doc_name, *args, **kwargs)
    return wrapped


def _metadata(obj, family, source, dimensions):
    obj.addProperty("App::PropertyString", "TommeFamily", "Transmission")
    obj.TommeFamily = family
    obj.addProperty("App::PropertyString", "DimensionSource", "Transmission")
    obj.DimensionSource = source or "user supplied nominal dimensions; catalog not verified"
    obj.addProperty("App::PropertyString", "DimensionRecord", "Transmission")
    obj.DimensionRecord = "Initial input record (creation time): %s; current dimensions are the live native properties." % dimensions
    obj.addProperty("App::PropertyString", "ValidationLimit", "Transmission")
    obj.ValidationLimit = "geometry only; no load, fatigue, process, or product certification"


def _validate_shape(obj):
    obj.Document.recompute()
    shape = obj.Shape
    if shape.isNull() or not shape.isValid():
        raise RuntimeError("generated shape is null or invalid")
    if len(shape.Solids) != 1 or shape.Volume <= 0:
        raise RuntimeError("generated part must contain exactly one positive-volume solid")
    try:
        errors = shape.check(True)
    except Exception as exc:
        raise RuntimeError("BOP validation unresolved: %s" % exc)
    if errors:
        raise RuntimeError("BOP validation failed: %s" % errors)
    return {"valid": True, "bop": "passed", "solids": len(shape.Solids),
            "volume_mm3": shape.Volume}


class _PolylinePath:
    """Document proxy that regenerates the route from editable point values."""
    def __init__(self, obj):
        obj.Proxy = self

    def execute(self, obj):
        points = list(obj.PathPoints)
        if len(points) < 2 or any((b - a).Length <= 1e-7 for a, b in zip(points, points[1:])):
            raise ValueError("path needs distinct consecutive points")
        obj.Shape = Part.makePolygon(points)
        obj.PathLength = sum((b - a).Length for a, b in zip(points, points[1:]))

    def onDocumentRestored(self, obj):
        obj.Proxy = self


class _RectSection:
    """Rectangular section proxy, regenerated from its two live dimensions."""
    def __init__(self, obj):
        obj.Proxy = self

    def execute(self, obj):
        w, h = float(obj.SectionWidth.Value), float(obj.SectionHeight.Value)
        if not math.isfinite(w) or not math.isfinite(h) or w <= 0 or h <= 0:
            raise ValueError("section dimensions must be positive and finite")
        p = list(obj.SectionCenter)
        n = obj.SectionNormal
        n.normalize()
        if "SectionWidthAxis" in obj.PropertiesList:
            u = App.Vector(obj.SectionWidthAxis)
            u = u - n * u.dot(n)
            if u.Length <= 1e-9:
                raise ValueError("section width axis is parallel to path tangent")
            u.normalize()
        else:
            ref = App.Vector(0, 0, 1) if abs(n.z) < 0.9 else App.Vector(0, 1, 0)
            u = n.cross(ref); u.normalize()
        v = n.cross(u); v.normalize()
        c = App.Vector(p[0], p[1], p[2])
        corners = [c + u*(-w/2) + v*(-h/2), c + u*(w/2) + v*(-h/2),
                   c + u*(w/2) + v*(h/2), c + u*(-w/2) + v*(h/2)]
        obj.Shape = Part.makePolygon(corners + [corners[0]])

    def onDocumentRestored(self, obj):
        obj.Proxy = self


def _open_belt_geometry(distance, radius1, radius2):
    """Return external tangent contacts, exact circular arcs, wire and length."""
    if distance <= abs(radius1 - radius2):
        raise ValueError("center distance must exceed the absolute pitch-radius difference")
    dx = (radius1 - radius2) / distance
    dy = math.sqrt(1.0 - dx * dx)
    theta = math.atan2(dy, dx)
    n_upper, n_lower = App.Vector(dx, dy, 0), App.Vector(dx, -dy, 0)
    c1, c2 = App.Vector(0, 0, 0), App.Vector(distance, 0, 0)
    p1u, p2u = c1 + n_upper * radius1, c2 + n_upper * radius2
    p1l, p2l = c1 + n_lower * radius1, c2 + n_lower * radius2
    e_top = Part.makeLine(p1u, p2u)
    e_bottom = Part.makeLine(p2l, p1l)
    circle2 = Part.Circle(c2, App.Vector(0, 0, 1), radius2)
    # Reverse of the short CCW arc lower -> upper gives upper -> lower on the right.
    arc2 = Part.ArcOfCircle(circle2, -theta, theta).toShape().reversed()
    circle1 = Part.Circle(c1, App.Vector(0, 0, 1), radius1)
    # Reverse of the major CCW arc upper -> lower gives lower -> upper on the left.
    arc1 = Part.ArcOfCircle(circle1, theta, 2.0 * math.pi - theta).toShape().reversed()
    wire = Part.Wire([e_top, arc2, e_bottom, arc1])
    tangent_length = math.sqrt(distance * distance - (radius1 - radius2) ** 2)
    theta2 = 2.0 * theta
    theta1 = 2.0 * math.pi - theta2
    analytic_length = 2.0 * tangent_length + radius2 * theta2 + radius1 * theta1
    return wire, analytic_length, tangent_length, theta1, theta2


class _OpenBeltPath:
    """Live two-pulley open belt pitch path with exact tangent and circular edges."""
    def __init__(self, obj):
        obj.Proxy = self

    def execute(self, obj):
        d = float(obj.CenterDistance.Value)
        r1, r2 = float(obj.PitchRadius1.Value), float(obj.PitchRadius2.Value)
        wire, length, tangent, wrap1, wrap2 = _open_belt_geometry(d, r1, r2)
        obj.Shape = wire
        obj.PathLength = length
        obj.TangentLength = tangent
        obj.WrapAngle1 = math.degrees(wrap1)
        obj.WrapAngle2 = math.degrees(wrap2)

    def onDocumentRestored(self, obj):
        obj.Proxy = self


class _OpenBeltSection:
    """Cross-section positioned and oriented from the first live path tangent."""
    def __init__(self, obj):
        obj.Proxy = self

    def execute(self, obj):
        path = obj.PathObject
        if path is None or path.Shape.isNull() or not path.Shape.Edges:
            raise ValueError("belt path is unavailable")
        edge = path.Shape.Edges[0]
        vertices = edge.Vertexes
        if len(vertices) < 2:
            raise ValueError("belt tangent edge is invalid")
        center = vertices[0].Point
        tangent = vertices[-1].Point.sub(vertices[0].Point)
        tangent.normalize()
        obj.SectionCenter = center
        obj.SectionNormal = tangent
        obj.SectionWidthAxis = App.Vector(0, 0, 1)
        w, h = float(obj.SectionWidth.Value), float(obj.SectionHeight.Value)
        u = App.Vector(0, 0, 1)
        v = tangent.cross(u); v.normalize()
        corners = [center + u*(-w/2) + v*(-h/2), center + u*(w/2) + v*(-h/2),
                   center + u*(w/2) + v*(h/2), center + u*(-w/2) + v*(h/2)]
        obj.Shape = Part.makePolygon(corners + [corners[0]])

    def onDocumentRestored(self, obj):
        obj.Proxy = self


@_transactional
def create_open_belt(doc_name, name, center_distance_mm, pitch_radius1_mm,
                     pitch_radius2_mm, section_width_mm, section_height_mm,
                     source, transmission_kind="belt"):
    """Create an exact planar open belt/chain pitch path and swept catalog section.

    Centers are fixed at (0,0,0) and (center_distance_mm,0,0). Section width is
    axial (Z); section height is radial in the layout plane. A chain path follows
    the pitch circles and is only a keep-out envelope, not polygonal engagement.
    """
    doc, name = _doc(doc_name), _name(name)
    d = _positive(center_distance_mm, "center_distance_mm")
    r1 = _positive(pitch_radius1_mm, "pitch_radius1_mm")
    r2 = _positive(pitch_radius2_mm, "pitch_radius2_mm")
    width = _positive(section_width_mm, "section_width_mm")
    height = _positive(section_height_mm, "section_height_mm")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("source must identify catalog provenance")
    if transmission_kind not in ("belt", "chain"):
        raise ValueError("transmission_kind must be belt or chain")
    _, expected_length, tangent, wrap1, wrap2 = _open_belt_geometry(d, r1, r2)
    path = doc.addObject("PartDesign::FeaturePython", name + "PitchPath")
    path.addProperty("App::PropertyLength", "CenterDistance", "Transmission"); path.CenterDistance = d
    path.addProperty("App::PropertyLength", "PitchRadius1", "Transmission"); path.PitchRadius1 = r1
    path.addProperty("App::PropertyLength", "PitchRadius2", "Transmission"); path.PitchRadius2 = r2
    path.addProperty("App::PropertyLength", "PathLength", "Transmission")
    path.addProperty("App::PropertyLength", "TangentLength", "Transmission")
    path.addProperty("App::PropertyAngle", "WrapAngle1", "Transmission")
    path.addProperty("App::PropertyAngle", "WrapAngle2", "Transmission")
    _OpenBeltPath(path)
    section = doc.addObject("PartDesign::FeaturePython", name + "Section")
    section.addProperty("App::PropertyLink", "PathObject", "Transmission"); section.PathObject = path
    section.addProperty("App::PropertyLength", "SectionWidth", "Transmission"); section.SectionWidth = width
    section.addProperty("App::PropertyLength", "SectionHeight", "Transmission"); section.SectionHeight = height
    section.addProperty("App::PropertyVector", "SectionCenter", "Transmission")
    section.addProperty("App::PropertyVector", "SectionNormal", "Transmission")
    section.addProperty("App::PropertyVector", "SectionWidthAxis", "Transmission")
    _OpenBeltSection(section)
    sweep = doc.addObject("Part::Sweep", name)
    sweep.Sections, sweep.Spine = [section], path
    sweep.Solid, sweep.Frenet = True, False
    _metadata(sweep, "%s pitch-path envelope" % transmission_kind, source,
              "center_distance_mm=%g; pitch_radius1_mm=%g; pitch_radius2_mm=%g; section_width_mm=%g; section_height_mm=%g" %
              (d, r1, r2, width, height))
    sweep.addProperty("App::PropertyLink", "PathObject", "Transmission"); sweep.PathObject = path
    sweep.addProperty("App::PropertyLink", "SectionObject", "Transmission"); sweep.SectionObject = section
    sweep.addProperty("App::PropertyString", "TransmissionKind", "Transmission"); sweep.TransmissionKind = transmission_kind
    sweep.addProperty("App::PropertyLength", "AnalyticPitchPathLength", "Transmission")
    sweep.setExpression("AnalyticPitchPathLength", "PathObject.PathLength")
    result = _validate_shape(sweep)
    actual_length = path.Shape.Length
    if abs(actual_length - expected_length) > max(1e-5, expected_length * 1e-7):
        raise RuntimeError("path length mismatch: geometric %.9g mm vs analytic %.9g mm" %
                           (actual_length, expected_length))
    return {"object": sweep.Name, "path": path.Name, "section": section.Name,
            "path_length_mm": actual_length, "analytic_path_length_mm": expected_length,
            "tangent_length_mm": tangent, "wrap_angles_deg": [math.degrees(wrap1), math.degrees(wrap2)],
            "units": "mm", "transmission_kind": transmission_kind,
            "representation": "exact external tangents and circular pitch arcs; swept nominal section",
            "warning": "chain pitch path is continuous circular approximation; no polygonal links, teeth, engagement, tension, or dynamics",
            "validation": result}


@_transactional
def create_shaft(doc_name, name, steps):
    """Create a fully constrained stepped shaft sketch and revolution."""
    doc, name = _doc(doc_name), _name(name)
    if not isinstance(steps, (list, tuple)) or not steps:
        raise ValueError("steps must be a non-empty list")
    parsed = []
    for i, step in enumerate(steps):
        if not isinstance(step, dict):
            raise ValueError("each step must provide length_mm and diameter_mm")
        length = _positive(step.get("length_mm"), "step length")
        diameter = _positive(step.get("diameter_mm"), "step diameter")
        if parsed and abs(parsed[-1][1] - diameter) <= 1e-9:
            parsed[-1] = (parsed[-1][0] + length, diameter)
        else:
            parsed.append((length, diameter))
    body = doc.addObject("PartDesign::Body", name)
    sketch = doc.addObject("Sketcher::SketchObject", name + "Profile")
    body.addObject(sketch)
    # Sketch x is radius and y is the shaft axis. Each edge receives an
    # orientation constraint, consecutive coincidence and governing dimensions.
    vertices = [(0.0, 0.0)]
    y = 0.0
    for i, (length, diameter) in enumerate(parsed):
        radius = diameter / 2.0
        if i == 0:
            vertices.append((radius, y))
        vertices.append((radius, y + length))
        y += length
        if i + 1 < len(parsed):
            vertices.append((parsed[i + 1][1] / 2.0, y))
    vertices.extend([(0.0, y), (0.0, 0.0)])
    geometry = []
    for a, b in zip(vertices, vertices[1:]):
        geo = sketch.addGeometry(Part.LineSegment(App.Vector(a[0], a[1], 0),
                                                  App.Vector(b[0], b[1], 0)), False)
        geometry.append((geo, "Horizontal" if abs(a[1] - b[1]) < 1e-8 else "Vertical"))
    for geo, orientation in geometry:
        sketch.addConstraint(Sketcher.Constraint(orientation, geo))
    for index, (geo, _) in enumerate(geometry):
        next_geo = geometry[(index + 1) % len(geometry)][0]
        sketch.addConstraint(Sketcher.Constraint("Coincident", geo, 2, next_geo, 1))
    # Anchor the profile at the origin. The closing vertical edge is thereby
    # already on the revolution axis through endpoint coincidence.
    sketch.addConstraint(Sketcher.Constraint("Coincident", geometry[0][0], 1, -1, 1))
    y = 0.0
    for i, (length, diameter) in enumerate(parsed):
        outer_radius = diameter / 2.0
        # Find the vertical edge beginning at this step's axial station/radius.
        target = next(geo for geo, orient in geometry
                      if orient == "Vertical"
                      and abs(sketch.Geometry[geo].StartPoint.x - outer_radius) < 1e-7
                      and abs(sketch.Geometry[geo].StartPoint.y - y) < 1e-7)
        length_constraint = sketch.addConstraint(Sketcher.Constraint("Distance", target, length))
        diameter_constraint = sketch.addConstraint(Sketcher.Constraint("DistanceX", target, 1, outer_radius))
        length_prop, diameter_prop = "StepLength%d" % (i + 1), "StepDiameter%d" % (i + 1)
        sketch.addProperty("App::PropertyLength", length_prop, "Shaft dimensions")
        setattr(sketch, length_prop, length)
        sketch.addProperty("App::PropertyLength", diameter_prop, "Shaft dimensions")
        setattr(sketch, diameter_prop, diameter)
        sketch.setExpression("Constraints[%d]" % length_constraint, length_prop)
        sketch.setExpression("Constraints[%d]" % diameter_constraint, diameter_prop + " / 2")
        y += length
    doc.recompute()
    solver_status = sketch.solve()
    if getattr(sketch, "DoF", 1) != 0 or solver_status < 0:
        raise RuntimeError("shaft profile sketch has unconstrained degrees of freedom: %s" %
                           getattr(sketch, "DoF", "unknown"))
    revolution = body.newObject("PartDesign::Revolution", name + "Revolution")
    revolution.Profile = sketch
    revolution.ReferenceAxis = (sketch, ["V_Axis"])
    revolution.Angle = 360
    sketch.Visibility = False
    _metadata(revolution, "stepped shaft", "user supplied dimensions",
              repr([{"length_mm": l, "diameter_mm": d} for l, d in parsed]))
    result = _validate_shape(revolution)
    return {"object": revolution.Name, "body": body.Name, "profile": sketch.Name,
            "parameters": {"steps": parsed, "units": "mm", "sketch_fully_constrained": getattr(sketch, "FullyConstrained", None),
                           "solver_dof": getattr(sketch, "DoF", None), "solver_status": solver_status},
            "validation": result}


@_transactional
def create_pulley(doc_name, name, outer_diameter_mm, face_width_mm,
                  bore_diameter_mm, section_name, source="", pitch_diameter_mm=None):
    """Create a plain pulley envelope; explicit outside diameter, no groove claim."""
    doc, name = _doc(doc_name), _name(name)
    d = _positive(outer_diameter_mm, "outer_diameter_mm")
    width = _positive(face_width_mm, "face_width_mm")
    bore = _positive(bore_diameter_mm, "bore_diameter_mm")
    section = _name(section_name)
    if bore >= d:
        raise ValueError("bore diameter must be smaller than pitch diameter")
    body = doc.addObject("PartDesign::Body", name)
    sketch = doc.addObject("Sketcher::SketchObject", name + "Section")
    body.addObject(sketch)
    sketch.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), d / 2), False)
    sketch.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), bore / 2), False)
    pad = body.newObject("PartDesign::Pad", name + "Pad")
    pad.Profile, pad.Length = sketch, width
    sketch.Visibility = False
    _metadata(pad, "pulley envelope", source,
              "outer_diameter_mm=%g; face_width_mm=%g; bore_diameter_mm=%g; section=%s" %
              (d, width, bore, section))
    pad.addProperty("App::PropertyString", "SectionName", "Transmission")
    pad.SectionName = section
    pad.addProperty("App::PropertyLength", "PitchDiameter", "Transmission")
    pad.PitchDiameter = _positive(pitch_diameter_mm, "pitch_diameter_mm") if pitch_diameter_mm is not None else 0
    if pad.PitchDiameter and pad.PitchDiameter > d:
        raise ValueError("pitch diameter cannot exceed outer diameter")
    result = _validate_shape(pad)
    return {"object": pad.Name, "body": body.Name, "profile": sketch.Name,
            "representation": "plain cylindrical envelope; belt grooves not modeled",
            "units": "mm", "validation": result}


@_transactional
def create_sprocket_envelope(doc_name, name, outer_diameter_mm, pitch_diameter_mm,
                             face_width_mm, bore_diameter_mm, tooth_count,
                             chain_standard, source):
    """Catalog-dimensioned silhouette envelope, explicitly without tooth geometry."""
    doc, name = _doc(doc_name), _name(name)
    outer = _positive(outer_diameter_mm, "outer_diameter_mm")
    pitch = _positive(pitch_diameter_mm, "pitch_diameter_mm")
    width = _positive(face_width_mm, "face_width_mm")
    bore = _positive(bore_diameter_mm, "bore_diameter_mm")
    if isinstance(tooth_count, bool) or not isinstance(tooth_count, int) or tooth_count < 3:
        raise ValueError("tooth_count must be an integer >= 3")
    _name(chain_standard)
    if not isinstance(source, str) or not source.strip():
        raise ValueError("source must identify catalog provenance")
    if outer <= bore or pitch >= outer:
        raise ValueError("require bore < outer diameter and pitch diameter < outer diameter")
    body = doc.addObject("PartDesign::Body", name)
    sketch = doc.addObject("Sketcher::SketchObject", name + "EnvelopeSection")
    body.addObject(sketch)
    sketch.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), outer / 2), False)
    sketch.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), bore / 2), False)
    pad = body.newObject("PartDesign::Pad", name + "Envelope")
    pad.Profile, pad.Length = sketch, width
    sketch.Visibility = False
    _metadata(pad, "chain sprocket envelope; no teeth modeled", source,
              "outer=%g; pitch=%g; width=%g; bore=%g; teeth=%d; standard=%s" %
              (outer, pitch, width, bore, tooth_count, chain_standard))
    pad.addProperty("App::PropertyInteger", "ToothCount", "Transmission"); pad.ToothCount = tooth_count
    pad.addProperty("App::PropertyString", "ChainStandard", "Transmission"); pad.ChainStandard = chain_standard
    pad.addProperty("App::PropertyLength", "PitchDiameter", "Transmission"); pad.PitchDiameter = pitch
    result = _validate_shape(pad)
    return {"object": pad.Name, "body": body.Name, "profile": sketch.Name,
            "representation": "catalog-dimensioned cylindrical envelope; no chain teeth or engagement geometry",
            "units": "mm", "validation": result}


@_transactional
def create_transmission_envelope(doc_name, name, path_points,
                                 section_width_mm, section_height_mm,
                                 source, representation="nominal envelope"):
    """Sweep a catalog-sized rectangular section around an explicit 3D path."""
    doc, name = _doc(doc_name), _name(name)
    w, h = _positive(section_width_mm, "section_width_mm"), _positive(section_height_mm, "section_height_mm")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("source must identify catalog/document provenance")
    if not isinstance(path_points, (list, tuple)) or len(path_points) < 2:
        raise ValueError("path_points must contain at least two [x,y,z] points")
    points = []
    for point in path_points:
        if not isinstance(point, (list, tuple)) or len(point) != 3:
            raise ValueError("each path point must contain x, y, z in mm")
        points.append(App.Vector(*[_finite(v, "path coordinate") for v in point]))
    lengths = [(b - a).Length for a, b in zip(points, points[1:])]
    if any(v <= 1e-7 for v in lengths):
        raise ValueError("path contains duplicate consecutive points")
    path = doc.addObject("PartDesign::FeaturePython", name + "Path")
    path.addProperty("App::PropertyString", "Definition", "Transmission")
    path.Definition = "polyline path; editable points are retained in PathPoints"
    path.addProperty("App::PropertyVectorList", "PathPoints", "Transmission")
    path.PathPoints = points
    _PolylinePath(path)
    path.addProperty("App::PropertyLength", "PathLength", "Transmission")
    path.PathLength = sum(lengths)
    # Section is a closed wire in a plane normal to the first path tangent.
    tangent = points[1].sub(points[0])
    tangent.normalize()
    ref = App.Vector(0, 0, 1) if abs(tangent.z) < 0.9 else App.Vector(0, 1, 0)
    u = tangent.cross(ref); u.normalize()
    v = tangent.cross(u); v.normalize()
    center = points[0]
    section = doc.addObject("PartDesign::FeaturePython", name + "Section")
    section.addProperty("App::PropertyLength", "SectionWidth", "Transmission")
    section.SectionWidth = w
    section.addProperty("App::PropertyLength", "SectionHeight", "Transmission")
    section.SectionHeight = h
    section.addProperty("App::PropertyVector", "SectionCenter", "Transmission")
    section.SectionCenter = points[0]
    section.addProperty("App::PropertyVector", "SectionNormal", "Transmission")
    section.SectionNormal = tangent
    _RectSection(section)
    sweep = doc.addObject("Part::Sweep", name)
    sweep.Sections = [section]
    sweep.Spine = path
    sweep.Solid = True
    sweep.Frenet = False
    _metadata(sweep, "transmission envelope", source,
              "section_width_mm=%g; section_height_mm=%g; representation=%s" % (w, h, representation))
    sweep.addProperty("App::PropertyLink", "PathObject", "Transmission")
    sweep.PathObject = path
    sweep.addProperty("App::PropertyLink", "SectionObject", "Transmission")
    sweep.SectionObject = section
    result = _validate_shape(sweep)
    return {"object": sweep.Name, "path": path.Name, "section": section.Name,
            "path_length_mm": sum(lengths), "units": "mm",
            "representation": representation,
            "warning": "polyline sweep is nominal; no teeth, links, flexure, tension or kinematics",
            "validation": result}


def _finite(value, label):
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError("%s must be finite" % label)
    if not math.isfinite(value):
        raise ValueError("%s must be finite" % label)
    return value
