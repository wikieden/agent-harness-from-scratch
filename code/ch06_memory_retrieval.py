"""第 6 章 · 记忆与知识：存在哪、怎么存、怎么找回来。

讲义：ai-agent-harness/notes/lessons/06-memory-retrieval.md
运行：uv run python ch06_memory_retrieval.py

不用真嵌入模型：稠密检索用手写的 3 维向量（参考书第 3 章的例子），稀疏检索用纯 Python 的 BM25。
"""

from __future__ import annotations

import math

# ── 第一步：记忆的层次与格式 ─────────────────────────────────────────
SIMPLE_NOTES = ["用户在 TechCorp 工作", "用户是高级工程师", "用户负责推荐系统"]
JSON_CARD = {"work": {"company": {"name": "TechCorp"}, "position": {"title": "高级工程师"}}}


def update_card(card: dict, path: str, value: str) -> dict:
    """JSON 卡片按路径部分更新（work.position.title），别的字段不动。"""
    node = card
    *parents, leaf = path.split(".")
    for key in parents:
        node = node.setdefault(key, {})
    node[leaf] = value
    return card


# ── 第二步：稠密与稀疏检索 ───────────────────────────────────────────
def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return round(dot / (math.hypot(*a) * math.hypot(*b)), 2)


def idf_bm25(n_docs: int, df: int) -> float:
    """BM25 的 IDF：ln((N − df + 0.5) / (df + 0.5))，词越稀有越大。"""
    return round(math.log((n_docs - df + 0.5) / (df + 0.5)), 2)


def bm25(query: list[str], docs: list[list[str]], k1: float = 1.5, b: float = 0.75) -> list[float]:
    """对每篇文档算 BM25 分（文档是分好词的列表）。"""
    n, avgdl = len(docs), sum(map(len, docs)) / len(docs)
    scores = []
    for d in docs:
        s = 0.0
        for q in query:
            df = sum(q in x for x in docs)
            tf = d.count(q)
            if tf:
                idf = math.log((n - df + 0.5) / (df + 0.5))
                s += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(d) / avgdl))
        scores.append(round(s, 3))
    return scores


FILL = "其他"
CORPUS = [  # 10 篇、每篇 10 个词；"模型"出现在 3 篇，"蒸馏"出现在 2 篇，和参考书日志的 df 一致
    ["模型", "蒸馏", "蒸馏"] + [FILL] * 7,
    ["模型"] * 3 + [FILL] * 7,
    ["模型"] + [FILL] * 9,
    ["蒸馏"] + [FILL] * 9,
] + [[FILL] * 10 for _ in range(6)]


# ── 第三步：混合检索的融合 ───────────────────────────────────────────
def rrf(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    """倒数排名融合：每路排名第 r（从 1 数）贡献 1/(k + r)；只看排名，不看原始分。"""
    score: dict[str, float] = {}
    for ranking in rankings:
        for r, doc in enumerate(ranking, start=1):
            score[doc] = score.get(doc, 0.0) + 1 / (k + r)
    return sorted(((d, round(s, 5)) for d, s in score.items()), key=lambda x: -x[1])


# 查询"HTTP 403 怎么解决"：稠密懂语义但会把泛泛的"服务器错误"排前面；稀疏只认字面的"403"
DENSE = ["服务器错误综述", "HTTP 403 报错排查", "权限被拒绝怎么办", "nginx 403 配置"]
SPARSE = ["HTTP 403 报错排查", "nginx 403 配置", "403 状态码列表", "服务器错误综述"]


# ── 第四步：MemGPT 的分页内存 ─────────────────────────────────────────
def memgpt_queue(msg_tokens: list[int], window: int, warn: float = 0.7, flush: float = 1.0, evict: float = 0.5):
    """按 MemGPT §2.1：上下文到 70% 发"内存压力"警告；到 100% 把约 50% 窗口的旧消息挪进 recall storage。"""
    queue: list[int] = []
    recall: list[int] = []
    events = []
    for i, t in enumerate(msg_tokens, start=1):
        queue.append(t)
        used = sum(queue)
        if used >= flush * window:
            freed = 0
            while queue and freed < evict * window:
                freed += queue[0]
                recall.append(queue.pop(0))
            events.append((i, "flush", sum(queue)))
        elif used >= warn * window:
            events.append((i, "memory_pressure", used))
    return {"in_context": sum(queue), "recall_storage": len(recall), "events": events}


def main() -> None:
    print("第一步 JSON 卡片部分更新")
    print(" ", update_card(JSON_CARD, "work.position.title", "技术主管"))

    print("\n第二步 稠密：余弦相似度（参考书 3 维例子）")
    a, b, c = (0.9, 0.5, 0.1), (0.8, 0.6, 0.1), (0.1, 0.1, 0.9)
    print("  养猫 vs 猫咪饲养：", cosine(a, b), "  养猫 vs 股票：", cosine(a, c))
    print("  稀疏：BM25 的 IDF，N=10：'模型' df=3 →", idf_bm25(10, 3), "；'蒸馏' df=2 →", idf_bm25(10, 2))
    print("  BM25 打分（10 篇小语料）：", bm25(["模型", "蒸馏"], CORPUS))

    print("\n第三步 混合检索：RRF 融合（k=60）")
    for d, s in rrf([DENSE, SPARSE]):
        print(f"  {s:.5f}  {d}")

    print("\n第四步 MemGPT：窗口 1000，每条消息 120")
    print(" ", memgpt_queue([120] * 12, 1000))


if __name__ == "__main__":
    main()
