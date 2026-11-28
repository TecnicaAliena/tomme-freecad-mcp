"""Executable real MCP/GUI smoke for Fasteners and Cables, not a mocked test."""
import asyncio
from datetime import timedelta
import json
import os
from pathlib import Path
import sys
import traceback

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import test_mcp_integration as runner

PACKAGE = Path(__file__).resolve().parents[1]


async def exercise(output, port):
    report = {'success': False, 'calls': [], 'gates': {}, 'port': port,
              'transport': 'real MCP stdio -> dedicated GUI RPC', 'raw_python_used': False}
    env = {**os.environ, 'PYTHONPATH': str(PACKAGE / 'src'),
           'TOMME_FREECAD_PORT': str(port), 'TOMME_MCP_PROFILE': 'all'}
    async with stdio_client(StdioServerParameters(command=sys.executable,
            args=['-m', 'tomme_freecad_mcp.server'], env=env)) as (reader, writer):
        async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=180)) as session:
            await session.initialize()
            report['tools'] = [t.model_dump(mode='json') for t in (await session.list_tools()).tools]

            async def call(tool, expect_error=False, **arguments):
                response = await session.call_tool(tool, arguments)
                raw = next((c.text for c in response.content if c.type == 'text'), '')
                try:
                    value = json.loads(raw) if raw else {}
                except json.JSONDecodeError:
                    value = {'text': raw}
                error = bool(response.isError or (isinstance(value, dict) and value.get('status') == 'error'))
                report['calls'].append({'tool': tool, 'arguments': arguments, 'is_error': error, 'value': value})
                runner.write(output / 'report.json', report)
                assert error == expect_error, (tool, value)
                return value.get('data', value) if isinstance(value, dict) else value

            try:
                fc = await call('fasteners_capabilities')
                hc = await call('harness_capabilities')
                assert fc['available'] and hc['available'], (fc, hc)
                report['gates']['addons'] = {'fasteners': fc, 'harness': hc}
                await call('create_document', name='MachineExtensions')
                doc = 'MachineExtensions'
                plate = await call('sheetmetal_create_base', doc_name=doc,
                                   width_mm=30., depth_mm=30., thickness_mm=8., name='Fixture')
                await call('create_sketch', doc_name=doc, name='Clearance',
                           body_name=plate['body_name'], offset=8.)
                await call('sketch_add_circle', doc_name=doc, sketch_name='Clearance', cx=15., cy=15., radius=2.75)
                await call('partdesign_pocket', doc_name=doc, sketch_name='Clearance',
                           name='ThroughHole', through_all=True)
                edges = (await call('list_subelements', doc_name=doc, obj_name='ThroughHole', kind='edge'))['items']
                circular = [e for e in edges if e.get('radius') and abs(e['radius'] - 2.75) < 1e-6]
                selected = max(circular, key=lambda e: e['bbox']['max'][2])
                edge = selected['selection']['subelement']
                spec = {'nominal_diameter_mm': 5., 'diameter': 'M5', 'edge_name': edge,
                        'screw_type': 'ISO4017', 'washer_type': 'ISO7089', 'nut_type': 'ISO4032',
                        'screw_length_mm': 20., 'grip_length_mm': 8.}
                mounted = await call('fasteners_mount_stack', doc_name=doc, body_name=plate['body_name'],
                                     hole_feature_name='ThroughHole', spec=spec)
                report['gates']['native_stack'] = mounted
                report['gates']['fastener_bop'] = []
                for component in mounted['components']:
                    if 'name' not in component:
                        continue
                    quality = await call('machine_check_geometry', doc_name=doc, object_name=component['name'])
                    assert quality['valid'] and quality['bop']['status'] == 'passed', quality
                    report['gates']['fastener_bop'].append(quality)
                # Invalid geometry/reference must be rejected without adding objects.
                before = await call('inspect_document', doc_name=doc)
                await call('fasteners_mount_stack', expect_error=True, doc_name=doc,
                           body_name=plate['body_name'], hole_feature_name='ThroughHole',
                           spec={**spec, 'edge_name': 'Edge99999'})
                after = await call('inspect_document', doc_name=doc)
                assert before == after
                report['gates']['invalid_fastener_unchanged'] = True

                path = await call('harness_create_path', doc_name=doc,
                                  points_mm=[[60., 0., 0.], [100., 0., 0.], [100., 30., 0.]])
                cable = await call('harness_create_cable', doc_name=doc, path_name=path['object_name'],
                                   conductor_gauge_mm2=1.5, insulation_thickness_mm=.8,
                                   bend_radius_mm=10., stripped_wire_length_mm=0., minimum_bend_radius_mm=8.)
                connector = await call('harness_create_connector', doc_name=doc, holes=2,
                                       hole_area_mm2=1.5, thickness_mm=1., height_mm=8.)
                terminal = await call('harness_create_terminal', doc_name=doc)
                terminal_name = terminal['object_name']
                await call('set_placement', doc_name=doc, obj_name=terminal_name, x=60., y=0., z=0.)
                attachment = await call('harness_attach_path_end', doc_name=doc, path_name=path['object_name'],
                                        terminal_name=terminal_name, side='start')
                assert attachment['connected_wires']
                report['gates']['native_harness'] = {'path': path, 'cable': cable, 'connector': connector,
                                                     'terminal': terminal, 'attachment': attachment}
                report['gates']['harness_bom'] = await call('harness_bom', doc_name=doc)
                native = output / 'MachineExtensions.FCStd'
                await call('save_document_safe', doc_name=doc, path=str(native))
                await call('close_document_safe', doc_name=doc, discard_changes=True)
                await call('open_document', path=str(native))
                reopened = await call('harness_inspect', doc_name=doc, object_name=cable['object_name'])
                assert reopened['proxy_class'] == 'ArchCable' and reopened['valid'], reopened
                report['gates']['harness_reopened'] = reopened
                quality = await call('machine_check_geometry', doc_name=doc, object_name=cable['object_name'])
                assert quality['valid'] and quality['bop']['status'] == 'passed', quality
                report['gates']['harness_bop_reopened'] = quality
                props = await call('get_properties', doc_name=doc, obj_name=mounted['components'][0]['name'])
                report['gates']['fastener_properties_reopened'] = props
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
