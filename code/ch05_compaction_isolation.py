"""第 5 章 · 压缩与隔离：给上下文做减法。

讲义：ai-agent-harness/notes/lessons/05-compaction-isolation.md
运行：uv run python ch05_compaction_isolation.py

缓存命中沿用第 4 章的"最长公共前缀"模拟（块一样才算命中）。token 数是编的整数；
单价沿用第 2 章（没命中 3、命中 0.30 USD / 百万 token）。
"""

from __future__ import annotations

PRICE_UNCACHED, PRICE_CACHED = 3.0, 0.30
PREFIX = [("system", 1500), ("tools", 2000), ("task", 200)]  # 静态前缀：永远不动
ACTION, OBS, STUB = 100, 3000, 50  # 每轮模型动作、一次工具结果、省略后留下的存根（带路径）
WINDOW, KEEP_RECENT, TURNS = 32_000, 2, 20  # 上下文窗口、原样保留最近几轮、总轮数
SOFT = int(0.8 * WINDOW)  # 软阈值：到 80% 才动手（参考书实验 2-10 策略六）


def lcp_tokens(prev: list[tuple[str, int]], cur: list[tuple[str, int]]) -> int:
    """同第 4 章：和上一轮请求的最长公共前缀（按块比较）= 命中缓存的 token 数。"""
    hit = 0
    for a, b in zip(prev, cur):
        if a != b:
            break
        hit += b[1]
    return hit


# ── 第一步：压缩的第二个价值——把"要数的"变成"能查的" ─────────────────
def cage_records(black: int = 90, white: int = 10) -> list[str]:
    """参考书 L1011 的宠物店巡查记录：一笼一条。"""
    return ["黑猫"] * black + ["白猫"] * white


def tally(records: list[str]) -> str:
    """统计交给代码，写成一行结论放进上下文；模型之后只要"查"这一行。"""
    return "当前统计：" + "，".join(f"{k} {records.count(k)} 只" for k in dict.fromkeys(records))


# ── 第二、三步：三种做法下，每轮请求长什么样 ───────────────────────────
def turn_blocks(i: int, elided: bool) -> list[tuple[str, int]]:
    """第 i 轮留在历史里的两块：模型动作 + 工具结果（或它的存根）。"""
    obs = (f"obs{i}:stub", STUB) if elided else (f"obs{i}", OBS)
    return [(f"act{i}", ACTION), obs]


def run(strategy: str, turns: int = TURNS) -> dict:
    """strategy：none 不管理；every_turn 每轮把最近 2 轮之前的结果都换成存根；
    threshold 到软阈值才一次性把中间所有结果换成存根（批量）。"""
    elided: set[int] = set()
    prev: list[tuple[str, int]] = []
    hit = miss = peak = 0
    compactions: list[int] = []
    rows: list[tuple[int, int]] = []  # 每轮 (总长, 命中)
    for k in range(1, turns + 1):
        history = range(1, k)
        middle = [i for i in history if i < k - KEEP_RECENT]
        todo = [i for i in middle if i not in elided]
        size = sum(t for i in history for _, t in turn_blocks(i, i in elided)) + sum(t for _, t in PREFIX)
        if todo and (strategy == "every_turn" or (strategy == "threshold" and size >= SOFT)):
            elided |= set(todo)
            compactions.append(k)
        cur = PREFIX + [b for i in history for b in turn_blocks(i, i in elided)]
        total = sum(t for _, t in cur)
        if total > WINDOW:
            return {"ok": False, "overflow_at": k, "peak": peak, "rows": rows}
        h = lcp_tokens(prev, cur)
        rows.append((total, h))
        hit, miss, peak, prev = hit + h, miss + total - h, max(peak, total), cur
    usd = round((hit * PRICE_CACHED + miss * PRICE_UNCACHED) / 1e6, 5)
    return {"ok": True, "hit": hit, "miss": miss, "usd": usd, "peak": peak, "compactions": compactions, "rows": rows}


# ── 第四步：隔离与可恢复 ─────────────────────────────────────────────
def main_context_growth(n_files: int = 10, file_tokens: int = OBS, brief: int = 200, report: int = 1500) -> dict:
    """主 Agent 亲自读 n 个文件 vs 交给子 Agent，只收一段结论：主上下文各涨多少。"""
    return {"inline": n_files * (ACTION + file_tokens), "subagent": brief + report}


class FileStore:
    """Manus 的"可恢复压缩"：正文从上下文里拿掉，但路径留着，随时能读回来。"""

    def __init__(self) -> None:
        self.files: dict[str, str] = {}

    def elide(self, path: str, content: str) -> str:
        self.files[path] = content
        return f"[已存到 {path}，{len(content)} 字；需要时用 read_file 读回]"

    def recall(self, path: str) -> str:
        return self.files[path]


def main() -> None:
    print("第一步 先算好的结论，模型只需检索")
    print(" ", tally(cage_records()))

    print("\n第二、三步 同一条 20 轮轨迹，三种上下文管理（窗口 32000）")
    for s in ("none", "every_turn", "threshold"):
        r = run(s)
        print(f"  {s:10s}", {k: v for k, v in r.items() if k != "rows"})

    print("\n第四步 子 Agent 隔离：主上下文增长")
    print(" ", main_context_growth())
    store = FileStore()
    stub = store.elide("/sandbox/page_3.md", "某网页正文……" * 100)
    print("  存根：", stub)
    print("  读回来和原文一样：", store.recall("/sandbox/page_3.md") == "某网页正文……" * 100)


if __name__ == "__main__":
    main()
