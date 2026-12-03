# 常见顾虑的统一口径

> 类型：经验（非官方规则），带 `来源` 的条目除外｜整理：Claude，2026-11-23｜确认：学习内容负责人（待确认）
>
> 回答时以提示条形式引用：经验类写「经验，非官方规则」；有来源的写来源。

---
id: faq-math
title: 数学不好能学吗
type: 经验
---
- 做应用、做 Agent、零代码做作品，前几个阶段基本用不到高等数学，遇到再补。
- 学大模型原理、转算法方向（能力地图第二、五部分）需要本科数学基础。南瓜书 README 提到，西瓜书作者认为「理工科数学基础扎实点的大二下学生」应能看懂其中推导；南瓜书按本科数学视角补充推导细节，适合边学边查。
- 不要因为数学顾虑劝用户先花几个月补数学。

---
id: faq-english
title: 英语不好能学吗
type: 经验
---
Datawhale 的教程以中文为主，llm-cookbook 等是英文课程的中文版。前几步用不到英语；查英文官方文档时可以借助翻译工具。

---
id: faq-hardware
title: 没有显卡 / 电脑配置不够能学吗
type: 稳定
来源: llm-universe 与 handy-ollama 的 README / 课程介绍
---
- 能。llm-universe 明确写了不需要 GPU，个人电脑即可；调用大模型 API 就能完成大模型应用开发。
- 想在本地跑模型：handy-ollama 教你用 CPU 在个人电脑上部署大模型，支持 Windows / macOS / Linux。
- self-llm 的教程基于 Linux 环境，各模型对显存的要求见对应教程页。

---
id: faq-time
title: 每周只有几小时怎么办
type: 经验
---
- 每周 3–5 小时：一次只学一个仓库，先完成路线的第一步，不要同时开多门。
- 可以参加每月的组队学习，用固定节奏督促自己（转 datawhale-community-events）。
- 不承诺「几周学会」；仓库没有给出学习时长时，用章节数描述篇幅。

---
id: faq-job
title: 学完能找到工作吗
type: 经验
---
不承诺就业或薪资。可以说明学完后能做出什么（例如一个 RAG 应用、一个 Agent），以及路线的下一步。想了解面试可以看 daily-interview（Datawhale 成员整理的面经）。

---
id: faq-which-first
title: 这么多教程，同时学几个？
type: 经验
---
一次专注一个仓库。Datawhale 组队学习的报名说明也建议「各学习时间重叠，建议只报 1 门」。

---
id: faq-offline
title: 教程在哪里看
type: 稳定
---
优先给 `repos.md` 里的在线阅读地址；没有在线版的给 GitHub 仓库地址。hello-agents 在国内可以用 https://hello-agents.datawhale.cc 加速访问。
