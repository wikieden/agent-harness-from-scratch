# 从零造 Agent Harness

**在线阅读：<https://wikieden.github.io/agent-harness-from-scratch/>** · [讲义目录](https://wikieden.github.io/agent-harness-from-scratch/lessons/index.html) · [全部动画](https://wikieden.github.io/agent-harness-from-scratch/animations/index.html) · [复习卡片](https://wikieden.github.io/agent-harness-from-scratch/review.html) · [全部讲义书](https://wikieden.github.io/ai-books/)

> 英文名 Agent Harness from Scratch。
> 在线阅读：<https://wikieden.github.io/agent-harness-from-scratch/>
> 18 章全部写完 · 18 个动画（GIF + 可交互页面）· 18 张静态图 · 36 张复习卡片 · 以李博杰《深入理解 AI Agent》为主线，补 Anthropic / OpenAI / Manus 的工程文章和 2026 年的 harness 研究

## 这本书讲什么

从"调一次大模型 API"讲起：Agent 和工作流差在哪，一个最小的 Agent 循环长什么样，每一轮请求里装了什么、账单为什么随轮数平方涨，工具接口为什么能让同一个模型成绩差一倍；再往上搭上下文工程、记忆、Skills 和 MCP；然后进入本书的重点 **harness 工程**：约束、验证、纠正，编排模式，coding agent 的内部结构，跨多个上下文窗口的长程任务，"Agent 每犯一次错就改一次环境"，多 Agent；最后讲怎么评估（pass@k 和 pass^k）、为什么 harness 是评测里的隐藏变量，以及让 Agent 自己改进 harness。

- **适合谁**：会写 Python、用过大模型 API 或 Claude Code / Codex 这类工具的人。Transformer 只要知道"有上下文窗口、按 token 计费"；KV 缓存、RL 这些在用到的那一章现场补，需要细节时链接到本仓库的 Transformer、强化学习讲义。
- **读完能做什么**：读懂 Claude Code、Codex、OpenHands、mini-swe-agent 这类 harness 的结构；自己写一个带约束 / 验证 / 纠正的 Agent 循环；对一个 Agent 失败案例判断是模型问题还是 harness 问题；做 学习计划 的里程碑 AH-M1–AH-M8（从 100 行 agent 到在 τ²-bench / Terminal-Bench 子集上做 harness 消融）。
- **怎么读**：按章顺序读。每章先看讲解和动画，再自己做练习，最后用复习卡片隔几天考自己。

## 讲解的特点

- **一次一小步**：每个概念按"白话类比 → 公式或结构（每个符号说清楚）→ 小数字亲手算一遍"讲。
- **每章一个动画**：Agent 循环、上下文账单、工具返回值预算、缓存断点……都能播放、单步、拖滑块。
- **关键步骤配静态图**：18 张图嵌在讲解里（图 N-1），数字取自代码对照的输出：ReAct 三轮轨迹、前缀缓存、SWE-agent 消融、上下文拼法的费用、子 Agent 隔离、RRF 融合、代码调工具、提示链出错率、Agentless、语义解析拦截、长任务交接、脚本守卫、多 Agent 调研、pass@k 与 pass^k、harness 方差、自动改 harness、GRPO 学习信号、七个子系统地图。
- **对照原文**：讲到参考书、论文、工程文章的地方标本地文本行号（如 SWE-agent L365–L372），原文在 `materials/`。
- **数字可复现**：不调真模型，代码对照用写死回复的假模型跑循环，每次结果一样；论文里的数字照抄原表并标出处。
- **术语不设门槛**：缩写第一次出现就给英文全称并逐词解释，全书缩写见 [缩写与术语表](https://wikieden.github.io/agent-harness-from-scratch/lessons/appendix-glossary.html)。
- **每章都有代码对照**：纯 Python，Mac 上直接跑，配测试核对和讲义一致；只算讲过的例子，不提前给练习答案。
- **每章收尾有口诀**：全部口诀汇总在本页末尾。

## 示例动画

| | | |
|---|---|---|
| ![Agent 循环](https://wikieden.github.io/agent-harness-from-scratch/animations/01-agent-loop.gif) | ![上下文账单](https://wikieden.github.io/agent-harness-from-scratch/animations/02-context-cost.gif) | ![工具返回预算](https://wikieden.github.io/agent-harness-from-scratch/animations/03-tool-budget.gif) |
| **第 1 章** Model 出一步、Harness 执行、结果写回轨迹 · [讲义](https://wikieden.github.io/agent-harness-from-scratch/lessons/01-agent-and-harness.html) · [▶ 交互](https://wikieden.github.io/agent-harness-from-scratch/animations/01-agent-loop.html) | **第 2 章** 输入按轮数平方涨，前缀缓存省 5.7 倍，时间戳一放全白费 · [讲义](https://wikieden.github.io/agent-harness-from-scratch/lessons/02-messages-loop-cost.html) · [▶ 交互](https://wikieden.github.io/agent-harness-from-scratch/animations/02-context-cost.html) | **第 3 章** 不限条数三次吃掉 72000 token，分页只要 3690 · [讲义](https://wikieden.github.io/agent-harness-from-scratch/lessons/03-tool-design.html) · [▶ 交互](https://wikieden.github.io/agent-harness-from-scratch/animations/03-tool-budget.html) |

## 目录

| 章 | 主题 | 一句话精要 | 动画 | 卡片 | 状态 |
|---|---|---|---|---|---|
| **第一部分** | **最小 Agent** | | | | |
| 1 | [Agent = Model + Harness](https://wikieden.github.io/agent-harness-from-scratch/lessons/01-agent-and-harness.html) | 谁决定下一步；Harness 五功能；思考–行动–观察；看不到的不存在 | [01](https://wikieden.github.io/agent-harness-from-scratch/animations/01-agent-loop.html) | H01–H02 | 正文 ✅，练习待作答 |
| 2 | [消息、循环与账单](https://wikieden.github.io/agent-harness-from-scratch/lessons/02-messages-loop-cost.html) | 四种角色；无状态重发；NS + aN(N−1)/2；前缀缓存省 5.7×；三道停止闸 | [02](https://wikieden.github.io/agent-harness-from-scratch/animations/02-context-cost.html) | H03–H04 | 正文 ✅，练习待作答 |
| 3 | [工具设计](https://wikieden.github.io/agent-harness-from-scratch/lessons/03-tool-design.html) | 名字 + 描述 + schema；ACI 消融；返回值预算；可操作报错 | [03](https://wikieden.github.io/agent-harness-from-scratch/animations/03-tool-budget.html) | H05–H06 | 正文 ✅，练习待作答 |
| **第二部分** | **上下文** | | | | |
| 4 | [上下文工程](https://wikieden.github.io/agent-harness-from-scratch/lessons/04-context-engineering.html) | context rot 与注意力预算；提示词高度；工具遮住不删；状态栏追加末尾 | [04](https://wikieden.github.io/agent-harness-from-scratch/animations/04-cache-layout.html) | H07–H08 | 正文 ✅，练习待作答 |
| 5 | [压缩与隔离](https://wikieden.github.io/agent-harness-from-scratch/lessons/05-compaction-isolation.html) | 三个动机（要数的变能查）；省略 → 召回 → 摘要分层；前缀不动、批量压；子 Agent 隔离与文件系统外部记忆 | [05](https://wikieden.github.io/agent-harness-from-scratch/animations/05-compaction-cache.html) | H09–H10 | 正文 ✅，练习待作答 |
| 6 | [记忆与知识](https://wikieden.github.io/agent-harness-from-scratch/lessons/06-memory-retrieval.html) | 轨迹 vs 长期记忆；稠密 / 稀疏 / RRF 混合检索；智能体化 RAG；MemGPT 分页 | [06](https://wikieden.github.io/agent-harness-from-scratch/animations/06-hybrid-retrieval.html) | H11–H12 | 正文 ✅，练习待作答 |
| 7 | [Skills、MCP 与代码执行](https://wikieden.github.io/agent-harness-from-scratch/lessons/07-skills-mcp-code.html) | 专用工具 vs Skill；渐进披露；MCP 风险；写代码调工具 | [07](https://wikieden.github.io/agent-harness-from-scratch/animations/07-code-vs-calls.html) | H13–H14 | 正文 ✅，练习待作答 |
| **第三部分** | **Harness 工程** | | | | |
| 8 | [编排](https://wikieden.github.io/agent-harness-from-scratch/lessons/08-orchestration.html) | pⁿ 复合错误；路由、并行、编排者、评估者–优化者 | [08](https://wikieden.github.io/agent-harness-from-scratch/animations/08-chain-reliability.html) | H15–H16 | 正文 ✅，练习待作答 |
| 9 | [Coding Agent 的 harness](https://wikieden.github.io/agent-harness-from-scratch/lessons/09-coding-agent.html) | 四象限；唯一匹配编辑；11 系统源码；Agentless | [09](https://wikieden.github.io/agent-harness-from-scratch/animations/09-edit-formats.html) | H17–H18 | 正文 ✅，练习待作答 |
| 10 | [约束、验证、纠正](https://wikieden.github.io/agent-harness-from-scratch/lessons/10-constrain-verify-correct.html) | 三层护栏；致命三要素；语义解析；分级恢复与熔断 | [10](https://wikieden.github.io/agent-harness-from-scratch/animations/10-recovery-ladder.html) | H19–H20 | 正文 ✅，练习待作答 |
| 11 | [长程任务](https://wikieden.github.io/agent-harness-from-scratch/lessons/11-long-running.html) | 特性清单 + 进度文件；一次一个特性；planner / generator / evaluator | [11](https://wikieden.github.io/agent-harness-from-scratch/animations/11-session-handoff.html) | H21–H22 | 正文 ✅，练习待作答 |
| 12 | [Harness 工程](https://wikieden.github.io/agent-harness-from-scratch/lessons/12-harness-engineering.html) | 错一次改一次环境；AGENTS.md 当目录；规则写成脚本两头测 | [12](https://wikieden.github.io/agent-harness-from-scratch/animations/12-prose-vs-guard.html) | H23–H24 | 正文 ✅，练习待作答 |
| 13 | [多 Agent](https://wikieden.github.io/agent-harness-from-scratch/lessons/13-multi-agent.html) | 共享上下文原则；新信息才有用；15 倍 token；六种失败 | [13](https://wikieden.github.io/agent-harness-from-scratch/animations/13-fan-out.html) | H25–H26 | 正文 ✅，练习待作答 |
| **第四部分** | **评估与进化** | | | | |
| 14 | [评估](https://wikieden.github.io/agent-harness-from-scratch/lessons/14-evaluation.html) | 看终态不看自述；pass@k vs pass^k；验证器、rubric、失败归因；配对显著性 | [14](https://wikieden.github.io/agent-harness-from-scratch/animations/14-pass-at-k.html) | H27–H28 | 正文 ✅，练习待作答 |
| 15 | [Harness 是隐藏变量](https://wikieden.github.io/agent-harness-from-scratch/lessons/15-harness-hidden-variable.html) | 同模型换 harness token 差几十倍；HV / MV 7.8 倍、排名反转；重跑当尺子；Harness Card | [15](https://wikieden.github.io/agent-harness-from-scratch/animations/15-harness-variance.html) | H29–H30 | 正文 ✅，练习待作答 |
| 16 | [自我进化与自动优化 harness](https://wikieden.github.io/agent-harness-from-scratch/lessons/16-self-evolution.html) | 四种载体；Reflexion 反思、Voyager 技能库；Meta-Harness 读完整轨迹改 harness；Harness-Zero 蒸馏；三道安全边界 | [16](https://wikieden.github.io/agent-harness-from-scratch/animations/16-harness-search.html) | H31–H32 | 正文 ✅，练习待作答 |
| 17 | [后训练与 harness 的边界](https://wikieden.github.io/agent-harness-from-scratch/lessons/17-post-training.html) | 先改 harness 再训练；SFT 照地图、RL 拿指南针；GRPO 组内优势与有信号的概率；评估集变训练数据 | [17](https://wikieden.github.io/agent-harness-from-scratch/animations/17-grpo-signal.html) | H33–H34 | 正文 ✅，练习待作答 |
| 18 | [总复盘：拆一个真 harness](https://wikieden.github.io/agent-harness-from-scratch/lessons/18-wrap-up.html) | 七个子系统对上各章；逐行读 mini-swe-agent；装好闸的 MiniHarness；五个设计模式与 14 项清单 | [18](https://wikieden.github.io/agent-harness-from-scratch/animations/18-mini-harness.html) | H35–H36 | 正文 ✅，练习待作答 |
| 附录 | [缩写与术语表](https://wikieden.github.io/agent-harness-from-scratch/lessons/appendix-glossary.html) | 全书缩写、术语、论文名 | — | — | 随章更新 |

## 联系与合作

欢迎来信：<wikieden@gmail.com>。可以合作的方向：

- 讲义勘误与建议
- 课程 / 企业内训
- 内容合作与转载授权
- 赞助本系列持续更新

赞助请发邮件联系。

---

本仓库由私有学习仓库里的脚本 `tools/publish-transformer/build.py` 自动生成，内容摘自讲义目录，不要直接修改这里的文件。
