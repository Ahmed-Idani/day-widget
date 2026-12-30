# Installs Parasang on Windows 10 and 11, or updates it. No administrator needed.
#
#   irm https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.ps1 | iex
#
# To remove it: Settings > Apps > Parasang.
#
# It installs the latest release. For another one, first: $env:DAY_WIDGET_VERSION = 'v1.0.0'
#
# This script gets Python (the signed one from python.org, in a folder of its own, nothing else on
# this computer sees it) and the release, and checks both. The release then installs itself:
# src/parasang/system/install.py, which changes nothing until the new version was tried.
#
# It uses only commands that Windows also allows where it limits PowerShell: no .NET calls.
& {
  $ErrorActionPreference = 'Stop'
  $ProgressPreference = 'SilentlyContinue'      # the progress bar makes downloads very slow
  $repo = 'https://github.com/Ahmed-Idani/day-widget'
  $main = 'day_widget.py'                       # MAIN in src/parasang/system/updates.py
  $version = '3.14.11'
  $sum = '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
  $root = "$env:LOCALAPPDATA\day-widget"
  $python = "$root\python-$version"
  $work = "$root\download-$PID"

  function Say($text) { Write-Host "  - $text" }
  function Get-Checked($url, $file, $sha256) {
    try { Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $file }
    catch { throw "Could not download $url. Nothing was changed. Check your connection and try again." }
    if ($sha256 -and (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $sha256) {
      throw 'The download is damaged: its checksum is wrong. Nothing was changed. Try again.'
    }
  }

  function Test-Python {                        # is all of it there?
    if (-not (Test-Path -LiteralPath "$python\pythonw.exe")) { return $false }
    try { & "$python\python.exe" -c "import ctypes, ssl, tarfile, winreg" 2>$null; return $LASTEXITCODE -eq 0 }
    catch { return $false }
  }

  try {
    if ($env:OS -ne 'Windows_NT') { throw 'This installer is for Windows.' }
    $kind = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    if ($kind -ne 'AMD64') { throw "Parasang does not run on this kind of processor yet ($kind)." }
    Write-Host 'Installing Parasang'
    New-Item -ItemType Directory -Force -Path $work | Out-Null

    if (-not (Test-Python)) {
      Say "Downloading Python $version from python.org (12 MB)"
      Get-Checked "https://www.python.org/ftp/python/$version/python-$version-embed-amd64.zip" "$work\python.zip" $sum
      Expand-Archive -LiteralPath "$work\python.zip" -DestinationPath "$work\python"
      if (Test-Path -LiteralPath $python) {     # half of one, for example after a full disk
        Get-Process python, pythonw -ErrorAction SilentlyContinue |
          Where-Object { $_.Path -and (Split-Path $_.Path) -eq $python } | Stop-Process -Force
        Start-Sleep 1
        Remove-Item -LiteralPath $python -Recurse -Force
      }
      Move-Item -LiteralPath "$work\python" -Destination $python
    }

    if ($env:DAY_WIDGET_LOCAL) {                # a folder with the files of a release, for tests
      $source = $env:DAY_WIDGET_LOCAL
    } else {
      $from = if ($env:DAY_WIDGET_VERSION) { "$repo/releases/download/$env:DAY_WIDGET_VERSION" } else { "$repo/releases/latest/download" }
      Get-Checked "$from/SHA256SUMS" "$work\SHA256SUMS" $null
      $line = Get-Content -LiteralPath "$work\SHA256SUMS" |
        Where-Object { $_ -match '^[0-9a-f]{64}  [A-Za-z0-9._-]+\.tar\.gz$' } | Select-Object -First 1
      if (-not $line) { throw 'The release has no checksum for its files. Nothing was changed.' }
      $wanted, $name = $line -split '  '
      Say "Downloading $($name -replace '\.tar\.gz$')"
      Get-Checked "$from/$name" "$work\release.tar.gz" $wanted
      & "$python\python.exe" -c "import sys, tarfile; tarfile.open(sys.argv[1]).extractall(sys.argv[2], filter='data')" "$work\release.tar.gz" "$work\release"
      if ($LASTEXITCODE -ne 0) { throw 'The download could not be unpacked. Nothing was changed.' }
      $source = (Get-ChildItem -LiteralPath "$work\release" -Directory | Select-Object -First 1).FullName
    }
    if (-not (Test-Path -LiteralPath "$source\$main")) { throw 'The download looks wrong. Nothing was changed.' }

    $rest = if ($env:DAY_WIDGET_NO_START) { '--no-start' } else { @() }
    & "$python\python.exe" "$source\$main" --install $rest
    if ($LASTEXITCODE -eq 0) {
      Say 'It is on your desktop, behind your windows: press Windows+D to see it.'
      Write-Host 'Done. To remove it: Settings > Apps > Parasang.' -ForegroundColor Green
    } else {
      Write-Host 'Parasang was not installed.' -ForegroundColor Red
    }
  } catch {
    Write-Host "Error: $_" -ForegroundColor Red     # no exit: that would close this window
  } finally {
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue }
  }
}
