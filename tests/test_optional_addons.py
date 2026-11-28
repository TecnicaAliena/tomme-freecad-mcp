"""Optional addon resolution and MCP routing, without loading CAD DLLs."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'addon'))
sys.path.insert(0, str(ROOT / 'src'))
from tomme_freecad_bridge.addon_paths import _activate
from tomme_freecad_mcp import server
from tomme_freecad_mcp.client import DOMAINS


class OptionalAddonsTests(unittest.TestCase):
    def test_explicit_missing_addon_rejected(self):
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, {}, clear=True):
            with patch.dict(os.environ, {'TOMME_CABLES_PATH': str(Path(td) / 'missing')}):
                with self.assertRaisesRegex(ValueError, 'missing'):
                    _activate(td)

    def test_config_relative_paths_and_env_precedence(self):
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, {}, clear=True), patch.object(sys, 'path', list(sys.path)):
            root = Path(td)
            (root / 'config').mkdir()
            for folder in ('configured', 'override'):
                (root / folder).mkdir()
            (root / 'config/addons.json').write_text(json.dumps({'cables': 'configured'}), encoding='utf-8')
            self.assertEqual(_activate(root)['cables'], str((root / 'configured').resolve()))
            os.environ['TOMME_CABLES_PATH'] = str(root / 'override')
            self.assertEqual(_activate(root)['cables'], str((root / 'override').resolve()))

    def test_new_tools_route_only_structured_functions(self):
        calls = [
            (server.fasteners_mount_stack, ('D', 'Body', 'Hole', {'grip_length_mm': 10}), 'fasteners_ops', 'mount_stack'),
            (server.fasteners_mount_threaded_hole, ('D', 'Body', 'Hole', {}), 'fasteners_ops', 'mount_threaded_hole'),
            (server.harness_create_path, ('D', [[0., 0., 0.], [10., 0., 0.]]), 'harness_ops', 'create_path'),
            (server.harness_create_cable, ('D', 'Path', 1.5), 'harness_ops', 'create_cable'),
            (server.harness_create_connector, ('D', 2, 1.5, 2., 10.), 'harness_ops', 'create_connector'),
        ]
        for function, arguments, module, operation in calls:
            with self.subTest(tool=function.__name__), patch.object(server.core, '_call', return_value={'routed': True}) as call:
                self.assertEqual(function(*arguments), {'routed': True})
                self.assertEqual(call.call_args.args, ('tomme_freecad_bridge.' + module, operation))
                self.assertEqual(call.call_args.kwargs['doc_name'], 'D')
        self.assertEqual(DOMAINS['fasteners'], 'tomme_freecad_bridge.fasteners_ops')
        self.assertEqual(DOMAINS['harness'], 'tomme_freecad_bridge.harness_ops')


if __name__ == '__main__':
    unittest.main()
