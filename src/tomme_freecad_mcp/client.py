"""Python API sharing the exact GUI queue and operations used by MCP."""
import os
from freecad_mcp.connection import FreeCADConnection

DOMAINS = {name:f'freecad_ai_bridge.{name}_ops' for name in
           ('document','geometry','sketcher','partdesign','part','assembly','techdraw','draft','mesh','exchange','view')}
DOMAINS['core']='freecad_ai_bridge.operations'
DOMAINS['sheetmetal']='tomme_freecad_bridge.sheetmetal_ops'
DOMAINS['fasteners']='tomme_freecad_bridge.fasteners_ops'
DOMAINS['harness']='tomme_freecad_bridge.harness_ops'
DOMAINS['quality']='tomme_freecad_bridge.quality_ops'
for _domain, _module in [('library', 'library_ops'), ('motion', 'motion_ops'),
                         ('transmission', 'transmission_ops'), ('fastener_assembly', 'fastener_assembly_ops'),
                         ('engineering', 'engineering_ops')]:
    DOMAINS[_domain] = 'tomme_freecad_bridge.' + _module


class FreeCADClient:
    """Local, external Python client; never imports FreeCAD/OCC DLLs."""
    def __init__(self,port=None,timeout=120):
        port=int(port or os.environ.get('TOMME_FREECAD_PORT','9987'))
        if not 1024<=port<=65535:raise ValueError('Invalid local bridge port')
        self._connection=FreeCADConnection('127.0.0.1',port,timeout)

    def operation(self,domain,function,**arguments):
        """Invoke a public allowlisted bridge operation, with explicit document arguments.

        Names are the native Python bridge functions, not MCP tool aliases.
        No arbitrary module imports, Python source or expressions are evaluated here.
        """
        if domain not in DOMAINS:raise ValueError('Unknown CAD domain')
        if not isinstance(function,str) or not function.isidentifier() or function.startswith('_'):
            raise ValueError('A public operation name is required')
        return self._connection.call_function(DOMAINS[domain],function,**arguments)

    def sheetmetal_capabilities(self):
        return self.operation('sheetmetal','capabilities')

    def create_sheet_base(self,doc_name,width_mm,depth_mm,thickness_mm,name='SheetBase'):
        return self.operation('sheetmetal','create_base',doc_name=doc_name,width_mm=width_mm,
                              depth_mm=depth_mm,thickness_mm=thickness_mm,name=name)
