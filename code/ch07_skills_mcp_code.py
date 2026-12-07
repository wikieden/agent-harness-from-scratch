"""第 7 章 · Skills、MCP 与代码执行：能力很多时，一次让模型看见多少。

讲义：ai-agent-harness/notes/lessons/07-skills-mcp-code.md
运行：uv run python ch07_skills_mcp_code.py

token 数除了标明出处的，都是编的整数。
"""

from __future__ import annotations


# ── 第一步：一项能力做成什么形态（参考书第 4 章 L38–L69 的四个维度） ─────────
def choose_form(security: bool, complex_params: bool, changes_often: bool, strong_model: bool) -> str:
    """有安全 / 审计要求或参数复杂 → 专用工具；常变、模型强 → Skill + 通用执行器。"""
    if security or complex_params:
        return "专用工具"
    if changes_often or strong_model:
        return "Skill + 通用执行器"
    return "专用工具"


# ── 第二步：渐进披露 ──────────────────────────────────────────────────
META, BODY, REF = 60, 2_000, 5_000  # 一个 skill 的目录条目、SKILL.md 正文、附带的参考文件


def skills_context(n_skills: int, used: int, refs_read: int, progressive: bool = True) -> int:
    """n 个 skill 装着，本次用到 used 个、读了 refs_read 份参考文件，上下文里要放多少 token。"""
    if not progressive:  # 全部正文和参考文件一开始就塞进去
        return n_skills * (META + BODY + REF)
    return n_skills * META + used * BODY + refs_read * REF


def tool_search_context(all_defs: int = 72_000, other: int = 5_200, search_tool: int = 500, found: int = 3_000) -> dict:
    """Anthropic advanced tool use L44–L60：50+ 个 MCP 工具全量加载约 72K；工具搜索只放约 500 + 找到的约 3K。
    other（系统提示词等）是按原文"77K / 8.7K"倒推的。"""
    upfront = all_defs + other
    search = search_tool + found + other
    return {"upfront": upfront, "search": search, "saved": round(1 - search / upfront, 3)}


# ── 第三步：用代码调工具（预算合规检查，原文 L137–L197 的场景，数字按比例编） ─────
ITEM_TOKENS = 25  # 一条报销明细进上下文约多少 token
BUDGET = 14_000  # 每人季度差旅预算（USD）


def expenses(person: int) -> list[int]:
    """第 person 个人的报销明细：50–100 条，每条金额确定（不用随机数，结果可复现）。"""
    n = 50 + (person * 7) % 51
    return [60 + (person * 13 + j * 29) % 180 for j in range(n)]


def budget_check(n_people: int = 20, mode: str = "direct") -> dict:
    """direct：每次工具调用的全部明细都进上下文；code：模型写一段代码在沙箱里循环、求和、过滤，只把结论带回来。"""
    over = [p for p in range(n_people) if sum(expenses(p)) > BUDGET]
    if mode == "direct":
        sizes = [len(expenses(p)) * ITEM_TOKENS for p in range(n_people)]
        tokens = sum(sizes)
        model_calls = n_people + 1  # 每个工具调用一轮，最后一轮汇总
        resent = sum(sum(sizes[:k]) for k in range(1, n_people + 1))  # 第 2 章：每轮把之前的结果再发一遍
    else:
        tokens = 300 + 40 * len(over)  # 代码本身 + 每个超支者一行结论
        model_calls = 2  # 一轮写代码，一轮读结果作答
        resent = tokens
    return {"over_budget": over, "context_tokens": tokens, "model_calls": model_calls, "resent_tokens": resent}


def main() -> None:
    print("第一步 能力做成什么形态")
    for args in ((True, False, False, True), (False, False, True, True), (False, True, True, True)):
        print(f"  安全={args[0]} 参数复杂={args[1]} 常变={args[2]} 强模型={args[3]} → {choose_form(*args)}")

    print("\n第二步 渐进披露：装 30 个 skill，本次用 1 个、读 1 份参考")
    print("  渐进：", skills_context(30, 1, 1), " 全塞：", skills_context(30, 1, 1, progressive=False))
    print("  工具搜索（原文数字）：", tool_search_context())

    print("\n第三步 20 人预算检查：直接调工具 vs 写代码调工具")
    for mode in ("direct", "code"):
        print(f"  {mode:6s}", budget_check(mode=mode))


if __name__ == "__main__":
    main()
