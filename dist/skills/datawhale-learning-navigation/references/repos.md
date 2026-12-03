# 仓库卡

> 类型：稳定｜整理：Claude，2026-11-23｜确认：学习内容负责人 + 各仓库维护者（待确认）
>
> 来源与标记：
> - **难度**：`官` = datawhale.cn 课程页标注（核对 2026-11-23）；`推` = Claude 根据 README 目标读者推断，**待负责人确认**。回答时 `推` 的难度要说成「大致适合……」，不要说成官方定级。
> - **适合 / 前置**：来自各仓库 README；未写明的标「README 未写明」。
> - **最近更新**：GitHub API `pushed_at`，2026-11-23 查询，仅作参考；有 gh 时以实时查询为准。
> - 仓库地址统一为 `https://github.com/datawhalechina/<仓库名>`。
> - **目录路径**：读章节目录时优先用这里写的路径；空着就按 SKILL.md 的顺序去试。

## 编程与基础

| 仓库 | 一句话 | 难度 | 适合 / 前置 | 在线阅读 | 目录路径 | 学完接 | 最近更新 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| learn-python-the-smart-way-v2 | 聪明办法学 Python 第二版，系统的 Python 入门 | 初级（推） | 零基础；官方培养方案所有方向的第一门基础课 | https://datawhalechina.github.io/learn-python-the-smart-way-v2/ | — | llm-cookbook / 吃瓜教程 | 2026-08 |
| joyful-pandas | Pandas 中文教程 | 初级（推） | 会 Python；数据分析、推荐、大数据方向基础课 | http://inter.joyfulpandas.datawhale.club/ | — | hands-on-data-analysis | 2024-04 |
| wonderful-sql | 从 0 到 1 掌握 SQL | 初级（推） | 零基础 | — | — | joyful-pandas | 2026-08 |

## 大模型应用与 Agent

| 仓库 | 一句话 | 难度 | 适合 / 前置 | 在线阅读 | 目录路径 | 学完接 | 最近更新 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| llm-cookbook | 面向开发者的 LLM 入门，吴恩达大模型系列课程中文版 | 初级（推） | 会 Python 的开发者 | https://datawhalechina.github.io/llm-cookbook/ | — | llm-universe / hello-agents | 2025-06（更新较少） |
| hugging-llm | ChatGPT 原理与应用开发指南 | 初级（官） | README 未写明；官方培养方案 NLP 方向实践课 | https://datawhalechina.github.io/hugging-llm/#/ | — | llm-universe | 2026-06 |
| llm-universe | 面向小白开发者的大模型应用开发教程：API、知识库、RAG 应用、评估 | 初级（推） | 有基础 Python 能力即可，不需要 AI / 算法背景，不需要 GPU | https://datawhalechina.github.io/llm-universe/ | docs/ | all-in-rag | 2026-08 |
| all-in-rag | RAG 技术全栈指南，10 章含 2 个项目实战 | 中级（推） | 具备 Python 基础语法和常用库、基础 Linux 命令行 | https://datawhalechina.github.io/all-in-rag/ | docs/（chapter1–chapter10） | hello-agents | 2026-11 |
| hello-agents | 从零开始的智能体原理与实践，16 章 | 中级（官） | 基础 Python；知道怎么通过 API 调用 LLM；不需要算法或训练背景 | https://hello-agents.datawhale.cc （国内）/ https://datawhalechina.github.io/hello-agents/ | docs/ | deepagents-in-action | 2026-11 |
| deepagents-in-action | 基于 LangChain / LangGraph 构建生产级 Agent，17 章 | 中级（官） | README 未写明；建议先学 hello-agents（推） | https://datawhalechina.github.io/deepagents-in-action/ | — | agentic-rl-lab | 2026-11 |
| hugging-multi-agent | 基于 MetaGPT 的多智能体开发 | 中级（官） | 具备 Python 基础（datawhale.cn 课程介绍） | https://deepwisdom.feishu.cn/wiki/MLILw0EdRiyiYRkJLgOcskyAnUh | — | — | 2024-05（更新较少） |
| agentic-rl-lab | LLM Agent 强化学习算法复现与研究 | 待确认 | README 未核对 | https://datawhalechina.github.io/agentic-rl-lab/ | — | — | 2026-11 |
| handy-ollama | 动手学 Ollama，用 CPU 在个人电脑上部署大模型 | 初级（官） | 不需要高性能显卡；覆盖 Windows / macOS / Linux | https://datawhalechina.github.io/handy-ollama/ | — | llm-universe | 2026-01 |
| self-llm | 开源大模型食用指南：Linux 环境下部署、微调开源大模型 | 中级（官） | 基于 Linux；建议顺序：环境配置 → 模型部署 → 微调 | GitHub README | support_model.md（模型列表） | happy-llm | 2026-11 |

## 大模型原理

| 仓库 | 一句话 | 难度 | 适合 / 前置 | 在线阅读 | 目录路径 | 学完接 | 最近更新 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| happy-llm | 从零开始构建大模型，8 章：NLP 基础到 Agentic RL | 中级（官） | 扎实的 Python；了解深度学习和 NLP 概念更好；每章单独配环境 | https://datawhalechina.github.io/happy-llm/ | docs/（chapter1–chapter8） | diy-llm | 2026-08 |
| llms-from-scratch-cn | 从 0 构建 GLM4 / Llama3 / RWKV6 | 中级（官） | 仅需 Python 基础（仓库简介） | — | — | happy-llm | 2026-09 |
| base-llm | 从 NLP 到 LLM 的算法全栈教程 | 中级（官） | README 未核对 | https://datawhalechina.github.io/base-llm/ | — | happy-llm | 2026-09 |
| tiny-universe | 大模型白盒子构建指南，全手搓 | 中级（官） | README 未核对 | — | — | diy-llm | 2026-02 |
| diy-llm | 大模型是怎样炼成的：基于斯坦福 CS336，16 章 + 6 项编程作业 | 高级（官） | 建议先学完 happy-llm（推） | https://datawhalechina.github.io/diy-llm/ | — | — | 2026-11 |
| so-large-lm | 大模型基础知识 | 待确认 | README 未核对 | https://datawhalechina.github.io/so-large-lm | — | happy-llm | 2026-06 |

## 机器学习与深度学习

| 仓库 | 一句话 | 难度 | 适合 / 前置 | 在线阅读 | 目录路径 | 学完接 | 最近更新 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| pumpkin-book | 南瓜书：西瓜书公式详解 | 中级（推） | 以西瓜书为主线，推不出公式时再查；按本科数学基础的视角讲解 | — | — | leedl-tutorial | 2026-04 |
| machine-learning-toy-code | 西瓜书代码实战 | 初级（推） | 配合吃瓜教程 | — | — | leedl-tutorial | 2025-05 |
| leedl-tutorial | 李宏毅深度学习教程（苹果书），提供 PDF | 中级（推） | README 未核对 | PDF 见仓库 | — | thorough-pytorch | 2026-10 |
| thorough-pytorch | 深入浅出 PyTorch | 初级（推） | 会 Python | https://datawhalechina.github.io/thorough-pytorch/ | — | happy-llm | 2026-01 |
| easy-rl | 强化学习中文教程（蘑菇书） | 中级（推） | README 未核对 | 见仓库简介 | — | agentic-rl-lab | 2026-11 |
| fun-rec | 推荐系统入门教程 | 中级（推） | 官方培养方案推荐方向必修课 | https://datawhalechina.github.io/fun-rec/ | — | torch-rechub | 2026-06 |

## 零代码与 AI 工具

| 仓库 | 一句话 | 难度 | 适合 / 前置 | 在线阅读 | 目录路径 | 学完接 | 最近更新 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| easy-vibe | Vibe Coding 101：AI 产品构建入门，三个阶段 | 初级（推） | 零基础可从第一阶段开始；也面向产品经理、学生、开发者 | https://datawhalechina.github.io/easy-vibe/ | docs/ | vibe-vibe | 2026-10 |
| vibe-vibe | 系统化 Vibe Coding 教程，从零到全栈 | 初级（推） | README 未核对 | https://www.vibevibe.cn | — | — | 2026-04 |
| hello-claw | 从零掌握 OpenClaw 个人 AI 助理 | 初级（官） | 从安装部署开始，进阶部分讲 Agent 原理 | https://datawhalechina.github.io/hello-claw | — | hello-agents | 2026-11 |
| coze-ai-assistant | 用 Coze 搭建 AI 私人提效助理 | 初级（官） | 适合想从 0 到 1 用 Coze 搭智能体的人，不适合进阶 | — | — | hello-claw | 2026-01 |

## AI+X 方向（用户明确问到时再推荐）

| 仓库 | 一句话 | 难度 | 最近更新 |
| --- | --- | --- | --- |
| every-embodied | 从零构建具身智能机器人，仅需 Python 基础 | 初级（官） | 2026-11 |
| whale-quant | 量化金融开源课程 | 中级（官） | 2026-11 |
| zero-to-sglang | 从零手搓 SGLang 推理引擎 | 高级（官） | 2026-11 |

## 能力地图引用的其他仓库

信息来自 GitHub 仓库简介（2026-11-23 查询）；README 均未核对，难度待确认。

| 仓库 | 一句话 | 难度 | 在线阅读 | 最近更新 |
| --- | --- | --- | --- | --- |
| faster-git | Git 中文教程 | 待确认 | https://datawhalechina.github.io/faster-git/ | 2026-01 |
| math-for-ai | 《人工智能的数学基础》 | 待确认 | https://datawhalechina.github.io/math-for-ai/#/ | 2026-08 |
| powerful-numpy | 巨硬的 NumPy（官方培养方案基础课） | 待确认 | — | 2024-03（更新较少） |
| hands-on-data-analysis | 动手学数据分析，以项目为主线（官方培养方案数据分析必修） | 待确认 | — | 2024-05（更新较少） |
| fantastic-matplotlib | matplotlib 奇遇记（官方培养方案数据分析选修） | 待确认 | — | 未查询 |
| wow-plotly | Plotly 可视化学习（官方培养方案数据分析选修） | 待确认 | — | 2024-01（更新较少） |
| juicy-bigdata | 大数据处理导论（官方培养方案大数据必修） | 待确认 | https://datawhalechina.github.io/juicy-bigdata/ | 2025-08 |
| dive-into-cv-pytorch | 动手学 CV（PyTorch 版，官方培养方案 CV 必修） | 待确认 | — | 2024-02（更新较少） |
| hugging-sd | Stable Diffusion 教程（官方培养方案 CV 必修） | 待确认 | — | 未查询 |
| llm-algo-leetcode | 用 PyTorch / Triton 动手实现大模型算法与系统 | 待确认 | https://datawhalechina.github.io/llm-algo-leetcode/ | 2026-11 |
