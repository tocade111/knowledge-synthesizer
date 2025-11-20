import sys
import textwrap
from pathlib import Path
from typing import Dict, List, Optional

import yaml

# 路径 & 配置
CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.append(str(PROJECT_ROOT))

from llm_client import call_llm  # noqa: E402


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


CFG = load_config()


def _truncate(text: str, max_chars: int) -> str:
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3] + "..."


def build_summary_prompt(
    papers: List[Dict],
    topic: Optional[str] = None,
) -> str:
    """
    根据论文列表和主题构建提示词。
    topic 优先使用传入的 topic_override，其次使用 config.agent.topic，
    再退回到 config.arxiv.default_query，最后默认 "AI agents"。
    """
    if not topic:
        topic = (
            CFG.get("agent", {}).get("topic")
            or CFG.get("arxiv", {}).get("default_query", "AI agents")
        )

    language = CFG.get("agent", {}).get("language", "zh")

    paper_blocks = []
    for idx, p in enumerate(papers, start=1):
        authors = p.get("authors") or "Unknown"
        affiliations = p.get("affiliations") or "Unknown"

        block = textwrap.dedent(
            f"""
            [{idx}] Title: {p.get('title','').strip()}
            Authors: {authors}
            Affiliations: {affiliations}
            Source: {p.get('source','arxiv')}
            Published: {p.get('published','')}
            Link: {p.get('link','')}

            Abstract:
            {_truncate(p.get('summary',''), 1200)}
            """
        ).strip()
        paper_blocks.append(block)

    papers_text = "\n\n".join(paper_blocks)

    if language == "zh":
        instruction = f"""
# Role
你是一名拥有 10 年经验的资深 AI 研究员，同时也是一名目光犀利的科技专栏主编。你擅长从海量的 arXiv 论文摘要中剥离炒作，精准捕捉真正的技术创新点。

# Task
现在有若干篇关于「{topic}」及相关交叉领域的最新论文（包含题目、作者、单位、摘要）。请你阅读并深度分析这些内容，产出一份**「深度综述简报」**。

# Data Processing Rules
1. **信息源清洗**：如果输入数据中缺失“单位/Affiliation”，请尝试根据已知知名作者进行推断，若无法推断则标记为“-”。
2. **评分标准 (1-5)**：
   - 🌟🌟🌟🌟🌟 (5/5): 必读。SOTA 级别的突破、提出了全新的范式或解决了长期痛点。
   - 🌟🌟🌟🌟 (4/5): 值得关注。有坚实的工程落地价值或有趣的理论视角。
   - 🌟🌟🌟 (3/5): 中规中矩。增量式改进，适合特定细分领域读者。
   - 🌟🌟 (2/5): 一般。常规的排列组合或实验不够充分。
   - 🌟 (1/5): 不推荐。与主题无关或质量存疑。
3. **关联性桥接**：如果某篇论文的主题看似与「{topic}」不直接相关，**必须**在分析中指出该方法可以如何迁移/启发「{topic}」领域的研究。

# Output Format & Guidelines (Markdown)

## 0. 论文概览与评分
请输出一个 Markdown 表格。
- **表头**：编号 | 推荐指数 | 题目 | 核心机构/作者 | 简评 (一句话)
- **要求**：
    - 编号与后文引用 [1] 保持一致。
    - 推荐指数使用 emoji (如 ⭐⭐⭐⭐)。
    - 机构若过长可使用简称（如 MIT, Google DeepMind）。

## 1. 领域风向标 (Executive Summary)
不要写废话。请用 **3-4 个简练的段落** 总结本轮论文的整体趋势：
- **技术栈趋势**：大家都在用什么技术？（如：是否都在结合 LLM？是否都在关注稀疏化？）
- **解决什么问题**：集中攻克的是效率问题、推理能力还是多模态？
- **洞察**：作为资深研究员，你觉得这些工作对「{topic}」的总体启发是什么？

## 2. 深度剖析 (Deep Dive)
将论文按**技术流派**或**应用场景**分类（如：*架构优化类*、*多智能体协同类*、*垂直领域应用类*），每类下包含：
- **小标题**：概括该类的核心方向。
- **核心解读**：
    - 引用对应论文编号 [x]。
    - **机制拆解**：不要只翻译摘要！解释它具体怎么做的（如：用了什么新的 Loss 函数，设计了什么 Prompt 链，引入了什么数学先验）。
    - **量化指标**：如果有，必须列出具体的提升数据（如：效率提升 30%，收敛速度快 2 倍）。
    - **批判性思考**：它的局限性是什么？或者它的方法论对设计 {topic} 有什么非直觉的启发？

## 3. 编辑精选 (Editor's Choice)
挑选 **1-2 篇** 评分最高或最有趣的论文进行高光展示。
- **格式**：
    > **[编号] 题目**
    > - **入选理由**：直击痛点的理由。
    > - **一句话启示**：给正在做 {topic} 的工程师/研究员的一个具体建议。

## 4. 潜在盲点与机会 (Future & Gaps)
基于这些论文，指出 3 个值得深挖的方向：
- 还有什么显而易见的问题没被解决？
- 现有的方法在工程落地（如延迟、成本）上有什么隐患？
- 跨学科的结合点在哪里？

---
**注意**：
- 输出必须使用中文。
- 保持语气专业、客观但犀利，拒绝“正确的废话”。
- 所有数学符号请使用 LaTeX 格式。
"""
        header = "下面是本轮要分析的论文列表（带编号）："
    else:
        instruction = f"""
You are a senior AI researcher. You are given several recent papers about "{topic}". 
Read their titles, authors, affiliations and abstracts, and produce a structured English survey report in Markdown.

Your report must have the following sections:
1. **Overall Summary**: 3–5 sentences summarizing the common theme and importance of these works.
2. **Key Advances / Highlights**: 3–6 bullet points. For each point:
   - Indicate which papers it refers to (using indices like [1], [2]).
   - Explain the new methods / findings / practical impact.
   - When relevant, mention key authors or institutions (e.g. top universities, well-known labs, major companies) to indicate the weight of the work.
3. **Papers to Prioritize**: select 1–3 papers you consider most important. For each:
   - Provide the title and main authors or affiliations.
   - Use 3–5 sentences to explain why it is important (methodological novelty, quality of experiments, implications for practice, etc.).
4. **Future Directions**: 3–5 open questions or future directions that emerge from these papers.

Requirements:
- Do not simply translate abstracts; synthesize and analyze.
- Always reference papers using indices [1], [2], ... when discussing them.
- The final output must be valid Markdown, not JSON or code blocks of structured data.
"""
        header = "Here are the papers to analyze (with indices):"

    prompt = f"""{instruction.strip()}

{header}

{papers_text}
"""

    return prompt.strip()


def summarize_papers_with_llm(
    papers: List[Dict],
    topic_override: Optional[str] = None,
) -> str:
    """
    根据论文列表调用 LLM 生成综述。
    topic_override 若不为 None，则作为本轮主题写入提示词（比如当前的 query）。
    """
    if not papers:
        lang = CFG.get("agent", {}).get("language", "zh")
        return "本轮没有可供总结的论文。" if lang == "zh" else "There are no papers to summarize in this run."

    prompt = build_summary_prompt(papers, topic=topic_override)

    model = CFG["llm"]["model"]
    temperature = CFG["llm"].get("temperature", 0.3)
    max_tokens = CFG["llm"].get("max_tokens", 2048)

    return call_llm(
        prompt,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
    )


if __name__ == "__main__":
    print("synthesizer module. Use from main_v1.")
