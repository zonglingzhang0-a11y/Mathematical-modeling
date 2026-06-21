"""LaTeX 编译器 - 将 .tex 编译为 PDF"""
import subprocess
import shutil
from pathlib import Path
from typing import Optional


class LatexCompiler:
    """LaTeX PDF 编译器

    支持：
    - 本地 texlive/MikTeX
    - Docker texlive 容器（Phase 2）
    """

    def __init__(self, use_docker: bool = False):
        self.use_docker = use_docker
        self._check_tex_available()

    def compile(self, tex_path: Path, output_dir: Optional[Path] = None) -> Optional[Path]:
        """编译 .tex 文件为 PDF

        Args:
            tex_path: .tex 文件路径
            output_dir: 输出目录（默认为 .tex 所在目录）

        Returns:
            生成的 PDF 文件路径，失败返回 None
        """
        tex_path = Path(tex_path)
        output_dir = Path(output_dir) if output_dir else tex_path.parent
        output_dir.mkdir(parents=True, exist_ok=True)

        if not tex_path.exists():
            print(f"[LaTeX] 文件不存在: {tex_path}")
            return None

        if self.use_docker:
            return self._docker_compile(tex_path, output_dir)
        else:
            return self._local_compile(tex_path, output_dir)

    def _local_compile(self, tex_path: Path, output_dir: Path) -> Optional[Path]:
        """本地编译"""
        # 使用 xelatex（支持中文）
        compiler = self._find_compiler()

        if not compiler:
            print("[LaTeX] 未找到 LaTeX 编译器，跳过 PDF 生成")
            return None

        try:
            # 编译两次以解决交叉引用
            for _ in range(2):
                result = subprocess.run(
                    [compiler, "-interaction=nonstopmode", "-output-directory",
                     str(output_dir), str(tex_path)],
                    capture_output=True,
                    text=True,
                    timeout=60,
                    cwd=str(tex_path.parent),
                )

                if result.returncode != 0:
                    # 检查是否是致命错误（nonstopmode 也会返回非零）
                    log_file = output_dir / f"{tex_path.stem}.log"
                    if log_file.exists():
                        log = log_file.read_text(encoding='utf-8', errors='ignore')
                        if 'Fatal error' in log:
                            print(f"[LaTeX] 编译致命错误:\n{log[-500:]}")
                            return None

            pdf_path = output_dir / f"{tex_path.stem}.pdf"
            if pdf_path.exists():
                print(f"[LaTeX] PDF 已生成: {pdf_path}")
                return pdf_path

        except subprocess.TimeoutExpired:
            print("[LaTeX] 编译超时")
        except Exception as e:
            print(f"[LaTeX] 编译异常: {e}")

        return None

    def _docker_compile(self, tex_path: Path, output_dir: Path) -> Optional[Path]:
        """使用 Docker 容器编译（Phase 2 实现）"""
        # 检查 Docker 是否可用
        if not shutil.which('docker'):
            print("[LaTeX] Docker 不可用，回退到本地编译")
            return self._local_compile(tex_path, output_dir)

        try:
            abs_tex = tex_path.resolve()
            abs_out = output_dir.resolve()

            result = subprocess.run([
                "docker", "run", "--rm",
                "-v", f"{abs_tex.parent}:/work",
                "texlive/texlive:latest",
                "xelatex", "-interaction=nonstopmode",
                "-output-directory=/work",
                f"/work/{tex_path.name}",
            ], capture_output=True, text=True, timeout=120)

            pdf_path = output_dir / f"{tex_path.stem}.pdf"
            if pdf_path.exists():
                return pdf_path
        except Exception as e:
            print(f"[LaTeX] Docker 编译失败: {e}")

        return None

    def _find_compiler(self) -> Optional[str]:
        """查找可用的 LaTeX 编译器"""
        for compiler in ['xelatex', 'pdflatex', 'lualatex']:
            if shutil.which(compiler):
                return compiler
        return None

    def _check_tex_available(self) -> bool:
        """检查 LaTeX 是否可用"""
        compiler = self._find_compiler()
        if compiler:
            print(f"[LaTeX] 找到编译器: {compiler}")
            return True
        else:
            print("[LaTeX] 未安装 LaTeX，将只输出 .tex 文件")
            return False
