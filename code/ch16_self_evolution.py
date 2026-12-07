"""第 16 章 · 自我进化与自动优化 harness：经验沉淀到哪里，谁来改 harness。

讲义：ai-agent-harness/notes/lessons/16-self-evolution.md
运行：uv run python ch16_self_evolution.py

不调真模型："反思""提议者"都是写死规则的函数；论文数字照抄并标出处。
"""

from __future__ import annotations

import random


# ── 第一步：经验沉淀到四种载体（参考书第 9 章表 9-2） ─────────────────────
def route_update(kind: str) -> str:
    """事实 → 知识库；能用话说清的判断原则 → Prompt / Skill；可确定执行的约束 → 程序 / harness；
    高维感知、风格、隐式策略 → 模型参数。"""
    return {
        "fact": "知识库",
        "principle": "Prompt / Skill",
        "hard_constraint": "程序 / harness",
        "perception_or_style": "模型参数",
    }[kind]


# ── 第二步：Reflexion 与 Voyager：语言反思、技能库 ───────────────────────
def reflexion(attempts: list[str], tests, max_trials: int = 4) -> dict:
    """每次失败，把"错在哪、下次怎么做"写成一句反思存进记忆；下一次尝试带着记忆。
    attempts[i] 是带着前 i 条反思时模型会写出的代码（写死）。"""
    memory: list[str] = []
    for t, src in enumerate(attempts[:max_trials], start=1):
        failed = [name for name, ok in tests(src) if not ok]
        if not failed:
            return {"trials": t, "memory": memory}
        memory.append(f"第 {t} 次没过 {failed[0]}：下次先处理这个情况")
    return {"trials": None, "memory": memory}


def abs_tests(src: str):
    ns: dict = {}
    exec(src, ns)  # noqa: S102 候选代码是本文件写死的字符串
    f = ns["f"]
    return [("正数", f(3) == 3), ("负数", f(-2) == 2), ("零", f(0) == 0)]


ATTEMPTS = ["def f(x):\n    return x\n", "def f(x):\n    return -x if x < 0 else x\n"]


class SkillLibrary:
    """Voyager：验证过的程序存成技能，按描述检索复用；新任务能用旧技能拼出来就不用从头写。"""

    def __init__(self) -> None:
        self.skills: dict[str, str] = {}

    def add(self, name: str, code: str, verified: bool) -> bool:
        if verified:  # 只收验证通过的
            self.skills[name] = code
        return verified

    def cost(self, needs: list[str], write_cost: int = 10, reuse_cost: int = 1) -> int:
        return sum(reuse_cost if n in self.skills else write_cost for n in needs)


# ── 第三步：Meta-Harness：外层循环搜 harness 代码 ────────────────────────
KNOBS = {"压缩": ["不压", "阈值批量"], "重试": ["不重试", "退避"], "编辑": ["行号", "唯一匹配"],
         "验证": ["不测", "跑测试"], "工具结果": ["全量", "分页"]}
BEST = {"压缩": "阈值批量", "重试": "退避", "编辑": "唯一匹配", "验证": "跑测试", "工具结果": "分页"}


def evaluate(h: dict) -> tuple[float, list[str]]:
    """分数 = 设对的部件占比；轨迹 = 失败时能看到是哪个部件出的事。"""
    wrong = [k for k in KNOBS if h[k] != BEST[k]]
    return round(1 - len(wrong) / len(KNOBS), 2), wrong


def search(proposer: str, budget: int = 20, seed: int = 0) -> list[float]:
    """scores：提议者只看分数，随机改一个部件，变好才留；traces：能读到轨迹，直接改出问题的那个部件。
    返回每次评估后的历史最好分。"""
    rng = random.Random(seed)
    h = {k: v[0] for k, v in KNOBS.items()}
    score, wrong = evaluate(h)
    best = [score]
    for _ in range(budget - 1):
        cand = dict(h)
        if proposer == "traces" and wrong:
            k = wrong[0]
        else:
            k = rng.choice(list(KNOBS))
        cand[k] = rng.choice([v for v in KNOBS[k] if v != h[k]]) if proposer == "scores" else BEST[k]
        s, w = evaluate(cand)
        if s >= score:
            h, score, wrong = cand, s, w
        best.append(score)
    return best


META_HARNESS_ABLATION = {  # Meta-Harness 表 3：在线文本分类，提议者能看到什么
    "只看分数": (34.6, 41.3),
    "分数 + 摘要": (34.9, 38.7),
    "完整轨迹": (50.0, 56.7),
}  # (中位数, 最好)


# ── 第四步：安全边界：改动先进待验证区，安全机制不许自己改 ────────────────────
PROTECTED = ("tests/", "validators/", "release_gate.py", "audit.log")


def accept_update(changed_files: list[str], heldout_before: float, heldout_after: float) -> str:
    if any(f.startswith(PROTECTED) or f in PROTECTED for f in changed_files):
        return "拒绝：改到了验证器 / 测试 / 发布门槛"
    if heldout_after <= heldout_before:
        return "拒绝：留出集上没有变好"
    return "进入灰度"


def main() -> None:
    print("第一步 经验该放哪")
    for k in ("fact", "principle", "hard_constraint", "perception_or_style"):
        print(f"  {k:20s} → {route_update(k)}")

    print("\n第二步 Reflexion 与技能库")
    print(" ", reflexion(ATTEMPTS, abs_tests))
    lib = SkillLibrary()
    print("  空库做'挖铁 + 造镐'：", lib.cost(["挖铁", "造镐"]))
    lib.add("挖铁", "...", verified=True)
    lib.add("造镐", "...", verified=False)
    print("  存了验证过的挖铁后：", lib.cost(["挖铁", "造镐"]))

    print("\n第三步 只看分数 vs 读完整轨迹")
    print("  scores：", search("scores"))
    print("  traces：", search("traces"))

    print("\n第四步 更新门槛")
    print(" ", accept_update(["skills/refund.md"], 0.62, 0.66))
    print(" ", accept_update(["tests/test_refund.py"], 0.62, 0.90))


if __name__ == "__main__":
    main()
