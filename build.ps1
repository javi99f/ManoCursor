[CmdletBinding()]
param(
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"

Push-Location $projectRoot
try {
    if (-not (Test-Path -LiteralPath $python)) {
        python -m venv .venv
    }
    if (-not $SkipInstall) {
        & $python -m pip install --disable-pip-version-check -r requirements-dev.txt
        & $python -m pip install --disable-pip-version-check -e . --no-deps
    }

    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\download_model.ps1
    & $python .\tools\generate_icon.py
    & $python .\tools\check_version.py
    & $python -m pytest
    & $python -m PyInstaller --noconfirm --clean .\ManoCursor.spec

    $bundle = Join-Path $projectRoot "dist\ManoCursor"
    $executable = Join-Path $bundle "ManoCursor.exe"
    if (-not (Test-Path -LiteralPath $executable)) {
        throw "PyInstaller no creó dist\ManoCursor\ManoCursor.exe"
    }

    $smokeLog = Join-Path $projectRoot "dist\smoke-test.log"
    if (Test-Path -LiteralPath $smokeLog) {
        Remove-Item -LiteralPath $smokeLog -Force
    }
    $smoke = Start-Process -FilePath $executable -ArgumentList @("--smoke-test", "--smoke-log", $smokeLog) -WindowStyle Hidden -PassThru
    if (-not $smoke.WaitForExit(60000)) {
        $smokeProcesses = Get-CimInstance Win32_Process | Where-Object {
            $_.Name -eq "ManoCursor.exe" -and
            $_.ExecutablePath -eq $executable -and
            $_.CommandLine -like "*--smoke-test*"
        }
        $smokeProcesses | ForEach-Object {
            Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        }
        $lastStage = if (Test-Path -LiteralPath $smokeLog) {
            (Get-Content -LiteralPath $smokeLog -Tail 1)
        } else {
            "sin registro"
        }
        throw "El ejecutable agotó 60 segundos en la etapa: $lastStage"
    }
    if ($smoke.ExitCode -ne 0) {
        throw "El ejecutable no superó la prueba interna (código $($smoke.ExitCode))."
    }

    $archive = Join-Path $projectRoot "dist\ManoCursor-Windows-x64.zip"
    if (Test-Path -LiteralPath $archive) {
        Remove-Item -LiteralPath $archive -Force
    }
    Compress-Archive -LiteralPath $bundle -DestinationPath $archive -CompressionLevel Optimal
    $hash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  ManoCursor-Windows-x64.zip" | Set-Content -LiteralPath .\dist\SHA256SUMS.txt -Encoding ascii

    $version = (& $python -c "from manocursor import __version__; print(__version__)").Trim()
    $manifest = [ordered]@{
        version = $version
        publishedAt = (Get-Date).ToUniversalTime().ToString("o")
        repository = "https://github.com/javi99f/ManoCursor"
        release = "https://github.com/javi99f/ManoCursor/releases/tag/v$version"
        download = "https://github.com/javi99f/ManoCursor/releases/download/v$version/ManoCursor-Windows-x64.zip"
        sha256 = $hash
    }
    $manifest | ConvertTo-Json | Set-Content -LiteralPath .\dist\latest.json -Encoding utf8
    Write-Host "Compilación verificada: dist\ManoCursor\ManoCursor.exe"
    Write-Host "Paquete: dist\ManoCursor-Windows-x64.zip"
    Write-Host "SHA-256: $hash"
}
finally {
    Pop-Location
}
