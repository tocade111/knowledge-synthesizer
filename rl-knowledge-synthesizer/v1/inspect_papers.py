from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional
from datetime import datetime
import sys

# 确保项目根在 sys.path 里
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.append(str(PROJECT_ROOT))

from tools.db_utils import get_conn  # noqa: E402


def list_papers(
    limit: int = 20,
    keyword: Optional[str] = None,
    only_unprocessed: bool = False,
) -> None:
    """
    在命令行中列出 DB 中的论文，显示：
    - 标题
    - 作者 / 单位
    - 发布时间 / 创建时间
    - 是否 processed
    - search_query（本论文是通过哪个 query 抓取的）
    """
    conn = get_conn()
    cur = conn.cursor()

    base_sql = """
        SELECT id, title, authors, affiliations, published, created_at, processed_at, search_query
        FROM papers
    """
    conditions = []
    params = []

    if keyword:
        conditions.append(
            "(title LIKE ? OR authors LIKE ? OR affiliations LIKE ? OR search_query LIKE ?)"
        )
        kw_like = f"%{keyword}%"
        params.extend([kw_like, kw_like, kw_like, kw_like])

    if only_unprocessed:
        conditions.append("processed_at IS NULL")

    if conditions:
        base_sql += " WHERE " + " AND ".join(conditions)

    base_sql += """
        ORDER BY 
            CASE 
                WHEN published IS NOT NULL THEN datetime(published)
                ELSE datetime(created_at)
            END DESC
        LIMIT ?;
    """
    params.append(limit)

    cur.execute(base_sql, params)
    rows = cur.fetchall()
    conn.close()

    if not rows:
        print("没有符合条件的论文。")
        return

    print(f"共返回 {len(rows)} 篇论文：\n")
    for idx, row in enumerate(rows, start=1):
        (
            paper_id,
            title,
            authors,
            affiliations,
            published,
            created_at,
            processed_at,
            search_query,
        ) = row

        published_str = published or created_at or "-"
        processed_flag = "✅" if processed_at else "❌"

        print(f"[{idx}] {title.strip() if title else '(无标题)'}")
        print(f"    ID: {paper_id}")
        print(f"    Authors: {authors or '-'}")
        print(f"    Affiliations: {affiliations or '-'}")
        print(f"    Published/Created: {published_str}")
        print(f"    Processed: {processed_flag}")
        print(f"    Search query: {search_query or '-'}")
        print()


def parse_args():
    parser = argparse.ArgumentParser(
        description="Inspect papers stored in SQLite DB."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="最多显示多少篇论文（默认 20）。",
    )
    parser.add_argument(
        "--keyword",
        type=str,
        default=None,
        help="按标题 / 作者 / 单位 / search_query 的关键字过滤。",
    )
    parser.add_argument(
        "--only-unprocessed",
        action="store_true",
        help="只显示尚未 processed 的论文。",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    list_papers(
        limit=args.limit,
        keyword=args.keyword,
        only_unprocessed=args.only_unprocessed,
    )
