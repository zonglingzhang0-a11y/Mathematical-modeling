"""数学建模 AI 助手 - CLI 入口

用法:
    # 从文本文件运行
    python -m mathmodel run problem.txt

    # 从 PDF 运行
    python -m mathmodel run problem.pdf

    # 交互模式
    python -m mathmodel interactive

    # 只做文献检索
    python -m mathmodel search "数学建模 层次分析法"
"""
import argparse
import asyncio
import sys
from pathlib import Path

# 确保能找到模块
sys.path.insert(0, str(Path(__file__).parent.parent))


def main():
    parser = argparse.ArgumentParser(
        description="数学建模 AI 助手 - 端到端赛题求解系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m mathmodel run problem.pdf              # 从 PDF 运行全流程
  python -m mathmodel run problem.txt              # 从文本文件运行
  python -m mathmodel run --no-literature problem.pdf  # 跳过文献检索
  python -m mathmodel search "数学建模 综合评价"    # 只做文献检索
  python -m mathmodel interactive                   # 交互模式
        """,
    )

    subparsers = parser.add_subparsers(dest='command', help='子命令')

    # run 命令
    run_parser = subparsers.add_parser('run', help='运行全流程')
    run_parser.add_argument('input', help='赛题文件路径（支持 PDF/TXT）或赛题文本')
    run_parser.add_argument('--no-literature', action='store_true',
                            help='跳过文献检索')
    run_parser.add_argument('--core-only', action='store_true',
                            help='只看核心期刊')
    run_parser.add_argument('--min-citations', type=int, default=0,
                            help='最低被引次数（默认 0）')
    run_parser.add_argument('--skip-execution', action='store_true',
                            help='跳过代码执行')
    run_parser.add_argument('--skip-pdf', action='store_true',
                            help='跳过 PDF 编译')
    run_parser.add_argument('--competition', choices=['cumcm', 'mcm'],
                            default='cumcm', help='竞赛类型')
    run_parser.add_argument('--output', '-o', help='输出目录')

    # search 命令
    search_parser = subparsers.add_parser('search', help='文献检索')
    search_parser.add_argument('keywords', nargs='+', help='检索关键词')
    search_parser.add_argument('--core-only', action='store_true',
                               help='只看核心期刊')
    search_parser.add_argument('--max', type=int, default=15,
                               help='最多结果数')

    # interactive 命令
    subparsers.add_parser('interactive', help='交互模式')

    args = parser.parse_args()

    if args.command == 'run':
        asyncio.run(_run_pipeline(args))
    elif args.command == 'search':
        asyncio.run(_run_search(args))
    elif args.command == 'interactive':
        _run_interactive()
    else:
        parser.print_help()


async def _run_pipeline(args):
    """执行全流程"""
    from backend.app.services.pipeline import Pipeline

    output_dir = Path(args.output) if args.output else None
    pipeline = Pipeline(output_dir=output_dir)

    # 判断输入类型
    input_path = Path(args.input)
    if input_path.exists() and input_path.is_file():
        print(f"📂 读取文件: {input_path}")
        state = await pipeline.run_file(
            str(input_path),
            use_literature=not args.no_literature,
            min_citations=args.min_citations,
            core_only=args.core_only,
            skip_code_execution=args.skip_execution,
            skip_latex_compile=args.skip_pdf,
            competition=args.competition,
        )
    else:
        # 视为纯文本
        state = await pipeline.run(
            problem_text=args.input,
            use_literature=not args.no_literature,
            min_citations=args.min_citations,
            core_only=args.core_only,
            skip_code_execution=args.skip_execution,
            skip_latex_compile=args.skip_pdf,
            competition=args.competition,
        )

    # 输出摘要
    print("\n" + "=" * 60)
    print("📊 流水线执行摘要")
    print("=" * 60)
    summary = state.to_dict()
    for key, value in summary.items():
        print(f"  {key}: {value}")


async def _run_search(args):
    """只执行文献检索"""
    from backend.app.modules.literature.cnki_search import CNKISearcher
    from backend.app.modules.literature.extractor import LiteratureExtractor

    keywords = args.keywords if isinstance(args.keywords, list) else [args.keywords]

    print(f"🔍 检索关键词: {keywords}")
    async with CNKISearcher(headless=True) as searcher:
        sessions = await searcher.search(
            keywords=keywords,
            max_results=args.max,
            core_only=args.core_only,
        )

    extractor = LiteratureExtractor()
    all_papers = extractor.extract_from_sessions(sessions)

    print(f"\n找到 {len(all_papers)} 篇论文:")
    print("-" * 60)
    for i, paper in enumerate(all_papers[:20], 1):
        core_tag = "【核心】" if paper.is_core else ""
        print(f"{i}. {core_tag} {paper.title}")
        print(f"   作者: {paper.authors} | {paper.source} | {paper.pub_date}")
        print(f"   被引: {paper.citations} | 下载: {paper.downloads}")
        if paper.abstract:
            print(f"   摘要: {paper.abstract[:150]}...")
        print()


def _run_interactive():
    """交互模式"""
    print("=" * 60)
    print("🎓 数学建模 AI 助手 - 交互模式")
    print("=" * 60)
    print("\n请输入赛题文本（支持多行输入）。")
    print("输入 END 或 Ctrl+D 结束输入。\n")

    lines = []
    try:
        while True:
            line = input()
            if line.strip() == 'END':
                break
            lines.append(line)
    except EOFError:
        pass

    if not lines:
        print("未输入任何内容，退出。")
        return

    problem_text = '\n'.join(lines)
    print(f"\n收到 {len(problem_text)} 字符的赛题描述。")

    # 简化版交互流程
    asyncio.run(_interactive_flow(problem_text))


async def _interactive_flow(problem_text: str):
    """交互模式的核心流程"""
    from backend.app.modules.analysis.parser import ProblemParser
    from backend.app.modules.analysis.classifier import ProblemClassifier
    from backend.app.modules.literature.analyzer import LiteratureAnalyzer
    from backend.app.modules.solver.code_generator import CodeGenerator
    from backend.app.modules.solver.executor import CodeExecutor
    from backend.app.config import config
    from pathlib import Path

    output_dir = config.output_dir / f"interactive_{int(__import__('time').time())}"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Step 1: 解析
    print("\n📖 分析赛题...")
    parser = ProblemParser()
    problem = parser.parse_text(problem_text)
    classifier = ProblemClassifier()
    analysis = classifier.analyze(problem_text, problem.title)
    print(f"   问题类型: {analysis.problem_type}")

    # Step 2: 问用户选择模型
    print("\n📚 基于分析，推荐以下方法方向：")
    analyzer = LiteratureAnalyzer()
    keywords = analyzer.generate_search_strategy(analysis.raw_response)
    if keywords:
        for i, kw in enumerate(keywords[:5], 1):
            print(f"   {i}. {kw}")

    print("\n💡 现在你可以:")
    print("   1. 选择一个方向深入了解")
    print("   2. 告诉我你想用的数学模型")
    print("   3. 输入 'help' 查看更多选项")

    while True:
        try:
            cmd = input("\n>>> ").strip()
            if cmd.lower() in ('quit', 'exit', 'q'):
                break
            elif cmd.lower() == 'help':
                print("命令: model <名称> - 选择模型 | solve - 生成代码 | quit - 退出")
            elif cmd.lower().startswith('model '):
                model_name = cmd[6:].strip()
                print(f"已选择模型: {model_name}")
                # 生成代码
                gen = CodeGenerator()
                code = gen.generate(
                    model_description=f"使用 {model_name} 方法求解以下问题:\n{problem_text[:2000]}",
                    thinking=True,
                )
                code_path = output_dir / "solver.py"
                gen.save_code(code, code_path)
                print(f"代码已保存到 {code_path}")
            elif cmd.lower() == 'solve':
                # 执行已有代码
                code_path = output_dir / "solver.py"
                if code_path.exists():
                    code = code_path.read_text(encoding='utf-8')
                    executor = CodeExecutor(output_dir=output_dir)
                    result = executor.execute(code)
                    print(result.summary())
                    print(result.stdout[:1000] if result.stdout else "")
                else:
                    print("请先输入 'model <名称>' 生成代码")
            else:
                print(f"未知命令: {cmd}")
        except (EOFError, KeyboardInterrupt):
            break

    print("\n👋 再见！")


if __name__ == '__main__':
    main()
