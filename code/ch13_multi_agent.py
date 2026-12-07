"""第 13 章 · 多 Agent：什么时候真比单 Agent 好，会怎么坏。

讲义：ai-agent-harness/notes/lessons/13-multi-agent.md
运行：uv run python ch13_multi_agent.py

不调真模型：子任务的 token 和耗时是编的；"各自猜默认值"用写死的表模拟。
"""

from __future__ import annotations

# ── 第一步：共享 / 不共享上下文：Cognition 的 Flappy Bird ─────────────────
SPEC = {"游戏": "Flappy Bird 克隆"}  # 规格里没写画风、物理参数
DEFAULTS_BY_AGENT = [  # 没看到彼此决定时，各子 Agent 自己补的默认值
    {"画风": "超级马里奥像素风", "重力": 9.8},
    {"画风": "扁平矢量", "重力": 0.5},
]


def build(shared_decisions: bool) -> dict:
    """不共享：两个子 Agent 各自补默认值，隐含决定互相冲突；共享：第二个看得到第一个的完整轨迹，沿用它的决定。"""
    made: list[dict] = []
    for i, defaults in enumerate(DEFAULTS_BY_AGENT):
        decision = dict(made[0]) if (shared_decisions and i > 0) else dict(defaults)
        made.append(decision)
    conflicts = [k for k in made[0] if made[0][k] != made[1][k]]
    return {"decisions": made, "conflicts": conflicts}


# ── 第二步：什么时候多 Agent 真的更好 ───────────────────────────────────
def research(n_directions: int, tokens_each: int = 20_000, minutes_each: int = 6, report: int = 1_500) -> dict:
    """广度优先调研：n 个互相独立的方向。单 Agent 顺序查、所有中间结果进一个上下文；
    多 Agent 每个子 Agent 在自己的窗口里查，只交一段报告，耗时取最慢的那个（加一轮汇总）。"""
    single = {"minutes": n_directions * minutes_each, "lead_context": n_directions * tokens_each}
    multi = {"minutes": minutes_each + 2, "lead_context": n_directions * report,
             "total_tokens": n_directions * tokens_each + n_directions * report}
    return {"single": single, "multi": multi}


def worth_it(task_value: float, chat_cost: float, multiplier: float = 15.0) -> bool:
    """Anthropic：Agent 约是聊天的 4 倍 token，多 Agent 约 15 倍；任务价值要盖得住。"""
    return task_value > chat_cost * multiplier


INFO_GAIN = {  # 参考书表 10-1：协作有没有带来新信息
    "同一模型自我审查": False,
    "不同 Agent 辩论同一段文本": False,
    "审核者看测试执行结果": True,
    "审核者看渲染截图": True,
    "审核者用外部工具查证": True,
}


# ── 第三步：失败模式：并发写、传话失真 ─────────────────────────────────
class VersionedFile:
    """乐观锁：写的时候带上读时的版本号，版本已经变了就拒绝，让 Agent 重新读再改。"""

    def __init__(self, text: str) -> None:
        self.text, self.version = text, 1

    def read(self) -> tuple[str, int]:
        return self.text, self.version

    def write(self, new_text: str, base_version: int) -> bool:
        if base_version != self.version:
            return False
        self.text, self.version = new_text, self.version + 1
        return True


def telephone(keep: float, hops: int) -> float:
    """每转述一次保留 keep 的关键信息（有损重编码），hops 次之后剩多少。"""
    return round(keep**hops, 3)


def main() -> None:
    print("第一步 不共享 vs 共享决定")
    print("  不共享：", build(False)["conflicts"], " 共享：", build(True)["conflicts"])

    print("\n第二步 5 个独立方向的调研")
    print(" ", research(5))
    print("  任务值 100、聊天成本 5：", worth_it(100, 5), "；任务值 50：", worth_it(50, 5))

    print("\n第三步 两个 Agent 同时改一个文件")
    f = VersionedFile("v1")
    _, va = f.read()
    _, vb = f.read()
    print("  A 写：", f.write("A 的修改", va), " B 用旧版本写：", f.write("B 的修改", vb), " 当前：", f.read())
    print("  传话 4 次、每次保留 90%：", telephone(0.9, 4), "；8 次：", telephone(0.9, 8))


if __name__ == "__main__":
    main()
