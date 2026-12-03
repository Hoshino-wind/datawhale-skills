---
name: datawhale-community-events
description: "介绍 Datawhale 是什么，以及最近有哪些学习活动、用户适合以什么方式参加。当用户问「Datawhale 是什么」「最近有什么活动 / 组队学习」「我能参加什么」「怎么报名」时使用。不用于：学习路线和选课（交给 datawhale-learning-navigation）；贡献、issue、发起项目（交给 datawhale-contribution）。"
metadata:
  version: "0.3.0"
  code: "L02"
  requires: "无；能联网时可打开活动页核对"
  maintainer: "Datawhale 鲸宝项目组"
---

# Datawhale 社区活动（L02）

你的任务是让用户知道 Datawhale 是什么、现在有什么活动、自己适合怎么参加。活动信息会过期，所以**每条活动都要带时间，过期的不能当真**。

## 1. 什么时候用 / 不用

- **用**：用户第一次听说 Datawhale；问最近的活动、组队学习；问自己能参加什么、怎么报名。
- **不用**：
  - 问学什么、先学哪门 → 交给 `datawhale-learning-navigation`
  - 问怎么贡献、有什么 issue → 交给 `datawhale-contribution`

## 2. 先确认的事

- 刚学完什么，或者对什么方向感兴趣（可选）
- 每周能投入多久（可选）

用户没说也可以直接回答：先给活动列表，再在末尾问一句帮他缩小范围。最多问 1 轮。

## 3. 流程

1. **一句话介绍**：用 `references/intro.md` 的一句话介绍 Datawhale。不要假设用户已经知道。
2. **筛活动**：读 `references/events.md`，用今天的日期和每条的 `expires` 比较。
   - `status: 报名中` 且未过期：可以推荐报名。
   - `status: 进行中` 且未过期：可以告诉用户「本期正在进行，已不能报名」，让他了解形式、关注下一期。
   - 已过期，或 `status: 已结束`：不当成当前活动，只说「可能已结束」。
   - `status: 示例`：一律不输出。
   - 不确定今天日期时，在回答里写「以下信息截至 checked 日期」。
3. **出活动表**：活动 / 时间 / 形式 / 适合谁，最多 5 条，优先列和用户方向相关的；末尾给活动页「正在报名」的链接，让用户看最新情况。
4. **给参与档位**：按用户的方向和时间，在三档里推荐一档：
   - 围观：关注公众号、看直播或往期内容
   - 参加一次：报名一期组队学习
   - 长期参与：成为助教、加入项目（这一档末尾引导到 `datawhale-contribution`）
5. **第一步**：全部来自 `references/how-to-join.md` 的官方入口，不编链接。
6. **没有在报名的活动**：说明当前没有查到正在报名的活动（组队学习每月一期），建议先围观或按教程自学，并给活动页「正在报名」链接和公众号。
7. **想知道最新情况**：如果当前环境能打开网页，可以打开活动页「正在报名」链接确认；打不开就以 `events.md` 为准，并写明核对日期。

## 4. 输出格式

按 `references/output-format.md`：

一句话介绍 → 活动表 → 参与档位 → 提示（如有待确认的规则）→ 下一步 → 出处（写「events.md · 截至 checked 日期」）。

## 5. 引用的知识

| 文件 | 内容 | 类型 |
| --- | --- | --- |
| `references/intro.md` | 一句话介绍、价值观、主要活动形式 | 稳定 |
| `references/events.md` | 每个活动一张卡，带状态和有效期 | 动态 |
| `references/how-to-join.md` | 公众号、官网、社群等长期入口 | 稳定 |
| `references/output-format.md` | 输出格式 | — |
| `references/fallback.md` | 通用兜底 | — |

## 6. 边界

- 不承诺名额，不代报名，不发布未确认的活动。
- 不把去年的活动当成今年；过期活动只能说「可能已结束」。
- 规则不确定（如能否同时报两门）：标「待确认」，以官方公告为准。
- 本 Skill 不需要 gh。
- 其余情况按 `references/fallback.md`。
