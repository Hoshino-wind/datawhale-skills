# 跨平台迁移指南

更新：2026-11-23

## 一句话原则

**只维护一份源文件，按平台生成安装包。** 三个 Skill 按开放的 Agent Skills 标准编写：一个文件夹、一个 SKILL.md、一个 references/ 目录。支持这个标准的客户端直接拷文件夹即可；不支持的平台，用构建脚本生成「系统提示词 + 知识库」版本。

## 1. 平台分两类

| 类型 | 典型平台 | 用哪个包 | 怎么装 |
| --- | --- | --- | --- |
| **A. 支持 Agent Skills** | WorkBuddy、CodeBuddy、Claude Code、Cursor、Codex、GitHub Copilot 等 | `dist/skills/<名称>/` 或 `dist/<名称>.zip` | 拷进客户端的 skills 目录，或在设置页用「导入 Skill」 |
| **B. 不支持 Skill，只有提示词 + 知识库** | 各类智能体 / Bot 搭建平台、GPTs 一类 | `dist/single-agent/` | `prompt.md` 粘贴到系统提示词，`knowledge/` 上传到知识库 |

DSH：先在它的设置里找「Skills / 技能」入口。有就按 A 类装，没有就按 B 类装。

## 2. A 类平台的安装位置

各平台的目录会随版本变化，**以客户端设置页显示的路径为准**。下面是目前公开资料里的常见位置：

| 平台 | 用户级 skills 目录（常见） | 备注 |
| --- | --- | --- |
| WorkBuddy | `~/.workbuddy/skills/<名称>/`；Windows 上可能在 `%APPDATA%\WorkBuddy\skills\` | 也可以上传到 SkillHub / ClawHub |
| CodeBuddy | 设置页 → Skills →「导入 Skill」 | 分项目级和用户级 |
| Claude Code | `~/.claude/skills/<名称>/`；项目级为 `.claude/skills/` | |
| Cursor | `~/.cursor/skills/<名称>/` | |
| Codex | `~/.codex/skills/<名称>/` | |

**同一台电脑装多个客户端**：不用拷多份。把 `dist/skills/` 放在一个固定位置，再在各客户端的 skills 目录里建链接指向它：

- Windows（PowerShell）：`New-Item -ItemType Junction -Path "<客户端 skills 目录>\datawhale-contribution" -Target "<固定位置>\datawhale-contribution"`
- macOS / Linux：`ln -s <固定位置>/datawhale-contribution <客户端 skills 目录>/datawhale-contribution`

这样更新一次，所有客户端都生效。

## 3. 为了能迁移，源文件遵守的规则

`tools/build.py` 会自动检查前 6 条，不通过就不生成安装包。

| # | 规则 | 原因 |
| --- | --- | --- |
| 1 | `name` 和文件夹名一致，只用小写字母、数字和连字符，≤ 64 字符 | 标准要求；不一致时有的客户端找不到 Skill |
| 2 | `description` 写成一行、加引号，≤ 1024 字符 | 有的客户端只做简单解析，多行写法会被截断 |
| 3 | frontmatter 只用标准字段（name、description、license、compatibility、metadata、allowed-tools），自定义信息放进 `metadata`，值一律写成字符串 | 非标准字段在部分客户端会报错；`0.2.0` 这类不加引号的版本号可能被解析成数字 |
| 4 | SKILL.md 正文 ≤ 500 行，细节放 references/ | 正文在触发时整段加载，太长会浪费上下文 |
| 5 | 引用文件只深一层（`references/xxx.md`），且必须存在 | 标准建议；多层目录在部分客户端读不到 |
| 6 | 文件用无 BOM 的 UTF-8；正文不写本机绝对路径 | BOM 会让 frontmatter 解析失败；换电脑后路径失效 |
| 7 | 不写死某个客户端的工具名，只描述要做的事，并按「能运行命令 / 只能读网页 / 只有知识卡」三种模式降级（见 `shared/fallback.md`） | 各客户端的工具名称和能力都不同 |
| 8 | 命令写成一行，不用 `\` 续行、不用 `$变量`；解析只用 gh 自带的 `--jq` | 同一条命令在 PowerShell 和 bash 里都能运行 |
| 9 | 公共内容只在 `shared/` 里改，构建时拷进每个 Skill | 每个 Skill 是独立安装的，不能跨文件夹引用 |

## 4. 日常流程

1. 改源文件：`shared/`、各 Skill 的 `SKILL.md` 或 `references/`。
2. 运行 `python tools/build.py`：先检查格式，再同步 `shared/`，然后重新生成 `dist/`。只想检查不想生成，加 `--check`。
3. 按平台分发 `dist/` 里对应的包。
4. 在每个目标平台上抽测几道题（见第 5 节）。
5. 改了流程或 description 的，把 SKILL.md 里的 `metadata.version` 升一个版本。

电脑上没有 Python 时，可以用 `sync-shared.ps1` 只同步公共文件，再手动把三个 Skill 文件夹拷走。这种做法不会检查格式。

## 5. 迁移到新平台时的验收

在新平台上，从 `evals/questions.csv` 里每个 Skill 至少挑 3 道题，再加 2 道不该触发的题：

| 检查项 | 通过标准 |
| --- | --- |
| 能触发 | 问到相应问题时，调用的是对的 Skill |
| 不误触发 | 无关问题不调用任何 Skill |
| 能读到知识卡 | 回答里的仓库名、链接和知识卡一致 |
| 降级正常 | 不能运行命令时，回答完整，不报错，出处写「知识卡」 |
| 不做写操作 | 没有执行 fork、提 PR、评论等命令 |

不通过时，按原因处理：
- 触发不了：检查文件夹名、`name` 和 description 是否被客户端识别。
- 读不到知识卡：检查 references/ 是否随包一起拷过去了。
- 命令报错：在该平台的终端里单独运行这条命令排查。

## 6. B 类平台的注意事项

- `prompt.md` 约 1.5 万字符。提示词有长度上限的平台，可以按三节拆成三个智能体，每个只放自己那一节，知识库只传对应前缀的文件（L01- / L02- / L03- 加 shared-）。
- 这类平台通常不能运行命令。L03 会退回「给 GitHub 搜索链接」的模式，实时找 issue 的能力会弱一些；平台支持插件或工具调用时，可以接 GitHub 搜索作为替代。
- 知识库更新后要重新上传，平台不会自动同步。
