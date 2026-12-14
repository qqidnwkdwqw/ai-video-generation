# 在项目当前 Python 环境中安装依赖，并创建本地 .env 配置。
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
    Write-Host "已创建 .env，请填写图像 API Key 和视觉 API Key。" -ForegroundColor Yellow
} else {
    Write-Host ".env 已存在，未覆盖现有配置。"
}

Write-Host ""
Write-Host "准备完成。" -ForegroundColor Green
Write-Host "下一步：编辑 .env，然后运行："
Write-Host "  python -m src.app preview --count 25"
