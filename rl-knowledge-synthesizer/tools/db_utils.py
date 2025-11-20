import os
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

import yaml

# 项目根目录：.../rl-knowledge-synthesizer
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


CFG = load_config()

_db_path_cfg = CFG["paths"]["db_path"]
if os.path.isabs(_db_path_cfg):
    DB_PATH = _db_path_cfg
else:
    DB_PATH = str(PROJECT_ROOT / _db_path_cfg)


def get_conn() -> sqlite3.Connection:
    """获取 SQLite 连接，确保目录存在。"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db() -> None:
    """初始化 papers 表（如不存在则创建）。"""
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS papers (
                id TEXT PRIMARY KEY,
                title TEXT,
                summary TEXT,
                source TEXT,
                link TEXT,
                published TEXT,
                authors TEXT,
                affiliations TEXT,
                search_query TEXT,               -- 新增：本次抓取使用的检索 query
                created_at TEXT DEFAULT (datetime('now')),
                processed_at TEXT
            );
            """
        )
        conn.commit()


def paper_exists(paper_id: str) -> bool:
    """检查给定 id 的论文是否已经存在。"""
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM papers WHERE id = ? LIMIT 1;", (paper_id,))
        return cur.fetchone() is not None


def insert_paper(paper: Dict) -> None:
    """
    插入一条论文记录（如已存在则忽略）。
    期望包含的 key：
      id, title, summary, source, link, published, authors, affiliations, search_query
    """
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT OR IGNORE INTO papers
                (id, title, summary, source, link, published, authors, affiliations, search_query)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                paper.get("id"),
                paper.get("title"),
                paper.get("summary"),
                paper.get("source", "arxiv"),
                paper.get("link"),
                paper.get("published"),
                paper.get("authors", ""),
                paper.get("affiliations", ""),
                paper.get("search_query", ""),
            ),
        )
        conn.commit()


def mark_paper_processed(paper_id: str) -> None:
    """将论文标记为已处理（processed_at 记当前时间）。"""
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "UPDATE papers SET processed_at = datetime('now') WHERE id = ?;",
            (paper_id,),
        )
        conn.commit()


def fetch_recent_papers(limit: int = 5, query: Optional[str] = None) -> List[Dict]:
    """
    从 DB 中按发布时间（或 created_at）倒序取最近的若干篇论文。
    - 若提供 query，则只返回该 query 抓取过的论文（search_query 完全匹配）。
    - 若 query 为 None，则不区分主题，返回全局最近的论文。
    """
    with get_conn() as conn:
        cur = conn.cursor()
        if query:
            cur.execute(
                """
                SELECT id, title, summary, source, link, published, authors, affiliations, search_query
                FROM papers
                WHERE search_query = ?
                ORDER BY 
                    CASE 
                        WHEN published IS NOT NULL THEN datetime(published)
                        ELSE datetime(created_at)
                    END DESC
                LIMIT ?;
                """,
                (query, limit),
            )
        else:
            cur.execute(
                """
                SELECT id, title, summary, source, link, published, authors, affiliations, search_query
                FROM papers
                ORDER BY 
                    CASE 
                        WHEN published IS NOT NULL THEN datetime(published)
                        ELSE datetime(created_at)
                    END DESC
                LIMIT ?;
                """,
                (limit,),
            )
        rows = cur.fetchall()

    papers: List[Dict] = []
    for row in rows:
        (
            paper_id,
            title,
            summary,
            source,
            link,
            published,
            authors,
            affiliations,
            search_query,
        ) = row
        papers.append(
            {
                "id": paper_id,
                "title": title,
                "summary": summary,
                "source": source,
                "link": link,
                "published": published,
                "authors": authors,
                "affiliations": affiliations,
                "search_query": search_query,
            }
        )
    return papers


if __name__ == "__main__":
    init_db()
    print(f"Initialized DB at {DB_PATH}")
