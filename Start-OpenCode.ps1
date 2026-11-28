param([string]$OpenCode = '')
$ErrorActionPreference = 'Stop'
$config = Join-Path $PSScriptRoot 'opencode.local.json'
if (-not (Test-Path -LiteralPath $config)) {
  throw 'Run Setup.ps1 first to generate the local MCP configuration.'
}
if (-not $OpenCode) {
  $candidate = Join-Path $env:APPDATA 'npm\node_modules\opencode-ai\bin\opencode.exe'
  if (Test-Path -LiteralPath $candidate) { $OpenCode = $candidate }
  else {
    $found = Get-Command opencode -ErrorAction SilentlyContinue
    if ($found) { $OpenCode = $found.Source }
  }
}
if (-not $OpenCode) { throw 'OpenCode not found. Pass -OpenCode <path>.' }
$env:OPENCODE_CONFIG = $config
Set-Location -LiteralPath $PSScriptRoot
& $OpenCode
