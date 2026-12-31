param(
    [int]$Port = 4416
)

$ErrorActionPreference = "Stop"

# Start the bgutil PO Token Provider as a background process.
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$serverDir = Join-Path $root ".runtime\bgutil-ytdlp-pot-provider\server"
$entrypoint = Join-Path $serverDir "build\main.js"
$logDir = Join-Path $root "runtime-logs"

if (-not (Test-Path $entrypoint)) {
    throw "Provider is not built. Run scripts\setup_pot_provider.ps1 first."
}

if (-not (Test-Path $logDir)) {
    New-Item -ItemType Directory -Path $logDir | Out-Null
}

$providerUrls = @("http://127.0.0.1:$Port", "http://[::1]:$Port")
foreach ($url in $providerUrls) {
    try {
        Invoke-WebRequest -UseBasicParsing $url -TimeoutSec 1 | Out-Null
        Write-Host "bgutil PO Token Provider is already reachable at $url"
        exit 0
    } catch {
        if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -lt 500) {
            Write-Host "bgutil PO Token Provider is already reachable at $url"
            exit 0
        }
    }
}

$nodePath = (Get-Command node).Source
Start-Process -FilePath $nodePath `
    -ArgumentList 'build/main.js', '--port', "$Port" `
    -WorkingDirectory $serverDir `
    -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $logDir "bgutil-provider.out.log") `
    -RedirectStandardError (Join-Path $logDir "bgutil-provider.err.log")

Start-Sleep -Seconds 3
Write-Host "bgutil PO Token Provider started on port $Port"


