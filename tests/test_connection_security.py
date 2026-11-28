from pathlib import Path
from email.message import Message
import sys
import types
import unittest
from unittest.mock import Mock, patch
from xmlrpc.server import SimpleXMLRPCRequestHandler


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "addon"))

from freecad_mcp.connection import FreeCADConnection, FreeCADRemoteError, _TimeoutTransport
from freecad_ai_bridge.security import raw_python_enabled, resolve_function


class ConnectionSecurityTests(unittest.TestCase):
    def test_rpc_http_requests_are_checked_before_dispatch(self):
        # Load the HTTP handler independently of the FreeCAD GUI runtime.
        from importlib.util import module_from_spec, spec_from_file_location

        path = ROOT / "addon/freecad_ai_bridge/rpc_server.py"
        spec = spec_from_file_location("rpc_http_test", path)
        module = module_from_spec(spec)
        with patch.dict(sys.modules, {"FreeCAD": Mock(), "freecad_ai_bridge.gui_executor": Mock()}):
            spec.loader.exec_module(module)
        cases = [({}, None), ({"Origin": "null"}, 403), ({"Sec-Fetch-Site": "same-origin"}, 403),
                 ({"Host": "example.invalid:9987"}, 403), ({"Host": "127.0.0.1:42"}, 403),
                 ({"Content-Type": "text/plain"}, 415)]
        for overrides, error in cases:
            with self.subTest(headers=overrides), patch.object(SimpleXMLRPCRequestHandler, "do_POST") as dispatch:
                handler = object.__new__(module.RequestHandler)
                handler.server = types.SimpleNamespace(server_address=("127.0.0.1", 9987))
                handler.send_error = Mock()
                handler.headers = Message()
                for key, value in ({"Host": "127.0.0.1:9987", "Content-Type": "text/xml"} | overrides).items():
                    handler.headers[key] = value
                handler.do_POST()
                if error is None:
                    dispatch.assert_called_once()
                    handler.send_error.assert_not_called()
                else:
                    dispatch.assert_not_called()
                    self.assertEqual(handler.send_error.call_args.args[0], error)

    def test_developer_mode_requires_exact_process_opt_in(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertFalse(raw_python_enabled())
        for value in ["", "0", "true", "True", "yes", "01", " 1", "1 ", "1"]:
            with self.subTest(value=value), patch.dict("os.environ", {"FREECAD_MCP_ALLOW_RAW_PYTHON": value}, clear=True):
                self.assertEqual(raw_python_enabled(), value == "1")

    def test_transport_sets_socket_timeout(self):
        connection = _TimeoutTransport(1.25).make_connection("127.0.0.1:9875")
        self.assertEqual(connection.timeout, 1.25)

    def test_connect_uses_configured_transport(self):
        with patch("xmlrpc.client.ServerProxy") as proxy:
            proxy.return_value.ping.return_value = "pong"
            self.assertTrue(FreeCADConnection(timeout=2.5).connect())
            self.assertEqual(proxy.call_args.kwargs["transport"].timeout, 2.5)

    def test_response_errors_propagate(self):
        with self.assertRaisesRegex(RuntimeError, "bad shape"):
            FreeCADConnection()._parse_response('{"error": "bad shape"}')

    def test_structured_error_preserves_code_and_references(self):
        response = ('{"error": "Missing document", "error_details": {"code": "document_not_found", "message": "Missing document", '
                    '"references": [{"document": "Missing"}], "retryable": false}}')
        with self.assertRaises(FreeCADRemoteError) as caught:
            FreeCADConnection()._parse_response(response)
        self.assertIsInstance(caught.exception, RuntimeError)
        self.assertEqual(caught.exception.code, "document_not_found")
        self.assertEqual(caught.exception.details["references"], [{"document": "Missing"}])
        self.assertFalse(caught.exception.details["retryable"])

    def test_legacy_error_and_success_are_compatible(self):
        connection = FreeCADConnection()
        self.assertEqual(connection._parse_response('{"result": {"name": "Box"}}'), {"name": "Box"})
        with self.assertRaises(FreeCADRemoteError) as caught:
            connection._parse_response('{"error": "bad shape", "traceback": "legacy trace"}')
        self.assertEqual(caught.exception.code, "legacy_error")
        self.assertIn("legacy trace", str(caught.exception))

    def test_untrusted_modules_and_private_names_rejected(self):
        for module, function in [("os", "getcwd"), ("freecad_ai_bridge.operations", "_get_doc"),
                                 ("freecad_ai_bridge.operations", "FreeCAD.openDocument")]:
            with self.subTest(module=module, function=function), self.assertRaises(ValueError):
                resolve_function(module, function)

    def test_only_locally_defined_functions_are_rpc_targets(self):
        module_name = "freecad_ai_bridge.operations"
        module = types.ModuleType(module_name)
        exec("def allowed():\n    return 42\n", module.__dict__)
        module.imported = lambda: None
        module.constructor = dict
        with patch.dict(sys.modules, {module_name: module}):
            self.assertEqual(resolve_function(module_name, "allowed")(), 42)
            for name in ["imported", "constructor", "missing"]:
                with self.subTest(name=name), self.assertRaises(ValueError) as caught:
                    resolve_function(module_name, name)
                self.assertEqual(caught.exception.code, "rpc_not_allowed")


if __name__ == "__main__":
    unittest.main()

