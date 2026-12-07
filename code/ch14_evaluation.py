"""第 14 章 · 评估：成功怎么定义，分数差多少才算真差。

讲义：ai-agent-harness/notes/lessons/14-evaluation.md
运行：uv run python ch14_evaluation.py

纯数学：不跑真模型，结果用写死的 0/1 表模拟。
"""

from __future__ import annotations

import math
from math import comb


# ── 第一步：一条任务怎么判：看终态，不看自述 ─────────────────────────────
def grade_trial(transcript_claims_done: bool, env_state: dict, expected: dict) -> dict:
    """outcome（环境终态）才是成功与否；transcript 里"已经订好了"只是自述。"""
    outcome_ok = all(env_state.get(k) == v for k, v in expected.items())
    return {"agent_says_done": transcript_claims_done, "outcome_ok": outcome_ok, "pass": outcome_ok}


def swe_verified(fail_to_pass: dict[str, bool], pass_to_pass: dict[str, bool]) -> dict:
    """SWE-bench Verified 把"修好了"拆成两组测试：FAIL_TO_PASS 修前挂、修后要过（问题解决了）；
    PASS_TO_PASS 修前修后都要过（没弄坏别的）。两组都全过才算通过。"""
    solved = all(fail_to_pass.values())
    no_regression = all(pass_to_pass.values())
    return {"solved": solved, "no_regression": no_regression, "pass": solved and no_regression}


def rubric_score(hits: dict[str, bool], weights: dict[str, float], veto: tuple[str, ...] = ()) -> float:
    """LLM 评判用的 rubric：按重要性加权；踩中一票否决项（如编造事实）直接 0 分。"""
    if any(hits.get(v) for v in veto):
        return 0.0
    total = sum(weights.values())
    return round(sum(w for k, w in weights.items() if hits.get(k)) / total, 3)


# ── 第二步：pass@k 与 pass^k ──────────────────────────────────────────
def pass_at_k(p: float, k: int) -> float:
    """k 次独立尝试至少成功一次：1 − (1 − p)^k。看能力上限。"""
    return round(1 - (1 - p) ** k, 4)


def pass_hat_k(p: float, k: int) -> float:
    """k 次独立尝试全部成功：p^k。看业务可靠性。"""
    return round(p**k, 4)


def unbiased(n: int, c: int, k: int) -> dict:
    """τ-bench §3 的无偏估计：一个任务跑 n 次、成功 c 次，从中任取 k 次。"""
    return {"pass@k": round(1 - comb(n - c, k) / comb(n, k), 4), "pass^k": round(comb(c, k) / comb(n, k), 4)}


# ── 第三步：失败归因：找第一处错 ───────────────────────────────────────
def first_error(steps: list[dict]) -> int | None:
    """轨迹按步检查，返回第一处违反规则 / 结果不对的步号；后面的错多半是它引起的。"""
    for i, s in enumerate(steps, start=1):
        if not s["ok"]:
            return i
    return None


# ── 第四步：统计显著性 ────────────────────────────────────────────────
def standard_error(p: float, n: int) -> float:
    return math.sqrt(p * (1 - p) / n)


def ci95(p: float, n: int) -> tuple[float, float]:
    se = standard_error(p, n)
    return round(p - 1.96 * se, 3), round(p + 1.96 * se, 3)


def mcnemar_exact(a: list[int], b: list[int]) -> dict:
    """配对比较：只看两个配置结果不同的题。b01 = A 错 B 对，b10 = A 对 B 错；
    零假设下它们各占一半，双侧精确二项检验。"""
    b01 = sum(1 for x, y in zip(a, b) if x == 0 and y == 1)
    b10 = sum(1 for x, y in zip(a, b) if x == 1 and y == 0)
    n = b01 + b10
    tail = sum(comb(n, i) for i in range(min(b01, b10) + 1)) / 2**n if n else 1.0
    return {"A错B对": b01, "A对B错": b10, "p_value": round(min(1.0, 2 * tail), 4)}


def main() -> None:
    print("第一步 任务怎么判")
    print("  订票：", grade_trial(True, {"reservation": None}, {"reservation": "UA88"}))
    print("  SWE-bench Verified：", swe_verified({"test_bug": True}, {"test_a": True, "test_b": False}))
    w = {"答出医生名字": 3, "关联两次对话": 2, "语气得体": 1}
    print("  rubric：", rubric_score({"答出医生名字": True, "语气得体": True}, w),
          rubric_score({"答出医生名字": True, "编造事实": True}, w, veto=("编造事实",)))

    print("\n第二步 单次 0.6、k=5")
    print("  pass@5 =", pass_at_k(0.6, 5), "  pass^5 =", pass_hat_k(0.6, 5))
    print("  单次 0.75、k=3：pass^3 =", pass_hat_k(0.75, 3))
    print("  一个任务跑 8 次成功 6 次，k=4：", unbiased(8, 6, 4))

    print("\n第三步 失败归因")
    traj = [{"step": "查用户", "ok": True}, {"step": "没核身份就改套餐", "ok": False}, {"step": "回复用户", "ok": False}]
    print("  第一处错在第", first_error(traj), "步")

    print("\n第四步 统计显著性")
    print("  100 题、70%：95% 区间", ci95(0.70, 100))
    a = [1] * 70 + [0] * 30
    b = [1] * 67 + [0] * 3 + [1] * 6 + [0] * 24  # B 多对了 6 题、少对了 3 题：73%
    print("  70% vs 73% 配对检验：", mcnemar_exact(a, b))
    c = [1] * 70 + [1] * 18 + [0] * 12  # C 在 A 错的 30 题里多对 18 题：88%
    print("  70% vs 88% 配对检验：", mcnemar_exact(a, c))


if __name__ == "__main__":
    main()
