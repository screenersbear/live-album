# Live Album for Windows: the one-time install. Paste this line into PowerShell and press Enter:
#   irm https://raw.githubusercontent.com/screenersbear/live-album/main/windows/install.ps1 | iex
# It installs the free tools Live Album uses (Python, ffmpeg, deno) with winget if they aren't here, puts the app in
# Developer\live-album in your home folder, adds Live Album to the Start menu and the desktop, and opens it.
# After this, Live Album keeps itself up to date: nothing to run again. Nothing is uploaded or paid for.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Repo = if ($env:LIVEALBUM_REPO) { $env:LIVEALBUM_REPO } else { "screenersbear/live-album" }
$Ref = if ($env:LIVEALBUM_REF) { $env:LIVEALBUM_REF } else { "main" }
$App = if ($env:LIVEALBUM_APP) { $env:LIVEALBUM_APP } else { Join-Path $HOME "Developer\live-album" }
$Data = if ($env:LIVEALBUM_HOME) { $env:LIVEALBUM_HOME } else { Join-Path $env:LOCALAPPDATA "Live Album" }
$step = 0; $total = 6
function Next($words) { $script:step++; Write-Host "`n[$script:step of $total] $words" -ForegroundColor Green }

function Refresh-Path {
  $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
  $user = [Environment]::GetEnvironmentVariable("Path", "User")
  $links = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links"
  $env:Path = "$links;$user;$machine;$env:Path"
}

function Find-Python {
  foreach ($try in @(
      (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
      "$env:ProgramFiles\Python312\python.exe")) {
    if (Test-Path $try) { return $try }
  }
  $py = Get-Command py -ErrorAction SilentlyContinue
  if ($py) {
    # Windows PowerShell 5.1 turns a native program's error output into a stopping error under "Stop", so a
    # missing 3.12 would end the script here instead of moving on to install it.
    $saved = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { $found = & py -3.12 -c "import sys; print(sys.executable)" 2>$null } catch { $found = $null }
    finally { $ErrorActionPreference = $saved }
    if ($LASTEXITCODE -eq 0 -and $found) { return "$found".Trim() }
  }
  $python = Get-Command python -ErrorAction SilentlyContinue
  if ($python -and $python.Source -notlike "*WindowsApps*") {
    $version = & $python.Source -c "import sys; print('%d.%d' % sys.version_info[:2])"
    if ($version -eq "3.12") { return $python.Source }
  }
  return $null
}

function Need($name, $command, $package) {
  if (Get-Command $command -ErrorAction SilentlyContinue) { Write-Host "$name is here"; return }
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    throw "winget (Windows' own installer) isn't here. Install 'App Installer' from the Microsoft Store, then run this line again."
  }
  Write-Host "Installing $name"
  winget install --id $package --exact --source winget --silent
  $code = $LASTEXITCODE
  Refresh-Path
  if (-not (Get-Command $command -ErrorAction SilentlyContinue)) {
    throw "$name didn't install, or Windows can't find it yet (winget said $code). Close PowerShell, open a new one and run this line again; if it stops here twice, tell Claude."
  }
  Write-Host "$name installed"
}

Next "Checking ffmpeg and deno (yt-dlp needs deno for YouTube)"
Refresh-Path
Need "ffmpeg" "ffmpeg" "Gyan.FFmpeg"
Need "deno" "deno" "DenoLand.Deno"

Next "Checking Python 3.12"
$Python = Find-Python
if (-not $Python) {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    throw "winget (Windows' own installer) isn't here. Install 'App Installer' from the Microsoft Store, then run this line again."
  }
  winget install --id Python.Python.3.12 --exact --source winget --scope user --silent
  $code = $LASTEXITCODE
  Refresh-Path
  $Python = Find-Python
  if (-not $Python) { throw "Python 3.12 didn't install (winget said $code). Run this line again; if it stops here twice, tell Claude." }
}
if (-not $Python) { throw "Python 3.12 didn't install. Run this line again; if it stops here twice, tell Claude." }
Write-Host "Python: $Python"

Next "Making Live Album's own Python (in $Data)"
New-Item -ItemType Directory -Force -Path $App, $Data | Out-Null
$Venv = Join-Path $Data "venv"
if (-not (Test-Path (Join-Path $Venv "Scripts\python.exe"))) { & $Python -m venv $Venv }
$VenvPy = Join-Path $Venv "Scripts\python.exe"
& $VenvPy -m pip install --upgrade --disable-pip-version-check -q pip

Next "Fetching Live Album and its parts (a few minutes the first time)"
Set-Content -Path (Join-Path $App "follow.txt") -Value $Ref -Encoding ascii
Invoke-WebRequest "https://raw.githubusercontent.com/$Repo/$Ref/windows/start.pyw" -OutFile (Join-Path $App "start.pyw") -UseBasicParsing
$env:LIVEALBUM_APP = $App
& $VenvPy (Join-Path $App "start.pyw") --install
if ($LASTEXITCODE -ne 0) { throw "Live Album didn't install. Run this line again; if it stops here twice, tell Claude." }

Next "Fetching the free speech model (about 145 MB, once; it then works offline)"
$Current = (Get-Content (Join-Path $App "current.txt")).Trim()
$env:PYTHONPATH = Join-Path $App "versions\$Current\engine"
& $VenvPy -X utf8 -c @"
from livealbum import words
if not words.available():
    print('The speech model package is missing: shows will be cut without listening to the words')
elif words.downloaded():
    print('Speech model already here')
else:
    from faster_whisper import download_model
    download_model(words.MODEL, cache_dir=str(words.models_dir()))
    print('Speech model ready')
"@
if ($LASTEXITCODE -ne 0) { Write-Host "The speech model didn't download. Live Album still works, and fetches it the first time it's needed." }
Remove-Item Env:PYTHONPATH

Next "Adding Live Album to the Start menu and the desktop"
$Pythonw = Join-Path $Venv "Scripts\pythonw.exe"
$Start = Join-Path $App "start.pyw"
$Icon = Join-Path $App "live-album.ico"
$Shell = New-Object -ComObject WScript.Shell
foreach ($folder in @([Environment]::GetFolderPath("Programs"), [Environment]::GetFolderPath("Desktop"))) {
  $link = $Shell.CreateShortcut((Join-Path $folder "Live Album.lnk"))
  $link.TargetPath = $Pythonw
  $link.Arguments = "`"$Start`""
  $link.WorkingDirectory = $App
  if (Test-Path $Icon) { $link.IconLocation = "$Icon,0" }
  $link.Description = "Turn a concert video into an album"
  $link.Save()
}
# livealbum:// links (App Hub's GO TO APP) open Live Album, for this Windows account only.
$Key = "HKCU:\Software\Classes\livealbum"
New-Item -Path "$Key\shell\open\command" -Force | Out-Null
Set-ItemProperty -Path $Key -Name "(default)" -Value "URL:Live Album"
Set-ItemProperty -Path $Key -Name "URL Protocol" -Value ""
Set-ItemProperty -Path "$Key\shell\open\command" -Name "(default)" -Value "`"$Pythonw`" `"$Start`" `"%1`""

& $VenvPy (Join-Path $App "versions\$Current\windows\check.py")
$Ready = $LASTEXITCODE -eq 0
if ($env:LIVEALBUM_NO_OPEN -ne "1") { Start-Process -FilePath $Pythonw -ArgumentList "`"$Start`"" -WorkingDirectory $App }
if ($Ready) {
  Write-Host "`nLive Album is installed and opening. It's in the Start menu and on the desktop, and it keeps itself up to date." -ForegroundColor Green
} else {
  Write-Host "`nLive Album is installed, but not everything is ready: see the 'Not ready' line above. Run this line again; if it says the same twice, tell Claude." -ForegroundColor Yellow
}
