$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host ""
Write-Host "=== AI Character Studio ===" -ForegroundColor Cyan

# Create the local environment file when needed.
$envPath = Join-Path $PSScriptRoot ".env"
$envExamplePath = Join-Path $PSScriptRoot ".env.example"

if (-not (Test-Path -LiteralPath $envPath)) {
    if (-not (Test-Path -LiteralPath $envExamplePath)) {
        throw ".env.example was not found."
    }
    Copy-Item -LiteralPath $envExamplePath -Destination $envPath
    Write-Host ".env created. Text and image generation API keys can be added when needed."
}

# Remove obsolete visual-inspection API settings from older .env files.
$obsoleteKeys = @(
    "VISION_API_KEY",
    "VISION_BASE_URL",
    "VISION_MODEL",
    "VISION_CONCURRENCY",
    "AUTO_APPROVE_THRESHOLD"
)

$envLines = [System.IO.File]::ReadAllLines($envPath)
$filteredLines = @(
    $envLines | Where-Object {
        $line = $_.Trim()
        $isObsolete = $false

        foreach ($key in $obsoleteKeys) {
            if ($line -match ("^{0}\s*=" -f [regex]::Escape($key))) {
                $isObsolete = $true
                break
            }
        }

        -not $isObsolete
    }
)

if ($filteredLines.Count -ne $envLines.Count) {
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllLines($envPath, [string[]]$filteredLines, $utf8NoBom)
    Write-Host "Removed obsolete visual-inspection API settings." -ForegroundColor Green
}

# Check required web packages without invoking inline Python code.
& python -m pip show fastapi uvicorn *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Web dependencies are missing. Running setup.ps1..." -ForegroundColor Yellow
    & (Join-Path $PSScriptRoot "setup.ps1")
}

# Start the local web application.
Write-Host ""
Write-Host "Local application: http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "API documentation: http://127.0.0.1:8000/docs"
Write-Host "Image inspection is performed in the ChatGPT/Gemini web interface."
Write-Host "No visual-inspection API key is required."
Write-Host "Press Ctrl+C to stop the server."
Write-Host ""

& python -m src.launcher
