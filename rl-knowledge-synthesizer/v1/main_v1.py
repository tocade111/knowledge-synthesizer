import os
import logging
import argparse
from datetime import datetime
from typing import Optional, List, Dict

import yaml

from v1.monitor import fetch_new_arxiv_papers
from v1.synthesizer import summarize_papers_with_llm
from tools.db_utils import mark_paper_processed, fetch_recent_papers
from logging_utils import setup_logging


def load_config():
    """加载全局配置。"""
    with open("config/config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


# 先加载配置，再初始化日志
CFG = load_config()
setup_logging()
logger = logging.getLogger("v1.main_v1")


def save_report(content: str, suffix: str = "") -> str:
    """
    把报告写入 data/reports/ 目录，返回文件路径。
    文件名形如：report_20251118_203512.md
    """
    report_dir = CFG["paths"]["v1_report_dir"]
    os.makedirs(report_dir, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = f"_{suffix}" if suffix else ""
    filename = f"report_{ts}{suffix}.md"
    path = os.path.join(report_dir, filename)

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

    logger.info(f"Report saved to {path}")
    return path


def run_v1_once(
    query: Optional[str] = None,
    max_results: Optional[int] = None,
) -> None:
    """
    V1 的一次完整运行流程：

    1. 从 Arxiv 拉取新论文（自动去重，写入 DB，并记录 search_query）
    2. 如果没有新论文，则从 DB 中取“当前 query”下最近的若干篇论文兜底
    3. 调用 LLM 生成综合报告（提示词中的 topic 优先使用 query）
    4. 保存报告到文件
    5. 标记这些论文为 processed
    """
    default_query = CFG["arxiv"].get("default_query", "")

    logger.info("🔍 正在从 Arxiv 获取新论文...")
    print("🔍 正在从 Arxiv 获取新论文...")

    new_papers: List[Dict] = fetch_new_arxiv_papers(
        query=query,
        max_results=max_results,
    )

    if not new_papers:
        logger.info("本次没有发现新论文，将尝试使用数据库中最近的论文（同一 query）。")
        print("ℹ️ 本次没有发现新论文，将尝试使用数据库中最近的论文。")

        max_papers = CFG.get("agent", {}).get("max_papers_per_run", 5)
        fallback_query = query or default_query
        new_papers = fetch_recent_papers(limit=max_papers, query=fallback_query)

        if not new_papers:
            logger.warning("数据库中也没有任何论文可用，任务结束。")
            print("⚠️ 数据库中也没有任何论文可用，任务结束。")
            return

        logger.info(
            f"从数据库中选取最近的 {len(new_papers)} 篇论文进行综合分析（search_query = {fallback_query!r}）。"
        )
        print(f"✅ 从数据库中选取最近的 {len(new_papers)} 篇论文进行综合分析。")
    else:
        logger.info(f"本次发现新论文 {len(new_papers)} 篇，将进行综合分析。")
        print(f"✅ 本次发现新论文 {len(new_papers)} 篇，将进行综合分析。")

    # 打印本轮要分析的论文标题
    for p in new_papers:
        title = (p.get("title") or "").strip()
        logger.info(f"Paper: {title}")
        print(" -", title)

    # 决定本轮“主题”用于提示词：优先 query，其次 config.agent.topic，再回退到默认 query
    effective_topic = (
        query
        or CFG.get("agent", {}).get("topic")
        or default_query
    )

    # 调用 LLM 生成报告
    logger.info("开始调用 LLM 生成综合报告。")
    print("\n🧠 正在调用 LLM 生成综合报告（可能需要几秒）...")
    report_body = summarize_papers_with_llm(
        new_papers,
        topic_override=effective_topic,
    )

    # ==== 在报告前面加一段元信息 ====
    run_time = datetime.now().isoformat(timespec="seconds")
    default_max_results = CFG["arxiv"].get("max_results", None)

    meta_lines = [
        f"**Run time:** {run_time}",
        f"**Query:** {query or default_query}",
        f"**Max results (per fetch):** {max_results or default_max_results}",
        f"**Papers used in this report:** {len(new_papers)}",
        f"**Topic (effective):** {effective_topic}",
        f"**Language:** {CFG.get('agent', {}).get('language', 'zh')}",
        "",
        "---",
        "",
    ]
    meta_block = "\n".join(meta_lines)

    report = meta_block + "\n" + report_body

    # 保存报告
    logger.info("保存报告到文件。")
    print("💾 正在保存报告...")
    path = save_report(report)
    print(f"✅ 报告已保存到: {path}")

    # 标记论文为已处理
    logger.info("标记论文为已处理。")
    print("📝 标记论文为已处理...")
    for p in new_papers:
        paper_id = p.get("id")
        if not paper_id:
            continue
        try:
            mark_paper_processed(paper_id)
            logger.debug(f"Marked paper {paper_id} as processed.")
        except Exception as e:
            logger.exception(f"标记论文 {paper_id} 失败: {e}")
            print(f"标记论文 {paper_id} 失败: {e}")

    logger.info("V1 本轮任务完成。")
    print("🎉 V1 本轮任务完成。")


def parse_args():
    """解析命令行参数，用于临时覆盖默认 query / max_results。"""
    parser = argparse.ArgumentParser(
        description="Run V1 knowledge synthesizer once."
    )
    parser.add_argument(
        "--query",
        type=str,
        default=None,
        help="Arxiv 检索关键词（覆盖 config.arxiv.default_query）。",
    )
    parser.add_argument(
        "--max-results",
        type=int,
        default=None,
        help="Arxiv 每次最多获取的论文数（覆盖 config.arxiv.max_results）。",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_v1_once(
        query=args.query,
        max_results=args.max_results,
    )
