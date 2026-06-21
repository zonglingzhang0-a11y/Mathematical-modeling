"""文献信息提取器 - 从检索结果中提取结构化信息"""
import json
from dataclasses import dataclass, field

from .cnki_search import SearchResult, SearchSession


@dataclass
class PaperInfo:
    """单篇论文的完整信息"""
    # 元数据
    title: str
    authors: str = ""
    source: str = ""            # 期刊/机构
    pub_date: str = ""
    db_type: str = ""           # 期刊/硕士/博士/会议
    citations: int = 0
    downloads: int = 0
    is_core: bool = False

    # 内容
    abstract: str = ""
    keywords: list[str] = field(default_factory=list)
    article_structure: str = ""
    methodology: str = ""       # 使用的方法（由 LLM 分析）
    innovation: str = ""        # 创新点

    # 引用
    url: str = ""

    def to_citation(self, style: str = "gb7714") -> str:
        """生成参考文献引用格式

        Args:
            style: 引用格式，支持 gb7714（国标）/ apa
        """
        if style == "gb7714":
            return self._gb7714_citation()
        return self._apa_citation()

    def _gb7714_citation(self) -> str:
        """GB/T 7714 格式"""
        authors = self.authors.replace(';', ',').replace('；', ',')
        parts = [
            f"{authors}.",
            f"{self.title}[{self._db_type_letter()}].",
            f"{self.source},",
            f"{self.pub_date}." if self.pub_date else "",
        ]
        return ' '.join(filter(None, parts))

    def _apa_citation(self) -> str:
        """APA 格式"""
        authors = self.authors.replace(';', ', ')
        return f"{authors} ({self.pub_date[:4]}). {self.title}. {self.source}."

    def _db_type_letter(self) -> str:
        types = {"期刊": "J", "硕士": "D", "博士": "D", "会议": "C", "图书": "M"}
        return types.get(self.db_type, "J")


class LiteratureExtractor:
    """从检索结果中提取和结构化文献信息"""

    def extract_from_sessions(
        self,
        sessions: list[SearchSession],
        fetch_details: bool = True,
        searcher=None,  # CNKISearcher instance
    ) -> list[PaperInfo]:
        """从多轮检索会话中提取论文信息

        Args:
            sessions: 检索会话列表
            fetch_details: 是否获取论文详情
            searcher: CNKISearcher 实例（用于打开详情页）
        """
        papers = []
        seen_titles = set()

        for session in sessions:
            for result in session.results:
                if result.title in seen_titles:
                    continue
                seen_titles.add(result.title)

                paper = PaperInfo(
                    title=result.title,
                    authors=result.authors,
                    source=result.source,
                    pub_date=result.pub_date,
                    db_type=result.db_type,
                    citations=result.citations,
                    downloads=result.downloads,
                    is_core=result.is_core,
                    abstract=result.abstract,
                    keywords=[k.strip() for k in result.keywords.split(';') if k.strip()],
                    article_structure=result.article_structure,
                    url=result.url,
                )
                papers.append(paper)

        return papers

    def to_summary_text(self, papers: list[PaperInfo], max_papers: int = 10) -> str:
        """将论文列表转化为摘要文本（供 LLM 分析用）

        Args:
            papers: 论文列表
            max_papers: 最多包含的论文数
        """
        lines = []
        lines.append(f"共检索到 {len(papers)} 篇相关论文。\n")
        lines.append("=" * 60)

        for i, paper in enumerate(papers[:max_papers], 1):
            core_tag = "【核心期刊】" if paper.is_core else ""
            lines.append(f"\n## 论文 {i} {core_tag}")
            lines.append(f"标题: {paper.title}")
            lines.append(f"作者: {paper.authors}")
            lines.append(f"来源: {paper.source} ({paper.pub_date})")
            lines.append(f"被引: {paper.citations} | 下载: {paper.downloads}")
            lines.append(f"类型: {paper.db_type}")
            if paper.abstract:
                lines.append(f"摘要: {paper.abstract}")
            if paper.keywords:
                lines.append(f"关键词: {'; '.join(paper.keywords)}")
            if paper.article_structure:
                lines.append(f"文章结构:\n{paper.article_structure}")
            lines.append(f"\n引用: {paper.to_citation('gb7714')}")
            lines.append("-" * 40)

        return '\n'.join(lines)

    def export_json(self, papers: list[PaperInfo], filepath: str) -> None:
        """导出为 JSON 文件"""
        data = []
        for p in papers:
            data.append({
                "title": p.title,
                "authors": p.authors,
                "source": p.source,
                "pub_date": p.pub_date,
                "citations": p.citations,
                "is_core": p.is_core,
                "abstract": p.abstract,
                "keywords": p.keywords,
                "citation": p.to_citation("gb7714"),
            })

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
