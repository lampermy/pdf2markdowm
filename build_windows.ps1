# PDF2Markdown Windows 打包脚本
# 使用方法: 右键点击 -> 使用 PowerShell 运行

$ErrorActionPreference = "Stop"

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "PDF2Markdown Windows 打包脚本" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# 检查 Python
Write-Host "[1/5] 检查 Python..." -ForegroundColor Yellow
try {
    $pyVersion = python --version 2>&1
    Write-Host "  Python 版本: $pyVersion" -ForegroundColor Green
} catch {
    Write-Host "  [错误] 未找到 Python，请先安装 Python 3.x" -ForegroundColor Red
    Read-Host "按 Enter 键退出"
    exit 1
}

# 安装依赖
Write-Host ""
Write-Host "[2/5] 安装依赖..." -ForegroundColor Yellow
pip install pyinstaller pymupdf Pillow

# 打包
Write-Host ""
Write-Host "[3/5] 开始打包..." -ForegroundColor Yellow
pyinstaller --windowed --onefile --name "PDF2Markdown" --clean pdf2md_gui.py

# 检查结果
Write-Host ""
Write-Host "[4/5] 检查打包结果..." -ForegroundColor Yellow
if (Test-Path "dist\PDF2Markdown.exe") {
    $size = (Get-Item "dist\PDF2Markdown.exe").Length / 1MB
    Write-Host "  [成功] 可执行文件: dist\PDF2Markdown.exe" -ForegroundColor Green
    Write-Host "  文件大小: $([math]::Round($size, 2)) MB" -ForegroundColor Green
} else {
    Write-Host "  [错误] 打包失败，请检查错误信息" -ForegroundColor Red
    Read-Host "按 Enter 键退出"
    exit 1
}

# 清理
Write-Host ""
Write-Host "[5/5] 清理临时文件..." -ForegroundColor Yellow
if (Test-Path build) {
    Remove-Item -Recurse -Force build
}
if (Test-Path PDF2Markdown.spec) {
    Remove-Item -Force PDF2Markdown.spec
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "打包完成！" -ForegroundColor Green
Write-Host "输出文件: dist\PDF2Markdown.exe" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "使用方法:" -ForegroundColor Yellow
Write-Host "  双击 dist\PDF2Markdown.exe 即可运行" -ForegroundColor White
Write-Host ""
Read-Host "按 Enter 键退出"
