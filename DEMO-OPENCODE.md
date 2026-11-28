# Demo on another Windows PC with Internet access

This package extracts to a folder independent of TommeCAD2. The STEP
recognizer and company models are not included. It requires FreeCAD 1.1.x
(verified with 1.1.4), Python 3.12, OpenCode, and, for sheet metal, the
compatible official SheetMetal workbench installed in FreeCAD.

## Preparation from CMD (recommended)

1. Extract `tomme-freecad-mcp.zip` to a folder on the PC.
2. Open **Command Prompt** (CMD) in the extracted folder and run:

```bat
Setup.cmd
```

The script uses `%LOCALAPPDATA%\Programs\Python\Python312\python.exe` or
`py -3.12`, creates `.venv`, installs the package, and writes
`opencode.local.json`. To preview the plan without making changes, run
`Setup.cmd --dry-run`. If an error occurs, the exit code is returned to the
prompt.

3. If SheetMetal is installed in a folder that is not detected automatically,
set the path in the same CMD window before launching FreeCAD:

```bat
set TOMME_SHEETMETAL_PATH=C:\path\Mod\SheetMetal
```

Alternatively, set the absolute path in `config\sheetmetal.json`, for example
`{"path":"C:/path/Mod/SheetMetal"}`. You do not need to copy FreeCAD's Python
runtime or change the global PATH.

## Launch and connect from CMD

In the same CMD window, run:

```bat
Start-FreeCAD.cmd
Start-OpenCode.cmd
```

FreeCAD opens in a new visible window dedicated to this bridge, with a separate
profile and configuration file. For a nonstandard installation:

```bat
Start-FreeCAD.cmd --freecad "D:\Apps\FreeCAD 1.1\bin\freecad.exe"
```

`Start-FreeCAD.cmd --dry-run` prints the command without launching FreeCAD.
The default port is 9987. If it is occupied, the launcher displays an error and
does not start or terminate any processes. Each launch creates a separate
directory under `profile\interactive-*`. The `ready.json` file in that
directory reports the bridge status, version, PID, and port. Check the file
after FreeCAD finishes starting.

The generated configuration enables the **entire structured CAD catalog**.
It does not select the OpenCode model and contains no credentials. Use the
model already configured on the machine. `Start-OpenCode.cmd` selects the local
`opencode.local.json` file only for the process launched by that command. Setup
does not change the PowerShell execution policy.

### PowerShell alternative

If the local policy allows scripts to run, you can use the included PowerShell
launchers:

```powershell
.\Setup.ps1
$env:TOMME_SHEETMETAL_PATH = 'C:\path\Mod\SheetMetal'
.\Start-FreeCAD.ps1 -ShowWindow
.\Start-OpenCode.cmd
```

If PowerShell blocks scripts, use the CMD sequence above. There is no need to
change the policy.

## Example requests for the agent

- “Check FreeCAD and SheetMetal capabilities. Create a new document, a 50×30 mm
  rectangular sketch with geometric constraints and driving dimensions, and a
  5 mm Pad. Measure the volume and solver state. Change the width to 60 mm and
  verify the change. Try undo and redo.”
- “Create a 50×40×2 mm sheet metal base. Find the 50 mm straight edge on the
  solid, create a 90° bent wall with a 2 mm inside radius and 15 mm length.
  Verify that it is an SMBendWall. Create the flat pattern with K-factor 0.4
  ANSI, chosen only for this demonstration. Save and reopen, then check the
  proxy and solids.”
- “Create three components in a new document. Insert them into a native
  Assembly, fix the first, and apply two Fixed joints to the others. Deliberately
  move one component, solve, and verify that it is restored. Check for
  interference, save and reopen, then solve again.”

The agent must use names returned by the tools and current geometric
references. It must not invent EdgeN/FaceN indices or use Block as a substitute
for the requested constraints. The demo's manufacturing values are not
specifications for real parts.

## Use without MCP, from Python

```python
from tomme_freecad_mcp.client import FreeCADClient

cad = FreeCADClient(port=9987)
cad.operation('core', 'create_document', name='PythonDemo')
base = cad.create_sheet_base('PythonDemo', 50, 40, 2)
print(base)
```

This API uses bridge functions, whose names may differ from MCP aliases. It
does not run FreeCAD in the external Python process.

## Scope of this release

The connection, contracts, CAD files, and deterministic tests are
reproducible. The success rate of any specific LLM on open-ended requests has
not been measured here. The package does not install an addon in a user's
personal GUI, expose RPC over the network, or create a public repository.
