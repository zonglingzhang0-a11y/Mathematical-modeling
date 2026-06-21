"""全流程流水线编排器 - 将审题→文献→建模→求解→论文串联为一条流水线"""
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..config import config
from ..modules.analysis.parser import ProblemParser, ProblemText
from ..modules.analysis.classifier import ProblemClassifier, ProblemAnalysis
from ..modules.literature.cnki_search import CNKISearcher, SearchSession
from ..modules.literature.extractor import LiteratureExtractor, PaperInfo
from ..modules.literature.analyzer import LiteratureAnalyzer, LiteratureAnalysis
from ..modules.solver.code_generator import CodeGenerator, GeneratedCode
from ..modules.solver.executor import CodeExecutor, ExecutionResult
from ..modules.solver.validator import ResultValidator, ValidationResult
from ..modules.paper.generator import PaperGenerator, Paper
from ..modules.paper.latex_engine import LatexEngine
from ..modules.paper.compiler import LatexCompiler


@dataclass
class PipelineState:
    """流水线状态，记录每一步的产出"""
    # Phase 1: 审题
    problem_text: Optional[ProblemText] = None
    problem_analysis: Optional[ProblemAnalysis] = None

    # Phase 2: 文献检索
    search_sessions: list[SearchSession] = field(default_factory=list)
    papers: list[PaperInfo] = field(default_factory=list)
    literature_analysis: Optional[LiteratureAnalysis] = None

    # Phase 3: 模型推荐
    model_recommendation: str = ""
    selected_model: str = ""

    # Phase 4: 代码生成与执行
    generated_code: Optional[GeneratedCode] = None
    execution_result: Optional[ExecutionResult] = None
    validation_result: Optional[ValidationResult] = None

    # Phase 5: 论文
    paper: Optional[Paper] = None
    pdf_path: Optional[Path] = None

    # 元数据
    session_id: str = ""
    start_time: float = 0.0
    output_dir: Path = field(default_factory=Path)

    def to_dict(self) -> dict:
        """序列化为字典"""
        return {
            "session_id": self.session_id,
            "problem_type": self.problem_analysis.problem_type if self.problem_analysis else "",
            "model_recommendation": self.model_recommendation[:500],
            "selected_model": self.selected_model,
            "papers_count": len(self.papers),
            "core_papers_count": sum(1 for p in self.papers if p.is_core),
            "execution_success": self.execution_result.success if self.execution_result else False,
            "execution_time": self.execution_result.execution_time if self.execution_result else 0.0,
            "validation_score": self.validation_result.overall_score if self.validation_result else 0.0,
            "paper_sections": len(self.paper.sections) if self.paper else 0,
            "pdf_generated": self.pdf_path is not None,
            "output_dir": str(self.output_dir),
        }

    def save(self, filepath: Path) -> None:
        """保存状态为 JSON"""
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)


class Pipeline:
    """数学建模全流程流水线

    用法:
        pipeline = Pipeline()
        state = await pipeline.run("赛题文本...")
        # 或者
        state = await pipeline.run_pdf("problem.pdf")
    """

    def __init__(self, output_dir: Optional[Path] = None):
        self.output_dir = Path(output_dir) if output_dir else config.output_dir

        # 初始化各模块
        self.parser = ProblemParser()
        self.classifier = ProblemClassifier()
        self.extractor = LiteratureExtractor()
        self.analyzer = LiteratureAnalyzer()
        self.code_generator = CodeGenerator()
        self.code_executor = CodeExecutor(
            output_dir=self.output_dir / "code_output",
            timeout=config.code_timeout,
        )
        self.validator = ResultValidator()
        self.latex_engine = LatexEngine()
        self.paper_generator = PaperGenerator(latex_engine=self.latex_engine)
        self.latex_compiler = LatexCompiler()

    async def run(
        self,
        problem_text: str,
        problem_title: str = "",
        use_literature: bool = True,
        min_citations: int = 0,
        core_only: bool = False,
        skip_code_execution: bool = False,
        skip_latex_compile: bool = False,
        competition: str = "cumcm",
    ) -> PipelineState:
        """运行全流程

        Args:
            problem_text: 赛题文本
            problem_title: 赛题标题
            use_literature: 是否检索文献
            min_citations: 最低被引数
            core_only: 只看核心期刊
            skip_code_execution: 跳过代码执行
            skip_latex_compile: 跳过 LaTeX 编译
            competition: 竞赛类型
        """
        session_id = f"mm_{int(time.time())}"
        output_dir = self.output_dir / session_id
        output_dir.mkdir(parents=True, exist_ok=True)

        state = PipelineState(
            session_id=session_id,
            start_time=time.time(),
            output_dir=output_dir,
        )

        print("=" * 60)
        print(f"🚀 数学建模 AI 助手 - 会话 {session_id}")
        print("=" * 60)

        # ========================================
        # Phase 1: 审题
        # ========================================
        print("\n📖 Phase 1/5: 审题分析...")
        state.problem_text = self.parser.parse_text(problem_text)
        state.problem_analysis = self.classifier.analyze(
            problem_text=problem_text,
            title=problem_title or state.problem_text.title,
        )
        print(f"   问题类型: {state.problem_analysis.problem_type}")
        print(f"   核心难点: {state.problem_analysis.core_challenge}")

        # ========================================
        # Phase 2: 文献检索
        # ========================================
        if use_literature:
            print("\n📚 Phase 2/5: 文献检索...")

            # 生成检索策略
            search_kws = self.analyzer.generate_search_strategy(
                problem_analysis=state.problem_analysis.raw_response
            )
            if not search_kws:
                search_kws = [state.problem_analysis.problem_type, "数学建模"]
            print(f"   检索词: {search_kws}")

            # 知网搜索（支持预搜索 JSON 文件）
            literature_file = output_dir.parent / "literature_results.json"
            if literature_file.exists():
                print(f"   从缓存加载文献: {literature_file}")
                import json
                with open(literature_file, encoding='utf-8') as lf:
                    cached = json.load(lf)
                from backend.app.modules.literature.extractor import PaperInfo
                state.papers = [
                    PaperInfo(**p) for p in cached.get('papers', [])
                ]
                print(f"   加载了 {len(state.papers)} 篇论文")
            else:
                try:
                    async with CNKISearcher(headless=False) as searcher:
                        sessions = await searcher.search(
                            keywords=search_kws[:3],
                            max_results=10,
                            min_citations=min_citations,
                            core_only=core_only,
                        )
                        state.search_sessions = sessions

                        # 提取论文信息
                        state.papers = self.extractor.extract_from_sessions(
                            sessions, fetch_details=False
                        )
                        print(f"   找到 {len(state.papers)} 篇论文 "
                              f"(核心: {sum(1 for p in state.papers if p.is_core)})")

                except Exception as e:
                    print(f"   ⚠️ 文献检索跳过（{e}），继续流程...")

            # 分析文献方法论
            if state.papers:
                papers_text = self.extractor.to_summary_text(state.papers, max_papers=8)
                state.literature_analysis = self.analyzer.analyze_papers(
                    papers_text=papers_text,
                    problem_context=problem_text[:500],
                )
                print(f"   推荐方法: {state.literature_analysis.recommended_methods[:3]}")

        # ========================================
        # Phase 3: 模型推荐
        # ========================================
        print("\n🎯 Phase 3/5: 模型推荐...")
        lit_summary = ""
        if state.literature_analysis:
            lit_summary = state.literature_analysis.raw_analysis

        state.model_recommendation = self.analyzer.generate_model_recommendation(
            problem_analysis=state.problem_analysis.raw_response,
            literature_analysis=state.literature_analysis or LiteratureAnalysis(),
        )
        print(f"   模型推荐已生成 ({len(state.model_recommendation)} 字符)")
        # 保存推荐结果
        (output_dir / "model_recommendation.md").write_text(
            state.model_recommendation, encoding='utf-8'
        )
        state.selected_model = state.model_recommendation[:2000]

        # ========================================
        # Phase 4: 代码生成与执行
        # ========================================
        print("\n💻 Phase 4/5: 代码生成与求解...")

        # 生成代码
        state.generated_code = self.code_generator.generate(
            model_description=state.model_recommendation[:3000],
            data_description=problem_text[:1000],
            thinking=True,
        )
        print(f"   代码已生成 ({len(state.generated_code.code)} 字符)")
        code_path = output_dir / "solver.py"
        self.code_generator.save_code(state.generated_code, code_path)

        if not skip_code_execution:
            # 安装依赖
            if state.generated_code.required_packages:
                print(f"   安装依赖: {state.generated_code.required_packages}")
                self.code_executor.install_packages(state.generated_code.required_packages)

            # 执行代码
            print("   执行代码...")
            state.execution_result = self.code_executor.execute(
                state.generated_code.code
            )
            print(f"   {state.execution_result.summary()}")

            # 拷贝生成的图片到论文目录
            import shutil
            code_output = self.code_executor.output_dir
            paper_dir = output_dir
            for png in code_output.glob("*.png"):
                dest = paper_dir / png.name
                shutil.copy2(png, dest)

            # 验证结果
            if state.execution_result.success:
                state.validation_result = self.validator.validate(
                    model_description=state.selected_model[:1000],
                    execution_stdout=state.execution_result.stdout,
                    execution_stderr=state.execution_result.stderr,
                    chart_count=len(state.execution_result.output_files),
                )
                print(f"   验证评分: {state.validation_result.overall_score}/10")

        # ========================================
        # Phase 5: 论文生成
        # ========================================
        print("\n📝 Phase 5/5: 论文生成...")

        # 收集参考文献
        references = []
        for p in state.papers:
            references.append(p.to_citation("gb7714"))

        # 构建求解结果描述
        results_text = ""
        if state.execution_result:
            results_text = state.execution_result.stdout[:2000]
        if state.validation_result:
            results_text += f"\n\n验证评价: {state.validation_result.overall_score}/10"

        # 生成论文
        state.paper = self.paper_generator.generate_full_paper(
            problem_info=problem_text[:3000],
            modeling_process=state.model_recommendation[:3000],
            solution_results=results_text,
            references=references,
            competition=competition,
        )
        print(f"   论文已生成 ({len(state.paper.sections)} 个章节)")

        # 保存 .tex
        tex_path = self.paper_generator.save(state.paper, output_dir)

        # 编译 PDF
        if not skip_latex_compile:
            state.pdf_path = self.latex_compiler.compile(tex_path, output_dir)

        # ========================================
        # 保存状态
        # ========================================
        state.save(output_dir / "pipeline_state.json")

        elapsed = time.time() - state.start_time
        print(f"\n{'=' * 60}")
        print(f"✅ 全流程完成！耗时 {elapsed:.0f}s")
        print(f"📂 输出目录: {output_dir}")
        if state.pdf_path:
            print(f"📄 论文 PDF: {state.pdf_path}")
        else:
            print(f"📝 论文 TeX: {tex_path}")
        print(f"{'=' * 60}")

        return state

    async def run_pdf(self, pdf_path: str, **kwargs) -> PipelineState:
        """从 PDF 文件运行全流程"""
        problem_text = self.parser.parse(pdf_path)
        return await self.run(
            problem_text=problem_text.raw_text,
            problem_title=problem_text.title,
            **kwargs,
        )

    async def run_file(self, filepath: str, **kwargs) -> PipelineState:
        """从任意文件运行全流程"""
        path = Path(filepath)
        if path.suffix.lower() == '.pdf':
            return await self.run_pdf(filepath, **kwargs)
        else:
            text = path.read_text(encoding='utf-8')
            return await self.run(text, **kwargs)
