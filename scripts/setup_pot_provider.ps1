$ErrorActionPreference = "Stop"

# Install and build the bgutil PO Token Provider used by yt-dlp.
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$providerDir = Join-Path $root ".runtime\bgutil-ytdlp-pot-provider"
$serverDir = Join-Path $providerDir "server"

if (-not (Test-Path $providerDir)) {
    git clone --single-branch --branch 1.3.1 `
        https://github.com/Brainicism/bgutil-ytdlp-pot-provider.git `
        $providerDir
}

Push-Location $serverDir
try {
    npm ci
    npx tsc
} finally {
    Pop-Location
}

Write-Host "bgutil PO Token Provider is ready at $serverDir"
