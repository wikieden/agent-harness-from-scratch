"""第 17 章 · 后训练与 harness 的边界：什么时候改 harness，什么时候改权重。

讲义：ai-agent-harness/notes/lessons/17-post-training.md
运行：uv run python ch17_post_training.py

不训练真模型：只算诊断规则、GRPO 的组内优势、信用分配这几件可以手算的事。
"""

from __future__ import annotations

from statistics import mean, pstdev


# ── 第一步：先诊断缺什么（参考书第 8 章表 8-4） ─────────────────────────
def diagnose(harness_can_fix: bool, pass_at_k: float, format_stable: bool, reliable_reward: bool) -> str:
    """按顺序问：不改权重能解决吗 → 能力在不在底座里 → 协议稳不稳 → 有没有可靠奖励。"""
    if harness_can_fix:
        return "改 harness / Prompt / RAG，不训练"
    if pass_at_k < 0.01:
        return "Mid-training（动态事实用 RAG）"
    if not format_stable:
        return "SFT（或约束解码）"
    if reliable_reward:
        return "RL"
    return "SFT / RFT / 离线偏好优化，先建评估"


# ── 第三步：GRPO：同一任务跑一组，按组内相对好坏更新 ─────────────────────
def group_advantages(rewards: list[float]) -> list[float]:
    """优势 = (奖励 − 组内平均) / 组内标准差；全组奖励一样时标准差为 0，优势全 0，没有学习信号。"""
    mu, sd = mean(rewards), pstdev(rewards)
    if sd == 0:
        return [0.0] * len(rewards)
    return [round((r - mu) / sd, 3) for r in rewards]


def signal_fraction(p: float, group: int = 16) -> float:
    """单次成功率 p 的任务，一组 group 次里既有成功又有失败（才有优势信号）的概率。"""
    return round(1 - p**group - (1 - p) ** group, 4)


# ── 第三步：多轮任务的信用分配 ──────────────────────────────────────────
def outcome_credit(n_turns: int, final_reward: float, gamma: float = 1.0) -> list[float]:
    """只有结果奖励：第 t 轮的回报 = γ^(T−1−t)·R；γ = 1 时每一轮拿到一样的分，分不出哪一步好。"""
    return [round(final_reward * gamma ** (n_turns - 1 - t), 3) for t in range(n_turns)]


def process_credit(step_ok: list[bool], final_reward: float, penalty: float = -0.5) -> list[float]:
    """加过程奖励：可验证的中间步骤出错当场扣分，其余步骤拿结果奖励。"""
    return [final_reward if ok else penalty for ok in step_ok]


# ── 第四步：评估集怎么变成训练数据（参考书表 8-5） ─────────────────────────
EVAL_TO_TRAIN = {
    "端到端回归任务（含验证器）": "RL 任务与可验证奖励；拒绝采样的采样池",
    "轨迹前缀回归任务": "DPO 偏好对、决策边界的 SFT 示范",
    "失败归因记录": "过程监督的负标签、路径惩罚规则",
    "rubric 多维评分与人工金标": "向量奖励各维度、生成式奖励模型的训练数据",
}


def main() -> None:
    print("第一步 诊断")
    cases = [("工具 schema 写得含糊", (True, 0.3, True, True)), ("新领域术语都不会", (False, 0.0, True, False)),
             ("偶尔做对、JSON 老出错", (False, 0.3, False, True)), ("能做对但不稳、有测试", (False, 0.3, True, True))]
    for name, args in cases:
        print(f"  {name:16s} → {diagnose(*args)}")

    print("\n第三步 GRPO：16 次里 4 次通过")
    adv = group_advantages([1] * 4 + [0] * 12)
    print("  通过的优势", adv[0], " 失败的优势", adv[-1])
    print("  全部失败：", set(group_advantages([0] * 16)))
    for p in (0.02, 0.1, 0.5, 0.95):
        print(f"  单次成功率 {p}：一组 16 次有信号的概率 {signal_fraction(p)}")

    print("\n第三步 信用分配：5 轮，最后成功 +1，第 2 轮调错了工具")
    print("  只看结果：", outcome_credit(5, 1.0))
    print("  加过程奖励：", process_credit([True, False, True, True, True], 1.0))


if __name__ == "__main__":
    main()
