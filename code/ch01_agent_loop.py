"""第 1 章 · Agent = Model + Harness：最小的 Agent 循环。

讲义：ai-agent-harness/notes/lessons/01-agent-and-harness.md
运行：uv run python ch01_agent_loop.py

不调用真模型：ScriptedModel 按写死的剧本回复（像 ReAct 论文里的 few-shot 轨迹），
这样每次跑出来的轨迹和数字都一样，能和讲义逐行对照。汇率是编的。
"""

from __future__ import annotations

import json

# 编的汇率（1 单位外币 = 多少美元），只为让数字好算
RATES = {"USD": 1.0, "EUR": 1.08, "GBP": 1.27, "JPY": 0.0067}
# 季度收入（单位：百万），和参考书第 1 章的多币种例子同一组
REVENUE = [("Q1", 2.5, "USD"), ("Q2", 2.1, "EUR"), ("Q3", 1.8, "GBP"), ("Q4", 380.0, "JPY")]


# ── 第一步：工作流 vs Agent ─────────────────────────────────────────
def workflow_total() -> float:
    """工作流：代码写死"查汇率 → 换算 → 求和"，模型（这里没有模型）不决定步骤。"""
    return round(sum(amount * RATES[cur] for _, amount, cur in REVENUE), 3)


# ── 第三步：环境里的工具 ───────────────────────────────────────────
def get_rate(currency: str) -> dict:
    if currency not in RATES:
        return {"error": f"unknown currency {currency!r}; supported: {sorted(RATES)}"}
    return {"currency": currency, "usd": RATES[currency]}


def calculate(expression: str) -> dict:
    allowed = set("0123456789.+-*/() ")
    if not set(expression) <= allowed:
        return {"error": "only digits and + - * / ( ) are allowed"}
    return {"value": round(eval(expression), 3)}


TOOLS = {"get_rate": get_rate, "calculate": calculate}


class ScriptedModel:
    """假模型：看轨迹里已经有几条工具结果，决定下一步（真模型是"读上下文 → 生成下一步"）。"""

    def __call__(self, context: list[dict]) -> dict:
        n_obs = sum(1 for m in context if m["role"] == "tool")
        errors = [m["content"]["error"] for m in context if m["role"] == "tool" and "error" in m["content"]]
        if errors:
            return {"role": "assistant", "thought": "工具报错，换不了汇率，只能如实说明。",
                    "answer": f"无法完成：{errors[0]}"}
        if n_obs == 0:
            return {
                "role": "assistant",
                "thought": "要先把 EUR、GBP、JPY 换成美元，三个汇率互不依赖，可以一起查。",
                "tool_calls": [{"name": "get_rate", "args": {"currency": c}} for c in ("EUR", "GBP", "JPY")],
            }
        if n_obs == 3:
            r = {m["content"]["currency"]: m["content"]["usd"] for m in context if m["role"] == "tool"}
            expr = f"2.5 + 2.1*{r['EUR']} + 1.8*{r['GBP']} + 380*{r['JPY']}"
            return {"role": "assistant", "thought": "汇率齐了，交给计算器算总和。",
                    "tool_calls": [{"name": "calculate", "args": {"expression": expr}}]}
        total = [m for m in context if m["role"] == "tool"][-1]["content"]["value"]
        return {"role": "assistant", "thought": "总和有了，除以 4 得平均。",
                "answer": f"年度总收入 {total} 百万美元，季度平均 {round(total / 4, 3)} 百万美元。"}


# ── 第二、三步：Harness 把循环跑起来 ────────────────────────────────
def run_agent(model, tools: dict, user_request: str, max_iterations: int = 10) -> tuple[str | None, list[dict]]:
    trajectory: list[dict] = [{"role": "user", "content": user_request}]
    for _ in range(max_iterations):
        decision = model(trajectory)  # Model：只决定下一步
        trajectory.append(decision)
        if "answer" in decision:  # 没有工具调用 → 结束
            return decision["answer"], trajectory
        for call in decision["tool_calls"]:  # Harness：校验并执行
            fn = tools.get(call["name"])
            obs = fn(**call["args"]) if fn else {"error": f"tool {call['name']!r} does not exist"}
            trajectory.append({"role": "tool", "name": call["name"], "content": obs})
    return None, trajectory


def count_steps(trajectory: list[dict]) -> dict:
    return {
        "model_calls": sum(1 for m in trajectory if m["role"] == "assistant"),
        "tool_calls": sum(1 for m in trajectory if m["role"] == "tool"),
        "messages": len(trajectory),
    }


def context_chars(trajectory: list[dict]) -> list[int]:
    """每次调用模型前，上下文有多长（字符数，代替 token 数）：轨迹只增不减。"""
    sizes, acc = [], 0
    for m in trajectory:
        if m["role"] == "assistant":
            sizes.append(acc)
        acc += len(json.dumps(m, ensure_ascii=False))
    return sizes


# ── 第四步：观察空间与动作空间 ──────────────────────────────────────
def run_without_rate_tool() -> tuple[str | None, list[dict]]:
    """把 get_rate 从动作空间拿掉：模型"知道"要查汇率，但这个动作不存在。"""
    return run_agent(ScriptedModel(), {"calculate": calculate}, "算年度总收入", max_iterations=3)


def main() -> None:
    print("第一步 工作流：代码写死步骤")
    print("  总收入 =", workflow_total(), "百万美元")

    print("\n第二、三步 Agent 循环：模型决定下一步，Harness 执行")
    answer, traj = run_agent(ScriptedModel(), TOOLS, "根据四个季度的收入，算年度总收入和季度平均")
    for m in traj:
        if m["role"] == "assistant":
            print("  [思考]", m["thought"])
            for c in m.get("tool_calls", []):
                print("  [行动]", c["name"], c["args"])
            if "answer" in m:
                print("  [回答]", m["answer"])
        elif m["role"] == "tool":
            print("  [观察]", m["content"])
    print("  计数：", count_steps(traj))
    print("  每次调模型前上下文的字符数：", context_chars(traj))

    print("\n第四步 拿掉 get_rate：动作不存在，模型知道也没用")
    answer, traj = run_without_rate_tool()
    print("  回答：", answer)
    print("  前三条工具结果：", [m["content"] for m in traj if m["role"] == "tool"][:3])


if __name__ == "__main__":
    main()
