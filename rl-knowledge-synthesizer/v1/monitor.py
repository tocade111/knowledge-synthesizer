from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional
import sys

import arxiv
import yaml

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.append(str(PROJECT_ROOT))

from tools.db_utils import init_db, insert_paper, paper_exists  # noqa: E402


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


CFG = load_config()
ARXIV_CFG = CFG["arxiv"]


def _get_sort_criterion():
    sort_by = ARXIV_CFG.get("sort_by", "submittedDate")
    if sort_by.lower().startswith("submitted"):
        return arxiv.SortCriterion.SubmittedDate
    else:
        return arxiv.SortCriterion.LastUpdatedDate


def _get_sort_order():
    sort_order = ARXIV_CFG.get("sort_order", "descending")
    if sort_order.lower().startswith("desc"):
        return arxiv.SortOrder.Descending
    else:
        return arxiv.SortOrder.Ascending


def fetch_new_arxiv_papers(
    query: Optional[str] = None,
    max_results: Optional[int] = None,
) -> List[Dict]:
    """
    从 Arxiv 拉取新论文，跳过 DB 中已有的，返回“本次新发现”的论文列表。
    同时会把这些论文写入 SQLite，并记录 search_query（用于按主题兜底）。
    """
    init_db()

    q = query or ARXIV_CFG.get("default_query", "AI agents")
    mr = max_results or ARXIV_CFG.get("max_results", 5)

    search = arxiv.Search(
        query=q,
        max_results=mr,
        sort_by=_get_sort_criterion(),
        sort_order=_get_sort_order(),
    )

    new_papers: List[Dict] = []

    for result in search.results():
        paper_id = result.entry_id

        # 去重：如果已经存在就跳过
        if paper_exists(paper_id):
            continue

        # 处理作者和单位
        authors_str = ""
        affiliations_str = ""

        if getattr(result, "authors", None):
            names = []
            affs = []
            for a in result.authors:
                # 作者名
                if getattr(a, "name", None):
                    names.append(a.name)
                # 单位（有的库把单位放在 affiliation / arxiv_affiliation）
                aff = getattr(a, "affiliation", None) or getattr(
                    a, "arxiv_affiliation", None
                )
                if aff:
                    affs.append(str(aff))

            if names:
                authors_str = ", ".join(names)
            if affs:
                affiliations_str = "; ".join(sorted(set(affs)))

        paper: Dict = {
            "id": paper_id,
            "title": result.title,
            "summary": result.summary,
            "source": "arxiv",
            "link": result.entry_id,
            "published": result.published.isoformat()
            if getattr(result, "published", None)
            else None,
            "authors": authors_str,
            "affiliations": affiliations_str,
            "search_query": q,  # 关键：记录本次使用的检索 query
        }

        insert_paper(paper)
        new_papers.append(paper)

    print(f"本次新发现论文数: {len(new_papers)}")
    for p in new_papers:
        print("——", (p.get("title") or "").strip())

    return new_papers


if __name__ == "__main__":
    fetch_new_arxiv_papers()
