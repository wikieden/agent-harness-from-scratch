"""第 9 章 · Coding Agent 的 harness：找、改、测、交。

讲义：ai-agent-harness/notes/lessons/09-coding-agent.md
运行：uv run python ch09_coding_agent.py

不调真模型："模型给出的编辑"和"候选补丁"都写死；测试是真的在本进程里跑。
"""

from __future__ import annotations

import re


# ── 第二步：编辑格式 ─────────────────────────────────────────────────
class EditError(Exception):
    pass


def str_replace(text: str, old: str, new: str) -> str:
    """Claude Code 式契约：old 必须在文件里恰好出现一次，否则报一条能照着改的错。"""
    n = text.count(old)
    if n == 0:
        raise EditError("old_string 没找到：先用 read_file 看当前内容，原样复制要改的那几行（含缩进）")
    if n > 1:
        raise EditError(f"old_string 出现了 {n} 次：多带几行上下文让它唯一，或者用 replace_all")
    return text.replace(old, new)


def edit_lines(lines: list[str], edits: list[tuple[int, int, list[str]]], bottom_up: bool) -> list[str]:
    """行号编辑：每条是 (起始行, 结束行, 新内容)，行号从 1 数、都按"编辑前"的文件给出。
    从上往下依次改，前面的编辑改变了行数，后面的行号就错位了；从下往上改则不受影响。"""
    out = list(lines)
    for start, end, new in sorted(edits, key=lambda e: e[0], reverse=bottom_up):
        out[start - 1 : end] = new
    return out


def cascade_find(text: str, old: str) -> tuple[str, int]:
    """多级匹配（Gemini CLI、Hermes、OpenCode 都有类似的级联）：先精确，再忽略行尾空白，再忽略所有缩进。"""
    if text.count(old) == 1:
        return "exact", text.index(old)
    strip_end = "\n".join(line.rstrip() for line in old.splitlines())
    t2 = "\n".join(line.rstrip() for line in text.splitlines())
    if t2.count(strip_end) == 1:
        return "rstrip", t2.index(strip_end)
    pattern = r"[ \t]*\n\s*".join(re.escape(line.strip()) for line in old.splitlines())
    hits = list(re.finditer(pattern, text))
    if len(hits) == 1:
        return "indent", hits[0].start()
    raise EditError("没找到唯一匹配")


# ── 第三步：Agentless 三阶段：定位 → 修复 → 验证 ──────────────────────
REPO = {
    "billing.py": "def total(prices, discount):\n    return sum(prices) * discount\n",
    "users.py": "def name(u):\n    return u['name']\n",
    "report.py": "def header():\n    return 'report'\n",
}
ISSUE = "total() 打完折价格反了：discount=0.2 表示打八折，应该是 sum * (1 - discount)"


def localize(issue: str, repo: dict[str, str], top: int = 1) -> list[str]:
    """定位：按 issue 里的标识符和文件内容重合多少给文件排序（Agentless 用的是层级定位，这里极简化）。"""
    words = set(re.findall(r"[A-Za-z_]+", issue))
    score = {f: sum(w in src for w in words) for f, src in repo.items()}
    return sorted(score, key=lambda f: -score[f])[:top]


CANDIDATES = [  # 修复：对定位到的文件采样几个候选补丁
    "def total(prices, discount):\n    return sum(prices) * discount\n",
    "def total(prices, discount):\n    return sum(prices) - discount\n",
    "def total(prices, discount):\n    return sum(prices) * (1 - discount)\n",
]


def run_tests(src: str) -> int:
    """验证：真的执行候选代码，跑三条测试，返回通过几条。"""
    ns: dict = {}
    exec(src, ns)  # noqa: S102 候选补丁是本文件里写死的字符串，不是外部输入
    cases = [(([100], 0.2), 80), (([50, 50], 0.5), 50), (([10], 0.0), 10)]
    return sum(abs(ns["total"](*args) - want) < 1e-9 for args, want in cases)


def agentless(issue: str) -> dict:
    files = localize(issue, REPO)
    scored = [(run_tests(c), i) for i, c in enumerate(CANDIDATES)]
    best_pass, best = max(scored)
    return {"localized": files, "tests_passed": [s for s, _ in scored], "chosen": best, "passes": best_pass}


def main() -> None:
    print("第二步 编辑格式")
    src = "a = 1\nb = 2\na = 1\n"
    for old in ("a = 1\n", "c = 3\n", "b = 2\n"):
        try:
            print(f"  str_replace({old!r}) →", repr(str_replace(src, old, "b = 20\n")))
        except EditError as e:
            print(f"  str_replace({old!r}) 报错：", e)
    lines = [f"L{i}" for i in range(1, 9)]
    edits = [(2, 2, ["new2a", "new2b", "new2c"]), (6, 6, ["new6"])]  # 都按原文件的行号
    print("  行号编辑，从上往下：", edit_lines(lines, edits, bottom_up=False))
    print("  行号编辑，从下往上：", edit_lines(lines, edits, bottom_up=True))
    text = "def f():\n    x = 1  \n    return x\n"
    print("  级联匹配：", cascade_find(text, "    x = 1\n    return x"), cascade_find(text, "x = 1\nreturn x"))

    print("\n第三步 Agentless：定位 → 修复 → 验证")
    print(" ", agentless(ISSUE))


if __name__ == "__main__":
    main()
