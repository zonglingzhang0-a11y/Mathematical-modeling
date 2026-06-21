"""赛题分类器 - 使用 LLM 分析问题类型和特征"""
from dataclasses import dataclass, field
from typing import Optional

from ...core.llm_client import llm_client
from ...core.prompts import PROBLEM_ANALYSIS_PROMPT


@dataclass
class ProblemAnalysis:
    """赛题分析结果"""
    # 基础信息
    problem_type: str = ""           # 优化类/评价类/预测类/分类类/微分方程类/统计类/图论类/混合类
    subtype: str = ""                # 更细粒度的分类
    confidence: float = 0.0          # 分类置信度

    # 关键要素
    objectives: list[str] = field(default_factory=list)    # 求解目标
    constraints: list[str] = field(default_factory=list)   # 约束条件
    known_data: list[str] = field(default_factory=list)    # 已知数据
    required_data: list[str] = field(default_factory=list) # 需要的数据

    # 分析
    difficulty: str = ""             # 整体难度评估
    core_challenge: str = ""         # 核心难点
    suggested_approach: str = ""     # 初步思路
    search_keywords: list[str] = field(default_factory=list)  # 推荐检索关键词

    # 原始输出
    raw_response: str = ""
    summary: str = ""                # 问题重述摘要


class ProblemClassifier:
    """使用 LLM 对赛题进行分类和分析"""

    def analyze(self, problem_text: str, title: str = "") -> ProblemAnalysis:
        """分析赛题并返回结构化结果

        Args:
            problem_text: 赛题全文
            title: 赛题标题
        """
        full_text = f"## 赛题标题\n{title}\n\n## 赛题内容\n{problem_text}"
        prompt = PROBLEM_ANALYSIS_PROMPT.format(problem_text=full_text)

        response = llm_client.chat(
            messages=[{"role": "user", "content": prompt}],
            thinking=True,
        )

        raw = llm_client.get_text(response)
        structured = self._parse_analysis(raw, problem_text)

        return structured

    def _parse_analysis(self, raw_response: str, problem_text: str) -> ProblemAnalysis:
        """从 LLM 原始输出中提取结构化信息"""
        import re

        result = ProblemAnalysis(raw_response=raw_response)

        # 提取问题类型
        type_patterns = {
            "优化类": r"优化类|最优化|规划问题|求最优",
            "评价类": r"评价类|综合评价|多指标|评估",
            "预测类": r"预测类|时间序列|趋势预测|回归预测",
            "分类类": r"分类|聚类|判别分析|模式识别",
            "微分方程类": r"微分方程|动态系统|连续模型",
            "统计类": r"统计分析|假设检验|相关性",
            "图论类": r"图论|网络|路径|最短路径|流|拓扑",
        }

        for ptype, pattern in type_patterns.items():
            if re.search(pattern, raw_response):
                if not result.problem_type:
                    result.problem_type = ptype
                else:
                    result.problem_type += "/" + ptype

        # 提取核心难点
        difficulty_match = re.search(
            r'(?:核心难点|最困难|主要难点)[：:]\s*(.+?)(?:\n|$)',
            raw_response
        )
        if difficulty_match:
            result.core_challenge = difficulty_match.group(1).strip()

        # 生成摘要
        result.summary = self._generate_summary(raw_response, problem_text)

        # 提取检索关键词
        kw_section = re.search(
            r'(?:检索关键词|搜索建议|关键词推荐)[：:]\s*(.+?)(?:\n\n|\n$|$)',
            raw_response,
            re.DOTALL
        )
        if kw_section:
            kws = re.findall(r'[\w一-鿿\s]+', kw_section.group(1))
            result.search_keywords = [k.strip() for k in kws if len(k.strip()) > 3][:5]

        return result

    def _generate_summary(self, raw_response: str, problem_text: str) -> str:
        """生成问题摘要"""
        # 取前 300 字
        return problem_text[:300] + "..." if len(problem_text) > 300 else problem_text
