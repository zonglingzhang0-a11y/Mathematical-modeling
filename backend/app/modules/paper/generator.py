"""论文生成器 - 分章节生成竞赛论文"""
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ...core.llm_client import llm_client
from ...core.prompts import (
    PAPER_ABSTRACT_PROMPT,
    PAPER_SECTION_PROMPT,
    FULL_PAPER_PROMPT,
)


@dataclass
class PaperSection:
    """论文章节"""
    name: str                    # 章节名（如"模型建立"）
    content: str                 # LaTeX 源码
    order: int = 0               # 章节顺序
    word_count: int = 0           # 字数

    @property
    def latex_label(self) -> str:
        """LaTeX section 标签"""
        label_map = {
            "摘要": "abstract",
            "问题重述": "problem_restatement",
            "问题分析": "problem_analysis",
            "模型假设": "model_assumptions",
            "符号说明": "notation",
            "模型建立": "model_construction",
            "模型求解": "model_solution",
            "结果分析": "result_analysis",
            "灵敏度分析": "sensitivity_analysis",
            "模型评价": "model_evaluation",
            "结论": "conclusion",
            "参考文献": "references",
        }
        return label_map.get(self.name, self.name.replace(' ', '_').lower())


@dataclass
class Paper:
    """完整论文"""
    title: str = ""
    abstract: str = ""
    sections: list[PaperSection] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    latex_source: str = ""
    compiled_pdf: Optional[Path] = None


class PaperGenerator:
    """分章节论文生成器

    工作流程：
    1. 先生成摘要
    2. 按章节逐一生成（问题重述 → 模型假设 → ... → 结论）
    3. 整合为完整 LaTeX 文档
    4. 编译为 PDF
    """

    # 国赛论文标准章节
    CUMCM_SECTIONS = [
        "问题重述",
        "问题分析",
        "模型假设",
        "符号说明",
        "模型建立与求解",
        "结果分析",
        "模型评价与改进",
        "结论",
    ]

    # 美赛论文标准章节
    MCM_SECTIONS = [
        "Introduction",
        "Assumptions and Justifications",
        "Notations",
        "Model Construction",
        "Model Solution",
        "Sensitivity Analysis",
        "Model Evaluation",
        "Conclusions",
    ]

    def __init__(self, latex_engine=None):
        self.latex_engine = latex_engine

    def generate_abstract(
        self,
        problem_summary: str,
        model_summary: str,
        results_summary: str,
    ) -> str:
        """生成论文摘要（最重要的部分！）"""
        prompt = PAPER_ABSTRACT_PROMPT.format(
            problem_summary=problem_summary,
            model_summary=model_summary,
            results_summary=results_summary,
        )

        response = llm_client.chat(
            messages=[{"role": "user", "content": prompt}],
            thinking=True,
            max_tokens=2000,
        )

        raw = llm_client.get_text(response)
        return self.clean_content(raw, "摘要")
    def generate_section(
        self,
        section_name: str,
        problem_info: str,
        modeling_process: str,
        solution_results: str,
        target_length: str = "800-1500字",
    ) -> str:
        """生成单个论文章节

        Args:
            section_name: 章节名称
            problem_info: 赛题信息
            modeling_process: 建模过程
            solution_results: 求解结果
            target_length: 目标长度
        """
        prompt = PAPER_SECTION_PROMPT.format(
            section_name=section_name,
            problem_info=problem_info,
            modeling_process=modeling_process,
            solution_results=solution_results,
            target_length=target_length,
        )

        response = llm_client.chat(
            messages=[{"role": "user", "content": prompt}],
            thinking=True,
            max_tokens=6000,
        )

        return llm_client.get_text(response)

    def generate_full_paper(
        self,
        problem_info: str,
        modeling_process: str,
        solution_results: str,
        references: list[str] = None,
        competition: str = "cumcm",
    ) -> Paper:
        """生成完整论文（全流程）

        Args:
            problem_info: 赛题信息
            modeling_process: 建模过程描述
            solution_results: 求解结果
            references: 参考文献列表
            competition: 竞赛类型 (cumcm/mcm)
        """
        sections_list = self.CUMCM_SECTIONS if competition == "cumcm" else self.MCM_SECTIONS
        references = references or []

        paper = Paper(title="数学建模竞赛论文")

        # Step 1: 生成摘要
        print("[Paper] 生成摘要...")
        paper.abstract = self.generate_abstract(
            problem_summary=problem_info[:500],
            model_summary=modeling_process[:500],
            results_summary=solution_results[:500],
        )

        # Step 2: 逐章节生成
        for i, section_name in enumerate(sections_list):
            print(f"[Paper] 生成章节: {section_name} ({i+1}/{len(sections_list)})")

            raw_content = self.generate_section(
                section_name=section_name,
                problem_info=problem_info,
                modeling_process=modeling_process,
                solution_results=solution_results,
            )

            # 清洗内容：去掉 ```latex 标记和重复标题
            cleaned = self.clean_content(raw_content, section_name)
            print(f"  -> {len(raw_content)} chars raw, {len(cleaned)} chars cleaned")

            paper.sections.append(PaperSection(
                name=section_name,
                content=cleaned,
                order=i,
                word_count=len(cleaned),
            ))

        # Step 3: 整合参考文献
        paper.references = references
        ref_section = PaperSection(
            name="参考文献",
            content=self._format_references(references),
            order=len(sections_list),
        )
        paper.sections.append(ref_section)

        # Step 4: 组装 LaTeX
        print("[Paper] 组装完整 LaTeX 文档...")
        paper.latex_source = self._assemble_latex(paper, competition)

        return paper

    @staticmethod
    def clean_content(text: str, section_name: str = "") -> str:
        """清洗 LLM 生成的 LaTeX 内容

        处理问题：
        - 移除 ```latex ``` 代码块标记
        - 移除重复的 \\section{...} 标题
        - 移除嵌入的 preamble 命令
        - 清理空白
        """
        if not text:
            return ""

        # 1. 移除 markdown 代码块标记
        text = text.replace('```latex', '').replace('```tex', '').replace('```', '')

        # 2. 移除重复的 \\section{...} 标题
        if section_name:
            # 使用简单字符串替换避免正则转义问题
            for pattern in [
                f'\\\\section{{{section_name}}}',
                f'\\\\section*{{{section_name}}}',
            ]:
                text = text.replace(pattern, '')

        # 3. 移除嵌入的 LaTeX preamble 命令（用字符串替换）
        preamble_commands = [
            '\\documentclass', '\\usepackage', '\\begin{document}',
            '\\end{document}', '\\maketitle', '\\geometry{',
            '\\hypersetup{', '\\title{',
        ]
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            stripped = line.strip()
            if any(stripped.startswith(cmd) for cmd in preamble_commands):
                continue  # 跳过 preamble 命令行
            cleaned_lines.append(line)
        text = '\n'.join(cleaned_lines)

        # 4. 替换 \\SI{数字}{单位} 为纯文本
        #    使用自定义函数匹配，避免正则转义问题
        def replace_si(s):
            import re as _re
            result = s
            # Pattern: \SI{num}{unit}
            pattern = '\\\\SI\\{([^}]+)\\}\\{([^}]+)\\}'
            result = _re.sub(pattern, lambda m: f'{m.group(1)} {m.group(2)}', result)
            # Pattern: \SI[opt]{num}{unit}
            pattern2 = '\\\\SI\\[[^\\]]*\\]\\{([^}]+)\\}\\{([^}]+)\\}'
            result = _re.sub(pattern2, lambda m: f'{m.group(1)} {m.group(2)}', result)
            return result
        text = replace_si(text)

        # 4.5 修复常见 LLM 生成的 LaTeX 错误
        # a) \su -> \sum (LLM 截断)
        text = re.sub(r'\\su(?![bm])', r'\\sum', text)
        # b) 数学环境内移除 $ 符号
        for env in ['align', 'aligned', 'equation', 'eqnarray', 'gather']:
            pattern = re.compile(
                r'(\\begin\{' + env + r'\}.*?\\end\{' + env + r'\})',
                re.DOTALL
            )
            def remove_dollars(m):
                return m.group(0).replace('$', '')
            text = pattern.sub(remove_dollars, text)
        # c) 缺失 $ 包围的下标变量
        for var in ['x_A', 'x_B', 'x_C', 'x_1', 'x_2', 'x_3',
                     'y_1', 'y_2', 'y_3', 'y_4',
                     'd_A', 'd_B', 'd_C']:
            text = re.sub(r'(?<!\$), ' + re.escape(var) + r'\$',
                         r', $' + var + r'$', text)
        # d) \geqslant -> \ge (兼容性)
        text = text.replace(r'\geqslant', r'\ge')

        # 5. 用 (1)(2) 替换圈号数字
        for i, c in enumerate('①②③④⑤⑥⑦⑧⑨', 1):
            text = text.replace(c, f'({i})')

        # 6. 清理多余空白
        text = text.strip()

        return text if text else ""

    def _assemble_latex(self, paper: Paper, competition: str) -> str:
        """将各章节组装为完整 LaTeX 文档"""
        from .latex_engine import LatexEngine
        engine = self.latex_engine or LatexEngine()
        return engine.assemble(paper, competition)

    def _format_references(self, references: list[str]) -> str:
        """格式化参考文献（仅返回内容，环境由模板提供）"""
        if not references:
            return ""

        lines = []
        for i, ref in enumerate(references, 1):
            lines.append(f"\\bibitem{{ref{i}}} {ref}")
        return '\n'.join(lines)

    def save(self, paper: Paper, output_dir: Path) -> Path:
        """保存论文为 .tex 文件"""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        tex_path = output_dir / "paper.tex"
        tex_path.write_text(paper.latex_source, encoding='utf-8')
        print(f"[Paper] 论文已保存到: {tex_path}")

        return tex_path
