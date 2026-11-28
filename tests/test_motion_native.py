"""Joint-driven collision sampling in native nested Assembly coordinates."""
import json
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
NATIVE = Path.home() / 'AppData/Local/Programs/FreeCAD 1.1/bin/python.exe'


class NativeMotionTests(unittest.TestCase):
    @unittest.skipUnless(NATIVE.is_file(), 'FreeCAD bundled Python missing')
    def test_colliding_sweep_solver_and_restoration(self):
        script = r'''
import sys,json
sys.path.insert(0, ROOT+'/freecad-mcp/addon')
import FreeCAD as A
from freecad_ai_bridge import assembly_ops as ops
from tomme_freecad_bridge.motion_ops import check_joint_sweep
d=A.newDocument('MotionTest')
for name in ('Base','Moving','Obstacle'):
 obj=d.addObject('Part::Box',name); obj.Length=2; obj.Width=2; obj.Height=2
d.recompute()
ops.create_assembly(d.Name,'Machine')
for name in ('Base','Moving','Obstacle'):
 ops.add_component(d.Name,'Machine',d.Name,name,name=name+'Link')
ops.set_grounded(d.Name,'Machine','BaseLink')
ops.create_joint(d.Name,'Machine','fixed','BaseLink','MovingLink',offset1_position=[10,0,0],name='Drive')
ops.create_joint(d.Name,'Machine','fixed','BaseLink','ObstacleLink',offset1_position=[20,0,0],name='Static')
parent=d.addObject('App::Part','Parent'); parent.addObject(d.getObject('Machine'))
parent.Placement=A.Placement(A.Vector(100,50,0),A.Rotation(A.Vector(0,0,1),90))
d.recompute()
original=d.getObject('MovingLink').Placement.copy()
result=check_joint_sweep(d.Name,'Machine','Drive',[10,0,0],[30,0,0],samples=5)
assert not result['collision_free_at_samples'] and result['state_restored'],result
colliding=[f for f in result['frames'] if f['unexpected_interferences']]
assert len(colliding)==1 and colliding[0]['sample']==2,result
assert abs(colliding[0]['unexpected_interferences'][0]['intersection_volume_mm3']-8)<1e-6
assert d.getObject('MovingLink').Placement.isSame(original,1e-8)
clear=check_joint_sweep(d.Name,'Machine','Drive',[5,0,0],[10,0,0],samples=4)
assert clear['collision_free_at_samples'] and clear['source_geometry_unchanged']
for bad in ({'samples':1},{'expected_contact_pairs':[['MovingLink','Missing']]}, {'start_rotation_deg':[0,float('nan'),0]}):
 try: check_joint_sweep(d.Name,'Machine','Drive',[10,0,0],[30,0,0],**bad)
 except ValueError: pass
 else: raise AssertionError('invalid motion accepted')
assert d.getObject('MovingLink').Placement.isSame(original,1e-8)
print(json.dumps({'passed':True,'detected_sample':colliding[0]['sample'],'state_restored':result['state_restored']}))
A.closeDocument(d.Name)
'''.replace('ROOT', repr(str(ROOT)))
        proc = subprocess.run([str(NATIVE), '-I', '-c', script], capture_output=True, text=True, timeout=180)
        self.assertEqual(proc.returncode, 0, proc.stdout + '\n' + proc.stderr)
        self.assertIn('"passed": true', proc.stdout)


if __name__ == '__main__':
    unittest.main()
