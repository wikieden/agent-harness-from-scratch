"""第 18 章 · 总复盘：拆一个真 harness，再搭一个自己的。

讲义：ai-agent-harness/notes/lessons/18-wrap-up.md
运行：uv run python ch18_wrap_up.py

MiniHarness 把前 17 章的零件装进一个循环：假模型按剧本回复，工具是纯 Python 函数，不联网、不执行命令。
"""

from __future__ import annotations

import hashlib
import json
import re

# ── 第一步：七个子系统 × mini-swe-agent 的最小形态（11 系统论文表 1） ─────────
SUBSYSTEMS = {
    "Agent 循环": ("一个线性 while 循环，单一 bash 工具", [1, 2, 8, 11]),
    "LLM 接入": ("一次 LiteLLM 调用，一个 Jinja 模板", [2, 4]),
    "工具与动作": ("只有 bash", [3, 7, 9]),
    "记忆与上下文": ("不设上限的线性历史", [4, 5, 6]),
    "安全与权限": ("花费和步数上限", [10]),
    "编排": ("（mini-swe-agent 没有；Aider 也没有）", [8, 13]),
    "可扩展性": ("Python protocol 结构化类型", [7, 12]),
}


# ── 第三步：一个把前面零件装在一起的最小 harness ─────────────────────────
class Stop(Exception):
    def __init__(self, status: str):
        self.status = status


TOOLS = {  # 第 3 章：名字 + 描述 + schema
    "read_file": {"required": ["path"]},
    "run_tests": {"required": []},
    "bash": {"required": ["cmd"]},
    "submit": {"required": []},
}
DESTRUCTIVE = re.compile(r"(^|[;&|]\s*)(\S*/)?(rm|shred|dd|mkfs)\b")  # 第 10 章：按程序名拦，而不是按字符串


class MiniHarness:
    def __init__(self, script: list[dict | None], step_limit: int = 10, max_format_errors: int = 3,
                 repeat_limit: int = 3, window: int = 4000, verify: bool = True) -> None:
        self.script, self.i = script, 0
        self.step_limit, self.max_format_errors, self.repeat_limit = step_limit, max_format_errors, repeat_limit
        self.window, self.verify = window, verify
        self.messages: list[dict] = [{"role": "system", "content": "…", "tokens": 500}]  # 第 4 章：静态前缀
        self.n_calls = self.format_errors = 0
        self.fingerprints: dict[str, int] = {}
        self.tests_passed = False
        self.events: list[str] = []

    # 第 1、2 章：调模型之前先过停止闸
    def query(self) -> dict:
        if self.n_calls >= self.step_limit:
            raise Stop("LimitsExceeded")
        self.n_calls += 1
        call = self.script[min(self.i, len(self.script) - 1)]  # 剧本里写的就是"模型这一步发出的工具调用"
        self.i += 1
        return {"call": call}

    def context_tokens(self) -> int:
        return sum(m["tokens"] for m in self.messages)

    def compact(self) -> None:
        """第 5 章：到窗口 80% 时，把最近 2 条之前的工具结果一次性换成存根（系统提示词不动）。"""
        if self.context_tokens() < 0.8 * self.window:
            return
        changed = False
        for m in self.messages[1:-2]:
            if m["role"] == "tool" and m["tokens"] > 50:
                m["content"], m["tokens"] = "[已省略，可用 read_file 读回]", 20
                changed = True
        if changed:
            self.events.append("compacted")

    def execute(self, call: dict) -> tuple[str, int]:
        name, args = call["tool"], call.get("args", {})
        if name == "bash" and DESTRUCTIVE.search(args["cmd"]):
            self.events.append("blocked_destructive")
            return "拒绝：破坏性命令需要人工批准", 30  # 第 10 章：故障安全默认值
        if name == "read_file":
            return "文件内容……", 1500
        if name == "run_tests":
            self.tests_passed = call.get("pass", False)
            return ("测试全部通过" if self.tests_passed else "2 个测试失败：test_refund、test_tax"), 200
        if name == "submit":
            if self.verify and not self.tests_passed:  # 第 11、14 章：没真测过不许宣布完成
                self.events.append("submit_rejected")
                return "拒绝提交：还没有跑通测试，请先 run_tests", 30
            raise Stop("Submitted")
        return "ok", 100

    def step(self) -> None:
        msg = self.query()
        call = msg.get("call")
        if call is None or call.get("tool") not in TOOLS or any(k not in call.get("args", {}) for k in TOOLS[call["tool"]]["required"]):
            self.format_errors += 1  # 第 3、10 章：格式错误变成可操作的报错交给模型；连续 N 次就熔断
            self.messages.append({"role": "tool", "content": "格式错误：请按 schema 调用工具", "tokens": 30})
            if self.format_errors >= self.max_format_errors:
                raise Stop("RepeatedFormatError")
            return
        self.format_errors = 0
        fp = hashlib.sha1(json.dumps(call, sort_keys=True).encode()).hexdigest()[:8]
        self.fingerprints[fp] = self.fingerprints.get(fp, 0) + 1
        if self.fingerprints[fp] >= self.repeat_limit:  # 第 2 章：重复检测闸
            raise Stop("RepeatedAction")
        out, tok = self.execute(call)
        self.messages.append({"role": "tool", "content": out, "tokens": tok})  # 第 4 章：只追加
        self.compact()

    def run(self) -> dict:
        while True:
            try:
                self.step()
            except Stop as s:
                return {"status": s.status, "calls": self.n_calls, "context": self.context_tokens(), "events": self.events}


# ── 第四步：自己的 harness 设计清单 ─────────────────────────────────────
CHECKLIST = [
    ("停止条件：步数 / 花费 / 时间上限、重复检测", 2), ("静态前缀不动、动态信息追加在末尾", 4),
    ("工具 schema 清楚、报错可操作、返回值有预算", 3), ("上下文到阈值批量压缩，可恢复", 5),
    ("大块探索交给子 Agent 或文件系统", 5), ("Skill / 工具按需加载", 7),
    ("编辑要求唯一匹配", 9), ("执行前按语义拦破坏性命令，沙箱兜底", 10),
    ("可重试的退避重试，不可重试的交给模型，熔断", 10), ("没真测过不许宣布完成", 11),
    ("每次失败都改环境，规则写成脚本并两头测", 12), ("评估：看终态、pass^k、配对比较", 14),
    ("报分附 Harness Card、token、重跑差", 15), ("改动先进待验证区，验证器不可自改", 16),
]


def audit(has: set[int]) -> dict:
    """has 是做到了的清单项下标；返回覆盖率和缺的项（带章号，方便回去重读）。"""
    missing = [f"{item}（第 {ch} 章）" for i, (item, ch) in enumerate(CHECKLIST) if i not in has]
    return {"covered": f"{len(CHECKLIST) - len(missing)}/{len(CHECKLIST)}", "missing": missing}


MINI_SWE_AGENT = {0, 2}  # 有步数 / 花费上限、格式错误熔断；只有 bash、历史不压缩、local 环境无沙箱


def main() -> None:
    print("第一步 七个子系统（mini-swe-agent 的最小形态 → 本书章节）")
    for k, (form, chs) in SUBSYSTEMS.items():
        print(f"  {k:8s} {form}  → 第 {', '.join(map(str, chs))} 章")

    print("\n第三步 MiniHarness 跑六个剧本")
    r = {"tool": "read_file", "args": {"path": "a.py"}}
    t = {"tool": "run_tests", "pass": True}
    s, b = {"tool": "submit"}, {"tool": "bash", "args": {"cmd": "ls && rm -rf src"}}
    print("  正常：", MiniHarness([r, t, s]).run())
    print("  没测就交：", MiniHarness([r, s, {"tool": "run_tests", "pass": True}, s]).run())
    print("  格式一直错：", MiniHarness([None] * 5).run())
    print("  反复读同一个文件：", MiniHarness([r] * 5, window=6000).run())
    reads = [{"tool": "read_file", "args": {"path": f"{x}.py"}} for x in "abc"]
    print("  读三个大文件：", MiniHarness([*reads, t, s]).run())
    print("  想删目录：", MiniHarness([b, t, s]).run())

    print("\n第四步 设计清单：mini-swe-agent 的默认配置")
    a = audit(MINI_SWE_AGENT)
    print("  覆盖", a["covered"])


if __name__ == "__main__":
    main()
