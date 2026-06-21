"""LaTeX 引擎 - 组装论文、渲染模板"""
import re
from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader


class LatexEngine:
    """LaTeX 文档组装引擎

    负责：
    1. 根据模板渲染完整的 .tex 文档
    2. 确保 LaTeX 语法正确
    3. 处理特殊字符转义
    """

    def __init__(self, template_dir: Optional[Path] = None):
        if template_dir is None:
            template_dir = Path(__file__).parent / "templates"
        self.template_dir = Path(template_dir)

        # Jinja2 模板环境
        self.jinja_env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            block_start_string='<%',
            block_end_string='%>',
            variable_start_string='<<',
            variable_end_string='>>',
        )

    def assemble(self, paper, competition: str = "cumcm") -> str:
        """将 Paper 对象组装为完整 LaTeX 源码

        Args:
            paper: Paper 对象
            competition: cumcm 或 mcm
        """
        # 选择模板
        if competition == "mcm":
            template_name = "mcm.tex.j2"
        else:
            template_name = "cumcm.tex.j2"

        # 构建模板上下文
        ctx = {
            "title": self._escape_latex(paper.title or "数学建模竞赛论文"),
            "abstract": paper.abstract,
            "sections": [
                {
                    "name": s.name,
                    "content": s.content,
                    "label": s.latex_label,
                }
                for s in paper.sections
            ],
            "references": paper.references,
        }

        try:
            template = self.jinja_env.get_template(template_name)
            return template.render(**ctx)
        except Exception:
            # 如果模板加载失败，使用内建模板
            return self._buildin_template(paper, competition)

    def _buildin_template(self, paper, competition: str) -> str:
        """内建 LaTeX 模板（备用）"""
        sections_latex = []
        for s in paper.sections:
            if s.name == "参考文献":
                sections_latex.append(s.content if s.content else
                    "\\begin{thebibliography}{99}\n\\end{thebibliography}")
            else:
                # 跳过空内容
                if not s.content or not s.content.strip():
                    continue
                sections_latex.append(
                    f"\\section{{{self._escape_latex(s.name)}}}\n"
                    f"\\label{{sec:{s.latex_label}}}\n"
                    f"{s.content}\n"
                )

        if competition == "mcm":
            doc_class = "\\documentclass[12pt]{article}"
            packages = [
                "\\usepackage[english]{babel}",
                "\\usepackage{graphicx}",
                "\\usepackage{amsmath,amssymb}",
                "\\usepackage{bm}",
                "\\usepackage{booktabs}",
                "\\usepackage{float}",
                "\\usepackage{hyperref}",
                "\\usepackage{geometry}",
                "\\geometry{margin=1in}",
            ]
        else:
            doc_class = "\\documentclass[12pt]{ctexart}"
            packages = [
                "\\usepackage{graphicx}",
                "\\usepackage{amsmath,amssymb}",
                "\\usepackage{bm}",
                "\\usepackage{siunitx}",
                "\\usepackage{booktabs}",
                "\\usepackage{float}",
                "\\usepackage{hyperref}",
                "\\usepackage{geometry}",
                "\\geometry{left=2.5cm,right=2.5cm,top=2.5cm,bottom=2.5cm}",
            ]

        return f"""{doc_class}
{'\\n'.join(packages)}

\\title{{{self._escape_latex(paper.title or '数学建模竞赛论文')}}}
\\author{{}}

\\begin{{document}}
\\maketitle

\\begin{{abstract}}
{paper.abstract}
\\end{{abstract}}

{'\\n'.join(sections_latex)}

\\end{{document}}
"""

    @staticmethod
    def _escape_latex(text: str) -> str:
        """转义 LaTeX 特殊字符"""
        replacements = {
            '&': '\\&',
            '%': '\\%',
            '$': '\\$',
            '#': '\\#',
            '_': '\\_',
            '{': '\\{',
            '}': '\\}',
            '~': '\\textasciitilde{}',
            '^': '\\textasciicircum{}',
        }
        for char, replacement in replacements.items():
            text = text.replace(char, replacement)
        return text

    @staticmethod
    def validate_latex(source: str) -> list[str]:
        """验证 LaTeX 源码的基本语法

        Returns:
            错误列表（空表示无错误）
        """
        errors = []

        # 检查括号匹配
        for env in ['document', 'abstract', 'figure', 'table', 'equation', 'align']:
            opens = len(re.findall(rf'\\begin{{\{env}}}', source))
            closes = len(re.findall(rf'\\end{{\{env}}}', source))
            if opens != closes:
                errors.append(f"环境 '{env}': 开始 {opens} 个, 结束 {closes} 个")

        # 检查花括号匹配
        brace_count = 0
        for char in source:
            if char == '{':
                brace_count += 1
            elif char == '}':
                brace_count -= 1
        if brace_count != 0:
            errors.append(f"花括号不匹配 (差值: {brace_count})")

        return errors
