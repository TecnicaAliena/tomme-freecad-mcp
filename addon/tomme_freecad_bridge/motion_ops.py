"""Native joint-frame sweeps with measured discrete collision gates."""
import hashlib
import math
import FreeCAD as App
from freecad_ai_bridge import assembly_ops as assembly
from tomme_freecad_bridge.machine_common import _document, _world_shape, _source, _number, _global_placement


def _vector(value, label):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(label + ' needs three components')
    return [_number(x, label) for x in value]


def _geometry_hash(obj):
    return hashlib.sha256(_source(obj).Shape.exportBrepToString().encode('utf-8')).hexdigest()


def _matrix(placement):
    return list(placement.toMatrix().A)


def check_joint_sweep(doc_name, assembly_name, joint_name, start_position_mm,
                      end_position_mm, start_rotation_deg=None, end_rotation_deg=None,
                      samples=21, contact_tolerance_mm=0.001,
                      volume_tolerance_mm3=1e-6, expected_contact_pairs=None):
    """Sweep Offset1 of a native joint, solve each frame and restore the original state.

    This is a parameter-driven motion of joint connector frames. It is not a
    transient dynamics simulation, nor a proof of continuous collision freedom.
    """
    doc = _document(doc_name)
    group = assembly._assembly(doc, assembly_name)
    joint = assembly._joint(group, joint_name)
    if joint.Suppressed:
        raise ValueError('The driven joint is suppressed')
    start = _vector(start_position_mm, 'start_position_mm')
    end = _vector(end_position_mm, 'end_position_mm')
    initial = joint.Offset1.copy()
    # Explicit Euler interpolation, same XYZ convention as existing CAD tools.
    current = list(reversed(initial.Rotation.toEuler()))
    rotations0 = _vector(start_rotation_deg if start_rotation_deg is not None else current, 'start_rotation_deg')
    rotations1 = _vector(end_rotation_deg if end_rotation_deg is not None else rotations0, 'end_rotation_deg')
    if type(samples) is not int or samples < 2:
        raise ValueError('samples must be an integer >= 2, including both endpoints')
    contact = _number(contact_tolerance_mm, 'contact_tolerance_mm', 0)
    volume_tol = _number(volume_tolerance_mm3, 'volume_tolerance_mm3', 0)
    components = [assembly._component(group, item.Name) for item in group.Group
                  if item.isDerivedFrom('App::Link')]
    names = {obj.Name for obj in components}
    expected = set()
    if expected_contact_pairs is not None:
        if not isinstance(expected_contact_pairs, list):
            raise ValueError('expected_contact_pairs must be a list')
        for pair in expected_contact_pairs:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2 or pair[0] == pair[1] or not set(pair) <= names:
                raise ValueError('Each expected pair must name two different assembly components')
            expected.add(tuple(sorted(pair)))
    originals = {obj.Name: obj.Placement.copy() for obj in components}
    hashes = {obj.Name: _geometry_hash(obj) for obj in components}
    if doc.HasPendingTransaction or App.getActiveTransaction():
        raise ValueError('Cannot sweep inside another caller transaction')
    doc.UndoMode = 1
    frames = []
    doc.openTransaction('Temporary native joint sweep')
    application_transaction = App.getActiveTransaction()
    error = None
    try:
        for index in range(samples):
            ratio = index / (samples - 1)
            position = [a + (b - a) * ratio for a, b in zip(start, end)]
            rotation = [a + (b - a) * ratio for a, b in zip(rotations0, rotations1)]
            joint.Offset1 = assembly._placement(position, rotation)
            doc.recompute()
            solver_code = assembly._solve(group)
            shapes = {obj.Name: _world_shape(obj) for obj in components}
            if any(not shape.isValid() for shape in shapes.values()):
                raise ValueError('A moved component has invalid geometry')
            pairs = []
            for i, first in enumerate(components):
                for second in components[i + 1:]:
                    left, right = shapes[first.Name], shapes[second.Name]
                    distance = float(left.distToShape(right)[0])
                    common = left.common(right)
                    volume = 0.0 if common.isNull() else float(common.Volume)
                    allowed = tuple(sorted((first.Name, second.Name))) in expected
                    pairs.append({'first': first.Name, 'second': second.Name,
                                  'distance_mm': distance, 'intersection_volume_mm3': volume,
                                  'interference': volume > volume_tol, 'expected_pair': allowed,
                                  'contact': volume <= volume_tol and distance <= contact})
            frames.append({'sample': index, 'fraction': ratio, 'offset1_position_mm': position,
                           'offset1_rotation_deg': rotation, 'solver_code': solver_code,
                           'component_placements': {obj.Name: _matrix(_global_placement(obj)) for obj in components},
                           'pairs': pairs,
                           'unexpected_interferences': [p for p in pairs if p['interference'] and not p['expected_pair']]})
    except Exception as exc:
        error = exc
    finally:
        # This operation owns only the temporary transaction opened above.
        doc.abortTransaction()
        if application_transaction and App.getActiveTransaction() == application_transaction:
            App.closeActiveTransaction(True, application_transaction[1])
        joint.Offset1 = initial
        for obj in components:
            obj.Placement = originals[obj.Name]
        doc.recompute()
    restored = max((max(abs(a - b) for a, b in zip(_matrix(obj.Placement), _matrix(originals[obj.Name])))
                    for obj in components), default=0.0) <= 1e-8
    source_unchanged = all(_geometry_hash(obj) == hashes[obj.Name] for obj in components)
    if not restored or not source_unchanged:
        raise RuntimeError('Motion audit did not restore placements or source geometry')
    if error is not None:
        raise error
    return {'assembly_name': group.Name, 'joint_name': joint.Name, 'frames': frames,
            'sample_count': len(frames), 'collision_free_at_samples': not any(f['unexpected_interferences'] for f in frames),
            'state_restored': restored, 'source_geometry_unchanged': source_unchanged,
            'max_offset_translation_step_mm': math.sqrt(sum((b-a)**2 for a,b in zip(start,end))) / (samples-1),
            'euler_step_deg': [(b-a)/(samples-1) for a,b in zip(rotations0,rotations1)],
            'interpolation': 'linear XYZ connector offsets and component-wise Euler angles',
            'continuous_collision_freedom': 'not_certified',
            'physical_dynamics': 'not_simulated', 'bop_check': 'not_run_by_motion_audit'}
