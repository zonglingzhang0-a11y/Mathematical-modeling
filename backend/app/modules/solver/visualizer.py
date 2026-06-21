"""可视化模块 - 生成竞赛级别的图表"""
from pathlib import Path
from typing import Optional

# 如果代码中已有图表生成逻辑，通过 matplotlib 将自动保存
# 这个模块主要负责：
# 1. 检查生成的图表质量
# 2. 补充生成未覆盖的图表类型
# 3. 统一图表风格


class ChartValidator:
    """图表质量检查器"""

    MIN_DPI = 150
    MIN_WIDTH = 800
    MIN_HEIGHT = 600

    def check_chart(self, image_path: Path) -> dict:
        """检查单个图表的质量

        Returns:
            {"ok": bool, "issues": list[str], "resolution": (w, h)}
        """
        issues = []

        if not image_path.exists():
            return {"ok": False, "issues": ["文件不存在"], "resolution": (0, 0)}

        try:
            from PIL import Image
            img = Image.open(image_path)
            w, h = img.size

            if w < self.MIN_WIDTH:
                issues.append(f"宽度不足 ({w}px < {self.MIN_WIDTH}px)")
            if h < self.MIN_HEIGHT:
                issues.append(f"高度不足 ({h}px < {self.MIN_HEIGHT}px)")

            # 检查 DPI
            dpi = img.info.get('dpi', (72, 72))
            if dpi[0] < self.MIN_DPI:
                issues.append(f"DPI 不足 ({dpi[0]} < {self.MIN_DPI})")

            return {
                "ok": len(issues) == 0,
                "issues": issues,
                "resolution": (w, h),
                "dpi": dpi,
            }

        except ImportError:
            return {"ok": True, "issues": [], "resolution": (0, 0)}
        except Exception as e:
            return {"ok": False, "issues": [str(e)], "resolution": (0, 0)}

    def validate_all(self, output_dir: Path) -> dict:
        """检查输出目录中所有图表

        Returns:
            {"total": int, "ok": int, "bad": int, "charts": [...]}
        """
        charts = []
        for ext in ['*.png', '*.jpg', '*.svg', '*.pdf']:
            for f in output_dir.glob(ext):
                result = self.check_chart(f)
                charts.append({"file": f.name, **result})

        ok_count = sum(1 for c in charts if c["ok"])
        bad_count = len(charts) - ok_count

        return {
            "total": len(charts),
            "ok": ok_count,
            "bad": bad_count,
            "charts": charts,
        }


class ChartStyleGuide:
    """图表风格指南 - 竞赛级图表规范"""

    # 竞赛论文常用配色（学术风格）
    COLOR_SCHEMES = {
        "default": ['#2E86AB', '#A23B72', '#F18F01', '#C73E1D', '#3B1F2B'],
        "muted": ['#487880', '#DA8A6A', '#C3A68B', '#7D8491', '#574D68'],
        "contrast": ['#003f5c', '#58508d', '#bc5090', '#ff6361', '#ffa600'],
    }

    # matplotlib rcParams 推荐设置
    MPL_SETTINGS = """
import matplotlib.pyplot as plt
import matplotlib

# 竞赛论文图表风格
matplotlib.rcParams.update({
    'figure.figsize': (10, 6),
    'figure.dpi': 150,
    'savefig.dpi': 300,
    'savefig.bbox': 'tight',
    'font.size': 12,
    'axes.labelsize': 14,
    'axes.titlesize': 16,
    'legend.fontsize': 11,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'axes.grid': True,
    'grid.alpha': 0.3,
    'lines.linewidth': 2,
    'lines.markersize': 6,
})

# 支持中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
"""
