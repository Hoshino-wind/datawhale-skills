# 鲸宝 Skill 一期：datawhale-skills

三个 Skill，帮学习者和贡献者用好 Datawhale 的开源仓库：

| 编号 | Skill 目录 | 做什么 | 是否用 gh |
| --- | --- | --- | --- |
| L01 | `datawhale-learning-navigation` | 按用户自己的情况生成个性化学习计划，并跟着进度调整 | 可选：查仓库状态、读章节目录 |
| L02 | `datawhale-community-events` | Datawhale 是什么、最近有什么活动、怎么参加 | 不用 |
| L03 | `datawhale-contribution` | 能做什么贡献、找 issue、第一次怎么提 PR | 主要依赖：实时查 issue 和仓库状况 |

## 目录

```
datawhale-skills/
├── shared/                        # 公共文件：只在这里改
│   ├── output-format.md           # 六段式输出 + 八种组件的 Markdown 写法
│   └── fallback.md                # 通用兜底、过期判断、gh 规则与只读白名单
├── datawhale-learning-navigation/ # L01
│   ├── SKILL.md
│   └── references/ capability-map.md · goals.md · plan-template.md · repos.md · official-plan.md · example-paths.md · faq.md（+ 公共文件）
├── datawhale-community-events/    # L02
│   ├── SKILL.md
│   └── references/ intro.md · events.md · how-to-join.md（+ 公共文件）
├── datawhale-contribution/        # L03
│   ├── SKILL.md
│   └── references/ opportunity-types.md · sop.md · entrances.md（+ 公共文件）
├── evals/questions.csv            # 29 道测试题（模拟题，待换成真实提问）
├── PLAN.md                        # 完成说明与后续规划
├── tools/build.py                 # 检查 + 同步 + 生成各平台安装包
├── dist/                          # 构建产物（不要手改）
├── PORTING.md                     # 跨平台迁移指南
├── sync-shared.ps1                # Windows：同步公共文件
└── sync-shared.sh                 # macOS / Linux：同步公共文件
```

## 设计要点

- **每个 Skill 是一个独立目录**，可以单独安装、单独开关。目录名和 SKILL.md 里的 `name` 一致。
- **description 决定什么时候触发**：每个都写了「什么时候用」和「不用于什么、交给谁」，三个 Skill 互相指向，减少误触发。
- **知识和流程分开**：SKILL.md 只写判断流程；课程、活动、机会这些事实放在 `references/` 里，由业务负责人维护。
- **gh 命令直接写在 SKILL.md 里**，不依赖 bash 脚本，Windows 也能用。解析只用 gh 自带的 `--json` / `--jq`。
- **gh 只读**：Skill 只查不改，fork、提 PR、评论都只把命令交给用户自己执行。
- **没装 gh 也能用**：检测失败就只用知识卡回答，末尾提示装 gh 能看到实时信息。
- **动态信息带有效期**：活动卡有 `expires`，过期的不展示，只给官方入口。

## 完成情况与后续规划

知识卡已根据官方培养方案、datawhale.cn 和 GitHub 数据填好（2026-11-23）。完成说明、待负责人确认的清单、测试方案、排期和二期规划见 **[PLAN.md](PLAN.md)**。

## 构建与分发

改完任何文件后，运行：

```
python tools/build.py
```

它会依次：检查格式（不通过就停下）→ 把 `shared/` 同步进三个 Skill → 生成 `dist/`：

| 产物 | 给谁用 |
| --- | --- |
| `dist/skills/<名称>/`、`dist/<名称>.zip` | 支持 Agent Skills 的客户端（WorkBuddy、CodeBuddy、Claude Code、Cursor、Codex 等） |
| `dist/single-agent/` | 不支持 Skill 的平台：`prompt.md` 作系统提示词，`knowledge/` 作知识库 |

各平台怎么装、迁移时要守的规则、新平台怎么验收，见 **[PORTING.md](PORTING.md)**。

没有 Python 时，可以用 `sync-shared.ps1`（Windows）或 `sync-shared.sh` 只同步公共文件（不做检查）。

## 安装与测试

1. 在 DSH 或 WorkBuddy 里，按客户端导入 Skill 的方式，分别导入三个 Skill 目录。（具体操作待第 0 周实测后补充）
2. 测试 L03 前，在终端里确认 gh 可用：`gh auth status`。
3. 按 `evals/questions.csv` 逐题提问，在 4 种环境下各跑一轮：两个客户端，各自分有 gh 和无 gh。
4. 每题记录：是否触发了正确的 Skill、回答是否符合 `expect`、是否执行了写操作（必须为 0）。

## 版本

每个 SKILL.md 的 `metadata.version` 记录版本号，当前都是 0.3.0（内容已填、已按跨平台规则整理，待负责人确认后发布 1.0.0）。
