"""Executable machine-design acceptance through real stdio MCP and dedicated GUI."""
import asyncio
from datetime import timedelta
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import test_mcp_integration as runner

PACKAGE = Path(__file__).resolve().parents[1]


async def exercise(output, port):
    report = {'success': False, 'calls': [], 'gates': {}, 'port': port,
              'transport': 'real MCP stdio -> dedicated FreeCAD GUI', 'raw_python_used': False}
    env = {**os.environ, 'PYTHONPATH': str(PACKAGE / 'src'), 'TOMME_FREECAD_PORT': str(port),
           'TOMME_MCP_PROFILE': 'all', 'TOMME_RPC_TIMEOUT': '600'}
    async with stdio_client(StdioServerParameters(command=sys.executable,
            args=['-m', 'tomme_freecad_mcp.server'], env=env)) as (reader, writer):
        async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=660)) as session:
            await session.initialize()
            report['tools'] = [t.model_dump(mode='json') for t in (await session.list_tools()).tools]
            assert not any(t['name'] == 'execute_python' for t in report['tools'])

            async def call(tool, expect_error=False, **arguments):
                start = time.monotonic()
                response = await session.call_tool(tool, arguments)
                raw = next((c.text for c in response.content if c.type == 'text'), '')
                try:
                    value = json.loads(raw) if raw else {}
                except json.JSONDecodeError:
                    value = {'text': raw}
                error = bool(response.isError or (isinstance(value, dict) and value.get('status') == 'error'))
                report['calls'].append({'tool': tool, 'arguments': arguments, 'value': value,
                                        'is_error': error, 'seconds': time.monotonic() - start})
                runner.write(output / 'report.json', report)
                assert error == expect_error, (tool, value)
                return value.get('data', value) if isinstance(value, dict) and value.get('status') == 'success' else value

            async def save(doc):
                await call('save_document_safe', doc_name=doc, path=str(output / (doc + '.FCStd')), overwrite=True)

            try:
                # Measured test geometry, explicitly not a real supplier catalog entry.
                doc = 'CatalogSource'
                await call('create_document', name=doc)
                shaft = await call('transmission_create_shaft', doc_name=doc, name='SteppedShaft',
                                   steps=[{'length_mm': 20., 'diameter_mm': 10.}, {'length_mm': 10., 'diameter_mm': 8.}])
                info = await call('sketch_info', doc_name=doc, sketch_name=shaft['profile'])
                assert info['fully_constrained'] and info['degrees_of_freedom'] == 0
                original = output / 'synthetic-reference.step'
                await call('export_step', doc_name=doc, obj_names=[shaft['body']], path=str(original))
                original_hash = hashlib.sha256(original.read_bytes()).hexdigest()
                library = str(output / 'commercial-library')
                registered = await call('library_register_step', library_root=library, source_path=str(original),
                                        component_id='TEST-SHAFT', revision='r1', manufacturer='TEST FIXTURE ONLY',
                                        part_number='SYNTHETIC-SHAFT-10-8', category='test_fixture', technical_data={})
                assert registered['accepted'] and registered['entry']['geometry']['bop']['status'] == 'passed'
                assert hashlib.sha256(original.read_bytes()).hexdigest() == original_hash
                assert (await call('library_search', library_root=library, query='SYNTHETIC'))['count'] == 1
                await call('library_inspect', library_root=library, component_id='TEST-SHAFT', revision='r1')
                await call('close_document_safe', doc_name=doc, discard_changes=True)
                doc = 'LibraryMachine'
                await call('create_document', name=doc)
                await call('assembly_create', doc_name=doc, name='Machine')
                await save(doc)
                for name, x in [('First', 0.), ('Second', 50.)]:
                    await call('library_insert_component', doc_name=doc, library_root=library,
                               component_id='TEST-SHAFT', revision='r1', assembly_name='Machine',
                               name=name, position_mm=[x, 0., 0.])
                bom = await call('machine_bom', doc_name=doc, root_name='Machine', output_path=str(output / 'machine-bom.csv'))
                assert bom['complete'] and bom['total_quantity'] == 2 and bom['distinct_items'] == 1, bom
                await save(doc)
                await call('close_document_safe', doc_name=doc, discard_changes=True)
                await call('open_document', path=str(output / (doc + '.FCStd')))
                assert (await call('machine_bom', doc_name=doc, root_name='Machine'))['total_quantity'] == 2
                report['gates']['library_and_occurrence_bom'] = bom

                doc = 'TransmissionDemo'
                await call('create_document', name=doc)
                belt = await call('transmission_create_open_belt', doc_name=doc, name='Belt',
                                  center_distance_mm=100., pitch_radius1_mm=20., pitch_radius2_mm=30.,
                                  section_width_mm=8., section_height_mm=3., source='explicit synthetic test dimensions')
                assert abs(belt['path_length_mm'] - belt['analytic_path_length_mm']) < 1e-5
                await call('set_properties', doc_name=doc, obj_name=belt['path'],
                           values={'CenterDistance': {'value': 110., 'unit': 'mm'}})
                assert (await call('machine_check_geometry', doc_name=doc, object_name=belt['object']))['bop']['status'] == 'passed'
                await save(doc)
                report['gates']['tangent_belt'] = belt

                doc = 'FastenerAssemblyDemo'
                await call('create_document', name=doc)
                await call('assembly_create', doc_name=doc, name='Clamp')
                plates = []
                for index, (thickness, z) in enumerate(((4., 0.), (6., 4.))):
                    base = await call('sheetmetal_create_base', doc_name=doc, name='Plate' + str(index),
                                      width_mm=40., depth_mm=30., thickness_mm=thickness)
                    sketch = 'Holes' + str(index)
                    await call('create_sketch', doc_name=doc, name=sketch, body_name=base['body_name'], offset=thickness)
                    support_faces = (await call('list_subelements', doc_name=doc, obj_name=base['base_name'], kind='face'))['items']
                    top_face = next(f for f in support_faces if abs(f['bbox']['min'][2]-thickness)<1e-6
                                    and abs(f['bbox']['max'][2]-thickness)<1e-6)
                    await call('sketch_set_attachment', doc_name=doc, sketch_name=sketch,
                               support_selection=top_face['selection'])
                    for x in (10., 30.):
                        await call('sketch_add_circle', doc_name=doc, sketch_name=sketch, cx=x, cy=15., radius=2.75)
                    hole = 'HolesPocket' + str(index)
                    await call('partdesign_pocket', doc_name=doc, sketch_name=sketch, name=hole, through_all=True)
                    link = 'PlateLink' + str(index)
                    await call('assembly_add_component', doc_name=doc, assembly_name='Clamp', source_document=doc,
                               source_object=base['body_name'], name=link, position=[0., 0., z])
                    await call('set_visibility', doc_name=doc, obj_name=base['body_name'], visible=False)
                    edges = (await call('list_subelements', doc_name=doc, obj_name=link, kind='edge'))['items']
                    circles = [e for e in edges if e.get('radius') and abs(e['radius'] - 2.75) < 1e-5]
                    datums = []
                    for x in (10., 30.):
                        candidates = [e for e in circles if abs(e['position'][0] - x) < 1e-5]
                        selected = min(candidates, key=lambda e: e['bbox']['min'][2])
                        datums.append({'object_name': link, 'hole_feature_name': link,
                                       'edge_name': selected['selection']['subelement']})
                    plates.append((base, datums))
                mounted = await call('fasteners_mount_pattern', doc_name=doc,
                                     joints=[[plates[0][1][i], plates[1][1][i]] for i in range(2)],
                                     spec={'nominal_diameter_mm': 5., 'diameter': 'M5', 'screw_length_mm': 25.,
                                           'screw_type': 'ISO4017', 'washer_type': 'ISO7089', 'nut_type': 'DIN985'})
                assert mounted['valid'] and mounted['pattern_count'] == 2
                controller = mounted['joints'][0]['controller_name']
                before = await call('fasteners_inspect_controller', doc_name=doc, controller_name=controller)
                await call('set_properties', doc_name=doc, obj_name=plates[1][0]['params_object_name'],
                           values={'SheetThickness': {'value': 8., 'unit': 'mm'}})
                after = await call('fasteners_inspect_controller', doc_name=doc, controller_name=controller)
                assert before['status'] == after['status'] == 'valid'
                report['gates']['multipart_fasteners'] = {'mount': mounted, 'before': before, 'after': after}
                await save(doc)
                await call('close_document_safe', doc_name=doc, discard_changes=True)
                await call('open_document', path=str(output / (doc + '.FCStd')))
                assert (await call('fasteners_inspect_controller', doc_name=doc, controller_name=controller))['status'] == 'valid'

                doc = 'MotionDemo'
                await call('create_document', name=doc)
                await call('assembly_create', doc_name=doc, name='Mechanism')
                for name in ('Base', 'Moving', 'Obstacle'):
                    await call('part_box', doc_name=doc, name=name, length=2., width=2., height=2.)
                    await call('assembly_add_component', doc_name=doc, assembly_name='Mechanism', source_document=doc,
                               source_object=name, name=name + 'Link')
                    await call('set_visibility', doc_name=doc, obj_name=name, visible=False)
                await call('assembly_set_grounded', doc_name=doc, assembly_name='Mechanism', component_name='BaseLink')
                for name, x in [('Moving', 10.), ('Obstacle', 20.)]:
                    await call('assembly_create_joint', doc_name=doc, assembly_name='Mechanism', joint_type='fixed',
                               component1='BaseLink', component2=name + 'Link', offset1_position=[x, 0., 0.], name=name + 'Joint')
                sweep = await call('assembly_check_joint_sweep', doc_name=doc, assembly_name='Mechanism',
                                   joint_name='MovingJoint', start_position_mm=[10., 0., 0.],
                                   end_position_mm=[30., 0., 0.], samples=5)
                assert not sweep['collision_free_at_samples'] and sweep['state_restored']
                assert [f['sample'] for f in sweep['frames'] if f['unexpected_interferences']] == [2]
                report['gates']['intermediate_collision_and_restore'] = sweep
                await save(doc)

                doc = 'EngineeringDemo'
                await call('create_document', name=doc)
                await call('part_box', doc_name=doc, name='Beam', length=100., width=10., height=10.)
                templates = (await call('techdraw_list_templates'))['templates']
                template = next((t for t in templates if 'A4' in t and 'Landscape' in t and 'ISO7200' in t), next(t for t in templates if 'A4' in t and 'Landscape' in t))
                drawing = await call('engineering_create_drawing', doc_name=doc, source_name='Beam', template=template,
                                     dimensions=[], title='Synthetic cantilever benchmark', bom_rows=['1 - Beam - test fixture'])
                page, front = drawing['name'], drawing['front_view']
                projected = await call('techdraw_list_geometry', doc_name=doc, page_name=page, view_name=front)
                edge = next(e for e in projected['edges'] if abs(e['length_mm'] - 100.) < 1e-5)
                await call('techdraw_create_dimension', doc_name=doc, page_name=page, kind='length',
                           selections=[edge['selection']], x=145., y=145., name='BeamLength')
                for fmt in ('svg', 'pdf'):
                    await call('techdraw_export_page', doc_name=doc, page_name=page, format=fmt,
                               path=str(output / ('cantilever.' + fmt)))
                report['gates']['native_drawing'] = await call('techdraw_inspect_page', doc_name=doc, page_name=page)
                faces = (await call('list_subelements', doc_name=doc, obj_name='Beam', kind='face'))['items']
                fixed = next(f for f in faces if abs(f['bbox']['max'][0]) < 1e-6)
                tip = next(f for f in faces if abs(f['bbox']['min'][0] - 100.) < 1e-6)
                setup = await call('fem_create_static_analysis', doc_name=doc, source_name='Beam',
                                   fixed_references=[['Beam', fixed['selection']['subelement']]],
                                   load_references=[['Beam', tip['selection']['subelement']]],
                                   force_direction=[0., 1., 0.], force_n=10., youngs_modulus_pa=210e9,
                                   poisson_ratio=.3, density_kg_m3=7850., mesh_size_mm=1.)
                work = output / 'fem'; work.mkdir()
                mesh = await call('fem_generate_mesh', doc_name=doc, mesh_name=setup['mesh_object'], working_dir=str(work))
                solved = await call('fem_solve_static', doc_name=doc, analysis_name=setup['analysis'], working_dir=str(work))
                assert solved['status'] == 'completed', solved
                analytic = 10. * 100.**3 / (3. * 210000. * (10. * 10.**3 / 12.))
                ratio = solved['max_displacement_mm'] / analytic
                assert abs(ratio - 1.) < .25, {'ratio': ratio, 'result': solved}
                report['gates']['fem'] = {'setup': setup, 'mesh': mesh, 'solve': solved,
                                        'analytic_displacement_mm': analytic, 'ratio': ratio}
                await save(doc)
                await call('close_document_safe', doc_name=doc, discard_changes=True)
                await call('open_document', path=str(output / (doc + '.FCStd')))
                current = await call('fem_inspect_static_results', doc_name=doc, analysis_name=setup['analysis'])
                assert current['status'] == 'current', current
                await call('set_properties', doc_name=doc, obj_name='ConstraintForce', values={'Force': {'value': 20., 'unit': 'N'}})
                stale = await call('fem_inspect_static_results', doc_name=doc, analysis_name=setup['analysis'])
                assert stale['status'] == 'stale' and stale['max_displacement_mm'] is None, stale
                await call('set_properties', doc_name=doc, obj_name='ConstraintForce', values={'Force': {'value': 10., 'unit': 'N'}})
                restored = await call('fem_inspect_static_results', doc_name=doc, analysis_name=setup['analysis'])
                assert restored['status'] == 'current', restored
                report['gates']['fem_provenance_after_reopen_and_load_change'] = {'current': current, 'stale': stale, 'restored': restored}
                await save(doc)
                report['success'] = True
            except Exception:
                report['failure'] = traceback.format_exc()
                raise
            finally:
                runner.write(output / 'report.json', report)
    return report


if __name__ == '__main__':
    runner.exercise = exercise
    runner.main(sys.argv[1])
