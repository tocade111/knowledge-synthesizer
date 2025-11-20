# RL Knowledge Synthesizer

A proactive multi-agent knowledge synthesis system that continuously tracks new research & news in a domain, summarizes them with LLMs, and uses simple reinforcement learning to optimize its summarization strategy over time.

## Roadmap

- **V1: Automation Script**
  - Fetch new Arxiv papers for a given topic
  - Deduplicate with SQLite
  - Summarize updates with an LLM

- **V2: Multi-Agent Architecture**
  - ResearchScout agent + LeadAnalyst agent
  - Tools: Arxiv search + Tavily news search
  - Structured reports: trends, key papers, industry news

- **V3: RL with LLM-as-Judge**
  - Different summarization strategies (academic-first vs news-first)
  - LLM critic outputs a score (0–10)
  - MAB / Q-learning to choose the best strategy

More details will be added as the project evolves.
