# Updating a machine with OpenCode already installed

TommeCAD FreeCAD MCP package 0.3.2 — November 28, 2026.
Complete catalog: 232 tools. This release includes the new workflows for
multi-part fasteners, transmissions, library/BOM, collisions, and drawings/FEM.
It does not yet include dimensional tables for ISO chains, guides, RPP/AT belts,
keys, and keyways. See TRANSMISSIONS.md and VALIDATION-20261029.md.

## 1. Preparation and backup

Save your documents and close OpenCode and the FreeCAD instance dedicated to
the old bridge. The bridge must be restarted: updating only the MCP server
leaves the old CAD modules in memory. Do not indiscriminately terminate other
FreeCAD processes.

Copy the entire old folder to a separate backup directory without renaming or
moving the active installation. In particular, keep:

- `opencode.local.json` and any custom OpenCode configuration;
- `config/addons.json`, `config/sheetmetal.json`, and any environment variables in use;
- documents, commercial libraries, and external Link dependencies.

The `.venv` copy is useful only for restoring to the same original path:
virtual environments are not portable between folders or computers.

## 2. Extraction

The ZIP contains a `tomme-freecad-mcp` folder. Copy **its contents** into the
previous package directory, confirming that files should be replaced. Do not
accidentally create a nested `tomme-freecad-mcp/tomme-freecad-mcp` folder. The
final directory should directly contain `Setup.cmd`, `Start-FreeCAD.cmd`,
`Start-OpenCode.cmd`, `src`, and `addon`.

The ZIP does not contain `.venv`, `config/addons.json`, `config/sheetmetal.json`,
`opencode.local.json`, models, or credentials, so extraction does not replace
them. If you choose a new directory, do not copy the old `.venv` into it. Run
setup and correct all absolute paths in the OpenCode connections.

## 3. Updating the host environment

Prerequisites: Windows, Python **3.12**, FreeCAD **1.1.4** (the tested version),
OpenCode already working, and an Internet connection for Python dependencies.
Do not use the Python bundled with FreeCAD for this setup.

Open a **Command Prompt (cmd)** in the package directory and run:

```bat
Setup.cmd
```

Setup reuses `.venv` if present, installs the updated package, and **regenerates
`opencode.local.json`** with paths for the current machine, port 9987, and the
`all` catalog. The backup in step 1 preserves any customizations. You do not
need to reinstall OpenCode or change the PowerShell policy.

If the previous `opencode.local.json` contained providers, models, other MCPs,
or personal instructions, restore those sections in the newly generated file.
Do not blindly restore the old `mcp.tomme-freecad` entry. Keep the new command
and `PYTHONPATH`. If you use an external OpenCode configuration, update only
that entry using the one in the newly generated file. Avoid two simultaneous
connections to the same server.

A custom port must be set both in the launcher and in the
`environment.TOMME_FREECAD_PORT` entry of the new `opencode.local.json`.

## 4. External addons

Addons are not included in the ZIP. Existing local installations can be reused.
Check that paths in `config` point to this machine rather than the source
computer. Tested versions and licenses are listed in
`upstream/optional-addons-20261028.json`.

- **Fasteners**: required for fasteners and the multi-part controller.
- **Cables**: required for harness commands.
- **SheetMetal**: required for sheet metal commands.
- **Gmsh and CalculiX**: required for FEM meshing and solving. Check availability with `engineering_capabilities`.

If needed, register the actual paths by replacing the examples:

```bat
.venv\Scripts\python.exe configure_addons.py --fasteners "C:\path\Fasteners" --cables "C:\path\Cables"
```

For SheetMetal, keep `config/sheetmetal.json`, or run this in the same Command
Prompt from which you launch FreeCAD:

```bat
set "TOMME_SHEETMETAL_PATH=C:\path\SheetMetal"
```

Restart the bridge after correcting paths or installing addons.

## 5. Launch

In the package Command Prompt, run:

```bat
Start-FreeCAD.cmd
```

If FreeCAD is not found:

```bat
Start-FreeCAD.cmd --freecad "C:\path\FreeCAD 1.1\bin\FreeCAD.exe"
```

Wait for the new dedicated instance to finish loading. The launcher prints the
`ready_file` path. Its JSON must report `status: ready`. Then launch:

```bat
Start-OpenCode.cmd
```

This launcher selects `opencode.local.json`. If port 9987 is occupied, check
that the old bridge is no longer running. Do not reuse it to test the update,
and do not terminate processes at random.

## 6. Check in OpenCode

Send this prompt:

> Check the tomme-freecad connection. Call tomme_capabilities and
> engineering_capabilities, and report the tool count and available addons.
> Check that fasteners_mount_pattern, transmission_create_shaft,
> library_register_step, machine_bom, assembly_check_joint_sweep, and
> fem_inspect_static_results are present. Then create a new document named
> TestUpdate with a 40 x 30 x 10 mm rectangular block and verify that its
> volume is 12000 mm3. Do not modify existing documents.

Expected: **232 tools**, a working connection, and volume **12000 mm3**. A
missing addon does not necessarily mean the MCP connection failed. Functions
that depend on it require that addon to be installed and configured. The test
must be run on the second machine to verify that setup. Tests run on the
development machine are documented in VALIDATION-20261029.md.

## 7. Restore the previous installation

After saving documents, close OpenCode and the new bridge. Move the updated
installation to a separate folder, then copy the complete backup **back to its
original path**, including its original configuration and `.venv`. Restart the
old launchers. Keep new documents separately: rolling back the software does
not automatically convert models.
