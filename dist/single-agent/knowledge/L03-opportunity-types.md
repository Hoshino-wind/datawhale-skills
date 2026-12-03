# 贡献机会：分档、识别与排序

> 类型：稳定｜整理：Claude，2026-11-23｜确认：开源项目负责人（待确认）

## 1. 组织内 issue 的实际情况（2026-11-23 用 GitHub API 统计）

- 组织内开放 issue 共约 1179 个。
- 最近更新的 100 个开放 issue 里：**75 个没有任何标签**，94 个没有 assignee。
- 出现过的标签：documentation 11 次、筹划 4、bug 3、立项 3、Contribution 2、help wanted 1、enhancement 1、python 1、dependencies 1。
- 打了 `good first issue` 的开放 issue 全组织只有 2 个，且都已半年以上没有更新。
- 最近 issue 最集中的仓库：llm-algo-leetcode、hello-agents、cpp-llm-engine、DOPMC、agentic-rl-lab、all-in-rag、zero-to-sglang、diy-llm。

**结论：不能靠标签找机会。** 做法是先取「开放、无人认领、近期有更新」的 issue，再按标题和标签判断属于哪一档。`documentation`、`bug`、`help wanted`、`good first issue` 标签只作为加分项。DOPMC 仓库里带 `筹划` / `立项` 标签的 issue 是新项目申请，属于第四档。

## 2. 四档机会（门槛由低到高）

| 档 | 事情 | 标题里常见的词 / 标签 | 门槛 | 适合 |
| --- | --- | --- | --- | --- |
| 一 | 修错别字、失效链接、排版、图片挂了、公式显示错误 | 错别字、typo、笔误、链接、404、排版、图片、显示、格式；documentation | 会用 GitHub 即可 | 第一次贡献；每周 < 2 小时 |
| 二 | 回答学习者提问、复现并确认报错、补注释、补运行截图、翻译 | 请问、求助、报错、运行不了、环境、安装、版本、翻译、English | 读得懂教程内容，能跑通代码 | 每周 2–5 小时 |
| 三 | 修代码 bug、适配新版本依赖、补章节内容、补代码示例 | bug、修复、更新、适配、新增、补充、建议；bug、enhancement | 熟悉相关技术 | 每周 > 5 小时 |
| 四 | 写新教程、发起新项目、认领机遇清单课题 | DOPMC 里的筹划 / 立项 issue；《开源机遇清单》 | 能长期投入，按《开源指南》走流程 | 只在用户主动问时推荐 |

判断不出档位的 issue，按第三档处理，并在机会表里写「需要先读 issue 确认」。

## 3. 筛选与排序规则

1. **去掉**：
   - 仓库已归档，或仓库超过 90 天没有提交；
   - issue 已有 assignee；
   - issue 超过 60 天没有更新；
   - issue 评论里已有人说「我来做」，或已经关联了 PR（看不了评论时，在机会表里提醒用户「先看评论区有没有人认领」）。
2. **按时间配档位**：每周 < 2 小时只推第一档；2–5 小时推一、二档；> 5 小时可推到第三档。第四档只在用户主动问时给。
3. **按技能配**：会写作 / 校对 → 第一档；会 Python → 二、三档里和 Python 相关的；会前端 → 带在线阅读网站的仓库（文档站问题）。
4. **同档内排序**：
   1. 用户以前贡献过的仓库（仅在用户同意查询后）
   2. 仓库有 CONTRIBUTING 文件
   3. PR 合并中位天数短
   4. issue 更新时间近
5. 最多列 5 条。

## 4. 没有合适 issue 时

- **自己发现第一档的小贡献**：打开 `datawhale-learning-navigation` 里任何一个教程的在线阅读页，找错别字、失效链接、过时的命令，直接提 PR。不需要先有 issue。
- **帮忙答疑**：去最近 issue 最多的仓库，回答学习者的提问。
- **长期参与**：给《Datawhale 开源机遇清单》（见 `entrances.md`）。

## 5. 《开源机遇清单》当前课题（2026-11-23 核对）

适合想发起新项目的用户。选中课题后按《Datawhale 开源指南》启动。

| 课题 | 简介 |
| --- | --- |
| AI 工具使用教程 | 教大众用好各种 AI 工具的教程 |
| OpenClaw | 复现 / 手搓教程、配套插件开发、安装教程等 |
| Harness Engineering | Context Engineering 的升级版，教程、项目、工具均可 |
| 人工智能快速入门 | 把机器学习、深度学习、LLM 串起来的高度压缩入门教程 |
| GUI Agent | 教程、项目、软件、工具均可 |
| Agentic RL | 教程、项目、软件、工具均可 |
| 上下文工程（Context Engineering） | 相关教程 |
| 端侧 AI | 部署在个人终端的小模型，教程、项目、工具均可 |
| 具身智能 | 目前社区仅有 every-embodied 一门 |
| PocketFlow | 关于 PocketFlow 框架的任意题材 |
| 大模型算法工程师的 LeetCode | 用于评估大模型算法工程师水平的 Benchmark |

清单会更新，以 https://github.com/datawhalechina/DOPMC/blob/main/OPPORTUNITY.md 为准。
