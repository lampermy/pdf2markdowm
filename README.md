# PDF2Markdown

一个简洁的 PDF 转 Markdown 工具，支持图片提取和实时进度显示。

## 功能特性

- ✅ PDF 转 Markdown 转换
- ✅ 支持图片提取（独立文件或 base64 内嵌）
- ✅ 实时进度显示（当前页/总页数）
- ✅ 简洁 GUI 界面
- ✅ 跨平台支持（macOS / Windows）

## 下载

### macOS
- 下载 `PDF2Markdown.app` 或 `PDF2Markdown`
- 双击运行（首次运行可能需要右键打开）

### Windows
1. 下载源代码
2. 运行 `build_windows.bat` 或 `build_windows.ps1`
3. 打包完成后运行 `dist\PDF2Markdown.exe`

## 使用方法

1. 选择 PDF 文件
2. 选择保存位置
3. 勾选需要的选项（图片内嵌等）
4. 点击"开始转换"
5. 等待进度完成

## 系统要求

| 平台 | 要求 |
|------|------|
| macOS | macOS 11+ (Big Sur 或更新) |
| Windows | Windows 10/11 |

## 开发

### 依赖
- Python 3.8+
- PyMuPDF (fitz)
- tkinter

### 运行源码
```bash
pip install pymupdf
python pdf2md_gui.py
```

## 打包

### macOS
```bash
pyinstaller --windowed --onefile --name "PDF2Markdown" pdf2md_gui.py
```

### Windows
```bash
pyinstaller --windowed --onefile --name "PDF2Markdown" pdf2md_gui.py
```

## 更新日志

### v4.0 (2026-04-30)
- 彻底修复行内空格问题
- 优化段落合并逻辑
- 收紧标题判断条件
- 添加后处理清洗
- 支持 macOS / Windows 双平台打包

## License

MIT
