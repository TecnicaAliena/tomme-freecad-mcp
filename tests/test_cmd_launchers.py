from __future__ import annotations
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import install
import launch_freecad


class InstallTests(unittest.TestCase):
    def test_dry_run_is_read_only_and_uses_full_catalog(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            result = install.install(root, dry_run=True)
            self.assertTrue(result["dry_run"])
            self.assertEqual(result["mcp_profile"], "all")
            self.assertFalse((root / ".venv").exists())
            self.assertFalse((root / "opencode.local.json").exists())
            self.assertEqual(result["install_command"][-2:], ["-e", str(root)])

    def test_install_creates_venv_runs_pip_and_writes_absolute_config(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            create = Mock()
            run = Mock()
            result = install.install(root, run=run, create_venv=create)
            create.assert_called_once_with(str(root.resolve() / ".venv"))
            run.assert_called_once_with(result["install_command"], cwd=str(root.resolve()), check=True)
            config = json.loads((root / "opencode.local.json").read_text(encoding="utf-8"))
            server = config["mcp"]["tomme-freecad"]
            self.assertEqual(server["environment"]["TOMME_MCP_PROFILE"], "all")
            self.assertEqual(server["environment"]["TOMME_FREECAD_PORT"], "9987")
            self.assertTrue(Path(server["command"][0]).is_absolute())
            self.assertTrue(Path(server["environment"]["PYTHONPATH"]).is_absolute())

    def test_pip_failure_propagates_and_does_not_write_config(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            run = Mock(side_effect=subprocess.CalledProcessError(19, ["pip"]))
            with self.assertRaises(subprocess.CalledProcessError):
                install.install(root, run=run, create_venv=Mock())
            self.assertFalse((root / "opencode.local.json").exists())
            self.assertTrue(run.call_args.kwargs["check"])


class FreeCADLauncherTests(unittest.TestCase):
    def test_launch_plan_uses_isolated_paths_and_disables_raw_python(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            freecad = root / "freecad.exe"
            freecad.touch()
            plan = launch_freecad.launch_plan(freecad, root=root, port=9987, run_id="test-run")
            command = plan["command"]
            self.assertIn("-M", command)
            self.assertIn("-u", command)
            self.assertIn("-s", command)
            self.assertEqual(plan["environment"]["FREECAD_MCP_ALLOW_RAW_PYTHON"], "0")
            self.assertEqual(plan["environment"]["TOMME_FREECAD_PORT"], "9987")
            self.assertTrue(plan["ready_file"].endswith("ready.json"))

    @patch("launch_freecad.port_is_listening", return_value=False)
    def test_launch_spawns_visible_gui_and_creates_unique_profile(self, _port_check):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            freecad = root / "freecad.exe"
            freecad.touch()
            popen = Mock(return_value=SimpleNamespace(pid=4321))
            result = launch_freecad.launch(freecad, root=root, popen=popen)
            self.assertEqual(result["pid"], 4321)
            self.assertTrue(Path(result["profile"]).is_dir())
            self.assertTrue((Path(result["profile"]) / "user").is_dir())
            self.assertTrue((Path(result["profile"]) / "system").is_dir())
            self.assertEqual(popen.call_args.kwargs["env"]["FREECAD_MCP_ALLOW_RAW_PYTHON"], "0")

    @patch("launch_freecad.port_is_listening", return_value=True)
    def test_port_conflict_fails_without_spawning_or_killing(self, _port_check):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            freecad = root / "freecad.exe"
            freecad.touch()
            popen = Mock()
            with self.assertRaisesRegex(RuntimeError, "already listening"):
                launch_freecad.launch(freecad, root=root, popen=popen)
            popen.assert_not_called()
            self.assertFalse((root / "profile").exists())


if __name__ == "__main__":
    unittest.main()

