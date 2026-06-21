"""代码生成器 - 使用 LLM 生成数学建模求解代码"""
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ...core.llm_client import llm_client
from ...core.prompts import CODE_GENERATION_PROMPT


@dataclass
class GeneratedCode:
    """生成的代码"""
    code: str
    language: str = "python"
    description: str = ""
    required_packages: list[str] = None

    def __post_init__(self):
        if self.required_packages is None:
            self.required_packages = []


class CodeGenerator:
    """使用 LLM 生成数学建模求解代码"""

    def generate(
        self,
        model_description: str,
        data_description: str = "",
        extra_requirements: str = "",
        thinking: bool = True,
    ) -> GeneratedCode:
        """生成求解代码

        Args:
            model_description: 选定的数学模型描述
            data_description: 数据说明（变量、格式等）
            extra_requirements: 额外要求
            thinking: 是否启用扩展思考
        """
        prompt = CODE_GENERATION_PROMPT.format(
            model_description=model_description,
            data_description=data_description or "使用合理模拟数据进行演示",
            extra_requirements=extra_requirements or "无特殊要求",
        )

        response = llm_client.chat(
            messages=[{"role": "user", "content": prompt}],
            thinking=thinking,
            max_tokens=16000,
        )

        raw = llm_client.get_text(response)

        # 提取代码块
        code = self._extract_code(raw)

        return GeneratedCode(
            code=code,
            language="python",
            description=self._extract_description(raw),
            required_packages=self._detect_imports(code),
        )

    def _extract_code(self, text: str) -> str:
        """从 LLM 输出中提取 Python 代码块"""
        # 匹配 ```python ... ``` 块
        pattern = r'```python\s*\n(.*?)```'
        matches = re.findall(pattern, text, re.DOTALL)

        if matches:
            return '\n\n'.join(matches)

        # 如果没有代码块标记，尝试提取 import 之后的内容
        lines = text.split('\n')
        code_start = -1
        for i, line in enumerate(lines):
            if line.strip().startswith(('import ', 'from ', '#!/')):
                code_start = i
                break

        if code_start >= 0:
            return '\n'.join(lines[code_start:])

        return text

    def _extract_description(self, text: str) -> str:
        """提取代码说明"""
        # 取第一个代码块之前的内容作为说明
        code_idx = text.find('```python')
        if code_idx > 0:
            return text[:code_idx].strip()
        return ""

    def _detect_imports(self, code: str) -> list[str]:
        """检测代码使用的 Python 包"""
        packages = set()

        import_patterns = [
            r'import\s+(\w+)',
            r'from\s+(\w+)\.',
        ]

        for pattern in import_patterns:
            for match in re.findall(pattern, code):
                pkg = match.split('.')[0]
                # 跳过标准库
                if pkg not in {'os', 'sys', 'json', 'math', 're', 'time',
                               'datetime', 'collections', 'itertools', 'functools',
                               'pathlib', 'typing', 'dataclasses', 'abc'}:
                    packages.add(pkg)

        return sorted(packages)

    def save_code(self, code: GeneratedCode, filepath: Path) -> None:
        """将代码保存到文件"""
        filepath.parent.mkdir(parents=True, exist_ok=True)
        filepath.write_text(code.code, encoding='utf-8')
        print(f"[CodeGen] 代码已保存到: {filepath}")
