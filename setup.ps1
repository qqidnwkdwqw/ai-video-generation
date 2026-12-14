$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host ""
Write-Host "=== AI Video Generation Setup ===" -ForegroundColor Cyan

# Check that Python is available.
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if ($null -eq $pythonCommand) {
    throw "Python was not found. Activate your Conda environment first."
}

# Read Python version from the standard command output.
$pythonVersionOutput = & python --version 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Failed to run python --version."
}
$pythonVersionText = ($pythonVersionOutput | Out-String).Trim()
if ($pythonVersionText -notmatch "^Python\s+(\d+)\.(\d+)") {
    throw "Could not parse Python version: $pythonVersionText"
}

$pythonMajor = [int]$Matches[1]
$pythonMinor = [int]$Matches[2]
if ($pythonMajor -lt 3 -or ($pythonMajor -eq 3 -and $pythonMinor -lt 10)) {
    throw "Python 3.10 or newer is required. Current version: $pythonVersionText"
}

Write-Host "Python version: $pythonVersionText" -ForegroundColor Green

# Install project dependencies.
Write-Host "Installing project dependencies..."
& python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    throw "Dependency installation failed. Check your network and Python environment."
}

# Create .env only when it does not already exist.
if (-not (Test-Path -LiteralPath ".env")) {
    if (-not (Test-Path -LiteralPath ".env.example")) {
        throw ".env.example was not found."
    }
    Copy-Item -LiteralPath ".env.example" -Destination ".env"
    Write-Host ".env created." -ForegroundColor Green
}
else {
    Write-Host ".env already exists. Existing settings were preserved."
}

Write-Host ""
Write-Host "Setup completed successfully." -ForegroundColor Green
Write-Host "Run .\start.ps1 to launch the application."
Write-Host "Text and image generation require their respective API keys."
Write-Host "Image inspection does not require an API key."
