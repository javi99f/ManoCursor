[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$assetDirectory = Join-Path $projectRoot "assets"
$target = Join-Path $assetDirectory "hand_landmarker.task"
$temporary = Join-Path $assetDirectory "hand_landmarker.download"
$expectedSha256 = "FBC2A30080C3C557093B5DDFC334698132EB341044CCEE322CCF8BCF3607CDE1"
$modelUrl = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"

New-Item -ItemType Directory -Path $assetDirectory -Force | Out-Null

if (Test-Path -LiteralPath $target) {
    $existingHash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
    if ($existingHash -eq $expectedSha256) {
        Write-Host "El modelo Hand Landmarker ya está verificado."
        exit 0
    }
}
try {
    Invoke-WebRequest -UseBasicParsing -Uri $modelUrl -OutFile $temporary
    $downloadedHash = (Get-FileHash -LiteralPath $temporary -Algorithm SHA256).Hash
    if ($downloadedHash -ne $expectedSha256) {
        throw "El modelo descargado no coincide con el SHA-256 esperado."
    }
    Move-Item -LiteralPath $temporary -Destination $target -Force
    Write-Host "Modelo Hand Landmarker descargado y verificado."
}
finally {
    if (Test-Path -LiteralPath $temporary) {
        Remove-Item -LiteralPath $temporary -Force
    }
}
