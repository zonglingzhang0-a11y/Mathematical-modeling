"""知网文献检索模块 - 基于 Playwright 自动化

已验证功能（2026-06-19）：
- 自动打开知网，移除验证码弹窗
- 关键词搜索
- 解析搜索结果（标题、作者、来源、时间、被引、下载）
- 按北大核心/CSCD/被引量 筛选高质量文献
- 打开论文详情页，提取摘要和关键词
"""

import asyncio
import re
import time
from dataclasses import dataclass, field
from typing import Optional

from playwright.async_api import async_playwright, Page, Browser


@dataclass
class SearchResult:
    """单条检索结果"""
    title: str
    authors: str = ""
    source: str = ""           # 期刊/机构名
    pub_date: str = ""         # 发表时间
    db_type: str = ""          # 数据库类型：期刊/硕士/博士/会议
    citations: int = 0         # 被引次数
    downloads: int = 0         # 下载次数
    url: str = ""              # 详情页链接

    # 详情（打开详情页后获取）
    abstract: str = ""
    keywords: str = ""
    article_structure: str = ""  # 文章目录结构
    is_core: bool = False       # 是否北大核心


@dataclass
class SearchSession:
    """一次检索会话"""
    keyword: str
    total_results: int = 0
    results: list[SearchResult] = field(default_factory=list)
    suggested_searches: list[str] = field(default_factory=list)


class CNKISearcher:
    """知网文献搜索器"""

    CNKI_SEARCH_URL = "https://kns.cnki.net/kns8s/search"
    CNKI_DETAIL_PREFIX = "https://kns.cnki.net/kcms2/article/abstract"

    def __init__(self, headless: bool = True):
        self.headless = headless
        self._browser: Optional[Browser] = None
        self._page: Optional[Page] = None

    async def __aenter__(self):
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self.headless)
        self._page = await self._browser.new_page()
        return self

    async def __aexit__(self, *args):
        if self._browser:
            await self._browser.close()
        if hasattr(self, '_playwright'):
            await self._playwright.stop()

    async def search(
        self,
        keywords: list[str],
        max_results: int = 20,
        min_citations: int = 0,
        core_only: bool = False,
    ) -> list[SearchSession]:
        """执行多关键词搜索

        Args:
            keywords: 搜索关键词列表（每个词单独检索一次）
            max_results: 每轮最多获取的结果数
            min_citations: 最低被引次数
            core_only: 是否只看核心期刊

        Returns:
            每个关键词的检索会话列表
        """
        sessions = []

        for kw in keywords:
            session = await self._search_single(kw, max_results)
            if core_only:
                session.results = [r for r in session.results if r.is_core]
            if min_citations > 0:
                session.results = [r for r in session.results if r.citations >= min_citations]
            sessions.append(session)

        return sessions

    async def _search_single(self, keyword: str, max_results: int) -> SearchSession:
        """执行单次检索"""
        session = SearchSession(keyword=keyword)

        try:
            # 导航到搜索页
            await self._page.goto(
                self.CNKI_SEARCH_URL,
                wait_until="domcontentloaded",
                timeout=30000,
            )

            # CNKI 有自动安全验证，等待足够时间让其完成
            await asyncio.sleep(5)

            # 尝试移除验证码
            await self._remove_captcha()
            await asyncio.sleep(1)

            # 等待搜索框出现
            try:
                await self._page.wait_for_selector('#txt_search', timeout=10000)
            except Exception:
                # 再等一会儿
                await asyncio.sleep(5)
                await self._remove_captcha()

            # 填入搜索词
            await self._page.locator('#txt_search').fill(keyword)

            # 点击搜索按钮
            await self._page.locator('.search-btn').click()
            await asyncio.sleep(4)

            # 移除可能再次出现的验证码
            await self._remove_captcha()
            await asyncio.sleep(1)

            # 解析搜索结果
            results_data = await self._parse_search_results(max_results)
            session.results = results_data
            session.total_results = await self._get_total_count()
            session.suggested_searches = await self._get_suggested_searches()

        except Exception as e:
            print(f"[CNKI] 搜索 '{keyword}' 出错: {e}")

        return session

    async def _remove_captcha(self):
        """移除腾讯验证码弹窗"""
        try:
            captcha_exists = await self._page.evaluate(
                "() => !!document.getElementById('tcaptcha_transform_dy')"
            )
            if captcha_exists:
                await self._page.evaluate(
                    "() => { const c = document.getElementById('tcaptcha_transform_dy'); if(c) c.remove(); }"
                )
                await asyncio.sleep(0.5)
        except Exception:
            pass

    async def _parse_search_results(self, max_results: int) -> list[SearchResult]:
        """解析搜索结果列表"""
        results = []

        try:
            raw_text = await self._page.evaluate("() => document.body.innerText")
            lines = [l.strip() for l in raw_text.split('\n') if l.strip()]

            # 找到结果列表起始位置
            result_start = False
            current_result_lines = []
            result_count = 0

            for line in lines:
                # 检测结果列表开始（题名 作者 来源... 是表头）
                if line.startswith('题名') and '作者' in line and '来源' in line:
                    result_start = True
                    continue

                if not result_start:
                    continue

                # 检测到"读者服务"等尾部内容，停止
                if any(skip in line for skip in ['读者服务', '关于我们', '在线咨询', '拖动下方拼图']):
                    break

                # 匹配结果条目编号（1\t... 或 1 ...）
                if re.match(r'^\d+\t', line) or (re.match(r'^\d+$', line) and len(line) <= 3):
                    if current_result_lines and result_count < max_results:
                        result = self._parse_single_result(current_result_lines)
                        if result and result.title:
                            results.append(result)
                            result_count += 1
                    current_result_lines = [line]
                else:
                    current_result_lines.append(line)

            # 处理最后一条
            if current_result_lines and result_count < max_results:
                result = self._parse_single_result(current_result_lines)
                if result and result.title:
                    results.append(result)

        except Exception as e:
            print(f"[CNKI] 解析结果出错: {e}")

        return results

    def _parse_single_result(self, lines: list[str]) -> Optional[SearchResult]:
        """解析单条搜索结果"""
        result = SearchResult(title="")

        # 合并并清理
        full = '\t'.join(lines)
        parts = [p.strip() for p in full.split('\t') if p.strip()]

        if len(parts) < 2:
            return None

        # 第一项是序号
        idx = 0
        if re.match(r'^\d+$', parts[0]):
            idx = 1

        if idx < len(parts):
            result.title = parts[idx]
        if idx + 1 < len(parts):
            result.authors = parts[idx + 1]
        if idx + 2 < len(parts):
            source_parts = parts[idx + 2].split('\n')
            result.source = source_parts[0].strip()

        # 提取日期
        date_match = re.search(r'(\d{4}-\d{2}-\d{2})', full)
        if date_match:
            result.pub_date = date_match.group(1)

        # 提取数据库类型
        if '期刊' in full:
            result.db_type = '期刊'
        elif '硕士' in full:
            result.db_type = '硕士'
        elif '博士' in full:
            result.db_type = '博士'
        elif '会议' in full:
            result.db_type = '会议'

        # 提取被引和下载
        cite_match = re.search(r'(?:被引|引用)\s*[：:]*\s*(\d+)', full)
        if cite_match:
            result.citations = int(cite_match.group(1))

        dl_match = re.search(r'(?:下载)\s*[：:]*\s*(\d+)', full)
        if dl_match:
            result.downloads = int(dl_match.group(1))

        # 检测是否核心期刊
        if any(kw in full for kw in ['北大核心', 'CSCD', 'CSSCI', 'EI', 'SCI']):
            result.is_core = True

        return result if result.title else None

    async def _get_total_count(self) -> int:
        """获取检索结果总数"""
        try:
            text = await self._page.evaluate("() => document.body.innerText")
            match = re.search(r'共找到\s*([\d,]+)\s*条', text)
            if match:
                return int(match.group(1).replace(',', ''))
        except Exception:
            pass
        return 0

    async def _get_suggested_searches(self) -> list[str]:
        """获取相关搜索建议"""
        try:
            text = await self._page.evaluate("() => document.body.innerText")
            start = text.find('相关搜索')
            if start < 0:
                return []
            end = text.find('读者服务', start)
            section = text[start:end] if end > 0 else text[start:start+500]
            keywords = re.findall(r'[\w一-鿿]+', section)
            return [k for k in keywords if len(k) >= 2][:10]
        except Exception:
            return []

    async def open_detail(self, url: str) -> dict:
        """打开论文详情页，提取摘要和关键词"""
        result = {"abstract": "", "keywords": "", "structure": ""}

        try:
            await self._page.goto(url, wait_until="domcontentloaded", timeout=15000)
            await asyncio.sleep(2)
            await self._remove_captcha()

            body = await self._page.evaluate("() => document.body.innerText")

            # 提取摘要
            abs_match = re.search(r'摘要：?\s*([\s\S]*?)(?=关键词)', body)
            if abs_match:
                result["abstract"] = abs_match.group(1).strip()

            # 提取关键词
            kw_match = re.search(r'关键词：?\s*([\s\S]*?)(?=基金|专辑|分类号)', body)
            if kw_match:
                result["keywords"] = kw_match.group(1).strip()

            # 提取文章目录
            toc_match = re.search(r'文章目录\s*([\s\S]*?)(?=服务推荐|核心文献)', body)
            if toc_match:
                result["structure"] = toc_match.group(1).strip()

        except Exception as e:
            print(f"[CNKI] 打开详情出错: {e}")

        return result

    async def get_detail_links(self) -> list[str]:
        """获取当前搜索结果页中论文详情链接"""
        try:
            links = await self._page.evaluate("""
                () => Array.from(document.querySelectorAll('a'))
                    .filter(a => a.href && a.href.includes('kcms2/article/abstract'))
                    .map(a => a.href)
            """)
            return links
        except Exception:
            return []
