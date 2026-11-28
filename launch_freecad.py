"""Launch an isolated, interactive FreeCAD GUI for the TommeCAD bridge."""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent


def find_freecad(explicit: str | None = None) -> Path:
    if explicit:
        candidate = Path(explicit).expanduser().resolve()
        if candidate.is_file():
            return candidate
        raise FileNotFoundError(f"FreeCAD executable not found: {candidate}")
    candidates = []
    local = os.environ.get("LOCALAPPDATA")
    program_files = os.environ.get("ProgramFiles")
    if local:
        candidates.extend([
            Path(local) / "Programs" / "FreeCAD 1.1" / "bin" / "freecad.exe",
            Path(local) / "Programs" / "FreeCAD 1.1.4" / "bin" / "freecad.exe",
        ])
    if program_files:
        candidates.extend([
            Path(program_files) / "FreeCAD 1.1" / "bin" / "freecad.exe",
            Path(program_files) / "FreeCAD 1.1.4" / "bin" / "freecad.exe",
        ])
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    locations = "\n".join(f"  {p}" for p in candidates) or "  %LOCALAPPDATA% and %ProgramFiles% are unset"
    raise FileNotFoundError(f"FreeCAD 1.1.x executable not found. Use --freecad PATH. Checked:\n{locations}")


def port_is_listening(host: str, port: int, timeout: float = 0.3) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def launch_plan(freecad: Path, root: Path = ROOT, port: int = 9987, run_id: str | None = None) -> dict:
    root = root.resolve()
    run_id = run_id or uuid.uuid4().hex
    profile = root / "profile" / f"interactive-{run_id}"
    user_home = profile / "user"
    system_home = profile / "system"
    macro = root / "Bootstrap-FreeCAD.FCMacro"
    mod = root / "Mod" / "FreeCADPythonIsolation"
    command = [str(freecad), "-M", str(mod), "-u", str(user_home / "user.cfg"),
               "-s", str(system_home / "system.cfg"), str(macro)]
    env = os.environ.copy()
    env.update({
        "FREECAD_USER_HOME": str(user_home),
        "TOMME_FREECAD_PORT": str(port),
        "TOMME_READY_FILE": str(profile / "ready.json"),
        "FREECAD_MCP_ALLOW_RAW_PYTHON": "0",
    })
    return {"command": command, "environment": env, "profile": str(profile),
            "ready_file": str(profile / "ready.json"), "port": port}


def launch(freecad: Path, *, root: Path = ROOT, port: int = 9987, show_window: bool = True,
           dry_run: bool = False, popen: Callable = subprocess.Popen) -> dict:
    if not 1024 <= port <= 65535:
        raise ValueError("TOMME_FREECAD_PORT must be between 1024 and 65535")
    if port_is_listening("127.0.0.1", port):
        raise RuntimeError(f"FreeCAD MCP bridge 127.0.0.1:{port} is already listening. Reuse that dedicated instance or choose another TOMME_FREECAD_PORT; no process was stopped.")
    plan = launch_plan(freecad.resolve(), root=root, port=port)
    if dry_run:
        return {"dry_run": True, "command": plan["command"], "profile": plan["profile"],
                "ready_file": plan["ready_file"], "port": port, "visible": show_window}
    Path(plan["profile"]).mkdir(parents=True, exist_ok=False)
    (Path(plan["profile"]) / "user").mkdir()
    (Path(plan["profile"]) / "system").mkdir()
    process = popen(plan["command"], env=plan["environment"])
    return {"pid": process.pid, "profile": plan["profile"], "ready_file": plan["ready_file"],
            "port": port, "visible": show_window}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start a dedicated FreeCAD GUI and local bridge")
    parser.add_argument("--freecad", help="path to FreeCAD executable")
    parser.add_argument("--port", type=int, default=int(os.environ.get("TOMME_FREECAD_PORT", "9987")))
    parser.add_argument("--dry-run", action="store_true", help="show launch plan without starting FreeCAD")
    args = parser.parse_args(argv)
    try:
        freecad = find_freecad(args.freecad)
        result = launch(freecad, port=args.port, dry_run=args.dry_run, show_window=True)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"FreeCAD launch failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    if not args.dry_run:
        print("FreeCAD is opening visibly. Check the ready_file above for the bridge startup result.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
