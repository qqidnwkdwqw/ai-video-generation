$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host ""
Write-Host "=== AI Character Studio ===" -ForegroundColor Cyan

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "已创建 .env。网页可以直接启动；人物方案生成和图片生成时才需要配置文本/图像 API Key。" -ForegroundColor Yellow
}

# 清理旧版本遗留的视觉质检 API 配置，不改动文本/图像生成配置。
$obsoleteKeys = @(
    "VISION_API_KEY",
    "VISION_BASE_URL",
    "VISION_MODEL",
    "VISION_CONCURRENCY",
    "AUTO_APPROVE_THRESHOLD"
)
$envPath = Join-Path $PSScriptRoot ".env"
$envLines = [System.IO.File]::ReadAllLines($envPath)
$filteredLines = @(
    $envLines | Where-Object {
        $line = $_.Trim()
        $obsolete = $false
        foreach ($key in $obsoleteKeys) {
            if ($line -match ("^{0}\s*=" -f [regex]::Escape($key))) {
                $obsolete = $true
                break
            }
        }
        -not $obsolete
    }
)
if ($filteredLines.Count -ne $envLines.Count) {
    $utf8NoBom = [System.Text.UTF8Encoding]::new($false)
    [System.IO.File]::WriteAllLines($envPath, [string[]]$filteredLines, $utf8NoBom)
    Write-Host "已移除旧版视觉质检 API 配置；图片审查不再调用 API。" -ForegroundColor Green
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
Write-Host "图片审查由 ChatGPT 等网页版模型完成，不需要视觉 API。"
Write-Host "按 Ctrl+C 停止服务。"

& python -m src.launcher
