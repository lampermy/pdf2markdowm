#!/usr/bin/env python3
"""
PDF → Markdown Converter v4 (彻底修复换行+空格问题)
简洁 GUI，支持进度显示 | macOS / Windows / Linux
图片导出为独立文件，Markdown 中引用路径

v4 修复重点：
1. span 文本直接拼接（不再用空格 join）→ 根除行内多余空格
2. 行合并时 strip 每行 + 单空格连接 → 根除双重空格
3. 大字号标题判断收紧 → 排除纯数字/年份/短文本被误判
4. 自适应段落合并阈值 → 根治每行断段问题
"""

import sys
import os
import re
import base64

# ── GUI ──────────────────────────────────────────────────────────────────────
try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
except ImportError:
    print("❌ tkinter 不可用")
    sys.exit(1)

# ── PDF 解析 ────────────────────────────────────────────────────────────────
try:
    import fitz  # PyMuPDF
except ImportError:
    print("❌ 请安装 PyMuPDF: pip install pymupdf")
    sys.exit(1)


# ── 正则：检测章节标题（必须以这些开头才算标题） ──────────────────────────
HEADING_PATTERNS = [
    re.compile(r'^[第一二三四五六七八九十\d]+\s*[章节部分篇]'),
    re.compile(r'^\d+(\.\d+)+\s'),
    re.compile(r'^[（(]\d+[）)]\s'),
]

# ── 应过滤的装饰性关键词 ────────────────────────────────────────────────────
DECORATIVE_KEYWORDS = frozenset(
    '财务报表分析 财务 报表分析 务报 表分析 财 '
    '国家会计学院 国立 学院 会计硕士 MPAcc '
    '版权 声明 前言 序 跋 后记 编写 说明 参考文献 思考题'
    .split()
)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PDF → Markdown")
        self.geometry("540x280")
        self.resizable(False, False)
        self._build_ui()
        self.pdf_path = None
        self.out_path = None

    # ── UI 构建 ──────────────────────────────────────────────────────────────
    def _build_ui(self):
        frm = ttk.Frame(self, padding=20)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text="PDF 文件：").grid(row=0, column=0, sticky="w", pady=6)
        self.path_var = tk.StringVar(value="（未选择）")
        ttk.Label(frm, textvariable=self.path_var, foreground="#555")\
            .grid(row=0, column=1, sticky="w", padx=8, pady=6)
        ttk.Button(frm, text="选择文件", command=self._pick_file)\
            .grid(row=0, column=2, pady=6)

        ttk.Label(frm, text="保存位置：").grid(row=1, column=0, sticky="w", pady=6)
        self.out_var = tk.StringVar(value="（未选择）")
        ttk.Label(frm, textvariable=self.out_var, foreground="#555")\
            .grid(row=1, column=1, sticky="w", padx=8, pady=6)
        ttk.Button(frm, text="选择保存位置", command=self._pick_out)\
            .grid(row=1, column=2, pady=6)

        self.embed_img = tk.BooleanVar(value=False)
        ttk.Checkbutton(frm, text="内嵌图片 base64（文件会很大，建议关闭）",
                        variable=self.embed_img).grid(
                            row=2, column=0, columnspan=3, sticky="w", pady=4)

        ttk.Label(frm, text="转换进度：").grid(row=3, column=0, sticky="w", pady=6)
        self.pbar = ttk.Progressbar(frm, length=300, mode="determinate")
        self.pbar.grid(row=3, column=1, columnspan=2, sticky="ew", padx=8, pady=6)
        self.pbar["maximum"] = 100

        self.page_label = ttk.Label(frm, text="", foreground="#888",
                                    font=("Courier", 10))
        self.page_label.grid(row=4, column=1, columnspan=2, sticky="w", padx=8)

        self.status_var = tk.StringVar(value="就绪")
        status_bar = ttk.Label(self, textvariable=self.status_var,
                              relief="sunken", anchor="w", padding=(8, 4))
        status_bar.pack(side="bottom", fill="x")

        btn_frame = ttk.Frame(frm)
        btn_frame.grid(row=5, column=0, columnspan=3, pady=(10, 0))
        self.start_btn = ttk.Button(btn_frame, text="开始转换",
                                    command=self._convert)
        self.start_btn.pack()

        frm.columnconfigure(1, weight=1)

    # ── 文件选择 ─────────────────────────────────────────────────────────────
    def _pick_file(self):
        p = filedialog.askopenfilename(
            title="选择 PDF 文件",
            filetypes=[("PDF 文件", "*.pdf"), ("所有文件", "*.*")]
        )
        if p:
            self.pdf_path = p
            self.path_var.set(os.path.basename(p))
            base = os.path.splitext(p)[0]
            self.out_path = base + ".md"
            self.out_var.set(os.path.basename(self.out_path))

    def _pick_out(self):
        p = filedialog.asksaveasfilename(
            title="保存 Markdown 文件",
            defaultextension=".md",
            filetypes=[("Markdown 文件", "*.md")]
        )
        if p:
            self.out_path = p
            self.out_var.set(os.path.basename(p))

    # ════════════════════════════════════════════════════════════════════════
    # v4 核心：提取单行文本 — 直接拼接 span，不插入额外空格
    # ════════════════════════════════════════════════════════════════════════
    @staticmethod
    def _extract_line_text(spans) -> str:
        """直接拼接所有 span 的 text，不额外加空格。PDF span 之间本就有间距。"""
        parts = []
        for s in spans:
            if isinstance(s, dict):
                parts.append(str(s.get("text", "")))
            else:
                parts.append(str(s))
        return "".join(parts).strip()

    # ── 辅助：严格章节标题匹配 ─────────────────────────────────────────────
    @staticmethod
    def _is_strict_heading(text: str) -> bool:
        t = text.strip()
        for pat in HEADING_PATTERNS:
            if pat.match(t):
                return True
        return False

    # ── 辅助：标题级别推断 ─────────────────────────────────────────────────
    @staticmethod
    def _heading_level(text: str) -> int:
        t = text.strip()
        if re.match(r'^[第][一二三四五六七八九十\d]+\s*部分', t):
            return 1
        if re.match(r'^[第][一二三四五六七八九十\d]+\s*章', t):
            return 2
        if re.match(r'^\d+\.\d+', t):
            return 3
        if re.match(r'^[（(]\d+[）)]', t):
            return 4
        return 3

    # ── 辅助：过滤装饰行/页码 ──────────────────────────────────────────────
    @staticmethod
    def _should_filter_line(text: str) -> bool:
        t = text.strip()
        if not t:
            return True
        if re.fullmatch(r'[⋯⋯⋯⋯⋯⋯⋯⋯⋯\-—―]{2,}', t):
            return True
        if re.fullmatch(r'[\-—―\s]+', t):
            return True
        if re.fullmatch(r'[－\-—]\s*\d+', t):
            return True
        if re.fullmatch(r'\d{1,4}', t):
            return True
        if re.match(r'^[（(]\d+[）)]$', t):
            return True
        if t in DECORATIVE_KEYWORDS:
            return True
        return False

    # ════════════════════════════════════════════════════════════════════════
    # 核心提取逻辑 — v4 彻底重写
    #
    # 三大修复：
    #   1. _extract_line_text 直接拼接 span（无额外空格）
    #   2. 行合并时每行 strip + 单空格连接
    #   3. 大字号标题排除纯数字/年份/短文本
    # ════════════════════════════════════════════════════════════════════════
    def _extract_page_text(self, page):
        blocks = page.get_text("dict")["blocks"]

        # 收集所有行：(y, x0, fsize, text, width)
        lines_info = []
        page_font_sizes = set()

        for block in blocks:
            if block["type"] != 0:
                continue
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                line_text = self._extract_line_text(spans)
                if not line_text:
                    continue
                bbox = line.get("bbox", [0, 0, 0, 0])
                x0 = bbox[0]
                y = bbox[1]
                w = bbox[2] - bbox[0]

                fsize = 0
                if spans and isinstance(spans[0], dict):
                    fsize = spans[0].get("size", 0)
                    page_font_sizes.add(round(fsize, 1))

                lines_info.append((y, x0, fsize, line_text, w))

        if not lines_info:
            return ""

        lines_info.sort(key=lambda li: li[0])

        # ── 第一遍：过滤装饰行/页码 ────────────────────────────────────────
        lines_info = [
            (y, x0, fs, lt, w)
            for y, x0, fs, lt, w in lines_info
            if not self._should_filter_line(lt)
        ]

        if not lines_info:
            return ""

        # ── 统计本页的行间距分布（自适应阈值） ──────────────────────────────
        gaps = []
        for i in range(1, len(lines_info)):
            gaps.append(lines_info[i][0] - lines_info[i - 1][0])

        if gaps:
            median_gap = sorted(gaps)[len(gaps) // 2]
            para_gap_threshold = max(median_gap * 2.5, 35.0)
        else:
            median_gap = 16.0
            para_gap_threshold = 40.0

        # ── 判断是否目录页 ─────────────────────────────────────────────────
        x_positions = sorted(set(li[1] for li in lines_info))
        page_sample = " ".join(li[3] for li in lines_info[:min(20, len(lines_info))])
        has_toc_keyword = any(kw in page_sample for kw in ("目 录", "目录", "Contents"))
        is_toc = (
            has_toc_keyword and
            len(x_positions) >= 3 and
            len(lines_info) >= 8 and
            sum(1 for i in range(1, len(x_positions))
                if 8 <= abs(x_positions[i] - x_positions[i - 1]) <= 25) >= 2
        )

        # ── 字号阈值 ────────────────────────────────────────────────────────
        all_sizes = sorted(page_font_sizes)
        if len(all_sizes) >= 3:
            heading_threshold = (all_sizes[-1] + all_sizes[-2]) / 2
        elif len(all_sizes) >= 2:
            heading_threshold = max(all_sizes) - 0.5
        else:
            heading_threshold = all_sizes[0] + 1.0 if all_sizes else 10.5

        # ═══════════════════════════════════════════════════════════════════
        # 智能段落合并引擎 v5 — 基于文本特征判断段落边界
        # ═══════════════════════════════════════════════════════════════════
        
        # 段落起始特征正则（只有匹配这些才分段）
        PARA_START_PATTERNS = [
            re.compile(r'^[瞯•·◆◇○●▪▫■□]'),  # 项目符号
            re.compile(r'^[１２３４５６７８９０一二三四五六七八九十百]+[、．.]'),  # 中文编号
            re.compile(r'^\([\d一二三四五六七八九十]+\)'),  # （一）（1）
            re.compile(r'^[（(][\d一二三四五六七八九十]+[）)]'),  # （1）(一)
            re.compile(r'^\d+[、．.\s]'),  # 1. 1、
            re.compile(r'^[第][一二三四五六七八九十\d]+[章节部分篇]'),  # 第一章
            re.compile(r'^\d+\.\d+'),  # 2.1
        ]
        
        # 段落内编号特征（前面有句末标点+空格）
        PARA_INLINE_PATTERNS = [
            re.compile(r'[。！？.!?；;]\s+[１２３４５６７８９０一二三四五六七八九十百]+[、．.畅]'),  # 。２畅
            re.compile(r'[。！？.!?；;]\s+\([\d一二三四五六七八九十]+\)'),  # 。（1）
            re.compile(r'[。！？.!?；;]\s+[（(][\d一二三四五六七八九十]+[）)]'),  # 。（一）
        ]
        
        def is_para_start(text):
            """判断文本是否是新段落的开头（只有这些特征才分段）"""
            t = text.strip()
            for pat in PARA_START_PATTERNS:
                if pat.match(t):
                    return True
            return False
        
        def has_inline_para_marker(text):
            """判断文本内部是否有段落标记（如 。２畅）"""
            for pat in PARA_INLINE_PATTERNS:
                if pat.search(text):
                    return True
            return False
        
        paragraphs = []
        cur_lines = []
        cur_x0 = None
        cur_max_fs = 0
        is_cur_heading = False

        def flush():
            nonlocal cur_lines, is_cur_heading, cur_x0, cur_max_fs
            if not cur_lines:
                return
            # v5 关键修复：每行先 strip，再用单空格连接
            raw = " ".join(line.strip() for line in cur_lines)
            # 压缩内部多余空格
            text = re.sub(r'[ \u3000\t]+', ' ', raw).strip()
            if not text:
                cur_lines = []
                return

            # 章节标题前缀匹配
            if self._is_strict_heading(text):
                level = self._heading_level(text)
                prefix = "#" * level
                result = f"{prefix} {text}"
                if paragraphs and paragraphs[-1] == result:
                    cur_lines = []
                    return
                paragraphs.append(result)
                cur_lines = []
                return

            # v5 修复：大字号标题收紧条件
            if (is_cur_heading
                    and cur_max_fs > heading_threshold + 1.0
                    and len(text) >= 6
                    and not re.fullmatch(r'[\d\s（）()\-\u2014\u2013\u4e00\u9192]+', text)):
                paragraphs.append(f"### {text}")
                cur_lines = []
                return

            # 目录缩进
            if is_toc and cur_x0 and cur_x0 > 75:
                indent = int((cur_x0 - 72) / 10)
                indent = max(1, min(indent, 4))
                paragraphs.append("  " * indent + "- " + text)
                cur_lines = []
                return

            # 检查段落内部是否有编号标记（如 。２畅），需要拆分
            if has_inline_para_marker(text):
                # 按段落标记拆分
                parts = re.split(r'(?<=[。！？.!?；;])\s+(?=[１２３４５６７８９０一二三四五六七八九十百]+[、．.畅]|\([\d一二三四五六七八九十]+\)|[（(][\d一二三四五六七八九十]+[）)])', text)
                for part in parts:
                    part = part.strip()
                    if part:
                        paragraphs.append(part)
            else:
                # 普通段落
                paragraphs.append(text)
            cur_lines = []

        for i, (y, x0, fsize, ltext, w) in enumerate(lines_info):
            line_is_heading = self._is_strict_heading(ltext)
            line_is_large = (fsize > heading_threshold and fsize > 0)
            line_is_para_start = is_para_start(ltext)
            
            if i == 0:
                # 第一行
                cur_lines = [ltext]
                cur_x0 = x0
                cur_max_fs = fsize
                is_cur_heading = line_is_heading or line_is_large
            else:
                # ① 明确章节标题 或 显著大字号 → 强制分段
                if line_is_heading or line_is_large:
                    flush()
                    cur_lines = [ltext]
                    cur_x0 = x0
                    is_cur_heading = True
                    cur_max_fs = fsize
                
                # ② 当前行是新段落开头（项目符号/编号）→ 分段
                elif line_is_para_start:
                    flush()
                    cur_lines = [ltext]
                    cur_x0 = x0
                    is_cur_heading = False
                    cur_max_fs = fsize
                
                # ③ 上一行是标题 → 当前行新起段落
                elif is_cur_heading:
                    flush()
                    cur_lines = [ltext]
                    cur_x0 = x0
                    is_cur_heading = line_is_heading or line_is_large
                    cur_max_fs = fsize
                
                # ④ 目录页：每行独立
                elif is_toc:
                    flush()
                    cur_lines = [ltext]
                    cur_x0 = x0
                    is_cur_heading = line_is_heading
                    cur_max_fs = fsize
                
                # ⑤ 其他所有情况 → 合并到当前段落
                else:
                    cur_lines.append(ltext)
                    if fsize > cur_max_fs:
                        cur_max_fs = fsize

        # flush 最后一段
        flush()

        return "\n\n".join(paragraphs)

    # ════════════════════════════════════════════════════════════════════════
    # 格式清洗（后处理）— 修复换行和空格问题
    # ════════════════════════════════════════════════════════════════════════
    def _clean_markdown(self, text: str) -> str:
        """
        后处理清洗 Markdown 文本，修复：
        1. 多余空格（行内连续空格、行尾空格）
        2. 段落内断行合并（同一 \n\n 块内的行合并）
        3. 误判标题（如 (1970) 被误判为 #### 标题）
        """
        # Step 1: 按 \n\n 分割成段落块（保留原始结构）
        blocks = text.split('\n\n')
        cleaned_blocks = []
        
        for block in blocks:
            if not block.strip():
                continue
            
            # Step 2: 处理每个段落块内的行
            lines = block.split('\n')
            block_lines = []
            
            for line in lines:
                # 行尾空格去除
                line = line.rstrip()
                if not line:
                    continue
                # 行内多余空格压缩
                if not line.startswith('```'):
                    line = re.sub(r'[ \u3000\t]+', ' ', line)
                # 修复误判标题：(1970) 这类年份被误判为 #### 标题
                if re.match(r'^#{2,4}\s*[（(]\d+[）)]\s*$', line.strip()):
                    line = re.sub(r'^#{2,4}\s*', '', line)
                block_lines.append(line)
            
            # Step 3: 合并段落内的断行
            #    规则：标题/列表/代码块/图片单独成行，其他行合并
            merged = []
            for line in block_lines:
                is_special = (
                    line.startswith('#') or
                    line.startswith('-') or
                    line.startswith('*') and not line.startswith('**') or
                    line.startswith('>') or
                    line.startswith('```') or
                    line.startswith('![')
                )
                if is_special:
                    merged.append(line)  # 特殊行独立
                elif merged and not merged[-1].startswith('#') and not merged[-1].startswith('-') and not merged[-1].startswith('>') and not merged[-1].startswith('```') and not merged[-1].startswith('!['):
                    # 合并到前一行（普通文本）
                    merged[-1] = merged[-1] + ' ' + line
                else:
                    merged.append(line)
            
            if merged:
                cleaned_blocks.append('\n'.join(merged))
        
        # Step 4: 用双换行连接所有段落块
        result = '\n\n'.join(cleaned_blocks)
        
        # Step 5: 最终清洗 — 修复特殊字符和格式
        # 5.1 替换 PDF 特殊字符 "畅" 为 "."
        result = result.replace('畅', '.')
        # 5.2 替换全角数字编号 "１." → "1." 等
        result = result.replace('１', '1').replace('２', '2').replace('３', '3')
        result = result.replace('４', '4').replace('５', '5').replace('６', '6')
        result = result.replace('７', '7').replace('８', '8').replace('９', '9').replace('０', '0')
        # 5.3 压缩因替换产生的多余空格
        result = re.sub(r'[ ]{2,}', ' ', result)
        # 5.4 修复行尾空格
        result = re.sub(r' +\n', '\n', result)
        # 5.5 修复中文字符之间的空格："会 计 研 究" → "会计研究"
        # 但保留标题/编号后的空格："1. 报表" → 保留，"报 表" → 合并
        result = re.sub(r'([\u4e00-\u9fa5])\s+(?=[\u4e00-\u9fa5])', r'\1', result)
        # 5.6 修复数字编号后无空格："1.报表" → "1. 报表"
        result = re.sub(r'(\d+\.)([\u4e00-\u9fa5])', r'\1 \2', result)
        # 5.7 修复标题后无空格："## 第一章财务报表" → "## 第一章 财务报表"
        result = re.sub(r'(#{1,6}\s*第[一二三四五六七八九十\d]+[章节部分篇])([\u4e00-\u9fa5])', r'\1 \2', result)
        
        return result

    # ── 核心转换逻辑 ──────────────────────────────────────────────────────────
    def _convert(self):
        if not self.pdf_path or not self.out_path:
            messagebox.showwarning("提示", "请先选择 PDF 文件和保存位置")
            return

        self.start_btn["state"] = "disabled"
        self.status_var.set("正在打开 PDF...")
        self.pbar["value"] = 0
        self.page_label.configure(text="")
        self.update_idletasks()

        try:
            doc = fitz.open(self.pdf_path)
            page_count = len(doc)
            embed = self.embed_img.get()
            pages_text = []
            img_counter = 0

            out_dir = os.path.dirname(os.path.abspath(self.out_path))
            out_base = os.path.splitext(os.path.basename(self.out_path))[0]
            img_dir = os.path.join(out_dir, f"{out_base}_images")
            os.makedirs(img_dir, exist_ok=True)

            for i in range(page_count):
                page_num = i + 1
                page = doc[i]

                text = self._extract_page_text(page)

                # 提取图片（处理旋转）
                img_parts = []
                image_list = page.get_images(full=True)
                rotation = page.rotation or 0

                for img_idx, img_info in enumerate(image_list):
                    try:
                        xref = img_info[0]
                        pix = fitz.Pixmap(doc, xref)

                        if pix.width < 16 or pix.height < 16:
                            pix = None
                            continue

                        if pix.n >= 5:
                            pix = fitz.Pixmap(fitz.csRGB, pix)

                        if rotation != 0:
                            import io
                            img_data = pix.tobytes("png")
                            pix = None
                            try:
                                from PIL import Image
                                pil_img = Image.open(io.BytesIO(img_data))
                                pil_img = pil_img.rotate(-rotation, expand=True)
                                buf = io.BytesIO()
                                pil_img.save(buf, format="PNG")
                                img_data = buf.getvalue()
                            except Exception:
                                pass
                        else:
                            img_data = pix.tobytes("png")
                            pix = None

                        img_counter += 1
                        img_name = f"p{page_num}_{img_counter}.png"
                        img_path = os.path.join(img_dir, img_name)

                        if embed:
                            b64 = base64.b64encode(img_data).decode()
                            md_img = (
                                f"\n\n![图片{img_counter}]"
                                f"(data:image/png;base64,{b64})\n\n"
                            )
                        else:
                            with open(img_path, "wb") as imgf:
                                imgf.write(img_data)
                            rel_path = os.path.relpath(img_path, out_dir)
                            md_img = f"\n\n![图片{img_counter}]({rel_path})\n\n"

                        img_parts.append(md_img)
                    except Exception:
                        continue

                page_md = text
                if img_parts:
                    page_md += "\n\n" + "\n".join(img_parts)
                pages_text.append(page_md)

                pct = int(page_num / page_count * 100)
                self.pbar["value"] = pct
                self.page_label.configure(
                    text=f"第 {page_num} 页 / 共 {page_count} 页"
                )
                self.status_var.set(
                    f"正在处理第 {page_num}/{page_count} 页..."
                )
                self.update_idletasks()

            doc.close()

            full_text = "\n".join(pages_text)
            
            # ═══════════════════════════════════════════════════════════════
            # 格式清洗（后处理）— 修复换行和空格问题
            # ═══════════════════════════════════════════════════════════════
            self.status_var.set("正在格式清洗...")
            self.update_idletasks()
            full_text = self._clean_markdown(full_text)
            
            self.status_var.set("正在写入文件...")
            self.update_idletasks()

            with open(self.out_path, "w", encoding="utf-8") as f:
                f.write(full_text)

            self.pbar["value"] = 100
            summary = f"共 {page_count} 页"
            if img_counter > 0:
                summary += f"，{img_counter} 张图片"
            if not embed and img_counter > 0:
                summary += f"\n图片目录: {img_dir}"
            self.status_var.set(f"✅ 转换完成！({summary})")
            self.page_label.configure(text=f"已保存 → {self.out_path}")
            messagebox.showinfo("完成",
                                f"转换成功！\n{summary}\n→ {self.out_path}")

        except Exception as e:
            import traceback
            detail = traceback.format_exc()
            self.status_var.set(f"❌ 错误: {e}")
            messagebox.showerror("错误", f"{e}\n\n{detail}")

        finally:
            self.start_btn["state"] = "normal"


if __name__ == "__main__":
    app = App()
    app.mainloop()
