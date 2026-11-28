"""Parametric harness and cable operations backed by the Cables workbench."""
import math
import os
import sys
import subprocess
from pathlib import Path
import xml.etree.ElementTree as ET
from functools import wraps

import FreeCAD as App


def _load_cables():
    path = os.environ.get("TOMME_CABLES_PATH")
    if not path:
        raise RuntimeError("TOMME_CABLES_PATH is not configured")
    if path not in sys.path:
        sys.path.insert(0, path)
    try:
        # Some FreeCAD distributions preload a top-level `freecad` package
        # whose package path excludes external workbenches.
        import freecad
        package_path = os.path.join(path, "freecad")
        if hasattr(freecad, "__path__") and package_path not in freecad.__path__:
            freecad.__path__.append(package_path)
        # Draft 1.1 moved this class out of the Draft namespace. Cables imports
        # it from Draft although it remains available in the canonical module.
        import Draft
        if not hasattr(Draft, "ViewProviderWire"):
            from draftviewproviders.view_wire import ViewProviderWire
            Draft.ViewProviderWire = ViewProviderWire
        import freecad.cables
    except Exception as exc:
        raise RuntimeError("Cables workbench unavailable at %s: %s" % (path, exc))
    return path


def _doc(name):
    if not isinstance(name, str) or not name:
        raise ValueError("doc_name must identify an open document")
    doc = App.getDocument(name)
    if doc is None:
        raise ValueError("document not found: %s" % name)
    return doc


def _activate(doc):
    # Workbench factories use FreeCAD.ActiveDocument rather than a doc argument.
    App.setActiveDocument(doc.Name)


def _check_transaction(doc):
    if getattr(doc, "HasPendingTransaction", False) or App.getActiveTransaction():
        raise RuntimeError("cannot run a Cables factory inside another open transaction")


def _transactional(function):
    """Wrap Cables mutations so their source-object edits roll back atomically."""
    @wraps(function)
    def wrapped(doc_name, *args, **kwargs):
        doc = _doc(doc_name)
        _check_transaction(doc)
        from freecad_ai_bridge.transactions import document_transaction
        succeeded = False
        try:
            with document_transaction(doc, "Tomme %s" % function.__name__):
                result = function(doc_name, *args, **kwargs)
            succeeded = True
            return result
        finally:
            # A few upstream factories open a GUI command transaction without
            # closing it. No transaction was active before this wrapper, so
            # any still-active application transaction was opened by our
            # operation and can be closed safely here.
            for _ in range(8):
                transaction = App.getActiveTransaction()
                if not transaction:
                    break
                App.closeActiveTransaction(not succeeded, transaction[1])
    return wrapped


def _obj(doc, name):
    obj = doc.getObject(name) if isinstance(name, str) else None
    if obj is None:
        raise ValueError("object not found: %s" % name)
    return obj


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


def _nonnegative(value, label):
    if isinstance(value, bool):
        raise ValueError("%s must be finite and nonnegative" % label)
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError("%s must be finite and nonnegative" % label)
    if not math.isfinite(value) or value < 0:
        raise ValueError("%s must be finite and nonnegative" % label)
    return value


def _bop_report(shape):
    """Run OCC BOPCheck separately on the complete result and each solid."""
    try:
        errors = shape.check(True) or []
        whole = {"status": "passed" if not errors else "failed",
                 "errors": [str(error) for error in errors]}
    except Exception as exc:
        message = str(exc)
        status = "failed" if "BOP" in message or "SelfIntersect" in message else "unresolved"
        whole = {"status": status, "errors": [message]}
    solids = []
    for index, solid in enumerate(shape.Solids, 1):
        try:
            errors = solid.check(True) or []
            solids.append({"solid_index": index, "status": "passed" if not errors else "failed",
                           "errors": [str(error) for error in errors]})
        except Exception as exc:
            solids.append({"solid_index": index, "status": "unresolved", "errors": [str(exc)]})
    pairwise = []
    shape_solids = list(shape.Solids)
    for i, first in enumerate(shape_solids):
        for j, second in enumerate(shape_solids[i + 1:], i + 2):
            try:
                common = first.common(second)
                volume = float(common.Volume)
                common_edges = len(common.Edges)
                common_faces = len(common.Faces)
                common_vertices = len(common.Vertexes)
                pairwise.append({"solid_a": i + 1, "solid_b": j,
                                 "intersection_volume_mm3": volume,
                                 "common_is_null": bool(common.isNull()),
                                 "common_edge_count": common_edges,
                                 "common_face_count": common_faces,
                                 "common_vertex_count": common_vertices,
                                 "relation": "overlap_volume" if volume > 1e-7 else
                                            ("zero_volume_contact" if common_edges or common_faces or common_vertices else
                                             ("disjoint" if common.isNull() else "unresolved_zero_volume_common"))})
            except Exception as exc:
                pairwise.append({"solid_a": i + 1, "solid_b": j,
                                 "relation": "unresolved", "error": str(exc)})
    return {"whole_shape": whole, "per_solid": solids, "pairwise_intersections": pairwise,
            "solid_count": len(shape.Solids), "volume_mm3": float(shape.Volume)}


def capabilities():
    try:
        path = _load_cables()
        from freecad.cables import archCable, archCableConnector, wireFlex
    except Exception as exc:
        return {"available": False, "addon_path": os.environ.get("TOMME_CABLES_PATH"),
                "error": str(exc)}
    version = None
    try:
        root = ET.parse(str(Path(path) / "package.xml")).getroot()
        version = next((e.text.strip() for e in root.iter()
                        if e.tag.rsplit("}", 1)[-1] == "version" and e.text), None)
    except (OSError, ET.ParseError):
        pass
    revision = None
    try:
        result = subprocess.run(["git", "-C", path, "rev-parse", "HEAD"],
                                capture_output=True, text=True, timeout=2, check=False)
        candidate = result.stdout.strip()
        if result.returncode == 0 and len(candidate) == 40 and all(
                c in "0123456789abcdefABCDEF" for c in candidate):
            revision = candidate.lower()
    except (OSError, subprocess.SubprocessError):
        pass
    return {"available": True, "addon_path": path,
            "version": version, "commit": revision, "wire_proxy": "WireFlex",
            "cable_proxy": "ArchCable", "connector_proxy": "ArchCableConnector",
            "api": {"path": "wireFlex.make_wireflex_from_vectors",
                    "cable": "archCable.makeCable(baseobj=..., gauge=...)",
                    "connector": "archCableConnector.makeCableConnector"}}


@_transactional
def create_path(doc_name, points_mm, name="CablePath", path_type="Wire"):
    """Create a native WireFlex from explicit document-global millimetre points."""
    _load_cables()
    from freecad.cables import wireFlex
    if path_type not in ("Wire", "BSpline_P", "BSpline_K"):
        raise ValueError("path_type must be Wire, BSpline_P, or BSpline_K")
    if not isinstance(points_mm, (list, tuple)) or len(points_mm) < 2:
        raise ValueError("points_mm must contain at least two 3D points")
    points = []
    for i, point in enumerate(points_mm):
        if not isinstance(point, (list, tuple)) or len(point) != 3:
            raise ValueError("point %d must contain three coordinates" % i)
        coords = [float(c) for c in point]
        if not all(math.isfinite(c) for c in coords):
            raise ValueError("point coordinates must be finite")
        points.append(App.Vector(*coords))
    if all((points[0] - point).Length < 1e-9 for point in points[1:]):
        raise ValueError("path points must not all coincide")
    doc = _doc(doc_name)
    _activate(doc)
    before = {o.Name for o in doc.Objects}
    try:
        if App.GuiUp:
            path = wireFlex.make_wireflex_from_vectors(points)
        else:
            # The upstream factory unconditionally constructs a GUI view
            # provider. In headless FreeCAD, create the same Draft wire and
            # attach the actual Cables proxy; no GUI view is fabricated.
            import Draft
            path = Draft.make_wire(points, closed=False, face=False, support=None)
            wireFlex.WireFlex(path)
            path.PathType = "Wire"
        if path is None:
            raise RuntimeError("Cables did not create a WireFlex")
        path.Label = name
        path.PathType = path_type
        doc.recompute()
        if type(path.Proxy).__name__ != "WireFlex" or path.Shape.isNull():
            raise RuntimeError("Cables path failed native proxy/shape validation")
        return {"object_name": path.Name, "proxy_class": type(path.Proxy).__name__,
                "path_type": path.PathType, "length_mm": float(path.Length.Value),
                "valid": bool(path.Shape.isValid())}
    except Exception:
        for obj in reversed(list(doc.Objects)):
            if obj.Name not in before:
                doc.removeObject(obj.Name)
        doc.recompute()
        raise


@_transactional
def create_cable(doc_name, path_name, conductor_gauge_mm2, name="Cable",
                 insulation_thickness_mm=None, outer_diameter_mm=None,
                 minimum_bend_radius_mm=None, bend_radius_mm=None,
                 stripped_wire_length_mm=None):
    """Create ArchCable; gauge is required because Cables otherwise assumes 2 mm²."""
    _load_cables()
    from freecad.cables import archCable
    gauge = _positive(conductor_gauge_mm2, "conductor_gauge_mm2")
    insulation = (_positive(insulation_thickness_mm, "insulation_thickness_mm")
                  if insulation_thickness_mm is not None else None)
    outer_diameter = (_positive(outer_diameter_mm, "outer_diameter_mm")
                      if outer_diameter_mm is not None else None)
    bend_min = (_positive(minimum_bend_radius_mm, "minimum_bend_radius_mm")
                if minimum_bend_radius_mm is not None else None)
    bend_radius = (_positive(bend_radius_mm, "bend_radius_mm")
                   if bend_radius_mm is not None else None)
    stripped_length = (_nonnegative(stripped_wire_length_mm, "stripped_wire_length_mm")
                       if stripped_wire_length_mm is not None else None)
    doc = _doc(doc_name)
    _activate(doc)
    path = _obj(doc, path_name)
    if type(getattr(path, "Proxy", None)).__name__ != "WireFlex":
        raise ValueError("path_name must reference a Cables WireFlex")
    bare_conductor_diameter = 2.0 * math.sqrt(gauge / math.pi)
    derived_insulation = None
    if outer_diameter is not None:
        if outer_diameter <= bare_conductor_diameter:
            raise ValueError("outer_diameter_mm must exceed the conductor diameter %.9g mm" % bare_conductor_diameter)
        derived_insulation = (outer_diameter - bare_conductor_diameter) / 2.0
        if insulation is not None and not math.isclose(
                bare_conductor_diameter + 2.0 * insulation, outer_diameter,
                rel_tol=0.0, abs_tol=1e-7):
            raise ValueError("outer_diameter_mm conflicts with conductor gauge and insulation thickness")
    elif insulation is None:
        derived_insulation = None
    before = {o.Name for o in doc.Objects}
    try:
        cable = archCable.makeCable(baseobj=path, gauge=gauge, name=name)
        if cable is None:
            raise RuntimeError("Cables did not create an ArchCable")
        doc.recompute()
        if type(cable.Proxy).__name__ != "ArchCable" or cable.Shape.isNull():
            raise RuntimeError("Cables cable failed native proxy/shape validation")
        applied_insulation = insulation if insulation is not None else derived_insulation
        if applied_insulation is not None:
            cable.InsulationThickness = applied_insulation
        if bend_radius is not None:
            cable.BaseWireFilletRadius = bend_radius
        if stripped_length is not None:
            cable.StrippedWireLength = stripped_length
        if outer_diameter is not None:
            doc.recompute()
            actual_diameter = float(cable.Diameter.Value)
            if not math.isclose(actual_diameter, outer_diameter, rel_tol=0.0, abs_tol=1e-7):
                raise RuntimeError("Cables measured Diameter %.9g mm differs from requested %.9g mm" %
                                   (actual_diameter, outer_diameter))
        doc.recompute()
        bop = _bop_report(cable.Shape)
        path_report = inspect(doc_name, path.Name)
        measured_radii = [r["radius_mm"] for r in path_report["curve_radii"]]
        bend_check = "not_requested"
        if bend_min is not None:
            if not measured_radii:
                bend_check = "unresolved_no_curved_edges"
            elif min(measured_radii) + 1e-7 < bend_min:
                raise ValueError("measured path radius %.9g mm is below requested minimum %.9g mm" %
                                 (min(measured_radii), bend_min))
            else:
                bend_check = "partial_arc_edges_only"
        return {"object_name": cable.Name, "proxy_class": type(cable.Proxy).__name__,
                "path_name": path.Name, "conductor_gauge_mm2": float(cable.ConductorGauge),
                "length_mm": float(cable.Length.Value), "valid": bool(cable.Shape.isValid()),
                "actual_diameter_mm": float(cable.Diameter.Value),
                "shape_bbox_mm": [float(cable.Shape.BoundBox.XLength),
                                  float(cable.Shape.BoundBox.YLength),
                                  float(cable.Shape.BoundBox.ZLength)],
                "bop_check": bop,
                "measured_path_curve_radii_mm": [float(radius) for radius in measured_radii],
                "actual_base_wire_fillet_radius_mm": float(cable.BaseWireFilletRadius.Value),
                "actual_stripped_wire_length_mm": float(cable.StrippedWireLength.Value),
                "workbench_defaults": {"insulation_thickness_mm": float(cable.InsulationThickness.Value),
                                       "stripped_wire_length_mm": float(cable.StrippedWireLength.Value)},
                "requested_insulation_thickness_mm": insulation,
                "applied_insulation_thickness_mm": float(cable.InsulationThickness.Value),
                "requested_outer_diameter_mm": outer_diameter,
                "minimum_bend_radius_mm": bend_min, "bend_radius_check": bend_check,
                "requested_bend_radius_mm": bend_radius,
                "requested_stripped_wire_length_mm": stripped_length}
    except Exception:
        for obj in reversed(list(doc.Objects)):
            if obj.Name not in before:
                doc.removeObject(obj.Name)
        doc.recompute()
        raise


@_transactional
def create_connector(doc_name, holes, hole_area_mm2, thickness_mm, height_mm,
                     name="CableConnector"):
    """Create a customized native Cables connector from explicit dimensions."""
    _load_cables()
    from freecad.cables import archCableConnector
    if isinstance(holes, bool) or not isinstance(holes, int) or holes < 1:
        raise ValueError("holes must be a positive integer")
    area = _positive(hole_area_mm2, "hole_area_mm2")
    thickness = _positive(thickness_mm, "thickness_mm")
    height = _positive(height_mm, "height_mm")
    doc = _doc(doc_name)
    _activate(doc)
    before = {o.Name for o in doc.Objects}
    try:
        connector = archCableConnector.makeCableConnector(
            nrofholes=holes, holesize=area, thickness=thickness,
            height=height, preset="Customized", name=name)
        if connector is None:
            raise RuntimeError("Cables did not create a CableConnector")
        doc.recompute()
        if type(connector.Proxy).__name__ != "ArchCableConnector":
            raise RuntimeError("connector does not have ArchCableConnector proxy")
        return {"object_name": connector.Name, "proxy_class": type(connector.Proxy).__name__,
                "holes": int(connector.NumberOfHoles), "hole_area_mm2": float(connector.HoleSize.Value),
                "thickness_mm": float(connector.Thickness.Value), "height_mm": float(connector.Height.Value),
                "valid": bool(connector.Shape.isValid())}
    except Exception:
        for obj in reversed(list(doc.Objects)):
            if obj.Name not in before:
                doc.removeObject(obj.Name)
        doc.recompute()
        raise


def inspect(doc_name, object_name):
    """Report measured path lengths, curve radii and declared Cables properties."""
    doc = _doc(doc_name)
    _activate(doc)
    obj = _obj(doc, object_name)
    proxy = type(getattr(obj, "Proxy", None)).__name__
    radii = []
    unresolved_edges = []
    if hasattr(obj, "Shape") and not obj.Shape.isNull():
        for index, edge in enumerate(obj.Shape.Edges, 1):
            try:
                curve = edge.Curve
                radius = getattr(curve, "Radius", None)
                if radius is not None and math.isfinite(float(radius)):
                    radii.append({"edge": "Edge%d" % index, "curve": type(curve).__name__,
                                  "radius_mm": float(radius), "edge_length_mm": float(edge.Length)})
            except Exception as exc:
                unresolved_edges.append({"edge": "Edge%d" % index, "reason": str(exc)})
    data = {"object_name": obj.Name, "label": obj.Label, "type_id": obj.TypeId,
            "proxy_class": proxy, "valid": bool(obj.Shape.isValid()) if hasattr(obj, "Shape") and not obj.Shape.isNull() else False,
            "measured_shape_length_mm": float(obj.Shape.Length) if hasattr(obj, "Shape") and not obj.Shape.isNull() else None,
            "solid_count": len(obj.Shape.Solids) if hasattr(obj, "Shape") and not obj.Shape.isNull() else 0,
            "curve_radii": radii, "unresolved_edges": unresolved_edges}
    if proxy == "ArchCable" and not obj.Shape.isNull():
        data["bop_check"] = _bop_report(obj.Shape)
    for prop, key in (("Length", "length_mm"), ("ConductorGauge", "conductor_gauge_mm2"),
                      ("InsulationThickness", "insulation_thickness_mm"),
                      ("Diameter", "diameter_mm"),
                      ("StrippedWireLength", "stripped_wire_length_mm"),
                      ("NumberOfHoles", "holes"), ("HoleSize", "hole_area_mm2"),
                      ("Thickness", "thickness_mm"), ("Height", "height_mm")):
        if prop in obj.PropertiesList:
            value = getattr(obj, prop)
            data[key] = float(value.Value) if hasattr(value, "Value") else value
    return data


def bom(doc_name):
    """Return a measured, deliberately non-electrical bill of materials."""
    doc = _doc(doc_name)
    entries = []
    for obj in doc.Objects:
        proxy = type(getattr(obj, "Proxy", None)).__name__
        if proxy not in ("ArchCable", "ArchCableConnector"):
            continue
        row = inspect(doc_name, obj.Name)
        row["quantity"] = 1
        entries.append(row)
    return {"items": entries, "count": len(entries),
            "limitations": ["No electrical rating, material, wire count, or manufacturing specification is inferred."]}


@_transactional
def attach_path_end(doc_name, path_name, terminal_name, side, terminal_vertex=None):
    """Attach WireFlex endpoint to a Cables CableTerminal using the workbench API."""
    _load_cables()
    from freecad.cables import cableutils
    if side not in ("start", "end"):
        raise ValueError("side must be start or end")
    doc = _doc(doc_name)
    _activate(doc)
    path = _obj(doc, path_name)
    terminal = _obj(doc, terminal_name)
    if type(getattr(path, "Proxy", None)).__name__ != "WireFlex":
        raise ValueError("path_name must reference a Cables WireFlex")
    if type(getattr(terminal, "Proxy", None)).__name__ != "CableTerminal":
        raise ValueError("terminal_name must reference a Cables CableTerminal")
    if terminal_vertex is not None:
        if not isinstance(terminal_vertex, str) or not terminal_vertex.startswith("Vertex"):
            raise ValueError("terminal_vertex must be an explicit VertexN reference")
        try:
            idx = int(terminal_vertex[6:])
        except ValueError:
            raise ValueError("terminal_vertex must be an explicit VertexN reference")
        if idx < 1 or idx > len(terminal.Shape.Vertexes):
            raise ValueError("terminal_vertex does not exist")
    before = (path.Vrtx_start, path.Vrtx_end, list(path.Vrtxs_mid), list(path.Vrtxs_mid_idx),
              list(terminal.ConnectedWires))
    try:
        cableutils.attach_wire_to_terminal([(path, ""), (terminal, terminal_vertex or "")], side)
        doc.recompute()
        connected = list(terminal.ConnectedWires)
        if not connected or path.Name not in " ".join(connected):
            raise RuntimeError("Cables did not register the endpoint connection")
        return {"path_name": path.Name, "terminal_name": terminal.Name,
                "side": side, "connected_wires": connected,
                "proxy_class": type(path.Proxy).__name__}
    except Exception:
        path.Vrtx_start, path.Vrtx_end, path.Vrtxs_mid, path.Vrtxs_mid_idx = before[:4]
        terminal.ConnectedWires = before[4]
        doc.recompute()
        raise


@_transactional
def create_terminal(doc_name, name="CableTerminal"):
    """Create a native CableTerminal using the workbench factory defaults."""
    _load_cables()
    from freecad.cables import cableTerminal
    doc = _doc(doc_name)
    _activate(doc)
    before = {o.Name for o in doc.Objects}
    try:
        terminal = cableTerminal.makeCableTerminal()
        if terminal is None or type(terminal.Proxy).__name__ != "CableTerminal":
            raise RuntimeError("Cables did not create a CableTerminal")
        terminal.Label = name
        doc.recompute()
        return {"object_name": terminal.Name, "proxy_class": type(terminal.Proxy).__name__,
                "number_of_connections": int(terminal.NumberOfConnections),
                "length_mm": float(terminal.Length.Value), "spacing_mm": float(terminal.Spacing.Value),
                "workbench_defaults": True}
    except Exception:
        for obj in reversed(list(doc.Objects)):
            if obj.Name not in before:
                doc.removeObject(obj.Name)
        doc.recompute()
        raise
