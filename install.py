"""Install the local TommeCAD MCP host without requiring PowerShell execution policy."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import venv
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent


def build_opencode_config(root: Path, python_exe: Path) -> dict:
    root = root.resolve()
    python_exe = python_exe.resolve()
    return {
        "$schema": "https://opencode.ai/config.json",
        "mcp": {
            "tomme-freecad": {
                "type": "local",
                "command": [str(python_exe), "-m", "tomme_freecad_mcp.server"],
                "environment": {
                    "PYTHONPATH": str(root / "src"),
                    "TOMME_FREECAD_PORT": "9987",
                    "TOMME_MCP_PROFILE": "all",
                },
                "timeout": 30000,
                "enabled": True,
            }
        },
    }


def install(root: Path = ROOT, *, dry_run: bool = False,
            run: Callable = subprocess.run, create_venv: Callable = venv.EnvBuilder(with_pip=True).create) -> dict:
    root = root.resolve()
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError(f"Python 3.12 is required to run install.py; current interpreter is {sys.version.split()[0]}")
    venv_dir = root / ".venv"
    venv_python = venv_dir / "Scripts" / "python.exe"
    config_path = root / "opencode.local.json"
    plan = {
        "root": str(root),
        "venv": str(venv_dir),
        "venv_python": str(venv_python),
        "config": str(config_path),
        "install_command": [str(venv_python), "-m", "pip", "install", "-e", str(root)],
    }
    if dry_run:
        return {"dry_run": True, **plan, "mcp_profile": "all"}

    if not venv_dir.exists():
        create_venv(str(venv_dir))
    run(plan["install_command"], cwd=str(root), check=True)
    config = build_opencode_config(root, venv_python)
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return {"dry_run": False, **plan, "mcp_profile": "all"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create the TommeCAD MCP venv and OpenCode config")
    parser.add_argument("--dry-run", action="store_true", help="print the plan without creating files or installing packages")
    args = parser.parse_args(argv)
    try:
        result = install(dry_run=args.dry_run)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Setup failed: {exc}", file=sys.stderr)
        return getattr(exc, "returncode", 1) or 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


