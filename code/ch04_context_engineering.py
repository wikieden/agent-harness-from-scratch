"""第 4 章 · 上下文工程：注意力是有限预算，动态信息往末尾放。

讲义：ai-agent-harness/notes/lessons/04-context-engineering.md
运行：uv run python ch04_context_engineering.py

前缀缓存用"和上一次请求的最长公共前缀"模拟：块一样才算命中，第一个不同的块之后全部不命中。
token 数是编的整数；单价沿用第 2 章（没命中 3、命中 0.30 USD / 百万 token）。
"""

from __future__ import annotations

PRICE_UNCACHED, PRICE_CACHED = 3.0, 0.30
SYSTEM, TOOL, PER_TURN, STATUS = 1500, 200, 500, 100  # 系统提示词、每个工具定义、每轮新增、状态栏
N_TOOLS, TURNS = 10, 20


# ── 第一步：注意力预算 ─────────────────────────────────────────────
def attention_pairs(n_tokens: int) -> int:
    """n 个 token 两两之间的关系数 n²：上下文长 10 倍，要照顾的关系多 100 倍。"""
    return n_tokens * n_tokens


def signal_density(relevant: int, total: int) -> float:
    """上下文里和当前决策真正相关的 token 占多少。"""
    return round(relevant / total, 4)


# ── 第二步：系统提示词写到"可执行" ──────────────────────────────────
VAGUE_RULE = "根据任务情况选择合适的计费类型。"
EXPLICIT_RULES = {  # 参考书第 2 章 L672–L690 的计费例子，改写成查表
    "谈判降低现有账单": "percentage",
    "退款": "fixed_fee",
    "取消订阅": "fixed_fee",
    "预订餐厅": "fixed_fee",
}


def billing_type(task: str) -> str:
    """规则写成表，同一个任务每次分类都一样；表里没有的明确交给人，不让模型自由发挥。"""
    return EXPLICIT_RULES.get(task, "ask_human")


# ── 第三、四步：请求怎么拼，缓存命中多少 ─────────────────────────────
def lcp_tokens(prev: list[tuple[str, int]], cur: list[tuple[str, int]]) -> int:
    """最长公共前缀（按块比较）的 token 数 = 这次请求能命中缓存的部分。"""
    hit = 0
    for a, b in zip(prev, cur):
        if a != b:
            break
        hit += b[1]
    return hit


def build_request(k: int, scenario: str) -> list[tuple[str, int]]:
    """第 k 轮（从 1 数）的请求，由一串 (名字, token 数) 的块组成。"""
    sys_block = ("system", SYSTEM)
    if scenario == "status_in_system":  # 把"第 k 轮、已调用 X 次"写进系统提示词
        sys_block = (f"system+status@{k}", SYSTEM + STATUS)
    n_tools = N_TOOLS - 1 if (scenario == "remove_tool" and k >= 10) else N_TOOLS
    blocks = [sys_block, (f"tools×{n_tools}", n_tools * TOOL), ("user", 200)]
    for i in range(1, k):
        if scenario == "status_at_end":  # 状态栏持久追加：每轮请求末尾加一条，之后留在历史里
            blocks.append((f"status@{i}", STATUS))
        blocks.append((f"turn{i}", PER_TURN))
    if scenario == "status_at_end":
        blocks.append((f"status@{k}", STATUS))
    return blocks


def simulate(scenario: str, turns: int = TURNS) -> dict:
    hit = miss = 0
    prev: list[tuple[str, int]] = []
    for k in range(1, turns + 1):
        cur = build_request(k, scenario)
        h = lcp_tokens(prev, cur)
        hit, miss, prev = hit + h, miss + sum(t for _, t in cur) - h, cur
    return {"hit": hit, "miss": miss, "usd": round((hit * PRICE_CACHED + miss * PRICE_UNCACHED) / 1e6, 5)}


def miss_at_turn(scenario: str, k: int) -> int:
    """第 k 轮有多少 token 没命中。"""
    prev, cur = build_request(k - 1, scenario), build_request(k, scenario)
    return sum(t for _, t in cur) - lcp_tokens(prev, cur)


# ── 第四步：状态栏两种更新方式的粗略账（参考书第 2 章 L961 的估算） ─────────
def status_update_costs(s: int, r: int, n: int, alpha: float) -> dict:
    """替换：每次更新让旧状态之后的 R 个已缓存 token 按原价重算；追加：旧状态一直留着，每轮按缓存价重读。
    单位：普通输入 token 当量（乘 3 USD / 百万 就是钱）。"""
    replace = (n - 1) * (1 - alpha) * r
    append = alpha * s * n * (n - 1) / 2
    return {"replace": round(replace, 1), "append": round(append, 1), "prefer": "append" if append < replace else "replace"}


def main() -> None:
    print("第一步 注意力预算：关系数随长度平方涨")
    for n in (10_000, 100_000):
        print(f"  {n} token → {attention_pairs(n):.0e} 对关系")
    print("  10 万 token 里只有 2000 相关，信号密度：", signal_density(2000, 100_000))

    print("\n第二步 规则写成表：同一个任务永远同一个结果")
    for task in ("退款", "取消订阅", "谈判降低现有账单", "帮我抢演唱会门票"):
        print(f"  {task} → {billing_type(task)}")

    print("\n第三、四步 20 轮里，不同拼法的缓存命中与费用")
    for sc in ("append_only", "status_in_system", "status_at_end", "remove_tool"):
        print(f"  {sc:17s}", simulate(sc))
    print("  remove_tool：第 10 轮没命中的 token =", miss_at_turn("remove_tool", 10),
          "（第 9 轮只有", miss_at_turn("remove_tool", 9), "）")

    print("\n第四步 状态栏更新：替换 vs 持久追加（S=100, R=2000, N=20, α=0.1）")
    print(" ", status_update_costs(100, 2000, 20, 0.1))


if __name__ == "__main__":
    main()
