"""Shared measured data and coordinate handling, without workbench policy."""
import math
import FreeCAD as App


def _document(name):
    doc = App.listDocuments().get(name)
    if doc is None:
        raise ValueError('Document is not open: ' + str(name))
    return doc


def _object(doc, name):
    obj = doc.getObject(name)
    if obj is None:
        raise ValueError('Object does not exist: ' + str(name))
    return obj


def _number(value, label, minimum=None):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(label + ' must be finite and numeric')
    if minimum is not None and value < minimum:
        raise ValueError(label + ' is below its allowed minimum')
    return float(value)


def _global_placement(obj):
    if hasattr(obj, 'getGlobalPlacement'):
        return obj.getGlobalPlacement()
    parent = obj.getParentGeoFeatureGroup() if hasattr(obj, 'getParentGeoFeatureGroup') else None
    if parent is not None:
        return _global_placement(parent) * obj.Placement
    return obj.Placement.copy()


def _world_shape(obj):
    if not hasattr(obj, 'Shape') or obj.Shape.isNull():
        raise ValueError('Object has no resolved shape: ' + obj.Name)
    shape = obj.Shape.copy()
    # Shape already contains the object's local placement. Apply only ancestors.
    shape.Placement = _global_placement(obj) * obj.Placement.inverse() * shape.Placement
    return shape


def _source(obj):
    seen = set()
    while obj.isDerivedFrom('App::Link'):
        key = (obj.Document.Name, obj.Name)
        if key in seen:
            raise ValueError('Cyclic App::Link')
        seen.add(key)
        if obj.LinkedObject is None:
            raise ValueError('Unresolved App::Link: ' + obj.Name)
        obj = obj.LinkedObject
    return obj


def _leaves(root):
    """Count occurrences through link/container trees; do not traverse Body history."""
    result, unresolved = [], []

    def visit(obj, path, ancestors, instance=None):
        key = (obj.Document.Name, obj.Name)
        if key in ancestors:
            unresolved.append({'path': path, 'reason': 'cyclic_reference'})
            return
        ancestors = ancestors | {key}
        if obj.isDerivedFrom('App::Link'):
            if obj.LinkedObject is None:
                unresolved.append({'path': path, 'reason': 'unresolved_link'})
            else:
                visit(obj.LinkedObject, path, ancestors, instance or obj)
            return
        atomic = bool(getattr(obj, 'MachineBOMAtomic', False))
        if atomic and hasattr(obj, 'MachineGeometryAccepted') and not obj.MachineGeometryAccepted:
            unresolved.append({'path': path, 'reason': 'commercial_source_geometry_not_accepted'})
            return
        if not atomic and not obj.isDerivedFrom('PartDesign::Body') and hasattr(obj, 'Group'):
            for child in obj.Group:
                if child.isDerivedFrom('Assembly::JointGroup'):
                    continue
                visit(child, path + '/' + child.Name, ancestors, instance)
        elif atomic or (hasattr(obj, 'Shape') and not obj.Shape.isNull()):
            if not hasattr(obj, 'Shape') or obj.Shape.isNull():
                unresolved.append({'path': path, 'reason': 'atomic_component_without_geometry'})
            else:
                result.append({'source': obj, 'instance': instance or obj, 'path': path})
        elif obj.isDerivedFrom('PartDesign::Body') or obj.isDerivedFrom('Part::Feature'):
            unresolved.append({'path': path, 'reason': 'physical_component_without_geometry'})

    visit(root, root.Name, set())
    return result, unresolved
