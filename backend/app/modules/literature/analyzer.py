"""文献交叉分析器 - 使用 LLM 分析多篇论文的方法论并提炼通用框架"""
from dataclasses import dataclass, field

from ...core.llm_client import llm_client
from ...core.prompts import LITERATURE_ANALYSIS_PROMPT, LITERATURE_SEARCH_STRATEGY_PROMPT
from .extractor import PaperInfo


@dataclass
class LiteratureAnalysis:
    """文献分析结果"""
    # 方法论汇总
    methods_found: list[str] = field(default_factory=list)       # 发现的方法列表
    method_categories: dict = field(default_factory=dict)         # 方法归类
    method_comparison: str = ""                                   # 方法对比文本

    # 框架提炼
    common_framework: str = ""                                    # 通用解题框架
    innovation_points: list[str] = field(default_factory=list)    # 创新点汇总

    # 推荐
    recommended_methods: list[str] = field(default_factory=list)  # 推荐使用的方法
    references: list[str] = field(default_factory=list)           # 推荐引用的文献

    # 检索建议
    suggested_keywords: list[str] = field(default_factory=list)   # 建议的检索词
    raw_analysis: str = ""                                        # LLM 原始输出


class LiteratureAnalyzer:
    """文献交叉分析器"""

    # 问题类型 → 知网检索词映射
    TYPE_KEYWORD_MAP = {
        "优化": ["线性规划", "整数规划", "最优化 模型"],
        "评价": ["层次分析法", "熵权法", "TOPSIS 综合评价"],
        "预测": ["时间序列 预测", "灰色预测", "BP神经网络 预测模型"],
        "分类": ["支持向量机 分类", "K-means 聚类", "决策树 分类"],
        "微分方程": ["微分方程 模型", "传染病模型", "种群模型"],
        "统计": ["回归分析", "主成分分析", "相关性分析"],
        "图论": ["最短路径 算法", "网络流", "图论 优化"],
    }

    def generate_search_strategy(self, problem_analysis: str) -> list[str]:
        """基于赛题分析，生成检索关键词

        优先使用问题类型映射表，再尝试 LLM 生成。
        """
        import re

        # 方法1：从问题类型直接映射
        keywords = []
        for ptype, kws in self.TYPE_KEYWORD_MAP.items():
            if ptype in problem_analysis:
                keywords.extend(kws)

        if keywords:
            return keywords[:5]

        # 方法2：尝试 LLM 生成
        try:
            prompt = LITERATURE_SEARCH_STRATEGY_PROMPT.format(
                analysis_summary=problem_analysis[:1000]
            )
            response = llm_client.chat(
                messages=[{"role": "user", "content": prompt}],
                thinking=False,
                max_tokens=500,
            )
            text = llm_client.get_text(response)

            # 查找编号列表中的关键词 (如 "1. 线性规划" 或 "核心检索词：线性规划")
            kw_patterns = [
                r'\d+[\.\、\)]\s*([\w一-鿿\s]{3,20}?)(?:\n|$|，|。)',
                r'(?:核心|扩展)检索词[：:]\s*(.+?)(?:\n|$)',
            ]
            for pat in kw_patterns:
                matches = re.findall(pat, text)
                if matches:
                    keywords = [m.strip() for m in matches if len(m.strip()) >= 3]
                    break
        except Exception:
            pass

        # 方法3：回退 - 从分析文本中提取关键概念
        if not keywords:
            concepts = re.findall(r'(?:线性规划|整数规划|优化模型|评价模型|预测模型'
                                  r'|层次分析法|熵权法|TOPSIS|神经网络|微分方程'
                                  r'|回归分析|聚类|最短路径|网络流)', problem_analysis)
            keywords = list(dict.fromkeys(concepts))

        return keywords[:5] if keywords else ["数学建模", "优化模型"]

    def analyze_papers(
        self,
        papers_text: str,
        problem_context: str = "",
    ) -> LiteratureAnalysis:
        """使用 LLM 分析论文并提炼方法论

        Args:
            papers_text: 论文摘要文本（由 extractor.to_summary_text() 生成）
            problem_context: 赛题背景（可选，帮助关联分析）
        """
        prompt = LITERATURE_ANALYSIS_PROMPT.format(
            literature_text=papers_text
        )

        if problem_context:
            prompt += f"\n\n## 赛题背景\n{problem_context}"

        response = llm_client.chat(
            messages=[{"role": "user", "content": prompt}],
            thinking=True,
            max_tokens=8000,
        )

        raw = llm_client.get_text(response)
        return self._parse_llm_output(raw)

    def _parse_llm_output(self, raw: str) -> LiteratureAnalysis:
        """解析 LLM 输出为结构化数据"""
        import re

        result = LiteratureAnalysis(raw_analysis=raw)

        # 提取推荐方法
        rec_section = re.search(
            r'(?:推荐方法|推荐使用|建议采用)[：:]\s*([\s\S]*?)(?:\n\n|\n#|$)',
            raw
        )
        if rec_section:
            methods = re.findall(r'[\w一-鿿（）()/]+', rec_section.group(1))
            result.recommended_methods = [m.strip() for m in methods if len(m.strip()) > 2]

        # 提取通用框架
        framework_section = re.search(
            r'(?:通用框架|解题框架|标准范式)[：:]\s*([\s\S]*?)(?:\n##|\n#|$)',
            raw
        )
        if framework_section:
            result.common_framework = framework_section.group(1).strip()

        # 提取参考文献
        refs = re.findall(r'\[\d+\]\s*(.+?)(?=\[\d+\]|\n\[|\Z)', raw, re.DOTALL)
        result.references = [r.strip() for r in refs if len(r.strip()) > 10]

        return result

    def generate_model_recommendation(
        self,
        problem_analysis: str,
        literature_analysis: LiteratureAnalysis,
    ) -> str:
        """结合赛题分析和文献分析，生成模型推荐报告"""
        from ...core.prompts import MODEL_RECOMMENDATION_PROMPT

        prompt = MODEL_RECOMMENDATION_PROMPT.format(
            analysis_summary=problem_analysis,
            literature_summary=literature_analysis.raw_analysis,
        )

        response = llm_client.chat(
            messages=[{"role": "user", "content": prompt}],
            thinking=True,
            max_tokens=6000,
        )

        return llm_client.get_text(response)
