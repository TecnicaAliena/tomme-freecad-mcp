"""Read-only geometric gates, independent from manufacturing suitability."""
import FreeCAD as App


def check_shape(doc_name, object_name, run_bop=True):
    doc = App.listDocuments().get(doc_name)
    if doc is None:
        raise ValueError('Document is not open: ' + str(doc_name))
    obj = doc.getObject(object_name)
    if obj is None or not hasattr(obj, 'Shape'):
        raise ValueError('Object with Shape is required: ' + str(object_name))
    if not isinstance(run_bop, bool):
        raise ValueError('run_bop must be boolean')
    shape = obj.Shape
    null = shape.isNull()
    result = {'object_name': obj.Name, 'null': null, 'valid': False if null else bool(shape.isValid()),
              'solid_count': 0 if null else len(shape.Solids),
              'volume_mm3': 0.0 if null else float(shape.Volume),
              'bop': {'status': 'not_run', 'issues': []},
              'manufacturing_suitability': 'not_assessed'}
    if run_bop:
        if null:
            result['bop'] = {'status': 'failed', 'issues': ['null_shape']}
        else:
            try:
                issues = shape.check(True)
                if issues is None or issues == []:
                    result['bop'] = {'status': 'passed', 'issues': []}
                elif isinstance(issues, (list, tuple)):
                    result['bop'] = {'status': 'failed', 'issues': [str(x) for x in issues]}
                else:
                    result['bop'] = {'status': 'unresolved', 'issues': [repr(issues)]}
            except Exception as exc:
                result['bop'] = {'status': 'failed', 'issues': [str(exc)], 'exception': type(exc).__name__}
    return result
