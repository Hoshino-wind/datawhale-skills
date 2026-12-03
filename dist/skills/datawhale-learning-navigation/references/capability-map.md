# 能力地图

> 类型：稳定｜整理：Claude，2026-11-23｜确认：学习内容负责人（待确认）
>
> 这是生成个性化学习计划的核心数据。每个**能力**有：前置能力、可以从哪里学（精确到章节的尽量写到章节）、自检方法。
> 规划时把用户的目标拆成能力，沿着「前置」往回找，去掉用户已经会的，剩下的就是要学的。
>
> 来源：章节信息来自各仓库 README（2026-11-22 至 23 查看）；前置关系依据 README 写明的前置要求和官方《人工智能培养方案》的课程顺序，其余由 Claude 按内容整理，标「推」。
> 仓库的难度、在线地址等见 `repos.md`。

## 怎么读这张表

- **前置**：学这个能力之前最好先具备的能力。「或」表示满足其一即可。
- **资源**：第一个是首选，后面是替代。选哪个由用户偏好决定（见 SKILL.md）。
- **自检**：用来判断用户是否已经具备这个能力。用户说「会一点」时，用自检问一两个问题，不要直接信或不信。

## 一、基础

| ID | 能力 | 前置 | 资源 | 自检 |
| --- | --- | --- | --- | --- |
| C01 | Python 基础 | 无 | learn-python-the-smart-way-v2 | 能自己写函数、用列表和字典、读写文件、用 pip 装包 |
| C02 | 命令行、虚拟环境与 Git | C01 | faster-git（Git）；all-in-rag 把「基础 Linux 命令行」列为前置 | 会建虚拟环境、装依赖、`git clone` / `commit` / `push` |
| C03 | NumPy / Pandas 数据处理 | C01 | powerful-numpy；joyful-pandas | 能用 Pandas 读 CSV、筛选、分组统计 |
| C04 | SQL | 无 | wonderful-sql | 能写带 JOIN 和 GROUP BY 的查询 |
| C05 | AI 数学基础（高数、线代、概率） | 无 | math-for-ai；pumpkin-book 按本科数学视角补推导 | 知道梯度、矩阵乘法、条件概率是什么，能看懂简单推导 |

## 二、机器学习与深度学习

| ID | 能力 | 前置 | 资源 | 自检 |
| --- | --- | --- | --- | --- |
| C10 | 机器学习基础 | C01；C05（可边学边补） | 吃瓜教程（西瓜书 + pumpkin-book）；machine-learning-toy-code（代码实战） | 能解释过拟合、交叉验证，用 sklearn 训练一个分类模型 |
| C11 | 深度学习基础 | C10 | leedl-tutorial | 能解释反向传播、CNN / RNN / 注意力的作用 |
| C12 | PyTorch | C01；与 C11 可并行 | thorough-pytorch | 能用 PyTorch 写一个训练循环 |
| C13 | 强化学习 | C11、C12 | easy-rl | 能解释策略、价值函数、Q-learning |

## 三、大模型应用开发

| ID | 能力 | 前置 | 资源 | 自检 |
| --- | --- | --- | --- | --- |
| C20 | 调用大模型 API 与 Prompt | C01 | llm-cookbook；llm-universe 第 1–2 章；hugging-llm | 能用 Python 调一次大模型 API，并写出结构清晰的提示词 |
| C21 | RAG 基础：知识库、检索、生成 | C20 | llm-universe 第 3–5 章；all-in-rag 第 1–6 章 | 能说清 RAG 的流程，做过一个能回答文档问题的 Demo |
| C22 | RAG 进阶与项目实战 | C21、C02 | all-in-rag 第 7–9 章 | 做过检索优化或效果评估 |
| C23 | 本地部署开源模型 | C01 | handy-ollama（CPU 即可）；进阶：self-llm 的部署部分（需 Linux，C02） | 在自己电脑上跑起一个开源模型并通过 API 调用 |
| C24 | 微调开源模型（LoRA 等） | C23 + C02；或 C12 | self-llm 的微调部分；happy-llm 第 6 章 | 做过一次 LoRA 微调 |

## 四、Agent

| ID | 能力 | 前置 | 资源 | 自检 |
| --- | --- | --- | --- | --- |
| C30 | Agent 原理与经典范式 | C20 | hello-agents 第 1–4 章（初识智能体、发展史、大模型基础、经典范式） | 能解释 ReAct 等范式，手写过一个调用工具的简单 Agent |
| C31 | Agent 框架与工程实践 | C30 | hello-agents 第 5–7 章（低代码平台、框架开发、自建框架）；deepagents-in-action（LangChain / LangGraph，17 章） | 用一个框架做过带工具调用的 Agent |
| C32 | Agent 进阶：记忆、上下文工程、通信协议、评估 | C31 | hello-agents 第 8–12 章 | 能说清记忆与检索、上下文工程各解决什么问题 |
| C33 | 多智能体 | C31 | hello-agents 第 15 章（赛博小镇）；hugging-multi-agent（MetaGPT） | 做过两个以上 Agent 协作的 Demo |
| C34 | Agentic RL | C32；C13（推） | hello-agents 第 11 章；happy-llm 第 8 章；agentic-rl-lab | 能解释 GRPO 等方法在 Agent 训练中的作用 |
| C35 | Agent 综合项目 | C31 | hello-agents 第 13–14 章（旅行助手、深度研究智能体）、第 16 章（毕业设计） | 独立完成一个完整的 Agent 应用 |

## 五、大模型原理

| ID | 能力 | 前置 | 资源 | 自检 |
| --- | --- | --- | --- | --- |
| C40 | NLP 基础与 Transformer | C12；C11（推） | happy-llm 第 1–2 章；base-llm | 能画出 Transformer 结构并解释注意力 |
| C41 | 预训练语言模型与大模型结构 | C40 | happy-llm 第 3–4 章；so-large-lm | 能比较 Encoder-only、Decoder-only 的区别 |
| C42 | 从零搭建并训练一个小模型 | C41 | happy-llm 第 5–6 章；llms-from-scratch-cn（README 写仅需 Python 基础）；tiny-universe | 从零训练过一个小模型（含 tokenizer） |
| C43 | 大模型训练全链路：分布式、MoE、对齐 | C42 | diy-llm（官方高级，16 章 + 6 项作业） | 完成 diy-llm 的编程作业 |
| C44 | 推理引擎与系统优化 | C42、C02 | zero-to-sglang（官方高级）；llm-algo-leetcode | 能解释 KV Cache、连续批处理 |

## 六、零代码与做产品

| ID | 能力 | 前置 | 资源 | 自检 |
| --- | --- | --- | --- | --- |
| C50 | 用 AI 辅助编程做出第一个作品 | 无 | easy-vibe 第一阶段；vibe-vibe | 用 AI 工具做出过一个能打开、能用的网页或小工具 |
| C51 | 全栈应用开发与上线 | C50 | easy-vibe 第二阶段（前端、后端、部署） | 有一个部署上线、别人能访问的应用 |
| C52 | 零代码搭 AI 助理与工作流 | 无 | hello-claw（OpenClaw）；coze-ai-assistant（Coze） | 搭过一个能自动完成某件事的助理或工作流 |

## 七、传统算法与数据方向

这些方向的课程顺序以官方培养方案为准，详见 `official-plan.md`。

| ID | 能力 | 前置 | 资源 |
| --- | --- | --- | --- |
| C60 | 推荐系统 | C10、C12、C03 | fun-rec；实践：fun-rec 新闻推荐 |
| C61 | 计算机视觉 | C11、C12 | dive-into-cv-pytorch；hugging-sd（图像生成） |
| C62 | 数据分析 | C03、C04 | hands-on-data-analysis；可视化：fantastic-matplotlib、wow-plotly |
| C63 | 大数据开发 | C04、C03 | juicy-bigdata |

## 八、AI+X（用户明确提到时）

| ID | 能力 | 前置 | 资源 |
| --- | --- | --- | --- |
| C70 | 具身智能 | C01（仓库简介写「仅需 Python 基础」） | every-embodied |
| C71 | 量化金融 | C01、C03 | whale-quant |

## 篇幅估算

仓库大多没有给出学习时长。排期时按下面的默认值估算，**并在计划里写明这是估算**：

- 一章约 3–5 小时（含读和动手）。这是 Claude 设定的默认值，待负责人用组队学习的历史周期校准。
- 用户学完第一个阶段后，按他实际用的时间重新估算后面的阶段。
