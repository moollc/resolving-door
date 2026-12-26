# Install Film Crop Bars generator into DaVinci Resolve (18 to 21+) on Windows.
# Works both from a local checkout/zip AND via `irm ... | iex`.
# Moves any existing copy aside as *.old-<timestamp>; never deletes.
$ErrorActionPreference = "Stop"

$RawUrl = if ($env:FILM_CROP_BARS_URL) {
  $env:FILM_CROP_BARS_URL
} else {
  "https://raw.githubusercontent.com/moollc/resolving-door/main/templates/Edit/Generators/Film%20Crop%20Bars.setting"
}

$ScriptDir = if ($MyInvocation.MyCommand.Path) { Split-Path -Parent $MyInvocation.MyCommand.Path } else { "" }
$LocalSrc = if ($ScriptDir) { Join-Path $ScriptDir "Edit\Generators\Film Crop Bars.setting" } else { "" }
$TmpSrc = ""

try {
  if ($LocalSrc -and (Test-Path $LocalSrc)) {
    $Src = $LocalSrc
  } else {
    $TmpSrc = Join-Path ([System.IO.Path]::GetTempPath()) ("film-crop-bars-" + [System.Guid]::NewGuid().ToString("N") + ".setting")
    Write-Host "Downloading Film Crop Bars.setting..."
    Invoke-WebRequest -UseBasicParsing -Uri $RawUrl -OutFile $TmpSrc
    $Src = $TmpSrc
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
} finally {
  if ($TmpSrc -and (Test-Path $TmpSrc)) { Remove-Item -Force $TmpSrc }
}
