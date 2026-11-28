"""Short real GUI export acceptance, including page scene initialization."""
import asyncio
from datetime import timedelta
import json
import os
from pathlib import Path
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import test_mcp_integration as runner

PACKAGE = Path(__file__).resolve().parents[1]


async def exercise(output, port):
    env = {**os.environ, 'PYTHONPATH': str(PACKAGE / 'src'), 'TOMME_FREECAD_PORT': str(port)}
    report = {'success': False, 'calls': []}
    async with stdio_client(StdioServerParameters(command=sys.executable,
            args=['-m','tomme_freecad_mcp.server'],env=env)) as (reader,writer):
        async with ClientSession(reader,writer,read_timeout_seconds=timedelta(seconds=180)) as session:
            await session.initialize()
            report['tools']=[t.model_dump(mode='json') for t in (await session.list_tools()).tools]
            async def call(tool,**args):
                r=await session.call_tool(tool,args)
                text=next((c.text for c in r.content if c.type=='text'),'')
                try: value=json.loads(text)
                except ValueError: value={'text':text}
                report['calls'].append({'tool':tool,'arguments':args,'value':value})
                runner.write(output/'report.json',report)
                assert not r.isError and value.get('status')!='error',(tool,value)
                return value['data'] if value.get('status')=='success' else value
            await call('create_document',name='DrawingExport')
            await call('part_box',doc_name='DrawingExport',name='Beam',length=100.,width=10.,height=10.)
            templates=(await call('techdraw_list_templates'))['templates']
            preferred=next((t for t in templates if 'A4' in t and 'Landscape' in t and 'ISO7200' in t),None)
            template=preferred or next(t for t in templates if 'A4' in t and 'Landscape' in t)
            page=await call('engineering_create_drawing',doc_name='DrawingExport',source_name='Beam',
                            template=template,dimensions=[],title='Synthetic cantilever benchmark',bom_rows=['1 - Beam - test fixture'])
            geometry=await call('techdraw_list_geometry',doc_name='DrawingExport',page_name=page['name'],view_name=page['front_view'])
            edge=next(e for e in geometry['edges'] if abs(e['length_mm']-100)<1e-5)
            await call('techdraw_create_dimension',doc_name='DrawingExport',page_name=page['name'],kind='length',
                       selections=[edge['selection']],x=145.,y=145.,name='BeamLength')
            for fmt in ('svg','pdf'):
                await call('techdraw_export_page',doc_name='DrawingExport',page_name=page['name'],format=fmt,path=str(output/('cantilever.'+fmt)))
            await call('save_document_safe',doc_name='DrawingExport',path=str(output/'DrawingExport.FCStd'))
            report['success']=True
            runner.write(output/'report.json',report)
    return report


if __name__=='__main__':
    runner.exercise=exercise
    runner.main(sys.argv[1])
