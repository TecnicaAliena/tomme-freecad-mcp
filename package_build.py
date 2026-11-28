from __future__ import annotations
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
EXCLUDED = {".venv", ".git", ".opencode", "node_modules", "__pycache__", ".pytest_cache", ".ruff_cache", "dist", "build", "output", "outputs", "profile"}
ROOT_FILES = {'.gitignore', 'AGENTS.md', 'LICENSE', 'README.md', 'DEMO-OPENCODE.md', 'AGGIORNAMENTO-OPENCODE.md',
              'VALIDAZIONE-20261029.md', 'FASTENERS-ASSEMBLY.md', 'TRANSMISSIONS.md', 'ENGINEERING.md', 'LIBRARY-MOTION.md', 'VALIDAZIONE.md', 'VALIDAZIONE-20261028.md', 'FASTENERS.md', 'HARNESS.md', 'MACCHINE-AUTOMATICHE.md', 'RONDELLE-SICUREZZA.md', 'configure_addons.py',
              'Bootstrap-FreeCAD.FCMacro', 'Detect-SheetMetal.ps1',
              'Setup.ps1', 'Start-FreeCAD.ps1', 'Start-OpenCode.ps1', 'Start-OpenCode.cmd',
              'Setup.cmd', 'install.py', 'Start-FreeCAD.cmd', 'launch_freecad.py',
              'opencode.example.json', 'package_build.py', 'pyproject.toml', 'TOOL-CATALOG.md', 'CONFRONTO-MCP-FREECAD.md'}
SOURCE_DIRS = ('src','addon','Mod','tests','upstream')

def files():
    candidates = [ROOT / name for name in ROOT_FILES]
    for directory in SOURCE_DIRS:
        candidates.extend((ROOT / directory).rglob('*'))
    for path in sorted(candidates):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in EXCLUDED for part in rel.parts) or path.name.endswith((".pyc", ".FCBak")):
            continue
        if path.name not in ROOT_FILES and path.suffix.lower() not in {'.py','.md','.txt','.json','.toml','.typed','.fcmacro'} and path.name not in {'LICENSE','COPYING','NOTICE'}:
            continue
        if rel.as_posix() in {"package_manifest.json", "tomme-freecad-mcp.zip"}:
            continue
        if path.name == 'opencode.local.json':
            continue  # Generated machine-specific paths, not part of a portable delivery.
        yield path, rel

def main():
    entries = []
    archive = ROOT / "tomme-freecad-mcp.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as zf:
        for path, rel in files():
            data = path.read_bytes()
            zf.writestr(f"tomme-freecad-mcp/{rel.as_posix()}", data)
            entries.append({"path": rel.as_posix(), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
        zf.writestr('tomme-freecad-mcp/package_manifest.json', json.dumps({'files':entries},indent=2))
    (ROOT / "package_manifest.json").write_text(json.dumps({"archive": archive.name, "files": entries}, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {archive.name} with {len(entries)} files; manifest: package_manifest.json")

if __name__ == "__main__":
    main()
