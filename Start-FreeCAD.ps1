param(
  [string]$FreeCAD = (Join-Path $env:LOCALAPPDATA 'Programs\FreeCAD 1.1\bin\freecad.exe'),
  [string]$Profile = (Join-Path $PSScriptRoot 'profile'),
  [switch]$ShowWindow
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path $FreeCAD) -and $env:ProgramFiles) {
  $fallback = Join-Path $env:ProgramFiles 'FreeCAD 1.1\bin\freecad.exe'
  if (Test-Path $fallback) { $FreeCAD = $fallback }
}
if (-not (Test-Path $FreeCAD)) { throw "FreeCAD 1.1 executable not found. Pass -FreeCAD <path>. Checked: $FreeCAD" }
$root = $PSScriptRoot
$port = if ($env:TOMME_FREECAD_PORT) { [int]$env:TOMME_FREECAD_PORT } else { 9987 }
$tcp = [System.Net.Sockets.TcpClient]::new()
try {
  $connect = $tcp.ConnectAsync('127.0.0.1', $port)
  if ($connect.Wait(300) -and $tcp.Connected) {
    throw "TommeCAD FreeCAD RPC port 127.0.0.1:$port is already listening. Reuse the existing dedicated instance or choose another TOMME_FREECAD_PORT; no process was stopped."
  }
} catch [System.Net.Sockets.SocketException] {
  # No listener on the configured loopback port.
} catch [System.AggregateException] {
  # ConnectAsync reports a refused connection through its task.
}
finally { $tcp.Dispose() }
$userHome = Join-Path $Profile 'user'
$systemHome = Join-Path $Profile 'system'
New-Item -ItemType Directory -Force -Path $userHome, $systemHome | Out-Null
$env:FREECAD_USER_HOME = $userHome
$env:TOMME_FREECAD_PORT = [string]$port
$ready = Join-Path $Profile 'ready.json'
Remove-Item -LiteralPath $ready -Force -ErrorAction SilentlyContinue
$env:TOMME_READY_FILE = $ready
$macro = Join-Path $root 'Bootstrap-FreeCAD.FCMacro'
$mod = Join-Path $root 'Mod\FreeCADPythonIsolation'
$userCfg = Join-Path $userHome 'user.cfg'
$systemCfg = Join-Path $systemHome 'system.cfg'
$windowStyle = if ($ShowWindow) { 'Normal' } else { 'Hidden' }
Start-Process -FilePath $FreeCAD -ArgumentList @('-M', ('"' + $mod + '"'), '-u', ('"' + $userCfg + '"'), '-s', ('"' + $systemCfg + '"'), ('"' + $macro + '"')) -WindowStyle $windowStyle
