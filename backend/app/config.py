"""配置管理模块"""
import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Config:
    """全局配置"""
    # 项目路径
    project_root: Path = field(default_factory=lambda: Path(__file__).parent.parent.parent.parent)
    output_dir: Path = field(default_factory=lambda: Path(__file__).parent.parent.parent.parent / "output")
    data_dir: Path = field(default_factory=lambda: Path(__file__).parent.parent.parent.parent / "data")

    # Claude API
    anthropic_api_key: Optional[str] = None
    anthropic_model: str = "claude-opus-4-8"
    anthropic_max_tokens: int = 64000
    thinking_budget: int = 16000

    # 文献检索
    cnki_base_url: str = "https://kns.cnki.net/kns8s"
    cnki_search_url: str = "https://kns.cnki.net/kns8s/search"

    # 代码执行
    code_timeout: int = 60          # 代码执行超时秒数
    code_max_memory_mb: int = 2048  # 最大内存 MB

    # 论文
    latex_template_dir: Path = field(default_factory=lambda: Path(__file__).parent.parent / "modules" / "paper" / "templates")

    def __post_init__(self):
        # 从环境变量读取
        self.anthropic_api_key = self.anthropic_api_key or os.getenv("ANTHROPIC_API_KEY")
        self.anthropic_model = os.getenv("ANTHROPIC_MODEL", self.anthropic_model)

        # 确保输出目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)

    @property
    def is_configured(self) -> bool:
        return bool(self.anthropic_api_key)


# 全局单例
config = Config()
