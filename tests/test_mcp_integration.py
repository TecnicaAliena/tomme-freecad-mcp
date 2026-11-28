"""Real stdio MCP -> isolated GUI RPC -> native CAD; no execute_python calls."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import traceback
from datetime import timedelta
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PACKAGE=Path(__file__).resolve().parents[1]


def write(path,data):path.write_text(json.dumps(data,indent=2,default=str),encoding='utf-8')


async def exercise(output,port):
    env={**os.environ,'PYTHONPATH':str(PACKAGE/'src'),'TOMME_MCP_PROFILE':'all',
         'TOMME_FREECAD_PORT':str(port),'TOMME_RPC_TIMEOUT':'120'}
    report={'success':False,'calls':[],'gates':{},'transport':'real MCP stdio -> XMLRPC GUI queue',
            'raw_python_used':False,'port':port}
    async with stdio_client(StdioServerParameters(command=sys.executable,
            args=['-m','tomme_freecad_mcp.server'],env=env)) as (reader,writer):
        async with ClientSession(reader,writer,read_timeout_seconds=timedelta(seconds=180)) as session:
            await session.initialize()
            listing=await session.list_tools()
            report['tools']=[t.model_dump(mode='json') for t in listing.tools]
            assert 'execute_python' not in [t.name for t in listing.tools]
            async def call(tool,expect_error=False,**arguments):
                tick=time.monotonic();response=await session.call_tool(tool,arguments)
                text=next((c.text for c in response.content if c.type=='text'),'')
                try:value=json.loads(text)
                except json.JSONDecodeError:value={'text':text}
                error=bool(response.isError or (isinstance(value,dict) and value.get('status')=='error'))
                report['calls'].append({'tool':tool,'arguments':arguments,'seconds':time.monotonic()-tick,
                                        'is_error':error,'value':value})
                write(output/'report.json',report)
                if expect_error:
                    assert error,(tool,value)
                    return value
                assert not error,(tool,value)
                return value['data'] if isinstance(value,dict) and value.get('status')=='success' else value
            try:
                capabilities=await call('get_capabilities')
                assert not capabilities['features']['raw_python_enabled']
                await call('create_document',name='TommeDemo')
                doc='TommeDemo'
                async def prism(label,width,depth,height):
                    await call('partdesign_body',name=label,doc_name=doc)
                    sk=label+'Sketch'
                    await call('create_sketch',name=sk,body_name=label,doc_name=doc)
                    await call('sketch_add_rectangle',sketch_name=sk,x1=0.,y1=0.,x2=width,y2=depth,doc_name=doc)
                    await call('sketch_constrain_coincident',sketch_name=sk,geo_idx1=0,point_idx1=1,geo_idx2=-1,point_idx2=1,doc_name=doc)
                    await call('sketch_constrain_length',sketch_name=sk,geo_idx=0,value=width,doc_name=doc)
                    await call('sketch_constrain_length',sketch_name=sk,geo_idx=1,value=depth,doc_name=doc)
                    info=await call('sketch_info',sketch_name=sk,doc_name=doc)
                    assert info['fully_constrained'] and info['degrees_of_freedom']==0,info
                    assert not any(c['type'] in ('Block','Lock') for c in info['constraints'])
                    await call('partdesign_pad',sketch_name=sk,length=height,name=label+'Pad',doc_name=doc)
                    measure=await call('measure',obj_name=label,doc_name=doc)
                    assert abs(measure['volume']-width*depth*height)<1e-6,measure
                    return info
                info=await prism('Plate',20.,10.,5.)
                report['gates']['native_part_analytic_volume_and_constraints']=info
                # Actual governing dimension edit, then undo/redo and volume checks.
                driving=next(c['index'] for c in info['constraints'] if c['first']==0 and c['type']=='Distance')
                await call('sketch_set_constraint_value',sketch_name='PlateSketch',constraint_idx=driving,value=24.,doc_name=doc)
                assert abs((await call('measure',obj_name='Plate',doc_name=doc))['volume']-1200)<1e-6
                await call('undo',doc_name=doc)
                assert abs((await call('measure',obj_name='Plate',doc_name=doc))['volume']-1000)<1e-6
                await call('redo',doc_name=doc)
                assert abs((await call('measure',obj_name='Plate',doc_name=doc))['volume']-1200)<1e-6
                report['gates']['governing_dimension_edit_undo_redo']=True
                await prism('Spacer',10.,5.,4.);await prism('Pin',4.,4.,2.)
                await call('assembly_create',doc_name=doc,name='Assembly')
                for source,name,x in [('Plate','PlateLink',0.),('Spacer','SpacerLink',40.),('Pin','PinLink',60.)]:
                    await call('assembly_add_component',doc_name=doc,assembly_name='Assembly',source_document=doc,
                               source_object=source,name=name,position=[x,0.,0.])
                await call('assembly_set_grounded',doc_name=doc,assembly_name='Assembly',component_name='PlateLink')
                for component,x in [('SpacerLink',40.),('PinLink',60.)]:
                    await call('assembly_create_joint',doc_name=doc,assembly_name='Assembly',joint_type='fixed',
                               component1='PlateLink',component2=component,offset1_position=[x,0.,0.],name='Fix'+component)
                async def check_assembly():
                    await call('assembly_set_component_pose',doc_name=doc,assembly_name='Assembly',component_name='SpacerLink',
                               position=[75.,0.,0.],rotation=[0.,0.,0.],solve=True)
                    assembly=await call('assembly_inspect',doc_name=doc,assembly_name='Assembly')
                    assert len(assembly['components'])==3 and len(assembly['joints'])==2,assembly
                    assert assembly['independent_dof']==0 and assembly['dof_exact'],assembly
                    spacer=next(c for c in assembly['components'] if c['name']=='SpacerLink')
                    assert abs(spacer['placement']['position'][0]-40)<1e-5,spacer
                    return assembly
                report['gates']['native_three_component_assembly_and_solver_restore']=await check_assembly()
                collisions=await call('assembly_check_collisions',doc_name=doc,assembly_name='Assembly')
                assert len(collisions['pairs'])==3 and not collisions['interferences'],collisions
                report['gates']['assembly_collisions']=collisions
                smcap=await call('sheetmetal_capabilities');assert smcap['sheetmetal_available'],smcap
                sheet=await call('sheetmetal_create_base',doc_name=doc,width_mm=50.,depth_mm=40.,thickness_mm=2.)
                assert sheet['sketch_fully_constrained']
                # Edge query is current-state, geometry measured rather than guessed EdgeN.
                edgeinfo=await call('list_subelements',doc_name=doc,obj_name=sheet['base_name'],kind='edge')
                report['sheet_edge_query']=edgeinfo
                # Exact geometry selector is resolved from the query below, no imported shape copy.
                items=edgeinfo.get('items',edgeinfo.get('subelements',[]))
                if not items:raise AssertionError(('edge query schema',edgeinfo))
                candidates=[i for i in items if abs(i.get('length',i.get('length_mm',-1))-50)<1e-5]
                if not candidates:raise AssertionError(('no measured 50mm edge',edgeinfo))
                item=candidates[0]
                edge=item.get('name') or item.get('subelement') or item.get('selection',{}).get('subelement')
                bend=await call('sheetmetal_add_wall',doc_name=doc,body_name=sheet['body_name'],base_name=sheet['base_name'],
                                edge_name=edge,radius_mm=2.,length_mm=15.,angle_deg=90.)
                assert bend['proxy_class']=='SMBendWall' and bend['valid'],bend
                report['gates']['native_sheetmetal']=await call('sheetmetal_inspect',doc_name=doc,body_name=sheet['body_name'])
                faces=await call('list_subelements',doc_name=doc,obj_name=sheet['body_name'],kind='face')
                planar=[f for f in faces['items'] if f['geometry_type']=='plane']
                face=max(planar,key=lambda f:f['area'])['selection']['subelement']
                unfolded=await call('sheetmetal_unfold',doc_name=doc,body_name=sheet['body_name'],face_name=face,k_factor=.4)
                report['gates']['official_sheetmetal_unfold']=unfolded
                await call('sheetmetal_unfold',expect_error=True,doc_name=doc,body_name=sheet['body_name'],face_name=face,k_factor=0.)
                before=await call('inspect_document',doc_name=doc)
                await call('sheetmetal_create_base',expect_error=True,doc_name=doc,width_mm=-1.,depth_mm=40.,thickness_mm=2.)
                await call('sheetmetal_add_wall',expect_error=True,doc_name=doc,body_name=sheet['body_name'],base_name=sheet['base_name'],
                           edge_name=edge,radius_mm=2.,length_mm=15.,angle_deg=90.)
                after=await call('inspect_document',doc_name=doc)
                assert before==after,'Negative calls changed document'
                report['gates']['negative_inputs_and_stale_tip_unchanged']=True
                native=output/'TommeDemo.FCStd'
                await call('save_document_safe',doc_name=doc,path=str(native))
                await call('export_step',doc_name=doc,obj_names=['Assembly',sheet['body_name']],path=str(output/'TommeDemo.step'))
                await call('close_document_safe',doc_name=doc,discard_changes=True)
                await call('open_document',path=str(native))
                reopened=await call('sheetmetal_inspect',doc_name=doc,body_name=sheet['body_name'])
                assert reopened['valid'] and any(f['proxy_class']=='SMBendWall' for f in reopened['features'])
                report['gates']['assembly_after_reopen_solver_restore']=await check_assembly()
                report['gates']['sheetmetal_after_reopen']=reopened
                report['success']=True
            except Exception:
                report['failure']=traceback.format_exc()
                raise
            finally:write(output/'report.json',report)
    return report


def main(output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    freecad=Path(os.environ.get('LOCALAPPDATA',''))/'Programs/FreeCAD 1.1/bin/freecad.exe'
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    ready=output/'ready.json';profile=output/'profile';profile.mkdir()
    env={**os.environ,'FREECAD_USER_HOME':str(profile),'TOMME_FREECAD_PORT':str(port),
         'TOMME_READY_FILE':str(ready),'TOMME_SHEETMETAL_PATH':str(PACKAGE.parent/'third_party/FreeCAD_SheetMetal'),
         'FREECAD_MCP_ALLOW_RAW_PYTHON':'0','PYTHONNOUSERSITE':'1'}
    startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
    command=[str(freecad),'-M',str(PACKAGE/'Mod/FreeCADPythonIsolation'),'-u',str(profile/'user.cfg'),
             '-s',str(profile/'system.cfg'),str(PACKAGE/'Bootstrap-FreeCAD.FCMacro')]
    with (output/'freecad.log').open('w',encoding='utf-8') as log:
        process=subprocess.Popen(command,env=env,stdout=log,stderr=subprocess.STDOUT,startupinfo=startup)
        try:
            tick=time.monotonic()
            while not ready.exists():
                if process.poll() is not None:raise RuntimeError('FreeCAD exited before ready; inspect freecad.log')
                if time.monotonic()-tick>90:raise TimeoutError('Dedicated FreeCAD startup exceeded 90s')
                time.sleep(.1)
            state=json.loads(ready.read_text());assert state.get('status')=='ready',state
            assert state['pid']==process.pid,'Readiness from unexpected process'
            report=asyncio.run(exercise(output,port))
            report['dedicated_process']={'pid':process.pid,'command':command,'ready':state}
            report['implementation_sha256']={str(p.relative_to(PACKAGE)):hashlib.sha256(p.read_bytes()).hexdigest()
                for directory in ('src','addon') for p in (PACKAGE/directory).rglob('*.py')}
            write(output/'report.json',report)
            print(json.dumps({'success':report['success'],'tools':len(report['tools']),
                              'calls':len(report['calls']),'report':str(output/'report.json')}))
        finally:
            # Only the dedicated process created here is terminated; never enumerate/kill user sessions.
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()


if __name__=='__main__':main(sys.argv[1])
