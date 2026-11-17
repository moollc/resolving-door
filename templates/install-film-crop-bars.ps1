# Install Film Crop Bars generator into DaVinci Resolve (18 to 21+) on Windows.
# Moves any existing copy aside as *.old-<timestamp>; never deletes.
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Src = Join-Path $ScriptDir "Edit\Generators\Film Crop Bars.setting"
if (-not (Test-Path $Src)) {
  Write-Error "Missing template: $Src"
  exit 1
}

$DestDir = if ($env:RESOLVE_GENERATORS_DIR) {
  $env:RESOLVE_GENERATORS_DIR
} else {
  Join-Path $env:APPDATA "Blackmagic Design\DaVinci Resolve\Support\Fusion\Templates\Edit\Generators"
}

New-Item -ItemType Directory -Force -Path $DestDir | Out-Null
$Dest = Join-Path $DestDir "Film Crop Bars.setting"
if (Test-Path $Dest) {
  $Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
  Move-Item -Path $Dest -Destination "$Dest.old-$Stamp"
  Write-Host "Moved previous template aside to: $Dest.old-$Stamp"
}

Copy-Item -Path $Src -Destination $Dest
Write-Host "Installed: $Dest"
Write-Host "Restart DaVinci Resolve, then find 'Film Crop Bars' under Effects > Toolbox > Generators."
