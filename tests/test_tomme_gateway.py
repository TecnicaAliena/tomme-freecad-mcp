import unittest
from unittest.mock import patch
from tomme_freecad_mcp.client import FreeCADClient
from tomme_freecad_mcp.server import selected_tools


class TommeGatewayTests(unittest.TestCase):
    def test_full_profile_keeps_every_registered_structured_tool(self):
        names={'execute_python','future_new_workbench_tool','partdesign_pad'}
        self.assertEqual(selected_tools(names,'all'),names-{'execute_python'})

    def test_explicit_unknown_profile_rejected(self):
        with self.assertRaises(ValueError):selected_tools(set(),'invented')

    def test_python_client_uses_same_sheetmetal_operation(self):
        client=FreeCADClient(port=9987)
        with patch.object(client._connection,'call_function',return_value={'ok':True}) as call:
            self.assertEqual(client.create_sheet_base('Document',50.,40.,2.),{'ok':True})
            call.assert_called_once_with('tomme_freecad_bridge.sheetmetal_ops','create_base',
                doc_name='Document',width_mm=50.,depth_mm=40.,thickness_mm=2.,name='SheetBase')
        for domain,name in [('os','system'),('sheetmetal','_rollback')]:
            with self.assertRaises(ValueError):client.operation(domain,name)


if __name__=='__main__':unittest.main()
