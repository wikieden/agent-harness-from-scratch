"""第 8 章 · 编排：工作流还是自主。

讲义：ai-agent-harness/notes/lessons/08-orchestration.md
运行：uv run python ch08_orchestration.py

不调真模型：每个"LLM 调用"是写死规则的函数；可靠性用概率算，不做抽样。
"""

from __future__ import annotations

from math import comb


# ── 第一步：链越长越容易错 ───────────────────────────────────────────
def chain_success(p: float, n: int) -> float:
    """n 步提示链，每步独立以概率 p 做对：全对的概率 pⁿ（复合错误）。"""
    return round(p**n, 4)


def chain_with_gate(p: float, n: int, retries: int = 1) -> float:
    """每步后加一道程序检查（gate），查出错就重做，最多重做 retries 次；假设检查不漏判。"""
    step = 1 - (1 - p) ** (retries + 1)
    return round(step**n, 4)


# ── 第二步：路由 ─────────────────────────────────────────────────────
ROUTES = {"退款": ("refund", "small"), "报错": ("tech_support", "large"), "崩溃": ("tech_support", "large")}


def route(query: str) -> tuple[str, str]:
    """先分类，再交给专门的流程和合适大小的模型；分不出来的走通用流程。"""
    for kw, target in ROUTES.items():
        if kw in query:
            return target
    return ("general", "small")


# ── 第三步：并行（分段、投票）与编排者–执行者 ──────────────────────────
def latency(step_seconds: list[float], parallel: bool) -> float:
    """顺序执行等于各段相加；并行等于最慢的那段（加汇总不计）。"""
    return max(step_seconds) if parallel else sum(step_seconds)


def vote_success(p: float, k: int) -> float:
    """同一任务独立跑 k 次（k 为奇数）取多数：多数做对的概率。"""
    return round(sum(comb(k, i) * p**i * (1 - p) ** (k - i) for i in range(k // 2 + 1, k + 1)), 4)


def orchestrate(task: str) -> list[str]:
    """编排者在运行时决定拆成几个子任务（这里按任务里提到的文件数拆），并行做法是事先写死的。"""
    files = [w for w in task.split() if w.endswith(".py")]
    return [f"修改 {f}" for f in files] + ["跑测试"]


# ── 第四步：评估者–优化者 ─────────────────────────────────────────────
CRITERIA = ("有标题", "不超过 50 字", "提到价格")


def evaluate(draft: str) -> list[str]:
    """评估者：按明确标准逐条打分，返回没满足的标准（这就是给优化者的反馈）。"""
    missing = []
    if not draft.startswith("【"):
        missing.append("有标题")
    if len(draft) > 50:
        missing.append("不超过 50 字")
    if "元" not in draft:
        missing.append("提到价格")
    return missing


def optimize(draft: str, feedback: list[str]) -> str:
    """优化者：每轮只按第一条反馈改一处（模拟"逐步改进"）。"""
    fix = feedback[0]
    if fix == "有标题":
        return "【新品】" + draft
    if fix == "不超过 50 字":
        return draft[:40]
    return draft + "，售价 99 元"


def evaluator_optimizer(draft: str, max_rounds: int = 5) -> tuple[str, int]:
    for rounds in range(max_rounds + 1):
        feedback = evaluate(draft)
        if not feedback:
            return draft, rounds
        draft = optimize(draft, feedback)
    return draft, max_rounds


def main() -> None:
    print("第一步 10 步提示链，每步 95% 做对")
    print("  不加检查：", chain_success(0.95, 10), " 每步加检查、错了重做一次：", chain_with_gate(0.95, 10))

    print("\n第二步 路由")
    for q in ("我要退款", "App 一打开就崩溃", "你们几点下班"):
        print(f"  {q} → {route(q)}")

    print("\n第三步 并行与投票")
    print("  三段 4、6、5 秒：顺序", latency([4, 6, 5], False), "秒，并行", latency([4, 6, 5], True), "秒")
    print("  单次 80% 做对，5 票取多数：", vote_success(0.8, 5))
    print("  编排者拆任务：", orchestrate("修 bug：改 api.py 和 db.py"))

    print("\n第四步 评估者–优化者")
    print(" ", evaluator_optimizer("这款耳机音质很好，续航 30 小时，适合通勤和运动时使用，佩戴舒适不压耳，颜色有黑白两款可选"))


if __name__ == "__main__":
    main()
