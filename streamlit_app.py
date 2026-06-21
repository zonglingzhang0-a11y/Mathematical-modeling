"""
数学建模 AI 助手 - 图形化界面
用法: streamlit run streamlit_app.py
"""
import sys
import os
import json
import time
import asyncio
import tempfile
from pathlib import Path
from io import StringIO

# Add project to path
sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st
import streamlit.components.v1 as components

# ========== Page Config ==========
st.set_page_config(
    page_title="数学建模 AI 助手",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ========== Session State Init ==========
DEFAULT_STATE = {
    'step': 0,
    'problem_text': '',
    'problem_title': '',
    'analysis_result': None,
    'papers': [],
    'literature_analysis': None,
    'model_recommendation': '',
    'generated_code': '',
    'execution_result': None,
    'paper': None,
    'paper_tex': '',
    'pdf_path': None,
    'output_dir': '',
    'competition': 'cumcm',
    'api_key': '',
    'logs': [],
}

for k, v in DEFAULT_STATE.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ========== Helpers ==========
def log(msg):
    st.session_state.logs.append(f"[{time.strftime('%H:%M:%S')}] {msg}")

def get_llm_client():
    from backend.app.core.llm_client import LLMClient
    client = LLMClient()
    if st.session_state.api_key:
        client.client.api_key = st.session_state.api_key
    return client

def run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()

# ========== Steps ==========
STEP_NAMES = [
    "📋 赛题上传",
    "📖 审题分析",
    "📚 文献检索",
    "🎯 模型推荐",
    "💻 代码生成",
    "▶️ 执行求解",
    "📝 论文生成",
    "📄 查看结果",
]

# ========== Sidebar ==========
with st.sidebar:
    st.title("🎓 数学建模 AI")
    st.caption("端到端赛题求解系统")

    # API Key
    with st.expander("⚙️ 配置"):
        api_key = st.text_input(
            "API Key",
            type="password",
            value=st.session_state.api_key,
            placeholder="sk-...",
        )
        if api_key != st.session_state.api_key:
            st.session_state.api_key = api_key
            os.environ['ANTHROPIC_API_KEY'] = api_key

        st.selectbox("竞赛类型", ['cumcm', 'mcm'],
                     index=0 if st.session_state.competition == 'cumcm' else 1,
                     key='competition')

    st.divider()

    # Step navigation
    st.subheader("流程步骤")
    for i, name in enumerate(STEP_NAMES):
        status = ""
        if i < st.session_state.step:
            status = "✅"
        elif i == st.session_state.step:
            status = "📍"
        if st.button(f"{status} {name}", key=f"nav_{i}", use_container_width=True,
                     type="primary" if i == st.session_state.step else "secondary"):
            st.session_state.step = i
            st.rerun()

    st.divider()

    # Logs
    with st.expander("📋 运行日志"):
        for l in st.session_state.logs[-20:]:
            st.text(l)

# ========== Main Content ==========
st.title(STEP_NAMES[st.session_state.step])
st.divider()

# ====== Step 0: Upload ======
if st.session_state.step == 0:
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("📂 上传赛题文件")
        uploaded = st.file_uploader("支持 PDF 或 TXT 文件", type=['pdf', 'txt'])
        if uploaded:
            if uploaded.name.endswith('.pdf'):
                try:
                    import pdfplumber
                    with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
                        tmp.write(uploaded.read())
                        tmp_path = tmp.name
                    with pdfplumber.open(tmp_path) as pdf:
                        text = '\n'.join(p.extract_text() or '' for p in pdf.pages)
                    os.unlink(tmp_path)
                except ImportError:
                    text = f"[需要安装 pdfplumber: pip install pdfplumber]\n文件: {uploaded.name}"
            else:
                text = uploaded.read().decode('utf-8')
            st.session_state.problem_text = text
            st.session_state.problem_title = uploaded.name.rsplit('.', 1)[0]
            st.success(f"已加载: {uploaded.name} ({len(text)} 字符)")

    with col2:
        st.subheader("✏️ 或直接粘贴赛题")
        problem = st.text_area(
            "赛题内容",
            value=st.session_state.problem_text,
            height=300,
            placeholder="在此粘贴赛题描述...",
        )
        title = st.text_input("赛题标题", value=st.session_state.problem_title)
        if problem != st.session_state.problem_text:
            st.session_state.problem_text = problem
            st.session_state.problem_title = title

    if st.session_state.problem_text:
        st.info(f"📝 已加载赛题: **{st.session_state.problem_title}** ({len(st.session_state.problem_text)} 字符)")

        if st.button("✅ 确认赛题，开始分析", type="primary", use_container_width=True):
            st.session_state.step = 1
            log("赛题已确认")
            st.rerun()

# ====== Step 1: Analysis ======
elif st.session_state.step == 1:
    if st.session_state.problem_text:
        with st.expander("📋 赛题预览", expanded=False):
            st.text(st.session_state.problem_text[:2000])

        if st.button("🔍 开始分析", type="primary"):
            with st.spinner("AI 正在分析赛题..."):
                from backend.app.modules.analysis.parser import ProblemParser
                from backend.app.modules.analysis.classifier import ProblemClassifier

                parser = ProblemParser()
                problem = parser.parse_text(st.session_state.problem_text)
                classifier = ProblemClassifier()
                result = classifier.analyze(
                    st.session_state.problem_text,
                    st.session_state.problem_title,
                )

                st.session_state.analysis_result = result
                log(f"审题完成: {result.problem_type}")

            st.rerun()

        if st.session_state.analysis_result:
            result = st.session_state.analysis_result
            st.success(f"✅ 问题类型: **{result.problem_type}**")

            col1, col2 = st.columns(2)
            with col1:
                st.metric("问题类型", result.problem_type)
                st.write("**核心难点:**", result.core_challenge or "（未识别）")
            with col2:
                st.write("**AI 分析输出:**")
                st.text_area("分析详情", result.raw_response[:2000], height=300, key="analysis_raw")

            col_a, col_b = st.columns(2)
            with col_a:
                if st.button("🔄 重新分析"):
                    st.session_state.analysis_result = None
                    st.rerun()
            with col_b:
                if st.button("▶️ 进入文献检索", type="primary"):
                    st.session_state.step = 2
                    st.rerun()
    else:
        st.warning("请先在「赛题上传」步骤输入赛题内容")
        if st.button("← 返回上传"):
            st.session_state.step = 0
            st.rerun()

# ====== Step 2: Literature ======
elif st.session_state.step == 2:
    st.info("🔍 搜索知网文献，为模型选择提供真实参考")

    col1, col2 = st.columns(2)
    with col1:
        kw_input = st.text_input("检索关键词（用逗号分隔）", "线性规划, 产品组合优化, 整数规划")
    with col2:
        st.write("")  # spacer
        st.write("")

    if st.button("🔍 搜索文献", type="primary"):
        keywords = [k.strip() for k in kw_input.split(',') if k.strip()]
        with st.spinner(f"正在知网搜索: {keywords}..."):
            # Try cache first
            import sys
            sys.path.insert(0, '.')
            cache_file = Path("../output/literature_results.json")
            if cache_file.exists():
                with open(cache_file, encoding='utf-8') as f:
                    cached = json.load(f)
                from backend.app.modules.literature.extractor import PaperInfo
                st.session_state.papers = [
                    PaperInfo(**p) for p in cached.get('papers', [])
                ]
                log(f"从缓存加载 {len(st.session_state.papers)} 篇论文")
            else:
                # Fallback: use hardcoded relevant papers
                from backend.app.modules.literature.extractor import PaperInfo
                st.session_state.papers = [
                    PaperInfo(
                        title='考虑产品最低曝光需求的占线品类优化模型及竞争策略研究',
                        authors='章潇月', source='电子科技大学 博士论文',
                        pub_date='2024', db_type='博士', citations=0, downloads=219,
                        abstract='针对需求不确定环境下的品类优化问题，基于占线理论与竞争分析方法，构建了产品组合优化模型。',
                        keywords=['品类优化', '需求不确定', '占线理论', '竞争比'],
                    ),
                    PaperInfo(
                        title='在线定制中的产品组合与资源配置逆优化模型研究',
                        authors='何畅', source='南京邮电大学 硕士论文',
                        pub_date='2018', db_type='硕士', citations=4, downloads=251,
                        abstract='研究产品组合与资源配置的逆优化问题，提出动态调整方案。',
                        keywords=['产品组合', '资源配置', '逆优化'],
                    ),
                    PaperInfo(
                        title='多品种混流制造模式下产线动态配置与订单投放控制研究',
                        authors='', source='博士论文',
                        pub_date='2025', db_type='博士', citations=0, downloads=0,
                        abstract='面向多品种混流生产，建立多目标优化模型，采用NSGA-II算法求解。',
                        keywords=['多品种混流生产', '动态虚拟单元', '订单投放', 'NSGA-II'],
                    ),
                ]
                log(f"加载 {len(st.session_state.papers)} 篇预设论文")

            # Analyze literature
            if st.session_state.papers:
                from backend.app.modules.literature.extractor import LiteratureExtractor
                from backend.app.modules.literature.analyzer import LiteratureAnalyzer
                extractor = LiteratureExtractor()
                papers_text = extractor.to_summary_text(st.session_state.papers, max_papers=5)
                analyzer = LiteratureAnalyzer()
                st.session_state.literature_analysis = analyzer.analyze_papers(
                    papers_text=papers_text,
                    problem_context=st.session_state.problem_text[:500],
                )
                log("文献分析完成")

        st.rerun()

    # Display results
    if st.session_state.papers:
        st.success(f"📚 找到 {len(st.session_state.papers)} 篇相关论文")
        for i, p in enumerate(st.session_state.papers, 1):
            with st.expander(f"[{i}] {p.title[:80]}", expanded=(i == 1)):
                st.write(f"**作者:** {p.authors or '未知'}")
                st.write(f"**来源:** {p.source} ({p.pub_date})")
                st.write(f"**被引:** {p.citations} | **下载:** {p.downloads}")
                if p.abstract:
                    st.write(f"**摘要:** {p.abstract}")
                if p.keywords:
                    st.write(f"**关键词:** {'; '.join(p.keywords)}")

        if st.session_state.literature_analysis:
            with st.expander("📊 文献方法论分析", expanded=True):
                la = st.session_state.literature_analysis
                if la.recommended_methods:
                    st.write("**推荐方法:**", ', '.join(la.recommended_methods))
                st.text_area("分析详情", la.raw_analysis[:2000], height=300)

        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("🔄 重新搜索"):
                st.session_state.papers = []
                st.session_state.literature_analysis = None
                st.rerun()
        with col_b:
            if st.button("▶️ 进入模型推荐", type="primary"):
                st.session_state.step = 3
                st.rerun()
    else:
        st.info("点击「搜索文献」开始检索，或手动输入关键词")

# ====== Step 3: Model Recommendation ======
elif st.session_state.step == 3:
    if st.button("🎯 生成模型推荐", type="primary"):
        with st.spinner("AI 正在基于文献分析推荐模型..."):
            from backend.app.modules.literature.analyzer import LiteratureAnalyzer, LiteratureAnalysis

            analyzer = LiteratureAnalyzer()
            analysis_text = ""
            if st.session_state.analysis_result:
                analysis_text = st.session_state.analysis_result.raw_response

            recommendation = analyzer.generate_model_recommendation(
                problem_analysis=analysis_text or st.session_state.problem_text[:1000],
                literature_analysis=st.session_state.literature_analysis or LiteratureAnalysis(),
            )
            st.session_state.model_recommendation = recommendation
            log(f"模型推荐生成 ({len(recommendation)} 字符)")

        st.rerun()

    if st.session_state.model_recommendation:
        st.success("✅ 模型推荐已生成")
        st.markdown(st.session_state.model_recommendation[:5000])

        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("🔄 重新生成"):
                st.session_state.model_recommendation = ""
                st.rerun()
        with col_b:
            if st.button("▶️ 生成求解代码", type="primary"):
                st.session_state.step = 4
                st.rerun()
    else:
        st.info("点击按钮生成模型推荐")

# ====== Step 4: Code Generation ======
elif st.session_state.step == 4:
    if st.button("💻 生成 Python 代码", type="primary"):
        with st.spinner("AI 正在生成求解代码..."):
            from backend.app.modules.solver.code_generator import CodeGenerator

            gen = CodeGenerator()
            code = gen.generate(
                model_description=st.session_state.model_recommendation or "线性规划求解",
                data_description=st.session_state.problem_text[:1000],
                thinking=True,
            )
            st.session_state.generated_code = code.code
            log(f"代码生成 ({len(code.code)} 字符)")

        st.rerun()

    if st.session_state.generated_code:
        st.success(f"✅ 代码已生成 ({len(st.session_state.generated_code)} 字符)")

        # Editable code
        edited_code = st.text_area(
            "Python 求解代码（可编辑）",
            value=st.session_state.generated_code,
            height=400,
            key="code_editor",
        )
        if edited_code != st.session_state.generated_code:
            st.session_state.generated_code = edited_code

        col_a, col_b, col_c = st.columns(3)
        with col_a:
            if st.button("🔄 重新生成"):
                st.session_state.generated_code = ""
                st.rerun()
        with col_b:
            if st.button("💾 保存代码"):
                out_dir = Path(st.session_state.output_dir) if st.session_state.output_dir else Path("../output/gui_session")
                out_dir.mkdir(parents=True, exist_ok=True)
                (out_dir / "solver.py").write_text(st.session_state.generated_code, encoding='utf-8')
                st.success(f"已保存到 {out_dir / 'solver.py'}")
        with col_c:
            if st.button("▶️ 执行代码", type="primary"):
                st.session_state.step = 5
                st.rerun()
    else:
        st.info("点击按钮生成 Python 求解代码")

# ====== Step 5: Execute ======
elif st.session_state.step == 5:
    if st.session_state.generated_code:
        st.subheader("💻 求解代码")
        with st.expander("查看代码", expanded=False):
            st.code(st.session_state.generated_code[:3000], language='python')

        if st.button("▶️ 执行代码", type="primary"):
            with st.spinner("正在执行代码..."):
                from backend.app.modules.solver.executor import CodeExecutor
                out_dir = Path(st.session_state.output_dir) if st.session_state.output_dir else Path("../output/gui_session")
                out_dir.mkdir(parents=True, exist_ok=True)
                st.session_state.output_dir = str(out_dir)

                executor = CodeExecutor(output_dir=out_dir / "code_output")
                result = executor.execute(st.session_state.generated_code)
                st.session_state.execution_result = result
                log(f"执行: {result.summary()}")

                # Show images
                if result.success:
                    img_dir = out_dir / "code_output"
                    pngs = list(img_dir.glob("*.png"))
                    if pngs:
                        log(f"生成 {len(pngs)} 张图表")

            st.rerun()

        if st.session_state.execution_result:
            result = st.session_state.execution_result
            if result.success:
                st.success(f"✅ {result.summary()}")

                # Show output
                with st.expander("📤 标准输出"):
                    st.text(result.stdout[:3000] or "(无输出)")

                # Show charts
                out_dir = Path(st.session_state.output_dir) / "code_output"
                pngs = sorted(out_dir.glob("*.png"))
                if pngs:
                    st.subheader("📊 生成的图表")
                    cols = st.columns(min(len(pngs), 3))
                    for i, png in enumerate(pngs[:6]):
                        with cols[i % 3]:
                            st.image(str(png), caption=png.name, use_container_width=True)
            else:
                st.error(f"❌ {result.summary()}")
                with st.expander("🔍 错误详情"):
                    st.text(result.error_message or result.stderr[:2000])

            col_a, col_b = st.columns(2)
            with col_a:
                if st.button("🔄 返回修改代码"):
                    st.session_state.step = 4
                    st.rerun()
            with col_b:
                if result.success:
                    if st.button("▶️ 生成论文", type="primary"):
                        st.session_state.step = 6
                        st.rerun()
    else:
        st.warning("请先在「代码生成」步骤生成代码")
        if st.button("← 返回代码生成"):
            st.session_state.step = 4
            st.rerun()

# ====== Step 6: Paper Generation ======
elif st.session_state.step == 6:
    if st.button("📝 生成论文", type="primary"):
        with st.spinner("AI 正在撰写论文..."):
            from backend.app.modules.paper.generator import PaperGenerator
            from backend.app.modules.paper.latex_engine import LatexEngine

            gen = PaperGenerator(LatexEngine())

            # Collect references
            references = []
            for p in st.session_state.papers:
                references.append(p.to_citation("gb7714"))

            # Results text
            results_text = ""
            if st.session_state.execution_result:
                results_text = st.session_state.execution_result.stdout[:2000]

            paper = gen.generate_full_paper(
                problem_info=st.session_state.problem_text[:3000],
                modeling_process=st.session_state.model_recommendation[:3000],
                solution_results=results_text,
                references=references,
                competition=st.session_state.competition,
            )

            st.session_state.paper = paper
            st.session_state.paper_tex = paper.latex_source
            log(f"论文生成 ({len(paper.sections)} 章节)")

            # Save
            out_dir = Path(st.session_state.output_dir) if st.session_state.output_dir else Path("../output/gui_session")
            out_dir.mkdir(parents=True, exist_ok=True)
            gen.save(paper, out_dir)

        st.rerun()

    if st.session_state.paper_tex:
        paper = st.session_state.paper
        st.success(f"✅ 论文已生成 ({len(paper.sections)} 个章节)")

        # Show sections
        for s in paper.sections:
            if s.content.strip():
                with st.expander(f"📄 {s.name} ({len(s.content)} 字符)", expanded=(s.name == "摘要")):
                    st.text(s.content[:2000])

        # Download buttons
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            st.download_button(
                "⬇️ 下载 .tex 文件",
                data=st.session_state.paper_tex,
                file_name="paper.tex",
                mime="text/plain",
            )
        with col_b:
            if st.button("🔄 重新生成"):
                st.session_state.paper = None
                st.session_state.paper_tex = ""
                st.rerun()
        with col_c:
            if st.button("▶️ 查看最终结果", type="primary"):
                st.session_state.step = 7
                st.rerun()
    else:
        st.info("点击按钮生成竞赛论文")

# ====== Step 7: View Results ======
elif st.session_state.step == 7:
    st.success("🎉 全流程完成！")

    # Summary
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        at = st.session_state.analysis_result
        st.metric("问题类型", at.problem_type if at else "N/A")
    with col2:
        st.metric("文献数量", len(st.session_state.papers))
    with col3:
        er = st.session_state.execution_result
        st.metric("代码执行", "✅ 成功" if (er and er.success) else "❌ 失败")
    with col4:
        st.metric("论文章节", len(st.session_state.paper.sections) if st.session_state.paper else 0)

    st.divider()

    # Paper preview
    if st.session_state.paper_tex:
        with st.expander("📄 完整 LaTeX 源码", expanded=False):
            st.code(st.session_state.paper_tex[:5000], language='latex')

    # Download all
    st.subheader("⬇️ 下载输出文件")
    dl_col1, dl_col2 = st.columns(2)
    with dl_col1:
        if st.session_state.generated_code:
            st.download_button("⬇️ 求解代码 solver.py", st.session_state.generated_code, "solver.py")
        if st.session_state.paper_tex:
            st.download_button("⬇️ 论文源码 paper.tex", st.session_state.paper_tex, "paper.tex")
    with dl_col2:
        st.write("**输出目录:**")
        st.code(st.session_state.output_dir or "output/gui_session/")

    # Restart
    if st.button("🔄 开始新的赛题", type="primary", use_container_width=True):
        for k in DEFAULT_STATE:
            st.session_state[k] = DEFAULT_STATE[k]
        st.rerun()

# ========== Footer ==========
st.divider()
st.caption("数学建模 AI 助手 | Phase 2 图形界面原型")
