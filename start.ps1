$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host ""
Write-Host "=== AI Character Studio ===" -ForegroundColor Cyan

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "已创建 .env。请先填写 API Key，再重新运行 start.ps1。" -ForegroundColor Yellow
    exit 1
}

& python -c "import fastapi, uvicorn"
if ($LASTEXITCODE -ne 0) {
    Write-Host "检测到 Web 依赖缺失，正在运行环境安装..." -ForegroundColor Yellow
    & .\setup.ps1
    if ($LASTEXITCODE -ne 0) {
        throw "环境准备失败。"
    }
}

Write-Host "本地服务地址：http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "API 文档：http://127.0.0.1:8000/docs"
Write-Host "按 Ctrl+C 停止服务。"

Start-Process "http://127.0.0.1:8000"
& python -m uvicorn src.web_app:app --host 127.0.0.1 --port 8000
