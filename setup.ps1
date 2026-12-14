$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host ""
Write-Host "=== AI Video Generation 环境准备 ===" -ForegroundColor Cyan

$pythonVersionText = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($LASTEXITCODE -ne 0) {
    throw "没有找到可用的 Python。请先安装 Python 3.11，或激活 Conda 环境后重试。"
}

$pythonVersion = [version]$pythonVersionText
if ($pythonVersion -lt [version]"3.10") {
    throw "当前 Python 版本为 $pythonVersionText，项目要求 Python 3.10 或更新版本，建议使用 3.11。"
}

Write-Host "当前 Python：$pythonVersionText"
Write-Host "正在安装项目依赖..."
& python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    throw "依赖安装失败，请检查网络和 Python 环境。"
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "已创建 .env。只有人物方案生成和图片生成需要配置文本/图像 API Key；图片审查不需要视觉 API。" -ForegroundColor Yellow
} else {
    Write-Host ".env 已存在，未覆盖现有配置。"
}

Write-Host ""
Write-Host "准备完成。可以先运行 .\start.ps1 打开网站。"
Write-Host "如需生成人物方案或图片，再填写 .env 中的 TEXT_API_KEY / IMAGE_API_KEY。"
Write-Host "图片检查由 ChatGPT 等网页版模型按 SPEC.md 完成，不需要 VISION_API_KEY。"
