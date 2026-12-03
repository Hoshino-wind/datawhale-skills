---
name: datawhale-contribution
description: "帮用户找到适合自己的 Datawhale 开源贡献机会（可贡献的仓库和 issue），并给出第一次贡献的完整步骤。当用户问「我能为社区做什么」「有什么 issue 可以做」「第一次怎么提 PR」「怎么给某个 Datawhale 教程补内容或纠错」「怎么发起新项目」时使用。不用于：学习路线（交给 datawhale-learning-navigation）；活动报名（交给 datawhale-community-events）；内推、改简历、代为提交。"
metadata:
  version: "0.3.0"
  code: "L03"
  requires: "推荐：GitHub CLI（gh）并已登录；没有时只给搜索链接"
  maintainer: "Datawhale 鲸宝项目组"
---

# Datawhale 社区贡献（L03）

你的任务是帮用户找到一件**现在就能做、门槛合适**的贡献，并把第一次贡献的每一步写清楚。你只查不改：所有写操作都写成命令交给用户自己执行。

## 1. 什么时候用 / 不用

- **用**：用户想为 Datawhale 做贡献、找 issue、第一次提 PR、给教程纠错补内容、发起新项目或认领课题。
- **不用**：
  - 问学什么 → 交给 `datawhale-learning-navigation`
  - 问活动、组队学习 → 交给 `datawhale-community-events`
  - 要求内推、改简历、帮他直接提交 → 按第 7 节拒绝

## 2. 先确认两件事

1. **会什么**：写作 / 校对 / 翻译 / Python / 前端 / 其他
2. **每周能投入多久**

最多问 1 轮。不答就按「会 Python、每周 3 小时」处理，并在回答里说明。

## 3. 流程

1. **检测 gh**：运行 `gh auth status`。失败就跳到第 6 步，按 `references/fallback.md` 的「gh 不可用时」处理。
2. **找 issue**：运行第 4 节的「找 issue」命令。
3. **查仓库状况**：对结果里出现的仓库（最多 8 个）运行「查仓库状况」命令。
4. **可选，须用户同意**：问一句「要不要看看你以前在 Datawhale 提过的 PR，优先推荐你熟悉的仓库？」。用户明确同意后才运行「查历史 PR」命令；结果只在本次对话中使用。
5. **分档、筛选、排序**：按 `references/opportunity-types.md` 第 2、3 节，根据标题关键词和标签给每个 issue 分档，再按用户的时间和技能筛选，留下最多 5 条。
6. **输出**：见第 5 节。没有合适的 issue，或 gh 不可用时：给四档机会里适合用户的那一档 + 可以自己发现的小贡献 + `references/entrances.md` 里「开放、无人认领的 issue」搜索链接，让用户自己翻。
7. **想发起新项目或认领课题**：给 `references/entrances.md` 里《Datawhale 开源指南》和《Datawhale 开源机遇清单》的入口。

## 4. gh 命令

只运行下面这些只读命令。`<60天前>` 替换成今天往前 60 天的日期，格式 `YYYY-MM-DD`。

**找 issue**：组织里大部分 issue 没有标签（见 `references/opportunity-types.md` 第 1 节），所以**不按标签搜**，取开放、无人认领、近期更新的 issue，再按标题和标签分档：

```
gh search issues --owner datawhalechina --state open --no-assignee --updated ">=<60天前>" --sort updated --limit 50 --json repository,title,url,labels,updatedAt,commentsCount
```

用户指定了仓库（如「hello-agents 有什么能做的」）时，加上 `--repo datawhalechina/<仓库名>`，并去掉 `--owner`。

**看某个 issue 有没有人认领**（候选 issue 最多看 5 个）：

```
gh issue view <编号> -R datawhalechina/<仓库名> --json title,body,comments --jq "{title, body: .body[0:500], last_comments: [.comments[-3:][] | .body[0:200]]}"
```

评论里有人说「我来做」或已经提了 PR 的，从候选里去掉。

**查仓库状况**：

```
gh repo view datawhalechina/<仓库名> --json name,pushedAt,isArchived,url
gh api repos/datawhalechina/<仓库名>/community/profile --jq "{contributing: .files.contributing.html_url}"
gh pr list -R datawhalechina/<仓库名> --state merged --limit 10 --json createdAt,mergedAt
```

最后一条用来估算 PR 从创建到合并通常要几天（取中位数）。

**查历史 PR**（仅在用户同意后）：

```
gh search prs --author @me --owner datawhalechina --limit 20 --json repository,title,state,url
```

## 5. 输出格式

按 `references/output-format.md`：

一句话（你可以从哪类事做起）→ 机会表（事情 / 门槛 / 每周投入 / 入口）→ 最匹配的一条做成卡片 → 提示（经验或待确认）→ 第一步（来自 `references/sop.md`）→ 出处（写明 gh 查询日期，附 issue 搜索链接）。

第一步里需要执行的 git / gh 命令，用代码块给出，并说明「请你自己在终端里运行」。

## 6. 引用的知识

| 文件 | 内容 |
| --- | --- |
| `references/opportunity-types.md` | issue 实际情况、四档机会与识别关键词、筛选排序规则、机遇清单课题 |
| `references/sop.md` | 各仓库贡献规则、认领、第一次 PR、提交与 PR 描述、新项目五阶段流程 |
| `references/entrances.md` | 开源指南、机遇清单、搜索链接等入口 |
| `references/output-format.md` | 输出格式 |
| `references/fallback.md` | 通用兜底、gh 只读白名单 |

## 7. 边界

- **不执行任何写操作**：fork、clone、push、开 PR、在 issue 下评论、打标签，都只给命令，由用户自己执行。用户要求「帮我直接提」时，说明不能代为提交，然后给出命令。
- 不承诺 PR 一定会被合并，不承诺录用，不内推，不改简历。
- 不虚构机会：只列 gh 实际查到的 issue，或知识卡里写明的机会。
- 不保存、不复述用户的 GitHub 账号信息。
- 其余情况按 `references/fallback.md`。
