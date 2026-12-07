"""第 12 章 · Harness 工程：Agent 每犯一次错，就改一次环境。

讲义：ai-agent-harness/notes/lessons/12-harness-engineering.md
运行：uv run python ch12_harness_engineering.py

不调真模型："错误多久犯一次""文字规则有多大效果"都是按原文量级编的期望值，不做抽样。
"""

from __future__ import annotations

import re
from dataclasses import dataclass


# ── 第一步：每犯一次错就改环境（Hashimoto Step 5） ──────────────────────
@dataclass
class Mistake:
    name: str
    rate: float  # 不加任何控制时，每个会话犯这个错的概率


MISTAKES = [Mistake("跑错测试命令", 0.6), Mistake("用了废弃 API", 0.4), Mistake("改完不跑 lint", 0.5),
            Mistake("rm -rf 删错目录", 0.1), Mistake("忘了更新文档", 0.3), Mistake("直接推 main", 0.2)]
PROSE_EFFECT = 0.10  # 文字规则让错误率降多少。取安全规则研究的量级（marmelab 引 2608.23550：4%–16%）；
#                      Hashimoto 说简单行为写进 AGENTS.md 几乎全好了，那种情形可改成 0.9 对比
GUARD_EFFECT = 1.00  # 写成脚本 / hook / linter，在动作生效前拦下（假设规则本身写对了）


def expected_mistakes(controls: dict[str, str]) -> float:
    """每个会话期望犯几次错；controls 把错误名映射到 'prose'（写进 AGENTS.md）或 'guard'（写成脚本）。"""
    total = 0.0
    for m in MISTAKES:
        effect = {"prose": PROSE_EFFECT, "guard": GUARD_EFFECT}.get(controls.get(m.name, ""), 0.0)
        total += m.rate * (1 - effect)
    return round(total, 3)


def harden(kind: str) -> list[float]:
    """按出现频率从高到低，每轮处理一个错误；返回每处理一个之后的期望错误数。"""
    controls: dict[str, str] = {}
    curve = [expected_mistakes(controls)]
    for m in sorted(MISTAKES, key=lambda x: -x.rate):
        controls[m.name] = kind
        curve.append(expected_mistakes(controls))
    return curve


# ── 第二步：AGENTS.md 是目录不是百科 ──────────────────────────────────
def is_table_of_contents(agents_md: str, max_lines: int = 100) -> dict:
    """OpenAI 把根指令文件定在约 100 行；超了就该拆到 docs/ 里，根文件只留指针。"""
    lines = [ln for ln in agents_md.splitlines() if ln.strip()]
    links = sum(bool(re.search(r"\]\(|docs/", ln)) for ln in lines)
    return {"lines": len(lines), "pointers": links, "ok": len(lines) <= max_lines}


# ── 第三步：规则写成脚本，并且两头都要测 ────────────────────────────────
def loose_guard(cmd: str) -> bool:
    return "rm -rf" in cmd


def tight_guard(cmd: str) -> bool:
    """拦"递归 + 强制删除"指向根目录或家目录的 rm，不管参数顺序和长短写法。"""
    tokens = cmd.replace(";", " ; ").split()
    if not tokens or tokens[0] != "rm":
        return False
    flags = " ".join(t for t in tokens if t.startswith("-"))
    recursive = bool(re.search(r"-\w*r|--recursive", flags))
    force = bool(re.search(r"-\w*f|--force", flags))
    targets = [t for t in tokens[1:] if not t.startswith("-") and t != ";"]
    return recursive and force and any(t in ("/", "~", "/*") for t in targets)


MUST_BLOCK = ["rm -rf /", "rm --recursive --force /", "rm / --recursive --force", "rm -fr ~", "rm -rf /; echo done"]
MUST_ALLOW = ["rm -rf /tmp/scratch-dir", "rm -rf build", "echo 'never rm -rf /'", "git rm -r --cached old"]


def guard_report(guard) -> dict:
    """漏放：该拦没拦；误拦：该放没放。marmelab：每条规则至少测两次，一次该触发、一次不该触发。"""
    missed = [c for c in MUST_BLOCK if not guard(c)]
    wrongly = [c for c in MUST_ALLOW if guard(c)]
    return {"missed": missed, "wrongly_blocked": wrongly}


# ── 第四步：控制会过期 ────────────────────────────────────────────────
@dataclass
class Control:
    rule: str
    incident: str  # 为哪次事故加的
    still_needed: bool  # 换新模型后再跑一遍评测：不加它还会犯吗


def prune(controls: list[Control]) -> list[str]:
    """模型已经不再犯的错，对应的控制只剩成本：删掉。"""
    return [c.rule for c in controls if c.still_needed]


def main() -> None:
    print("第一步 每处理一个错误后，每个会话期望犯错次数")
    print("  写成文字规则：", harden("prose"))
    print("  写成脚本守卫：", harden("guard"))

    print("\n第二步 AGENTS.md 是目录吗")
    toc = "# 项目\n- 架构见 [docs/architecture.md](docs/architecture.md)\n- 测试：`make test-fast`\n"
    print("  短目录：", is_table_of_contents(toc), " 300 行百科：", is_table_of_contents("规则\n" * 300))

    print("\n第三步 守卫两头测")
    print("  只认 'rm -rf'：", guard_report(loose_guard))
    print("  解析参数：", guard_report(tight_guard))

    print("\n第四步 换模型后清理")
    cs = [Control("测试用 make test-fast", "跑全量测试超时", True), Control("每步先写计划", "旧模型不规划就乱改", False)]
    print("  保留：", prune(cs))


if __name__ == "__main__":
    main()
