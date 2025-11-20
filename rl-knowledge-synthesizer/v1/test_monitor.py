from v1.monitor import fetch_new_arxiv_papers


def main():
    print("第一次运行：")
    papers = fetch_new_arxiv_papers()
    print(f"新论文数量: {len(papers)}")
    for p in papers:
        print(" -", p["title"])

    print("\n第二次运行（预期几乎没有新论文）：")
    papers_again = fetch_new_arxiv_papers()
    print(f"新论文数量: {len(papers_again)}")
    for p in papers_again:
        print(" -", p["title"])


if __name__ == "__main__":
    main()
