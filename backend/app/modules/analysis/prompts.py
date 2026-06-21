"""审题模块的 Prompt 扩展（如有赛题特定提示词可在此添加）"""
from ...core.prompts import PROBLEM_ANALYSIS_PROMPT, MODEL_RECOMMENDATION_PROMPT

# 为方便外部引用而导出
__all__ = ["PROBLEM_ANALYSIS_PROMPT", "MODEL_RECOMMENDATION_PROMPT"]
