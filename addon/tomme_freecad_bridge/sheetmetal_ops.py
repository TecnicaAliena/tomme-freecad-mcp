"""Native, parametric SheetMetal operations for the Tomme bridge."""

import math
import os
import sys

import FreeCAD as App
import Part
import Sketcher


def _doc(doc_name):
    if not isinstance(doc_name, str) or not doc_name:
        raise ValueError("doc_name must identify an open document")
    doc = App.getDocument(doc_name)
    if doc is None:
        raise ValueError("document not found: %s" % doc_name)
    return doc


def _finite_positive(value, label):
    if isinstance(value, bool):
        raise ValueError("%s must be finite and positive" % label)
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("%s must be finite and positive" % label)
    return value


def _valid_solid(shape):
    return not shape.isNull() and shape.isValid() and len(shape.Solids) == 1


def _rollback(doc, before_names, before_tips):
    for obj in reversed(list(doc.Objects)):
        if obj.Name not in before_names:
            doc.removeObject(obj.Name)
    for body_name, tip_name in before_tips.items():
        body = doc.getObject(body_name)
        if body is not None:
            body.Tip = doc.getObject(tip_name) if tip_name else None
    doc.recompute()


def _line_edge(shape, edge_name):
    if not isinstance(edge_name, str) or not edge_name.startswith("Edge"):
        raise ValueError("edge_name must be an explicit EdgeN reference")
    try:
        index = int(edge_name[4:])
    except ValueError:
        raise ValueError("edge_name must be an explicit EdgeN reference")
    if index < 1 or index > len(shape.Edges):
        raise ValueError("edge_name does not exist on the base feature")
    edge = shape.Edges[index - 1]
    if type(edge.Curve).__name__ not in ("Line", "LineSegment"):
        raise ValueError("SheetMetal wall edge must be linear")
    return edge


def capabilities():
    """Report the native operations and the configured SheetMetal addon path."""
    addon_path = os.environ.get("TOMME_SHEETMETAL_PATH")
    if addon_path and addon_path not in sys.path:
        sys.path.insert(0, addon_path)
    try:
        from SheetMetalCmd import SMBendWall
        available = SMBendWall is not None
        error = None
    except Exception as exc:
        available = False
        error = str(exc)
    return {"sheetmetal_available": available, "addon_path": addon_path,
            "bend_proxy": "SMBendWall" if available else None, "error": error}


def create_base(doc_name, width_mm, depth_mm, thickness_mm, name="SheetBase"):
    """Create a fully constrained rectangular plate and native PartDesign Pad."""
    width = _finite_positive(width_mm, "width_mm")
    depth = _finite_positive(depth_mm, "depth_mm")
    thickness = _finite_positive(thickness_mm, "thickness_mm")
    doc = _doc(doc_name)
    before = {obj.Name for obj in doc.Objects}
    before_tips = {obj.Name: (obj.Tip.Name if obj.Tip else None)
                   for obj in doc.Objects if obj.TypeId == "PartDesign::Body"}
    try:
        doc.openTransaction("Create sheet base")
        body = doc.addObject("PartDesign::Body", name + "Body")
        sketch = body.newObject("Sketcher::SketchObject", name + "Outline")
        points = [(0, 0), (width, 0), (width, depth), (0, depth)]
        for i, (x, y) in enumerate(points):
            x2, y2 = points[(i + 1) % 4]
            sketch.addGeometry(Part.LineSegment(App.Vector(x, y, 0), App.Vector(x2, y2, 0)), False)
        sketch.addConstraint([
            Sketcher.Constraint("Coincident", 0, 2, 1, 1),
            Sketcher.Constraint("Coincident", 1, 2, 2, 1),
            Sketcher.Constraint("Coincident", 2, 2, 3, 1),
            Sketcher.Constraint("Coincident", 3, 2, 0, 1),
            Sketcher.Constraint("Horizontal", 0), Sketcher.Constraint("Vertical", 1),
            Sketcher.Constraint("Horizontal", 2), Sketcher.Constraint("Vertical", 3),
            Sketcher.Constraint("Coincident", 0, 1, -1, 1),
            Sketcher.Constraint("Distance", 0, width), Sketcher.Constraint("Distance", 1, depth),
        ])
        pad = body.newObject("PartDesign::Pad", name)
        sketch.addProperty("App::PropertyLength", "SheetThickness", "SheetMetal", "Input sheet thickness")
        sketch.SheetThickness = thickness
        pad.Profile = sketch
        pad.setExpression("Length", "%s.SheetThickness" % sketch.Name)
        body.Tip = pad
        doc.recompute()
        if not sketch.FullyConstrained or not _valid_solid(pad.Shape):
            raise ValueError("base sketch or Pad failed validation")
        sketch.Visibility = False
        doc.commitTransaction()
        return {"body_name": body.Name, "base_name": pad.Name, "sketch_name": sketch.Name,
                "params_object_name": sketch.Name, "thickness_property": "SheetThickness",
                "width_mm": width, "depth_mm": depth, "thickness_mm": thickness,
                "sketch_fully_constrained": bool(sketch.FullyConstrained),
                "solid_volume_mm3": float(pad.Shape.Volume)}
    except Exception:
        try:
            doc.abortTransaction()
        except Exception:
            pass
        _rollback(doc, before, before_tips)
        raise


def add_wall(doc_name, body_name, base_name, edge_name, radius_mm, length_mm,
             angle_deg=90.0, name="Bend"):
    """Append a real SheetMetalCmd.SMBendWall feature to a supplied base edge."""
    radius = _finite_positive(radius_mm, "radius_mm")
    length = _finite_positive(length_mm, "length_mm")
    angle = float(angle_deg)
    if not math.isfinite(angle) or angle <= 0 or angle >= 180:
        raise ValueError("angle_deg must be finite and within 0..180 (exclusive)")
    doc = _doc(doc_name)
    body = doc.getObject(body_name)
    base = doc.getObject(base_name)
    if body is None or body.TypeId != "PartDesign::Body":
        raise ValueError("body_name must identify a PartDesign Body in doc_name")
    if base is None or base.Document != doc or base not in body.Group:
        raise ValueError("base_name must identify a feature belonging to body_name in doc_name")
    if body.Tip != base:
        raise ValueError("base_name must be the current Body Tip")
    if not _valid_solid(base.Shape):
        raise ValueError("base feature must contain one valid solid")
    _line_edge(base.Shape, edge_name)
    addon_path = os.environ.get("TOMME_SHEETMETAL_PATH")
    if addon_path and addon_path not in sys.path:
        sys.path.insert(0, addon_path)
    try:
        from SheetMetalCmd import SMBendWall
    except Exception as exc:
        raise RuntimeError("SheetMetalCmd.SMBendWall is unavailable: %s" % exc)
    before = {obj.Name for obj in doc.Objects}
    before_tips = {obj.Name: (obj.Tip.Name if obj.Tip else None)
                   for obj in doc.Objects if obj.TypeId == "PartDesign::Body"}
    try:
        doc.openTransaction("Add SheetMetal wall")
        feature = body.newObject("PartDesign::FeaturePython", name)
        SMBendWall(feature, base, [edge_name])
        feature.radius = radius
        feature.length = length
        feature.angle = angle
        feature.BendType = "Material Outside"
        feature.LengthSpec = "Leg"
        feature.AutoMiter = True
        body.Tip = feature
        doc.recompute()
        if type(feature.Proxy).__name__ != "SMBendWall" or not _valid_solid(feature.Shape):
            raise ValueError("SMBendWall failed to produce one valid solid")
        doc.commitTransaction()
        return {"body_name": body.Name, "feature_name": feature.Name,
                "proxy_class": type(feature.Proxy).__name__, "base_name": base.Name,
                "edge_name": edge_name, "radius_mm": radius, "length_mm": length,
                "angle_deg": angle, "solid_volume_mm3": float(feature.Shape.Volume),
                "valid": True}
    except Exception:
        try:
            doc.abortTransaction()
        except Exception:
            pass
        _rollback(doc, before, before_tips)
        raise


def inspect(doc_name, body_name):
    """Recompute and report feature semantics, parameters, dependencies and solid validity."""
    doc = _doc(doc_name)
    body = doc.getObject(body_name)
    if body is None or body.TypeId != "PartDesign::Body":
        raise ValueError("body_name must identify a PartDesign Body in doc_name")
    doc.recompute()
    features = []
    for obj in body.Group:
        proxy = getattr(obj, "Proxy", None)
        proxy_class = type(proxy).__name__ if proxy is not None else None
        record = {"name": obj.Name, "type": obj.TypeId, "proxy_class": proxy_class,
                  "dependencies": sorted({ref.Name for ref in getattr(obj, "OutList", []) if ref in body.Group})}
        if "SheetThickness" in obj.PropertiesList:
            record["governing_sheet_thickness_mm"] = float(obj.SheetThickness.Value)
        for prop, key in (("radius", "radius_mm"), ("length", "length_mm"), ("angle", "angle_deg")):
            if prop in obj.PropertiesList:
                value = getattr(obj, prop)
                record[key] = float(getattr(value, "Value", value))
        shape = getattr(obj, "Shape", None)
        if shape is not None and not shape.isNull():
            record.update({"solid_volume_mm3": float(shape.Volume), "valid": bool(shape.isValid()),
                           "solid_count": len(shape.Solids)})
        features.append(record)
    tip = body.Tip
    shape = tip.Shape if tip and hasattr(tip, "Shape") else Part.Shape()
    parameter_sketch = next((obj for obj in body.Group if "SheetThickness" in obj.PropertiesList), None)
    pad = next((obj for obj in body.Group if "Length" in obj.PropertiesList
                and (getattr(obj, "Profile", None) == parameter_sketch
                     or (isinstance(getattr(obj, "Profile", None), tuple)
                         and getattr(obj, "Profile")[0] == parameter_sketch))), None)
    expression = next((formula for prop, formula in getattr(pad, "ExpressionEngine", [])
                       if prop == "Length"), None) if pad is not None else None
    return {"body_name": body.Name, "tip_name": tip.Name if tip else None,
            "valid": _valid_solid(shape), "solid_count": len(shape.Solids),
            "solid_volume_mm3": float(shape.Volume) if not shape.isNull() else 0.0,
            "governing_parameters": ({"object_name": parameter_sketch.Name,
                "property": "SheetThickness", "value_mm": float(parameter_sketch.SheetThickness.Value),
                "pad_name": pad.Name, "pad_length_expression": expression}
                if parameter_sketch is not None and pad is not None else None),
            "features": features}


def unfold(doc_name, body_name, face_name, k_factor,
           k_factor_standard="ansi", name="Unfold"):
    """Create a persistent SheetMetal Unfold feature from an explicit planar body face.

    K-factor is always an explicit caller input; no material/process values are inferred.
    """
    factor = float(k_factor)
    if isinstance(k_factor, bool) or not math.isfinite(factor) or not 0 < factor < 1:
        raise ValueError("k_factor must be finite and strictly between 0 and 1")
    if k_factor_standard not in ("ansi", "din"):
        raise ValueError("k_factor_standard must be 'ansi' or 'din'")
    if not isinstance(face_name, str) or not face_name.startswith("Face"):
        raise ValueError("face_name must be an explicit FaceN reference")
    try:
        face_index = int(face_name[4:])
    except ValueError:
        raise ValueError("face_name must be an explicit FaceN reference")
    doc = _doc(doc_name)
    body = doc.getObject(body_name)
    if body is None or body.TypeId != "PartDesign::Body":
        raise ValueError("body_name must identify a PartDesign Body in doc_name")
    source = body.Tip
    if source is None or not _valid_solid(source.Shape):
        raise ValueError("body must have a current Tip containing one valid solid")
    if face_index < 1 or face_index > len(body.Shape.Faces):
        raise ValueError("face_name does not exist on the current Body shape")
    face = body.Shape.Faces[face_index - 1]
    if type(face.Surface).__name__ != "Plane":
        raise ValueError("face_name must select a planar face")
    addon_path = os.environ.get("TOMME_SHEETMETAL_PATH")
    if addon_path and addon_path not in sys.path:
        sys.path.insert(0, addon_path)
    try:
        from SheetMetalUnfoldCmd import SMUnfold
    except Exception as exc:
        raise RuntimeError("SheetMetalUnfoldCmd.SMUnfold is unavailable: %s" % exc)
    before = {obj.Name for obj in doc.Objects}
    before_tips = {obj.Name: (obj.Tip.Name if obj.Tip else None)
                   for obj in doc.Objects if obj.TypeId == "PartDesign::Body"}
    try:
        doc.openTransaction("Unfold sheet metal")
        feature = doc.addObject("Part::FeaturePython", name)
        SMUnfold(feature, body, [face_name])
        feature.KFactor = factor
        feature.KFactorStandard = k_factor_standard
        feature.MaterialSheet = "_manual"
        feature.ManualRecompute = False
        doc.recompute()
        if type(feature.Proxy).__name__ != "SMUnfold" or not _valid_solid(feature.Shape):
            raise ValueError("SMUnfold failed to produce one valid unfolded solid")
        doc.commitTransaction()
        return {"feature_name": feature.Name, "proxy_class": type(feature.Proxy).__name__,
                "source_body": body.Name, "source_tip": source.Name, "face_name": face_name,
                "k_factor": factor, "k_factor_standard": k_factor_standard,
                "solid_count": len(feature.Shape.Solids), "solid_volume_mm3": float(feature.Shape.Volume),
                "valid": bool(feature.Shape.isValid()), "parametric": True}
    except Exception:
        try:
            doc.abortTransaction()
        except Exception:
            pass
        _rollback(doc, before, before_tips)
        raise
