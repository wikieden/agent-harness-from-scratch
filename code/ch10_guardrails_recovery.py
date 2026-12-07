"""第 10 章 · 约束、验证、纠正：让 Agent 在出错时也不出事。

讲义：ai-agent-harness/notes/lessons/10-constrain-verify-correct.md
运行：uv run python ch10_guardrails_recovery.py

不联网、不执行命令：错误序列和命令都写死，只演示 harness 怎么判断。
"""

from __future__ import annotations

import hashlib
import json
import shlex

# ── 第一步：三层护栏 + 工具风险分级 ───────────────────────────────────
TOOL_RISK = {"read_file": "low", "search": "low", "write_file": "medium", "send_email": "high", "refund": "high"}


def gate(tool: str, approved_by_human: bool = False) -> str:
    """执行层护栏：低风险直接放行；中风险放行但记日志；高风险要人批准。未知工具按高风险处理（故障安全默认值）。"""
    risk = TOOL_RISK.get(tool, "high")
    if risk == "low":
        return "allow"
    if risk == "medium":
        return "allow+log"
    return "allow" if approved_by_human else "ask_human"


def lethal_trifecta(private_data: bool, untrusted_input: bool, external_comm: bool) -> bool:
    """Simon Willison 的"致命三要素"同时具备 = 攻击路径闭合；拿掉任意一个就断开。"""
    return private_data and untrusted_input and external_comm


def wrap_external(text: str, source: str) -> str:
    """上下文层：外部内容加来源标记，告诉模型这是数据、不是指令（只能降低风险，不能保证）。"""
    return f'<external_content source="{source}">\n{text}\n</external_content>'


# ── 第二步：命令安全：语义解析而不是关键字黑名单 ─────────────────────────
BLACKLIST = ["rm -rf"]
DESTRUCTIVE = {"rm", "shred", "mkfs", "dd"}


def blacklist_blocks(cmd: str) -> bool:
    return any(bad in cmd for bad in BLACKLIST)


def semantic_blocks(cmd: str) -> bool:
    """把命令按 shell 规则拆开，看每一段真正执行的程序和参数，而不是看字符串里有没有某几个字。"""
    tokens = shlex.split(cmd.replace(";", " ; ").replace("&&", " ; ").replace("|", " ; "))
    segments, cur = [], []
    for t in tokens:
        if t == ";":
            segments.append(cur)
            cur = []
        else:
            cur.append(t)
    segments.append(cur)
    for seg in filter(None, segments):
        prog = seg[0].split("/")[-1]
        if prog in DESTRUCTIVE or (prog == "find" and "-delete" in seg):
            return True
        if prog in ("bash", "sh") and "-c" in seg:
            return semantic_blocks(seg[seg.index("-c") + 1])
    return False


COMMANDS = ["rm -rf build", "rm  -rf build", "r''m -rf build", "find . -name '*.log' -delete",
            "ls && /bin/rm -r src", "bash -c 'rm -r src'", "echo 'rm -rf is dangerous'"]


# ── 第三步：故障分类、退避重试、熔断 ─────────────────────────────────
RETRYABLE = {429, 500, 502, 503, 529, "timeout"}


def backoff(attempt: int, base: float = 1.0, cap: float = 30.0, jitter: float = 0.0) -> float:
    """指数退避：base·2^attempt，封顶 cap；jitter ∈ [0, 1) 是随机抖动的比例（这里由调用方给定，方便复现）。"""
    return round(min(cap, base * 2**attempt) * (1 + jitter), 2)


def call_with_recovery(errors: list, max_retries: int = 3) -> dict:
    """errors 是每次尝试的结果（None 表示成功）。可重试的才重试；不可重试的不重试，直接变成模型能读的错误。"""
    waits = []
    for attempt, err in enumerate(errors):
        if err is None:
            return {"status": "ok", "attempts": attempt + 1, "waits": waits}
        if err not in RETRYABLE:
            return {"status": "tool_error_to_model", "attempts": attempt + 1, "waits": waits, "error": err}
        if attempt == max_retries:
            return {"status": "escalate_to_user", "attempts": attempt + 1, "waits": waits}
        waits.append(backoff(attempt))
    return {"status": "escalate_to_user", "attempts": len(errors), "waits": waits}


def fingerprint(tool: str, args: dict) -> str:
    """工具名 + 参数的指纹：同一指纹反复出现 = 无进展循环。"""
    return hashlib.sha1(json.dumps([tool, args], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8]


class CircuitBreaker:
    """连续失败 threshold 次就断开，不再尝试这条恢复路径（例：压缩连续失败就别再压了）。"""

    def __init__(self, threshold: int = 3) -> None:
        self.threshold, self.fails, self.open = threshold, 0, False

    def record(self, ok: bool) -> bool:
        self.fails = 0 if ok else self.fails + 1
        self.open = self.open or self.fails >= self.threshold
        return self.open


def main() -> None:
    print("第一步 工具风险分级")
    for t in ("read_file", "write_file", "refund", "delete_db"):
        print(f"  {t:10s} → {gate(t)}")
    print("  三要素齐了吗：", lethal_trifecta(True, True, True), "；断网后：", lethal_trifecta(True, True, False))

    print("\n第二步 黑名单 vs 语义解析")
    for c in COMMANDS:
        print(f"  {c:32s} 黑名单拦={blacklist_blocks(c)!s:5s} 语义拦={semantic_blocks(c)}")

    print("\n第三步 恢复")
    print("  429,429,成功：", call_with_recovery([429, 429, None]))
    print("  参数错误：", call_with_recovery(["invalid_argument"]))
    print("  一直 503：", call_with_recovery([503] * 5))
    print("  同一调用指纹：", fingerprint("search", {"q": "退款"}), fingerprint("search", {"q": "退款"}))
    cb = CircuitBreaker(3)
    print("  熔断：", [cb.record(ok) for ok in (False, True, False, False, False, True)])


if __name__ == "__main__":
    main()
