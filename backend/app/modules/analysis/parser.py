"""赛题解析器 - 支持 PDF 和文本输入"""
import re
from pathlib import Path
from typing import Optional
from dataclasses import dataclass


@dataclass
class ProblemText:
    """解析后的赛题结构化数据"""
    raw_text: str
    title: str = ""
    sections: list[dict] = None  # [{"heading": "...", "content": "..."}]
    figures_count: int = 0
    tables_count: int = 0
    attachments: list[str] = None  # 附件文件名列表

    def __post_init__(self):
        if self.sections is None:
            self.sections = []
        if self.attachments is None:
            self.attachments = []


class ProblemParser:
    """赛题解析器

    支持：
    - 纯文本输入
    - PDF 文件（需要 pdfplumber）
    - TXT 文件
    """

    def parse(self, source: str) -> ProblemText:
        """解析赛题，自动判断来源类型

        Args:
            source: 赛题文本、文件路径或 URL
        """
        path = Path(source)
        if path.exists() and path.is_file():
            if path.suffix.lower() == '.pdf':
                return self._parse_pdf(path)
            else:
                return self._parse_text_file(path)
        else:
            return self.parse_text(source)

    def parse_text(self, text: str) -> ProblemText:
        """解析纯文本赛题"""
        sections = self._split_sections(text)
        title = self._extract_title(text)
        figures = len(re.findall(r'图\s*\d+|Figure\s*\d+|fig\.\s*\d+', text, re.IGNORECASE))
        tables = len(re.findall(r'表\s*\d+|Table\s*\d+', text, re.IGNORECASE))
        attachments = self._extract_attachments(text)

        return ProblemText(
            raw_text=text,
            title=title,
            sections=sections,
            figures_count=figures,
            tables_count=tables,
            attachments=attachments,
        )

    def _parse_pdf(self, path: Path) -> ProblemText:
        """解析 PDF 赛题"""
        try:
            import pdfplumber
            with pdfplumber.open(str(path)) as pdf:
                texts = []
                for page in pdf.pages:
                    t = page.extract_text()
                    if t:
                        texts.append(t)
                full_text = "\n\n".join(texts)
                return self.parse_text(full_text)
        except ImportError:
            raise ImportError("需要安装 pdfplumber: pip install pdfplumber")
        except Exception as e:
            # 如果 pdfplumber 解析失败，尝试 PyMuPDF
            try:
                import fitz
                doc = fitz.open(str(path))
                texts = []
                for page in doc:
                    texts.append(page.get_text())
                doc.close()
                return self.parse_text("\n\n".join(texts))
            except ImportError:
                raise ImportError(
                    "PDF 解析需要 pdfplumber 或 PyMuPDF。\n"
                    "安装 pdfplumber: pip install pdfplumber\n"
                    "安装 PyMuPDF: pip install PyMuPDF"
                )

    def _parse_text_file(self, path: Path) -> ProblemText:
        """解析文本文件"""
        text = path.read_text(encoding='utf-8')
        return self.parse_text(text)

    def _split_sections(self, text: str) -> list[dict]:
        """将文本按标题分割为章节"""
        lines = text.split('\n')
        sections = []
        current_heading = "正文"
        current_content = []

        heading_patterns = [
            r'^[一二三四五六七八九十]、', r'^第[一二三四五六七八九十]',
            r'^\d+[\.、]', r'^[（(][一二三四五六七八九十][）)]',
            r'^[A-Z][A-Za-z\s]+$',
        ]

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue

            is_heading = any(re.match(p, stripped) for p in heading_patterns)
            if is_heading and len(stripped) < 80:
                if current_content:
                    sections.append({
                        "heading": current_heading,
                        "content": "\n".join(current_content),
                    })
                current_heading = stripped
                current_content = []
            else:
                current_content.append(stripped)

        if current_content:
            sections.append({
                "heading": current_heading,
                "content": "\n".join(current_content),
            })

        return sections

    def _extract_title(self, text: str) -> str:
        """提取赛题标题"""
        lines = text.strip().split('\n')
        for line in lines[:5]:
            stripped = line.strip()
            if len(stripped) > 5 and len(stripped) < 100:
                return stripped
        return "未识别赛题标题"

    def _extract_attachments(self, text: str) -> list[str]:
        """提取附件文件名"""
        patterns = [
            r'附件\s*[：:]\s*([^\s,，。\n]+)',
            r'Attachment\s*[：:]\s*([^\s,，。\n]+)',
            r'数据文件[：:]\s*([^\s,，。\n]+)',
        ]
        attachments = []
        for p in patterns:
            attachments.extend(re.findall(p, text, re.IGNORECASE))
        return list(set(attachments))
