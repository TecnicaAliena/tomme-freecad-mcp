param([string]$Python = (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'))
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not (Test-Path $Python)) {
  $pythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
  if ($pythonCommand) { $Python = $pythonCommand.Source }
}
if (-not (Test-Path $Python)) { throw 'Python 3.12 not found. Pass -Python <path>.' }
$pythonVersion = & $Python --version 2>&1
if ($LASTEXITCODE -ne 0) { throw "Python version check failed with exit code $LASTEXITCODE" }
if ($pythonVersion -notmatch '^Python 3\.12\.') { throw "Python 3.12 required; found $pythonVersion" }
$venv = Join-Path $root '.venv'
if (-not (Test-Path $venv)) {
  & $Python -m venv $venv
  if ($LASTEXITCODE -ne 0) { throw "venv creation failed with exit code $LASTEXITCODE" }
}
$vp = Join-Path $venv 'Scripts\python.exe'
& $vp -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed with exit code $LASTEXITCODE" }
& $vp -m pip install -e $root
if ($LASTEXITCODE -ne 0) { throw "package installation failed with exit code $LASTEXITCODE" }
$abs = (Resolve-Path $root).Path
$cfg = @{
  '$schema' = 'https://opencode.ai/config.json'
  mcp = @{
    'tomme-freecad' = @{
      type = 'local'
      command = @($vp, '-m', 'tomme_freecad_mcp.server')
      environment = @{ PYTHONPATH = (Join-Path $abs 'src'); TOMME_FREECAD_PORT = '9987'; TOMME_MCP_PROFILE = 'all' }
      timeout = 30000
      enabled = $true
    }
  }
} | ConvertTo-Json -Depth 8
$cfg | Set-Content -Encoding utf8 (Join-Path $root 'opencode.local.json')
Write-Host "Created $venv and opencode.local.json with the full structured catalog. Startup timeout applies to process startup, not CAD job completion."

