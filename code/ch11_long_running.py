"""第 11 章 · 长程任务：每个新窗口都失忆，进度要写在环境里。

讲义：ai-agent-harness/notes/lessons/11-long-running.md
运行：uv run python ch11_long_running.py

不调真模型：每个特性要花多少 token 是写死的；"会话"就是一个有 token 预算的循环。
"""

from __future__ import annotations

import json

WINDOW = 100  # 每个会话（上下文窗口）能花的预算，单位：千 token
FEATURES = [30, 45, 20, 35, 25, 40, 30, 20, 35, 25, 30, 45]  # 12 个特性各要多少千 token
ORIENT_WITH_NOTES = 5  # 有进度文件 + git log：读一下就知道做到哪了
ORIENT_BLIND = 25  # 没有交接物：翻代码猜做到哪了
SMOKE_TEST = 5  # 开工前先跑一遍基本的端到端测试


# ── 第二步：特性清单是 JSON，只许改 passes ──────────────────────────────
def feature_list(n: int = len(FEATURES)) -> list[dict]:
    return [{"id": i, "description": f"特性 {i}", "passes": False} for i in range(n)]


def mark_passing(features: list[dict], fid: int, edited: dict) -> list[dict]:
    """只接受把 passes 从 False 改成 True；想删条目、改描述，一律拒绝（原文：删改测试不可接受）。"""
    if set(edited) != {"passes"} or edited["passes"] is not True:
        raise ValueError("只能把 passes 改成 true，不能删改特性描述")
    out = json.loads(json.dumps(features))
    out[fid]["passes"] = True
    return out


# ── 第一、三步：两种 harness 跨会话跑同一个项目 ─────────────────────────
def _summary(sessions: int, done: int, declared: bool, log: list) -> dict:
    broken = sum(1 for x in log if x[0] == "broken")
    return {"sessions": sessions, "done": done, "declared_done": declared, "broken_handoffs": broken, "log": log}


def naive(max_sessions: int = 20, victory_at: float = 0.5) -> dict:
    """一口气做完：每个会话从头往后能做多少做多少，窗口用完时手上那个特性只做了一半、留下坏的状态。
    没有交接物，下一个会话先花 ORIENT_BLIND 猜进度，还要把半截特性推倒重来；
    看到已经做了一大半（≥ victory_at），就宣布"项目完成"。"""
    done, half_done, log = 0, False, []
    for s in range(1, max_sessions + 1):
        if done / len(FEATURES) >= victory_at:
            log.append(("declare_victory", done))
            return _summary(s - 1, done, True, log)
        budget = WINDOW - ORIENT_BLIND
        half_done = False
        while done < len(FEATURES):
            cost = FEATURES[done]
            if cost > budget:
                half_done = True
                break
            budget -= cost
            done += 1
        log.append(("broken" if half_done else "clean", done))
        if done == len(FEATURES):
            return _summary(s, done, True, log)
    return _summary(max_sessions, done, False, log)


def structured(max_sessions: int = 20) -> dict:
    """initializer 先建好特性清单、init.sh、进度文件；之后每个会话：读进度 → 冒烟测试 → 只做一个特性 → 测试通过才改 passes → commit + 写进度。"""
    features = feature_list()
    log = []
    for s in range(1, max_sessions + 1):
        todo = [f for f in features if not f["passes"]]
        if not todo:
            return {"sessions": s - 1, "done": len(features), "declared_done": True, "broken_handoffs": 0, "log": log}
        fid = todo[0]["id"]
        spent = ORIENT_WITH_NOTES + SMOKE_TEST + FEATURES[fid]
        assert spent <= WINDOW, "一个特性就超过窗口：要拆得更细"
        features = mark_passing(features, fid, {"passes": True})
        log.append(("clean", fid, spent))
    done = sum(f["passes"] for f in features)
    return {"sessions": max_sessions, "done": done, "declared_done": done == len(features), "broken_handoffs": 0, "log": log}


# ── 第四步：harness 的成本账（原文数字） ────────────────────────────────
RUNS = {"solo": (20, 9), "full_harness_opus45": (360, 200), "simplified_opus46": (240, 124)}  # (分钟, 美元)


def cost_ratio(a: str, b: str) -> float:
    return round(RUNS[a][1] / RUNS[b][1], 1)


def main() -> None:
    print("第一步 一口气做完（无交接物）")
    r = naive()
    print(" ", {k: v for k, v in r.items() if k != "log"}, r["log"])

    print("\n第三步 每次一个特性 + 进度文件 + 冒烟测试")
    r = structured()
    print(" ", {k: v for k, v in r.items() if k != "log"}, "每个会话花：", [x[2] for x in r["log"]])

    print("\n第二步 特性清单只许改 passes")
    try:
        mark_passing(feature_list(), 0, {"description": "（删掉这条）"})
    except ValueError as e:
        print("  拒绝：", e)

    print("\n第四步 成本：完整 harness / 单独跑 =", cost_ratio("full_harness_opus45", "solo"), "倍")


if __name__ == "__main__":
    main()
