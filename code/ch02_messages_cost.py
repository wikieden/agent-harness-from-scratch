"""第 2 章 · 消息、循环与账单：每一轮都把整段历史重发一遍。

讲义：ai-agent-harness/notes/lessons/02-messages-loop-cost.md
运行：uv run python ch02_messages_cost.py

token 数和单价是编的整数（单价取 Manus 博客举的 3 USD / 0.30 USD 每百万 token），只为好算；
缓存写入的加价（各家不同）这里忽略。
"""

from __future__ import annotations

PRICE_UNCACHED = 3.0  # USD / 百万 token，没命中缓存的输入
PRICE_CACHED = 0.30  # USD / 百万 token，命中前缀缓存的输入


# ── 第一、二步：消息的四种角色，一次带工具的往返 ─────────────────────
def build_two_requests() -> tuple[list[dict], list[dict]]:
    """第 1 次请求只有 system + user；第 2 次请求 = 第 1 次全部 + assistant(工具调用) + tool(结果)。"""
    req1 = [
        {"role": "system", "content": "你是理财助手。"},
        {"role": "user", "content": "1000 欧元是多少美元？"},
    ]
    req2 = req1 + [
        {"role": "assistant", "tool_calls": [{"id": "call_1", "name": "get_rate", "args": {"currency": "EUR"}}]},
        {"role": "tool", "tool_call_id": "call_1", "content": '{"usd": 1.08}'},
    ]
    return req1, req2


# ── 第三步：每一轮的输入长度、总量、账单 ───────────────────────────
def input_tokens_per_turn(prefix: int, per_turn: int, turns: int) -> list[int]:
    """第 k 轮（从 1 数）的输入 = 固定前缀 + 前 k−1 轮攒下的消息。"""
    return [prefix + (k - 1) * per_turn for k in range(1, turns + 1)]


def total_input_tokens(prefix: int, per_turn: int, turns: int) -> int:
    """闭式：N·S + a·N(N−1)/2，随轮数平方增长。"""
    return turns * prefix + per_turn * turns * (turns - 1) // 2


def cost_usd(prefix: int, per_turn: int, turns: int, cached: bool) -> dict:
    """有缓存时：第 k 轮里和第 k−1 轮相同的前缀按缓存价，新增的 per_turn 个按原价。"""
    xs = input_tokens_per_turn(prefix, per_turn, turns)
    if not cached:
        hit, miss = 0, sum(xs)
    else:
        hit = sum(xs[k - 1] for k in range(1, turns))  # 第 k+1 轮命中的 = 第 k 轮的整段输入
        miss = sum(xs) - hit
    usd = (hit * PRICE_CACHED + miss * PRICE_UNCACHED) / 1e6
    return {"hit": hit, "miss": miss, "usd": round(usd, 5)}


def cost_with_timestamp_in_system(prefix: int, per_turn: int, turns: int) -> dict:
    """系统提示词开头放了"当前时间（精确到秒）"：每轮前缀都变，缓存一次都命中不了。"""
    return cost_usd(prefix, per_turn, turns, cached=False)


# ── 第四步：停止条件 ───────────────────────────────────────────────
def loop_with_guards(decisions: list[dict], max_iterations: int = 8, max_repeats: int = 3) -> dict:
    """按顺序消费一串模型决策；遇到回答、超过上限、或同一个调用重复 max_repeats 次就停。"""
    seen: dict[str, int] = {}
    for i, d in enumerate(decisions[:max_iterations], start=1):
        if "answer" in d:
            return {"stop": "answer", "iterations": i}
        key = f"{d['name']}:{sorted(d['args'].items())}"
        seen[key] = seen.get(key, 0) + 1
        if seen[key] >= max_repeats:
            return {"stop": "repeat", "iterations": i, "call": key}
    return {"stop": "max_iterations", "iterations": min(len(decisions), max_iterations)}


def main() -> None:
    print("第一、二步 两次请求的消息列表")
    r1, r2 = build_two_requests()
    print("  第 1 次请求的角色：", [m["role"] for m in r1])
    print("  第 2 次请求的角色：", [m["role"] for m in r2])
    print("  第 2 次请求开头是否原样包含第 1 次：", r2[: len(r1)] == r1)

    print("\n第三步 20 轮任务：固定前缀 2000 token，每轮新增 500 token")
    xs = input_tokens_per_turn(2000, 500, 20)
    print("  第 1、2、10、20 轮的输入：", xs[0], xs[1], xs[9], xs[19])
    print("  20 轮输入合计：", total_input_tokens(2000, 500, 20), "（逐轮相加 =", sum(xs), "）")
    no = cost_usd(2000, 500, 20, cached=False)
    yes = cost_usd(2000, 500, 20, cached=True)
    print("  不用缓存：", no)
    print("  前缀缓存：", yes, " 省了", round(no["usd"] / yes["usd"], 2), "倍")
    print("  系统提示词开头放秒级时间戳：", cost_with_timestamp_in_system(2000, 500, 20))

    print("\n第四步 停止条件")
    stuck = [{"name": "read_file", "args": {"path": "a.py"}}] * 5
    print("  同一个 read_file 连发 5 次：", loop_with_guards(stuck))
    wander = [{"name": "search", "args": {"q": f"q{i}"}} for i in range(12)]
    print("  一直换关键词搜、从不回答：", loop_with_guards(wander))
    ok = [{"name": "search", "args": {"q": "x"}}, {"answer": "done"}]
    print("  搜一次就回答：", loop_with_guards(ok))


if __name__ == "__main__":
    main()
