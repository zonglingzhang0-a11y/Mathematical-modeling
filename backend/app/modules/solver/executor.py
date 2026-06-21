"""代码执行器 - 在子进程中安全运行生成的代码"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class ExecutionResult:
    """代码执行结果"""
    success: bool
    stdout: str = ""
    stderr: str = ""
    exit_code: int = -1
    execution_time: float = 0.0
    output_files: list[str] = field(default_factory=list)
    error_message: str = ""

    @property
    def has_error(self) -> bool:
        return not self.success or self.exit_code != 0

    def summary(self) -> str:
        """执行结果摘要"""
        if self.success:
            return (
                f"✅ 执行成功 (耗时 {self.execution_time:.1f}s)\n"
                f"生成文件: {', '.join(self.output_files) if self.output_files else '无'}"
            )
        return (
            f"❌ 执行失败 (exit code: {self.exit_code})\n"
            f"错误: {self.error_message or self.stderr[:500]}"
        )


class CodeExecutor:
    """代码执行器

    在子进程中安全执行 Python 代码。
    Phase 2 将升级为 Docker 沙箱执行。
    """

    def __init__(self, output_dir: Path, timeout: int = 60):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout

    def execute(self, code: str, input_data: dict = None) -> ExecutionResult:
        """执行 Python 代码

        Args:
            code: Python 源代码
            input_data: 输入数据（会保存为 JSON 供代码读取）
        """
        start_time = time.time()

        # 创建临时脚本文件
        script_path = self.output_dir / f"solver_{int(start_time)}.py"
        data_path = self.output_dir / f"input_{int(start_time)}.json"

        try:
            # 写入代码
            script_path.write_text(code, encoding='utf-8')

            # 如果有输入数据，写入 JSON
            if input_data:
                import json
                data_path.write_text(
                    json.dumps(input_data, ensure_ascii=False, indent=2),
                    encoding='utf-8'
                )

            # 在子进程中执行
            result = subprocess.run(
                [sys.executable, str(script_path)],
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=str(self.output_dir),
                env={
                    **dict(  # subprocess 需要普通 dict
                        (k, v) if v is not None else (k, '')
                        for k, v in {**{k: v for k, v in __import__('os').environ.items()},
                                     'PYTHONPATH': str(Path(__file__).parent.parent.parent.parent)}.items()
                    ),
                    'MM_INPUT_DATA': str(data_path) if input_data else '',
                    'MM_OUTPUT_DIR': str(self.output_dir),
                }
            )

            elapsed = time.time() - start_time

            # 收集输出文件
            output_files = list(self.output_dir.glob(f"solver_{int(start_time)}*"))
            output_files += list(self.output_dir.glob(f"figure_*.png"))
            output_files += list(self.output_dir.glob(f"*.json"))
            output_files = [
                str(f.relative_to(self.output_dir))
                for f in output_files if f != script_path
            ]

            return ExecutionResult(
                success=result.returncode == 0,
                stdout=result.stdout,
                stderr=result.stderr,
                exit_code=result.returncode,
                execution_time=elapsed,
                output_files=output_files,
                error_message="" if result.returncode == 0 else result.stderr[:1000],
            )

        except subprocess.TimeoutExpired:
            elapsed = time.time() - start_time
            return ExecutionResult(
                success=False,
                execution_time=elapsed,
                error_message=f"代码执行超时 ({self.timeout}s)",
                exit_code=-1,
            )
        except Exception as e:
            elapsed = time.time() - start_time
            return ExecutionResult(
                success=False,
                execution_time=elapsed,
                error_message=str(e),
                exit_code=-1,
            )

    def install_packages(self, packages: list[str]) -> bool:
        """安装代码需要的 Python 包

        Args:
            packages: 包名列表

        Returns:
            是否全部安装成功
        """
        if not packages:
            return True

        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", "--quiet"] + packages,
                capture_output=True,
                text=True,
                timeout=120,
            )
            return result.returncode == 0
        except Exception:
            return False
