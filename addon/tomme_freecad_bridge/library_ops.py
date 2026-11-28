"""Immutable commercial STEP library, native FreeCAD links and occurrence BOM."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import uuid

import FreeCAD as App
from tomme_freecad_bridge.machine_common import _document, _object, _leaves
from freecad_ai_bridge.transactions import document_transaction


def _hash(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def _id(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}', value):
        raise ValueError(label + ' must be a portable identifier, 1..80 characters')
    reserved = {'CON', 'PRN', 'AUX', 'NUL'} | {'COM%d' % i for i in range(1, 10)} | {'LPT%d' % i for i in range(1, 10)}
    if value.endswith('.') or value.split('.')[0].upper() in reserved:
        raise ValueError(label + ' is not a portable Windows filename')
    return value


def _folder(library_root, component_id, revision):
    root = Path(library_root).expanduser().resolve()
    path = root / _id(component_id, 'component_id') / _id(revision, 'revision')
    path.resolve().relative_to(root)
    return root, path


def _entry(library_root, component_id, revision, verify=True):
    root, path = _folder(library_root, component_id, revision)
    entry = json.loads((path / 'component.json').read_text(encoding='utf-8'))
    if entry['component_id'] != component_id or entry['revision'] != revision:
        raise ValueError('Library entry identity mismatch')
    if verify:
        for key, name in [('original_sha256', entry['original_file']), ('freecad_sha256', 'model.FCStd')]:
            target = (path / name).resolve()
            target.relative_to(path.resolve())
            if _hash(target) != entry[key]:
                raise ValueError('Library integrity check failed: ' + str(target))
    return path, entry


def _geometry(obj):
    shape = obj.Shape
    if shape.isNull():
        raise ValueError('Imported component has no geometry')
    try:
        issues = shape.check(True)
        bop = {'status': 'passed' if not issues else 'failed', 'issues': [str(x) for x in (issues or [])]}
    except Exception as exc:
        bop = {'status': 'failed', 'issues': [str(exc)]}
    b = shape.BoundBox
    return {'valid': bool(shape.isValid()), 'solid_count': len(shape.Solids),
            'volume_mm3': float(shape.Volume), 'bbox_mm': [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax],
            'brep_sha256': hashlib.sha256(shape.exportBrepToString().encode('utf-8')).hexdigest(),
            'bop': bop, 'manufacturing_suitability': 'not_assessed'}


def _datum(data):
    if not isinstance(data, dict):
        raise ValueError('technical_data must be a JSON object of named values')
    for key, value in data.items():
        if not isinstance(value, dict) or not {'value', 'unit', 'origin'} <= value.keys():
            raise ValueError('Each technical datum needs value, unit and origin: ' + str(key))
        if value['origin'] not in ('manufacturer', 'geometry', 'user', 'hypothesis'):
            raise ValueError('Unknown datum origin: ' + str(key))
        if value['origin'] == 'manufacturer' and not value.get('source'):
            raise ValueError('Manufacturer datum needs its document/URL source: ' + str(key))
    # Reject NaN/Infinity in otherwise flexible catalog metadata.
    json.dumps(data, allow_nan=False)


def register_step(library_root, source_path, component_id, revision, manufacturer,
                  part_number, category, technical_data, source_url='', configuration=''):
    """Archive an exact commercial STEP variant; incomplete identification is rejected."""
    root, final = _folder(library_root, component_id, revision)
    source = Path(source_path).expanduser().resolve()
    if source.suffix.lower() not in ('.step', '.stp') or not source.is_file():
        raise ValueError('Existing STEP/STP source required')
    for key, value in [('manufacturer', manufacturer), ('part_number', part_number), ('category', category)]:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(key + ' must be specified; cannot infer it from STEP geometry')
    _datum(technical_data)
    if final.exists():
        raise ValueError('Library revisions are immutable; choose a new revision')
    root.mkdir(parents=True, exist_ok=True)
    staging = root / '.staging'
    staging.mkdir(exist_ok=True)
    staging.resolve().relative_to(root)
    scratch = Path(tempfile.mkdtemp(prefix='component-', dir=str(staging)))
    before = _hash(source)
    doc = None
    previous = App.ActiveDocument
    try:
        originals = scratch / 'originali'
        originals.mkdir()
        copied = originals / ('source' + source.suffix.lower())
        shutil.copy2(source, copied)
        if _hash(copied) != before or _hash(source) != before:
            raise ValueError('Source changed during acquisition')
        import Import
        doc = App.newDocument('Library_' + uuid.uuid4().hex)
        Import.insert(str(copied), doc.Name)
        imported = list(doc.RootObjects)
        if not imported:
            raise ValueError('STEP import produced no objects')
        master = doc.addObject('App::Part', 'CommercialComponent')
        master.Label = manufacturer + ' ' + part_number
        for obj in imported:
            master.addObject(obj)
        for property_type, prop, value in [
            ('App::PropertyString', 'MachineComponentId', component_id),
            ('App::PropertyString', 'MachineRevision', revision),
            ('App::PropertyString', 'Manufacturer', manufacturer),
            ('App::PropertyString', 'PartNumber', part_number),
            ('App::PropertyString', 'ComponentCategory', category),
            ('App::PropertyString', 'Configuration', configuration),
            ('App::PropertyBool', 'MachineBOMAtomic', True)]:
            master.addProperty(property_type, prop, 'Commercial library')
            setattr(master, prop, value)
        doc.recompute()
        measured = _geometry(master)
        # Archiving an inventory item and accepting it for reuse are separate.
        geometry_accepted = measured['valid'] and measured['solid_count'] >= 1 and measured['bop']['status'] == 'passed'
        master.addProperty('App::PropertyBool', 'MachineGeometryAccepted', 'Commercial library')
        master.MachineGeometryAccepted = geometry_accepted
        model = scratch / 'model.FCStd'
        doc.saveAs(str(model))
        App.closeDocument(doc.Name)
        doc = App.openDocument(str(model))
        doc.recompute()
        reopened = _geometry(doc.getObject('CommercialComponent'))
        geometry_accepted = geometry_accepted and reopened['valid'] and reopened['solid_count'] >= 1 and reopened['bop']['status'] == 'passed'
        if doc.getObject('CommercialComponent').MachineGeometryAccepted != geometry_accepted:
            doc.getObject('CommercialComponent').MachineGeometryAccepted = geometry_accepted
            doc.save()
        if abs(reopened['volume_mm3'] - measured['volume_mm3']) > max(1e-7, measured['volume_mm3'] * 1e-9):
            raise ValueError('Library volume changed after reopening')
        App.closeDocument(doc.Name)
        doc = None
        if _hash(source) != before:
            raise ValueError('Source changed before library commit')
        from datetime import datetime, timezone
        entry = {'schema_version': 1, 'component_id': component_id, 'revision': revision,
                 'manufacturer': manufacturer, 'part_number': part_number, 'category': category,
                 'configuration': configuration, 'technical_data': technical_data,
                 'identity_verification': 'caller_supplied; not automatically crosschecked with manufacturer catalog',
                 'source_url': source_url, 'source_path_at_acquisition': str(source),
                 'acquired_utc': datetime.now(timezone.utc).isoformat(),
                 'original_file': copied.relative_to(scratch).as_posix(), 'original_sha256': before,
                 'freecad_sha256': _hash(model), 'root_name': 'CommercialComponent',
                 'freecad_version': list(App.Version()), 'geometry': reopened,
                 'geometry_accepted': geometry_accepted,
                 'status': 'accepted_for_geometric_reuse' if geometry_accepted else 'archived_geometry_needs_review',
                 'source_units': 'not parsed from STEP header; FreeCAD import normalized to mm',
                 'functional_verification': 'not_assessed'}
        (scratch / 'component.json').write_text(json.dumps(entry, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
        final.parent.mkdir(parents=True, exist_ok=True)
        scratch.rename(final)
        return {'path': str(final), 'entry': entry, 'accepted': geometry_accepted}
    finally:
        if doc is not None and doc.Name in App.listDocuments():
            App.closeDocument(doc.Name)
        if previous is not None and previous.Name in App.listDocuments():
            App.setActiveDocument(previous.Name)
        if scratch.exists():
            # Scratch was created by this call under the checked library root.
            scratch.resolve().relative_to(staging.resolve())
            shutil.rmtree(scratch)


def search(library_root, query='', category=None, manufacturer=None):
    root = Path(library_root).expanduser().resolve()
    rows, unresolved = [], []
    for path in sorted(root.glob('*/*/component.json')):
        if path.parts[-3].startswith('.'):
            continue
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            if category and data['category'].casefold() != category.casefold():
                continue
            if manufacturer and data['manufacturer'].casefold() != manufacturer.casefold():
                continue
            if query.casefold() not in json.dumps(data, ensure_ascii=False).casefold():
                continue
            rows.append({key: data[key] for key in ('component_id', 'revision', 'manufacturer', 'part_number', 'category', 'configuration', 'geometry_accepted', 'status')})
        except Exception as exc:
            unresolved.append({'path': str(path), 'error': str(exc)})
    return {'items': rows, 'unresolved': unresolved, 'count': len(rows)}


def inspect_component(library_root, component_id, revision):
    path, entry = _entry(library_root, component_id, revision)
    return {'path': str(path), 'entry': entry, 'integrity': 'passed'}


def insert_component(doc_name, library_root, component_id, revision, assembly_name=None,
                     name='CommercialInstance', position_mm=None, rotation_deg=None):
    target = _document(doc_name)
    if not target.FileName:
        raise ValueError('Save the target document before inserting a persistent external library Link')
    path, entry = _entry(library_root, component_id, revision)
    if not entry.get('geometry_accepted'):
        raise ValueError('Archived component is not accepted for geometric reuse: ' + json.dumps(entry['geometry']))
    model = (path / 'model.FCStd').resolve()
    previous = App.ActiveDocument
    sources = [doc for doc in App.listDocuments().values()
               if doc.FileName and Path(doc.FileName).resolve() == model]
    source = sources[0] if sources else App.openDocument(str(model))
    opened = not sources
    try:
        master = _object(source, entry['root_name'])
        if hashlib.sha256(master.Shape.exportBrepToString().encode('utf-8')).hexdigest() != entry['geometry']['brep_sha256']:
            raise ValueError('Open library master geometry differs from the immutable revision')
        for prop, key in [('MachineComponentId', 'component_id'), ('MachineRevision', 'revision'),
                          ('Manufacturer', 'manufacturer'), ('PartNumber', 'part_number'), ('Configuration', 'configuration')]:
            if getattr(master, prop, None) != entry[key]:
                raise ValueError('Open library master metadata changed: ' + prop)
        if assembly_name:
            from freecad_ai_bridge.assembly_ops import add_component
            with document_transaction(target, 'Insert commercial library component'):
                result = add_component(doc_name, assembly_name, source.Name, master.Name,
                                       name=name, position=position_mm, rotation=rotation_deg)
        else:
            from freecad_ai_bridge.assembly_ops import _placement
            placement = _placement(position_mm or [0, 0, 0], rotation_deg or [0, 0, 0])
            with document_transaction(target, 'Insert commercial library component'):
                link = target.addObject('App::Link', name)
                link.setLink(master)
                link.Placement = placement
                result = {'name': link.Name, 'source_document': source.Name, 'source_object': master.Name}
        result.update({'component_id': component_id, 'revision': revision,
                       'source_fcstd': str(model), 'integrity': 'passed',
                       'dependency': 'external revision-pinned FCStd; keep library or bundle dependencies'})
        return result
    except Exception:
        if opened:
            App.closeDocument(source.Name)
        raise
    finally:
        if previous is not None and previous.Name in App.listDocuments():
            App.setActiveDocument(previous.Name)


def bom(doc_name, root_name, output_path=None):
    doc = _document(doc_name)
    root = _object(doc, root_name)
    leaves, unresolved = _leaves(root)
    rows = {}
    verified_masters = {}
    for leaf in leaves:
        obj, instance = leaf['source'], leaf['instance']
        if hasattr(obj, 'MachineGeometryAccepted'):
            master_key = (obj.Document.Name, obj.Name)
            if master_key not in verified_masters:
                try:
                    model = Path(obj.Document.FileName).resolve()
                    _, record = _entry(str(model.parents[2]), obj.MachineComponentId, obj.MachineRevision)
                    if not record.get('geometry_accepted'):
                        raise ValueError('Library revision was not geometrically accepted')
                    if hashlib.sha256(obj.Shape.exportBrepToString().encode('utf-8')).hexdigest() != record['geometry']['brep_sha256']:
                        raise ValueError('Open master geometry changed')
                    for prop, key in [('Manufacturer','manufacturer'), ('PartNumber','part_number'), ('Configuration','configuration')]:
                        if getattr(obj, prop, None) != record[key]:
                            raise ValueError('Open master identity changed: ' + prop)
                    verified_masters[master_key] = None
                except Exception as exc:
                    verified_masters[master_key] = str(exc)
            if verified_masters[master_key] is not None:
                unresolved.append({'path': leaf['path'], 'reason': 'library_master_integrity',
                                   'error': verified_masters[master_key]})
                continue
        def value(key, default=''):
            return getattr(instance, key, getattr(obj, key, default))
        standard = str(getattr(obj, 'Type', '')) if type(getattr(obj, 'Proxy', None)).__name__ == 'FSScrewObject' else ''
        size = str(getattr(obj, 'Diameter', '')) if standard else ''
        length = str(getattr(obj, 'LengthCustom', '')) if standard and str(getattr(obj, 'Length', '')) == 'Custom' else str(getattr(obj, 'Length', '')) if standard else ''
        component_id, revision = value('MachineComponentId'), value('MachineRevision')
        material, finish, strength = [str(getattr(obj, prop, '')) for prop in ('Material', 'Finish', 'StrengthClass')]
        identity = ('library', component_id, revision, value('Configuration')) if component_id else (
            ('fastener', standard, size, length, material, finish, strength) if standard else ('source', obj.Document.FileName or obj.Document.Name, obj.Name))
        if identity not in rows:
            rows[identity] = {'component_id': component_id, 'revision': revision,
                              'manufacturer': value('Manufacturer'), 'part_number': value('PartNumber'),
                              'category': value('ComponentCategory', 'fastener' if standard else str(getattr(obj, 'TommeFamily', 'unclassified'))),
                              'configuration': value('Configuration'), 'standard': standard, 'size': size,
                              'length': length, 'material': material, 'finish': finish, 'strength_class': strength,
                              'quantity': 0, 'occurrence_paths': [],
                              'source_file': obj.Document.FileName, 'source_object': obj.Name}
        rows[identity]['quantity'] += 1
        rows[identity]['occurrence_paths'].append(leaf['path'])
    items = list(rows.values())
    report = {'items': items, 'total_quantity': sum(row['quantity'] for row in items),
              'distinct_items': len(items), 'unresolved': unresolved,
              'complete': not unresolved, 'counting': 'leaf occurrences, Body history excluded, commercial atomic roots respected'}
    if output_path:
        if unresolved:
            raise ValueError('Cannot export a complete BOM with unresolved occurrences: ' + json.dumps(unresolved))
        target = Path(output_path).expanduser().resolve()
        if target.exists():
            raise ValueError('BOM destination already exists; choose a new output path')
        target.parent.mkdir(parents=True, exist_ok=True)
        fields = ['component_id', 'revision', 'manufacturer', 'part_number', 'category', 'configuration', 'standard', 'size', 'length', 'material', 'finish', 'strength_class', 'quantity']
        data = io.StringIO(newline='')
        writer = csv.DictWriter(data, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(items)
        with target.open('x', encoding='utf-8-sig', newline='') as stream:
            stream.write(data.getvalue())
        report['csv_path'] = str(target)
    return report
