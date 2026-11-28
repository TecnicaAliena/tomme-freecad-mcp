"""Commercial library integrity, native links and occurrence counting."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
NATIVE = Path.home() / 'AppData/Local/Programs/FreeCAD 1.1/bin/python.exe'


class NativeLibraryTests(unittest.TestCase):
    @unittest.skipUnless(NATIVE.is_file(), 'FreeCAD bundled Python missing')
    def test_archive_integrity_bom_and_reopen(self):
        with tempfile.TemporaryDirectory() as temp:
            script = r'''
import sys, pathlib, hashlib, json
sys.path.insert(0, str(ROOT/'freecad-mcp/addon'))
import FreeCAD as A, Part
from tomme_freecad_bridge.library_ops import register_step, inspect_component, search, insert_component, bom
work=pathlib.Path(WORK)
src=work/'reference.step'
Part.makeBox(10,20,30).exportStep(str(src))
digest=hashlib.sha256(src.read_bytes()).hexdigest()
library=str(work/'library')
r=register_step(library,str(src),'TEST-001','r1','Test manufacturer','fixture-10x20x30','test_fixture',
 {'width':{'value':10,'unit':'mm','origin':'geometry','source':'synthetic fixture'}})
assert r['accepted'] and r['entry']['geometry']['solid_count']==1
assert abs(r['entry']['geometry']['volume_mm3']-6000)<1e-6
assert digest==hashlib.sha256(src.read_bytes()).hexdigest()
assert search(library,query='fixture')['count']==1
assert inspect_component(library,'TEST-001','r1')['integrity']=='passed'
try: register_step(library,str(src),'TEST-001','r1','Test','Fixture','test',{})
except ValueError: pass
else: raise AssertionError('immutable revision overwritten')
for bad in ('../escape','..','/absolute','CON','AUX.step','component.'):
 try: inspect_component(library,bad,'r1')
 except ValueError: pass
 else: raise AssertionError('invalid identifier accepted')
d=A.newDocument('LibraryAssembly'); root=d.addObject('App::Part','Machine')
try: insert_component(d.Name,library,'TEST-001','r1')
except ValueError: pass
else: raise AssertionError('unsaved external-link owner accepted')
target=work/'Machine.FCStd'; d.saveAs(str(target))
first=insert_component(d.Name,library,'TEST-001','r1',name='First')
second=insert_component(d.Name,library,'TEST-001','r1',name='Second',position_mm=[50,0,0])
for name in (first['name'],second['name']): root.addObject(d.getObject(name))
d.recompute()
report=bom(d.Name,root.Name,str(work/'bom.csv'))
assert report['complete'] and report['distinct_items']==1 and report['total_quantity']==2,report
assert report['items'][0]['quantity']==2
assert abs(d.getObject(second['name']).Shape.BoundBox.XMin-50)<1e-7
master=A.getDocument(first['source_document']).getObject('CommercialComponent')
master.PartNumber='unsaved alteration'
assert not bom(d.Name,root.Name)['complete']
try: insert_component(d.Name,library,'TEST-001','r1')
except ValueError: pass
else: raise AssertionError('unsaved master metadata alteration accepted')
master.PartNumber='fixture-10x20x30'
original_placement=master.Placement.copy(); master.Placement.Base=A.Vector(1,0,0); master.Document.recompute()
try: insert_component(d.Name,library,'TEST-001','r1')
except ValueError: pass
else: raise AssertionError('unsaved master geometry alteration accepted')
master.Placement=original_placement; master.Document.recompute()
d.saveAs(str(target)); A.closeDocument(d.Name)
for name in list(A.listDocuments()): A.closeDocument(name)
d=A.openDocument(str(target)); d.recompute()
for item in ('First','Second'):
 link=d.getObject(item); assert link.LinkedObject is not None and link.Shape.isValid()
assert bom(d.Name,'Machine')['total_quantity']==2
original=pathlib.Path(r['path'])/r['entry']['original_file']
saved=original.read_bytes(); original.write_bytes(saved+b'\n')
try: inspect_component(library,'TEST-001','r1')
except ValueError: pass
else: raise AssertionError('source tampering not detected')
original.write_bytes(saved)
model=pathlib.Path(r['path'])/'model.FCStd'; saved=model.read_bytes(); model.write_bytes(saved+b'\n')
try: insert_component(d.Name,library,'TEST-001','r1')
except ValueError: pass
else: raise AssertionError('model tampering not detected')
model.write_bytes(saved)
overlap=work/'overlap.step'
Part.makeCompound([Part.makeBox(10,10,10),Part.makeBox(10,10,10,A.Vector(5,0,0))]).exportStep(str(overlap))
bad=register_step(library,str(overlap),'DIAGNOSTIC','r1','Test','overlapping-compound','test_fixture',{})
assert not bad['accepted'] and bad['entry']['status']=='archived_geometry_needs_review',bad
assert pathlib.Path(bad['path']).is_dir()
try: insert_component(d.Name,library,'DIAGNOSTIC','r1')
except ValueError: pass
else: raise AssertionError('BOP-failed archived geometry reused as accepted component')
for name in list(A.listDocuments()): A.closeDocument(name)
print(json.dumps({'passed':True,'quantity':report['total_quantity'],'source_unchanged':True}))
'''.replace('ROOT', repr(ROOT)).replace('WORK', repr(temp))
            # repr(Path) is not portable code without a pathlib import alias.
            script = script.replace(repr(ROOT), 'pathlib.Path(' + repr(str(ROOT)) + ')')
            proc = subprocess.run([str(NATIVE), '-I', '-c', script], capture_output=True, text=True, timeout=180)
            self.assertEqual(proc.returncode, 0, proc.stdout + '\n' + proc.stderr)
            self.assertIn('"passed": true', proc.stdout)


if __name__ == '__main__':
    unittest.main()
