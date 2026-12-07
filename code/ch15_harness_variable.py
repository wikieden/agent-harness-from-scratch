"""第 15 章 · Harness 是隐藏变量：分数是模型和 harness 一起打出来的。

讲义：ai-agent-harness/notes/lessons/15-harness-hidden-variable.md
运行：uv run python ch15_harness_variable.py

GRID 照抄 Disclose the harness（arXiv 2605.23950）表 2；其余数字是编的或按原文量级估的。
"""

from __future__ import annotations

import math
from itertools import combinations
from statistics import NormalDist, pvariance


# ── 第一步：同一模型换 harness，成本可以差几十倍 ─────────────────────────
def per_solved_ratio(tokens_a: float, rate_a: float, tokens_b: float, rate_b: float) -> float:
    """每解决一题的 token：总 token / (通过率 × 题数)。两个 harness 跑同一题集时题数约掉，只要总 token 和通过率。"""
    return round((tokens_b / rate_b) / (tokens_a / rate_a), 1)


# ── 第二步：方差分解：harness 带来的波动 vs 模型带来的波动 ────────────────
HARNESSES = ["H1 最简", "H2 改进", "H3 完整"]
GRID = {  # SWE-bench Verified 100 题子集，两次运行的平均 pass@1（%）
    "GLM-5.1": [52.5, 56.5, 65.5],
    "GPT-5.4": [55.0, 58.5, 63.5],
    "Kimi K2.6": [52.0, 59.0, 60.5],
}


def variance_decomposition(grid: dict[str, list[float]]) -> dict:
    """HV(模型) = 固定模型、换 harness 的方差；MV(harness) = 固定 harness、换模型的方差（总体方差，单位 pp²）。"""
    hv = {m: round(pvariance(row), 2) for m, row in grid.items()}
    cols = list(zip(*grid.values()))
    mv = [round(pvariance(c), 2) for c in cols]
    ratio = (sum(hv.values()) / len(hv)) / (sum(mv) / len(mv))
    return {"HV": hv, "MV": mv, "HV/MV": round(ratio, 2)}


def ranking_reversals(grid: dict[str, list[float]]) -> int:
    """一对模型在两个 harness 下谁高谁低颠倒了，就算一次反转；3 对模型 × 3 对 harness 一共 9 次比较。"""
    n = 0
    for a, b in combinations(grid, 2):
        for i, j in combinations(range(len(HARNESSES)), 2):
            if (grid[a][i] - grid[b][i]) * (grid[a][j] - grid[b][j]) < 0:
                n += 1
    return n


# ── 第三步：拿重跑当尺子 ─────────────────────────────────────────────
def flip_rate(run_a: list[int], run_b: list[int]) -> float:
    """两次运行里结果不同（一次过、一次挂）的题占多少。"""
    return round(sum(x != y for x, y in zip(run_a, run_b)) / len(run_a), 3)


def detection_power(n_tasks: int, delta: float, flip: float = 0.13, alpha: float = 0.05) -> float:
    """配对比较能测出 delta（两个 harness 的通过率差）的概率，McNemar 的正态近似。
    flip 取原文"重跑翻转率中位数 13%"当作不一致题的比例（粗略假设）。"""
    z_crit = NormalDist().inv_cdf(1 - alpha / 2)
    z = delta * n_tasks / math.sqrt(flip * n_tasks)
    return round(NormalDist().cdf(z - z_crit), 2)


# ── 第四步：Harness Card：报分数时一起报什么 ─────────────────────────────
HARNESS_CARD = {  # Disclose the harness §5 的七层（ETCSOVG）
    "Execution": "运行环境、沙箱、步数和任务预算",
    "Tool": "工具列表、schema、报错约定",
    "Context": "窗口上限、压缩与检索策略、持久记忆",
    "Scheduling": "Agent 循环、重试与升级规则",
    "Observability": "记录了哪些日志和轨迹",
    "Verification": "校验、自检、异常检测",
    "Governance": "权限模型、副作用边界、人工审批点",
}


def missing_fields(card: dict[str, str]) -> list[str]:
    return [k for k in HARNESS_CARD if not card.get(k)]


def main() -> None:
    print("第一步 Terminal-Bench 2.0，Claude Opus 4.5 换 harness（Scaffold effect 引用的数字）")
    print("  输入 token 倍数：", round(256.9 / 3.9, 1), " 每解决一题的 token 倍数：", per_solved_ratio(3.9e6, 0.578, 256.9e6, 0.521))

    print("\n第二步 方差分解与排名反转")
    print(" ", variance_decomposition(GRID), " 反转：", ranking_reversals(GRID), "/ 9")

    print("\n第三步 重跑当尺子")
    r1 = [1, 1, 0, 0, 1, 1, 1, 0, 1, 0]
    r2 = [1, 0, 0, 1, 1, 1, 1, 0, 1, 0]
    print("  翻转率：", flip_rate(r1, r2))
    print("  45 题测 12 分差：", detection_power(45, 0.12), " 445 题测 5 分差：", detection_power(445, 0.05))

    print("\n第四步 Harness Card 缺了哪些")
    print(" ", missing_fields({"Execution": "Docker, 50 步", "Tool": "bash + str_replace"}))


if __name__ == "__main__":
    main()
