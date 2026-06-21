# 数学建模 AI 助手

端到端数学建模竞赛求解系统 —— 从审题、文献检索、建模、编程求解到论文生成的全流程 AI 辅助工具。

## 功能

- **审题分析**：LLM 自动分析赛题类型（优化/评价/预测/分类等），提取关键信息
- **文献检索**：自动搜索知网学术论文，提取方法论，交叉对比分析
- **模型推荐**：结合文献分析和赛题特征，推荐最优数学模型
- **代码生成**：LLM 生成 Python 求解代码，自动执行并产出结果
- **论文生成**：分章节生成 LaTeX 竞赛论文，支持国赛/美赛模板
- **图形界面**：Streamlit 可视化操作界面，分步控制全流程

## 项目结构

```
├── backend/app/
│   ├── core/           # LLM 客户端 + Prompt 模板
│   ├── modules/
│   │   ├── analysis/   # 审题模块（PDF解析 + 题型分类）
│   │   ├── literature/ # 文献检索模块（知网搜索 + 分析）
│   │   ├── solver/     # 求解模块（代码生成 + 执行 + 验证）
│   │   └── paper/      # 论文模块（LaTeX生成 + PDF编译）
│   └── services/       # 流水线编排器
├── scripts/            # 辅助脚本
├── streamlit_app.py    # GUI 界面
└── requirements.txt
```

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置 API Key
cp .env.example .env
# 编辑 .env，填入 ANTHROPIC_API_KEY

# 3. 命令行运行
python -m mathmodel run problem.pdf

# 4. 图形界面
streamlit run streamlit_app.py
```

## 技术栈

- **LLM**: DeepSeek / Claude API（Anthropic SDK 兼容）
- **文献检索**: Playwright 浏览器自动化
- **科学计算**: NumPy, SciPy, scikit-learn, Matplotlib
- **LaTeX**: Jinja2 模板 + Tectonic 编译
- **GUI**: Streamlit

## 已解决赛题

- **A 题（机械设备故障检测）**：微弱周期信号检测，频率 2.0000Hz，波形相关系数 0.949
- **B 题（纽约约租车调度）**：订单预测 R²=0.94，基地选址穷举最优覆盖率 87.3%

## 注意事项

- `.env` 文件包含 API 密钥，已加入 `.gitignore`，请勿上传
- 赛题数据文件（PDF/Excel）不包含在仓库中
- 输出文件（`output/`）不包含在仓库中
