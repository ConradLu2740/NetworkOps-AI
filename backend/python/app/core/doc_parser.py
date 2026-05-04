"""
文档解析模块
支持从PDF、Word、TXT、MD等格式中提取文本内容
"""

import os
from typing import Optional


def extract_text(file_path: str) -> str:
    """
    从文件中提取文本内容
    
    支持格式：.txt, .md, .pdf, .docx, .doc
    
    Args:
        file_path: 文件路径
        
    Returns:
        提取的文本内容，失败时返回空字符串
    """
    if not os.path.exists(file_path):
        return ""
    
    ext = os.path.splitext(file_path)[1].lower()
    
    extractors = {
        ".txt": _extract_txt,
        ".md": _extract_txt,
        ".pdf": _extract_pdf,
        ".docx": _extract_docx,
        ".doc": _extract_docx,
    }
    
    extractor = extractors.get(ext)
    if not extractor:
        return ""
    
    try:
        return extractor(file_path)
    except Exception as e:
        print(f"文档解析失败 [{file_path}]: {e}")
        return ""


def _extract_txt(file_path: str) -> str:
    """从纯文本文件提取内容"""
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def _extract_pdf(file_path: str) -> str:
    """
    从PDF文件提取文本
    使用pdfplumber库，支持表格提取
    """
    try:
        import pdfplumber
    except ImportError:
        print("pdfplumber未安装，无法解析PDF。请运行: pip install pdfplumber")
        return ""
    
    texts = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                texts.append(text)
            
            # 尝试提取表格内容
            tables = page.extract_tables()
            for table in tables:
                for row in table:
                    row_text = " | ".join(str(cell) if cell else "" for cell in row)
                    if row_text.strip():
                        texts.append(row_text)
    
    return "\n\n".join(texts)


def _extract_docx(file_path: str) -> str:
    """
    从Word文档提取文本
    使用python-docx库，支持段落和表格
    """
    try:
        from docx import Document
    except ImportError:
        print("python-docx未安装，无法解析Word文档。请运行: pip install python-docx")
        return ""
    
    doc = Document(file_path)
    texts = []
    
    # 提取段落文本
    for para in doc.paragraphs:
        if para.text.strip():
            texts.append(para.text)
    
    # 提取表格内容
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells)
            if row_text.strip():
                texts.append(row_text)
    
    return "\n\n".join(texts)
