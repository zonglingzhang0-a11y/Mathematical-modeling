"""结果验证器 - 使用 LLM 验证求解结果的质量"""
from dataclasses import dataclass

from ...core.llm_client import llm_client
from ...core.prompts import CODE_VALIDATION_PROMPT


@dataclass
class ValidationResult:
    """验证结果"""
    overall_score: float = 0.0        # 1-10 分
    is_reasonable: bool = True         # 结果是否合理
    issues: list[str] = None           # 发现的问题
    suggestions: list[str] = None      # 改进建议
    raw_response: str = ""

    def __post_init__(self):
        if self.issues is None:
            self.issues = []
        if self.suggestions is None:
            self.suggestions = []


class ResultValidator:
    """使用 LLM 验证求解结果的合理性"""

    def validate(
        self,
        model_description: str,
        execution_stdout: str,
        execution_stderr: str,
        chart_count: int = 0,
    ) -> ValidationResult:
        """验证执行结果

        Args:
            model_description: 模型描述
            execution_stdout: 标准输出
            execution_stderr: 错误输出
            chart_count: 生成的图表数量
        """
        prompt = CODE_VALIDATION_PROMPT.format(
            model_description=model_description,
            execution_output=(
                f"STDOUT:\n{execution_stdout[:3000]}\n\n"
                f"STDERR:\n{execution_stderr[:1000] if execution_stderr else '(无错误)'}\n\n"
                f"生成图表: {chart_count} 张"
            ),
            chart_descriptions=f"共生成 {chart_count} 张图表",
        )

        response = llm_client.chat(
            messages=[{"role": "user", "content": prompt}],
            thinking=False,
            max_tokens=3000,
        )

        raw = llm_client.get_text(response)
        return self._parse_validation(raw)

    def _parse_validation(self, raw: str) -> ValidationResult:
        """解析验证输出"""
        import re

        result = ValidationResult(raw_response=raw)

        # 提取评分
        score_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:/10|分)', raw)
        if score_match:
            try:
                result.overall_score = float(score_match.group(1))
            except ValueError:
                pass

        # 判断合理性
        if any(word in raw for word in ['不合理', '有问题', '错误', '异常']):
            result.is_reasonable = False

        # 提取问题
        issue_section = re.search(
            r'(?:问题|发现的错误|存在的问题)[：:]\s*([\s\S]*?)(?:\n##|\n#|\n\n改进|$)',
            raw
        )
        if issue_section:
            for line in issue_section.group(1).strip().split('\n'):
                line = line.strip()
                if line and len(line) > 5:
                    result.issues.append(line)

        # 提取建议
        suggest_section = re.search(
            r'(?:改进建议|建议|优化方向)[：:]\s*([\s\S]*?)$',
            raw
        )
        if suggest_section:
            for line in suggest_section.group(1).strip().split('\n'):
                line = line.strip()
                if line and len(line) > 5:
                    result.suggestions.append(line)

        return result
