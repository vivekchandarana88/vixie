# Builds vixie and its installer:  .\build.ps1
# -Step App or -Step Installer does one half, so that vixie.exe can be signed in between.
# Needs Python 3.11 with requirements.txt installed (a .venv here is used when present) and Inno Setup 6 or 7.
param([ValidateSet('All', 'App', 'Installer')] [string] $Step = 'All')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$python = if (Test-Path .venv\Scripts\python.exe) { '.venv\Scripts\python.exe' } else { 'python' }
$version = & $python -c "import vixie_update; print(vixie_update.APP_VERSION)"
if ($LASTEXITCODE -or -not $version) { throw 'Could not read the version from vixie_update.py' }
Write-Host "Building vixie $version"

if ($Step -ne 'Installer') {
    & $python -m PyInstaller vixie.spec --noconfirm --distpath release --workpath build\pyinstaller
    if ($LASTEXITCODE) { throw 'PyInstaller failed' }
    if ($Step -eq 'App') { exit 0 }
}

$iscc = @(
    (Get-Command iscc -ErrorAction SilentlyContinue).Source
    foreach ($root in "$env:LOCALAPPDATA\Programs", $env:ProgramFiles, ${env:ProgramFiles(x86)}) {
        foreach ($n in 7, 6) { "$root\Inno Setup $n\ISCC.exe" }
    }
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $iscc) { throw 'Inno Setup was not found: https://jrsoftware.org/isdl.php' }
& $iscc /Qp "/DAppVer=$version" vixie.iss
if ($LASTEXITCODE) { throw 'Inno Setup failed' }

$setup = "installer\vixie_Setup_$version.exe"
$sha = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
Write-Host "Ready: $setup"
Write-Host "SHA-256: $sha"
