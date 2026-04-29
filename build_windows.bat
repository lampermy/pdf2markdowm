@echo off
chcp 65001 >nul
echo ==========================================
echo PDF2Markdown Windows 打包脚本
echo ==========================================
echo.

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.x
    pause
    exit /b 1
)

REM 检查 pip
pip --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 pip，请检查 Python 安装
    pause
    exit /b 1
)

echo [1/4] 安装依赖...
pip install pyinstaller pymupdf

echo.
echo [2/4] 开始打包...
pyinstaller --windowed --onefile --name "PDF2Markdown" ^
    --add-data "%LOCALAPPDATA%\Programs\Python\Python3xx\Lib\site-packages\fitz;fitz" ^
    pdf2md_gui.py

echo.
echo [3/4] 打包完成！
if exist "dist\PDF2Markdown.exe" (
    echo [成功] 可执行文件: dist\PDF2Markdown.exe
) else (
    echo [错误] 打包失败，请检查错误信息
)

echo.
echo [4/4] 清理临时文件...
if exist build rmdir /s /q build

echo.
echo ==========================================
echo 打包完成！
echo 输出文件: dist\PDF2Markdown.exe
echo ==========================================
pause
