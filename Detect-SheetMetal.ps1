$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$cfg = Join-Path $root 'config\sheetmetal.json'
$addonRoot = if ($env:TOMME_SHEETMETAL_PATH) { $env:TOMME_SHEETMETAL_PATH } else { Join-Path $env:APPDATA 'FreeCAD\Mod\SheetMetal' }
if (Test-Path $addonRoot) { @{ path = (Resolve-Path $addonRoot).Path } | ConvertTo-Json | Set-Content -Encoding utf8 $cfg }
