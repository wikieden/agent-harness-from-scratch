"""第 3 章 · 工具设计：ACI、防呆、返回值预算、可操作的报错。

讲义：ai-agent-harness/notes/lessons/03-tool-design.md
运行：uv run python ch03_tool_design.py

SWE-agent 的数字取自论文 Table 3（`materials/text/papers/swe-agent-2405.15793.txt` L365–L372）；
搜索结果条数和每条 token 数是编的。
"""

from __future__ import annotations

# ── 第一步：工具 = 名字 + 描述 + 参数 schema ─────────────────────────
SEARCH_TOOL = {
    "name": "search_code",
    "description": (
        "在仓库里按正则搜代码，返回 文件:行号: 该行内容。"
        "一次最多返回 limit 条；结果更多时会提示用 page 翻页或把 pattern 写得更具体。"
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "pattern": {"type": "string", "description": "正则，例如 'def run_agent'"},
            "path": {"type": "string", "description": "从仓库根目录起的相对目录，例如 'src/'；默认整个仓库"},
            "limit": {"type": "integer", "default": 20, "maximum": 100},
            "page": {"type": "integer", "default": 1},
        },
        "required": ["pattern"],
    },
}


def validate_args(schema: dict, args: dict) -> list[str]:
    """Harness 在执行前校验参数：缺必填、多余字段、类型不对、超上限，都给出能照着改的提示。"""
    props, problems = schema["properties"], []
    for k in schema.get("required", []):
        if k not in args:
            problems.append(f"缺少必填参数 {k!r}（{props[k]['description']}）")
    for k, v in args.items():
        if k not in props:
            problems.append(f"没有参数 {k!r}；可用参数：{sorted(props)}")
        elif props[k]["type"] == "integer" and not isinstance(v, int):
            problems.append(f"{k!r} 应是整数，收到 {v!r}")
        elif "maximum" in props[k] and v > props[k]["maximum"]:
            problems.append(f"{k!r} 最大 {props[k]['maximum']}，收到 {v}")
    return problems


# ── 第二步：ACI 的消融数字（SWE-agent Table 3，SWE-bench Lite 解决率 %）──
SWE_AGENT_ABLATION = {
    "编辑器": {"edit + linting（默认）": 18.0, "edit 不带 linting": 15.0, "没有 edit 命令": 10.3},
    "搜索": {"汇总式搜索（默认）": 18.0, "逐条翻看式搜索": 12.0, "没有搜索命令": 15.7},
    "文件查看窗口": {"100 行（默认）": 18.0, "30 行": 14.3, "整个文件": 12.7},
    "历史": {"只留最近 5 条观察（默认）": 18.0, "完整历史": 15.0},
}


def ablation_drops() -> dict[str, dict[str, float]]:
    """每一组里，相对默认设置掉了多少个百分点。"""
    out = {}
    for group, rows in SWE_AGENT_ABLATION.items():
        base = next(iter(rows.values()))
        out[group] = {k: round(base - v, 1) for k, v in rows.items()}
    return out


# ── 第三步：返回值的 token 预算 ─────────────────────────────────────
def search_result_tokens(n_matches: int, tokens_per_match: int, limit: int | None) -> dict:
    """不限条数：全部塞回上下文；限条数：只回 limit 条，再加一行约 30 token 的翻页提示。"""
    if limit is None or n_matches <= limit:
        return {"returned": n_matches, "tokens": n_matches * tokens_per_match, "hint": False}
    return {"returned": limit, "tokens": limit * tokens_per_match + 30, "hint": True}


def context_left(window: int, used_before: int, tool_tokens: list[int]) -> list[int]:
    """一串工具结果依次进上下文后，窗口还剩多少。"""
    left, out = window - used_before, []
    for t in tool_tokens:
        left -= t
        out.append(left)
    return out


# ── 第四步：报错要能照着改 ─────────────────────────────────────────
def opaque_error() -> str:
    return "Error 400"


def actionable_error(args: dict) -> str:
    problems = validate_args(SEARCH_TOOL["input_schema"], args)
    return "参数有误：" + "；".join(problems) + "。示例：{\"pattern\": \"def run_agent\", \"path\": \"src/\"}"


def main() -> None:
    print("第一步 工具定义里模型能看到的三样")
    print("  名字：", SEARCH_TOOL["name"])
    print("  参数：", list(SEARCH_TOOL["input_schema"]["properties"]))
    print("  校验 {'pattern': 'x', 'limit': 500}：", validate_args(SEARCH_TOOL["input_schema"], {"pattern": "x", "limit": 500}))

    print("\n第二步 SWE-agent 消融：相对默认掉了几个百分点")
    for group, drops in ablation_drops().items():
        print(" ", group, drops)

    print("\n第三步 一次宽泛搜索命中 400 条，每条 60 token")
    full = search_result_tokens(400, 60, limit=None)
    paged = search_result_tokens(400, 60, limit=20)
    print("  不限条数：", full)
    print("  limit = 20：", paged)
    print("  窗口 200000、已用 30000，连搜 3 次不限条数后剩：", context_left(200_000, 30_000, [full["tokens"]] * 3))
    print("  同样 3 次，每次 limit = 20 后剩：", context_left(200_000, 30_000, [paged["tokens"]] * 3))

    print("\n第四步 同一个错误，两种报法")
    bad = {"query": "run_agent", "limit": "20"}
    print("  不透明：", opaque_error())
    print("  可操作：", actionable_error(bad))


if __name__ == "__main__":
    main()
