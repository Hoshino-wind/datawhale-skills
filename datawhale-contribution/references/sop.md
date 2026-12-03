# 贡献流程 SOP

> 类型：稳定｜整理：Claude，2026-11-23｜确认：开源项目负责人（待确认）
>
> 来源：
> - 《Datawhale 开源指南》 https://github.com/datawhalechina/DOPMC/blob/main/GUIDE.md （新项目流程）
> - hello-agents、happy-llm、self-llm、easy-vibe 等仓库 README 与 CONTRIBUTING（参与已有项目）
>
> 组织层面目前没有统一的「参与已有项目」规范，下面的通用做法综合自各仓库，**以目标仓库自己的 README / CONTRIBUTING 为准**。标「待确认」的地方回答时要原样标出。

## 一、参与已有项目

### 1. 先看目标仓库的规则

先打开目标仓库，看有没有 `CONTRIBUTING.md`，再看 README 里的「贡献」一节。目前常见的情况：

| 仓库 | 有什么规则 |
| --- | --- |
| easy-vibe | 有 CONTRIBUTING.md；改动要聚焦；PR 里说明问题和改动；视觉改动附截图；改文档站要先 `npm run build`；PR 标题如 `docs(case): add classroom helper` |
| hello-agents | README 写明：Bug 提 Issue，建议发起讨论，完善内容提 PR，实践案例可投稿「社区贡献精选」 |
| happy-llm | 欢迎 Issue 和 PR；投稿到 Extra-Chapter 要按 `Extra-Chapter/Readme.md` 的规范 |
| self-llm | 欢迎 Issue 和 PR；想深度参与可以联系团队成为维护者 |
| 其他仓库 | 大多只写「欢迎 Issue / PR」 |

### 2. 认领

- 有对应 issue：先在 issue 下留言，说明你打算怎么改，等维护者回复再动手（由用户自己评论）。
- 错别字、失效链接这类小改动：可以直接提 PR，不需要先认领。（待确认）

### 3. 第一次提 PR

**只改一两处文字**：在 GitHub 网页上打开要改的文件，点右上角的编辑（铅笔）按钮修改，网页会自动 fork 并引导你发起 PR。

**改动较多**：需要安装 git 和 GitHub CLI（gh），并运行 `gh auth login` 登录。以下命令请用户自己在终端里运行：

```
gh repo fork datawhalechina/<仓库名> --clone
cd <仓库名>
git switch -c fix/<简短描述>
# 修改文件后
git add -A
git commit -m "docs: 修正第 3 章错别字"
git push -u origin fix/<简短描述>
gh pr create --repo datawhalechina/<仓库名> --fill
```

### 4. 提交信息与 PR 标题

- 没有组织统一规范。easy-vibe 等仓库使用「类型(范围): 描述」的写法，可作参考：`docs:` 文档、`fix:` 修复、`feat:` 新内容。（待确认是否推广到全组织）
- 一个 PR 只做一件事，方便维护者审核。

### 5. PR 描述写什么

- 改了什么、为什么改；
- 关联的 issue：写 `Closes #编号`；
- 自检：本地预览过 Markdown 渲染 / 代码跑通过；视觉改动附截图。

### 6. 没人回复怎么办

- 在 PR 或 issue 下礼貌留言提醒。（等待多久后提醒：待确认）
- easy-vibe 的 README 提到，长时间没人回应可以联系 Datawhale 工作人员；组织主页给出的联系方式是微信 at-Sm1les（DOPMC 负责人）。

## 二、发起新项目（《Datawhale 开源指南》）

项目生命周期分五个阶段：

| 阶段 | 做什么 |
| --- | --- |
| 1. 筹划 | 项目负责人组队、排期、调研；选题可以是自拟课题、公共课题，或《开源机遇清单》里的课题。可以请保姆团队帮忙招募，但不能自行在 Datawhale 社群发招募信息 |
| 2. 立项 | 阅读并同意《Datawhale 开源项目行为准则》；在自己的 GitHub 账号下用 Datawhale 模板（repo-template）建仓库，仓库名只能用小写字母和「-」；内容完成 50% 时，在 DOPMC 仓库提「立项」类型的 issue；DOPMC 公开评审；通过后仓库转到 datawhalechina 组织 |
| 3. 内测 | README 加 Alpha 标识，保姆团队帮忙招募内测者，结束时发反馈问卷 |
| 4. 公测 | README 加 Beta 标识，通过组队学习公测并收集反馈 |
| 5. 毕业 | 内容全部完成后申请毕业评审，DOPMC 公开评审，通过后安排宣传 |

完整流程以 https://github.com/datawhalechina/DOPMC/blob/main/GUIDE.md 为准。
