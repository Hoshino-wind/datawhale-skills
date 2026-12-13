# Datawhale 学习导航（L01）

**v1.2.0**　帮助学习者选 Datawhale 教程，明确这周做什么、怎样算学会、下一次从哪里继续。可以只问一门课，也可以制定和调整一份完整计划。

## 这次能怎么用

| 对导航说 | v1.2 会怎样接续 |
| --- | --- |
| 这周只有 30 分钟，刚学了 25 分钟 | 从余下 5 分钟里选一个能保存结果的动作。只练了一部分也能登记用时 |
| 有两小时，能跑两次各 50 分钟的实验吗 | 先看时段顺序。两段各 60 分钟够用，60、20、20、20 分钟只能排下一次。[查看双实验计划](examples/双实验.md) |
| 上次修好了页码，还是总查回第一段 | 结合新反馈核对片段编号。反复失败时换小样例、退回前置，或给出同一验收目标的替代章节 |
| 还差 4 小时，怎么保住演示 | 比较延长周期、推迟独立选修和增加可用时长。保留必做前置，选择后再调整原计划 |
| 新项目能复用以前的能力吗 | 按需导入只含能力编号和等级的本地档案。有冲突时优先处理当前卡点，保留原进度 |

## 五个问题，一次只做一件事

| 学习者的问题 | [通知问答示例](examples/通知问答.md)中的回答 |
| --- | --- |
| 我在哪里 | 已独立调用模型，完成文本切分。接下来要让片段能定位回原文 |
| 我要去哪里 | 换两份通知，回答日期并给出原句，地点没有写就明确回答未知 |
| 哪条路适合我 | 沿用已有 Python 程序，优先做命令行演示。若交接要求变为画布维护，再核对平台能力 |
| 我现在做什么 | 用 25 分钟给两条通知片段补上文件名、页码，再打乱顺序查回原句 |
| 卡住怎么办 | 若只剩文字，先查加载环节。能从一条片段找到出处，再测两份材料 |

可以直接说「我会切分通知，一次只有 15 分钟，想做有出处的问答。告诉我现在先做什么，卡住时怎么回来」。只想看当前操作时，无需先完成问卷或保存文件。

## 开始使用

在支持 Agent Skills 的客户端导入 [安装包](dist/datawhale-learning-navigation.zip)，或复制 [完整目录](dist/skills/datawhale-learning-navigation/)。使用系统提示词和知识库的平台选择 [单智能体版](dist/single-agent/)。具体步骤见 [安装与迁移](PORTING.md)。

**不确定学什么**

> 我不会编程，分不清文档问答和 Agent，今天只有 30 分钟、不能联网。能先让我各试一次吗？

**确认学习起点**

> 我会一点 Python，想用代码做文档问答。给我两道短题判断从哪里开始，先别告诉我答案。

**比较路线**

> 我的目标是做一个查询通知的助手，回答要有出处。能使用公司现有平台，也能用 Python 调模型。哪条路更适合我，什么情况下值得换？

**新建计划**

> 我会 Python，能独立调用大模型 API，每周能学 5 小时，想做一个能查资料并生成带出处报告的 Agent。应该先读哪几章？这周做什么？

**带着进度回来**

> 我的第一阶段是 hello-agents 第 1–4 章。我完成了第 1 章的阅读和练习，用了 4 小时。接下来每周能学 4 小时，请保留备注，告诉我从哪里继续。

完整计划提供学习地图、每阶段可以演示的成果和验收办法。方向不明时先试学，已有明确需求时直接给起点。规划时只计算本期选定的范围。完整章节读练先按每章 3–5 小时试算。环境准备、短阅读、编程、实验和项目联调分别估。单元数不明时先列出能开始做的练习。读完全部章节后仍有独立实践要做的阶段会标为「待验收」。

## 怎样选路和接续

| 学习者的情况 | 导航给出的下一步 |
| --- | --- |
| 今天只能学 20 分钟 | 给一个入口和一个可当场核对的练习。完整计划和深入审查按需展开 |
| 已会一部分 | 按[知识点](datawhale-learning-navigation/references/topic-guide.md)核对能独立完成的操作，跳过已会的部分 |
| 想检查课程顺序 | [核对前置与重复任务](datawhale-learning-navigation/references/route-check.md)。同章的独立实验保留，共同读练只算一次 |
| 同时要做文档问答和工具调用 | 共用模型调用和输出检查，按最先要演示的成果排序，两个目标共用一份时间 |
| 停学一段时间 | [按实际表现复检](datawhale-learning-navigation/references/learning-review.md)。新题通过就续学，失败只补卡点，保留历史达标记录 |

## 有限时间怎么分配

先合计剩余工时，再逐周扣减预算。同一周可以连续学多个阶段。三项练习各需 3–5 小时，每周学 10 小时，合起来约 1–2 周。另有固定开课日、等待设备或独立项目时，另列这些约束。

本周起有 2、0、6 小时、之后每周恢复 5 小时，且距离展示只剩 3 周时，截止前可用 8 小时。若原定内容有 9–15 小时，时间缺口为 1–7 小时。优先保证核心演示，保留验收标准，列明推迟的内容。

只有一次读练实耗时，在原区间内按实耗暂估。若只花了半小时，后面三个同类完整章节仍先按 9–15 小时估。若用去 8 小时，则先按 9–24 小时估。两个或更多同类单元有实耗时，按累计实耗除以单元数。换教材、任务类型或难度后单独估。

## 保存与接续

- 完整计划默认保存为当前目录的 `my-learning-plan.md`。新建遇到同名文件会改用新名称。调整时先读取原文，保留备注和历史。只想在对话里操作时可直接说明。
- 无文件权限时保存回答，下次贴回原计划和新增进度。GitHub CLI（gh）只用于查教程状态和目录，离线时使用知识卡。
- 支持 Python 3.8+ 的环境可以使用 [进度脚本](datawhale-learning-navigation/scripts/plan.py)。计划需要包含 [模板](datawhale-learning-navigation/references/plan-template.md) 里的 v1 进度块。下面的命令从仓库根目录运行，默认只预览。后两行分别演示连续学习和跳读，假设计划中有 C30 阶段。

```sh
python3 datawhale-learning-navigation/scripts/plan.py my-learning-plan.md
python3 datawhale-learning-navigation/scripts/plan.py my-learning-plan.md --stage C30 --completed 1 --hours 4 --weekly 4
python3 datawhale-learning-navigation/scripts/plan.py my-learning-plan.md --stage C30 --done-units 1,3 --weekly 3
```

- `--completed` 填从本阶段开头连续完成的数量。跳读用 `--done-units` 按本阶段内的序号补记。例如第 1–4 章中完成第 1、3 章，进度为 2/4，下次从第 2 章开始。补记 `--done-units 2` 后直接进入第 4 章。旧计划只在正文写过跳读时，先核实并补录。
- `--hours` 填该阶段所有已完成单元的累计用时。未知总单元数核实后可用 `--units` 补齐。暂停用 `--weekly 0`。全部单元已完成且通过自检后才加 `--passed`。
- 保存时在同一条预览命令末尾加 `--expect-sha256 <上次预览的 sourceSha256> --save`，用实际摘要替换尖括号部分。脚本默认只更新进度块和可见快照。要同步改表格或笔记，可加 `--draft <完整草稿路径>`，先核对草稿保留原进度块、历史和个人备注。
- 有变更时脚本在同目录创建唯一的 `.bak` 备份并替换计划。隐藏的 `.<文件名>.datawhale.lock` 用于协调多个进程，退出后自动释放锁，空文件保留。遇到保存冲突要重新读取并核对差异，保留双方改动后再试。只读原件或重复字段会拦截保存。

### 审查与复检

下列命令分别演示只读审查、记录复检失败和复检通过的预览。后两条假设文档问答阶段编号为 C21，全部单元已经完成。只有加上保存参数才会写入。

```sh
python3 -B datawhale-learning-navigation/scripts/plan.py my-learning-plan.md --audit
python3 -B datawhale-learning-navigation/scripts/plan.py my-learning-plan.md --stage C21 --review needs-practice --note "新材料没有写地点，系统却编造了地址"
python3 -B datawhale-learning-navigation/scripts/plan.py my-learning-plan.md --stage C21 --review transferred --note "换两份通知后能引用原文，缺信息时明确回答未知"
```

- 查看 `audit` 与 `routeValid`。明确依赖缺失、前置倒序、循环和相同任务标识会阻止保存与导出。疑似重合、前置证据缺失和环境待核对只提示检查。工具依靠计划里的结构化信息，不能核实用户自述或推断任意正文里的依赖。
- `reviewHistory` 保存有日期的复检依据。补练优先于后续阶段，不会把学过的章节重新计费。`targetGroups` 显示各目标独占与共用工时。`unknown` 列出待核对的范围或预算。任务类型、依赖与复检代号见[计划模板](datawhale-learning-navigation/references/plan-template.md)。
- 只有基础字段的旧计划可继续使用。新建或调整计划时，可在草稿补充任务标识、目标和前置。已开始的阶段沿用原任务顺序、类型和标识。累计进度和复检历史由专用参数更新。

### 交互导航与只读地图

对助手说「把计划导出成交互地图」，或从仓库根目录运行以下命令。第一条用示例计划生成交互网页，第二条只预览单次时段变化，第三条生成不含脚本的只读快照。每次导出都要用新文件名。

```sh
python3 -B datawhale-learning-navigation/scripts/plan.py examples/通知问答.md --guide guide.html
python3 -B datawhale-learning-navigation/scripts/plan.py examples/通知问答.md --session-minutes 15
python3 -B datawhale-learning-navigation/scripts/plan.py examples/通知问答.md --map snapshot.html
```

打开交互地图，首屏查看当前练习。展开知识点能看到用途、判断标准和回归条件。按实际情况选择一个操作。

- **已掌握**　记录独立自检的结果。先完成当前单元，保留跳读记录。所有单元都学完后，再确认整段作品是否通过。
- **准备完成**　仅在时间不够、先做准备时出现。下次沿用材料继续完整练习，不增加完成数。
- **遇到困难**　写出最后成功的步骤和实际结果。本地规则会区分一些常见卡点，未识别时沿用原补练。重新导出后可看到新的动作、回归条件和遇阻次数。备选教材需预先提供核对记录，访问前再核实环境与入口。
- **只记用时**　填本次实际分钟和可选停点，当前单元保持原样。掌握、准备和遇阻也能附上本次用时。留空时不使用预计时长扣减。
- **结束本段**　放弃这一段剩余的分钟，转到下一段。若本段已学习，先登记实际用时。已结束的余量不计实耗。
- **调整时间**　改每周预算和单次连续时段。常规每周 0 小时表示暂停。若某项工作不能中断，先核实能否留足连续时间，再决定能否按期完成。

每次反馈先预览，可撤销或下载，再从同一版本的网页导入。网页不会直接改写 Markdown。将下载的 JSON 和对应计划交给助手即可。命令行用户可先按以下命令预览，把文件名换成实际路径。

```sh
python3 -B datawhale-learning-navigation/scripts/plan.py my-learning-plan.md --feedback feedback.json
```

核对结果里的 `navigation` 和 `feedbackAction`。确认后按上文加版本摘要和 `--save`。保存后重新导出，过期反馈不能套用到其他进度。只在本地使用含个人记录的计划和反馈，避免在反馈中填写敏感信息。

两种地图都能读取有 v1 进度块的 1–6 阶段计划。导出只包含展示字段，不带原始证据、个人备注或对话。新建时建议按[模板](datawhale-learning-navigation/references/plan-template.md)填写知识点和路线依据。旧计划没有这些字段时，页面按可用的阶段、名称和序号给出一般练习。更精确的建议需要先补齐对应信息。

### 本周时间与跨计划复用

以下命令相互独立。前四条只预览。「双实验」默认只有一段够长，第二条把相同预算调整为两段。档案导出会新建 JSON 文件，最后一条只预览导入效果。

```sh
python3 -B datawhale-learning-navigation/scripts/plan.py examples/通知问答.md --weekly 0.5 --spent-minutes 25
python3 -B datawhale-learning-navigation/scripts/plan.py examples/双实验.md --slots 60,60
python3 -B datawhale-learning-navigation/scripts/plan.py examples/双实验.md --spent-minutes 50
python3 -B datawhale-learning-navigation/scripts/plan.py examples/双实验.md --close-slot
python3 -B datawhale-learning-navigation/scripts/plan.py examples/通知问答.md --export-profile skills.json
python3 -B datawhale-learning-navigation/scripts/plan.py examples/双实验.md --import-profile skills.json
```

- `time` 标出整周预算、实耗、已放弃的时间和可用时段。`--slots` 一次填写本周从头到尾的全部时段，`default` 恢复常规估算。实际用时从前向后扣，预算下调时从尾部缩减。换周清空时段，当周实耗留在历史。未来周只有总预算时，无法证实的连续操作需要再次核对。
- `--spent-minutes` 只记本次新增，`--hours` 只用于估算同类单元速度。已经用地图记过的时间不用再填。保存新增用时或结束本段需附上预览的文件摘要，防止重复扣减。
- `adaptation` 在有期限且存在缺口、时段冲突或反复遇阻时给出三种试算。仅明确标注 `optional`、可独立推迟且不会破坏依赖的阶段参与选修试算。建议不会自动改动路线。
- 个人档案需本人选择使用。`profileChanges` 区分可新增的前置、需核实的自述、保留项和冲突项。该文件可手工编辑，无法证明来源。导入不改变课程进度和成绩，不复制姓名、笔记、任务、目标、章节、时间或计划标识。规则见[能力复用](datawhale-learning-navigation/references/learning-review.md)。

### 改变时间或学习方向

以下为相互独立的只读预览示例。换路线示例假定当前计划已有 C20、C30 两个阶段。

```sh
python3 datawhale-learning-navigation/scripts/plan.py my-learning-plan.md --weekly 5 --budgets 2,0,6 --deadline-weeks 3
python3 datawhale-learning-navigation/scripts/plan.py my-learning-plan.md --advance-weeks 1
python3 datawhale-learning-navigation/scripts/plan.py my-learning-plan.md --replan 'C20,C21=3'
```

- `--budgets` 从本周开始逐周指定实际可用小时，传 `default` 清空。常规每周 0 小时代表整体暂停。`--deadline-weeks` 设置包含本周的剩余周数，`--clear-deadline` 解除期限。`--advance-weeks` 明确推进时间，扣除已过的周预算和期限，不自动上报学习进度。
- `--replan` 按顺序列出全部保留、恢复或新增的阶段。上例保留 C20，将 C30 连同已完成的单元归档，从头学 C21 的 3 个单元。之后用 `--replan 'C20,C30'` 恢复原进度。新阶段总量未知可写 `C51=?`。仅在原顺序末尾扩缩范围时沿用 ID，更换教材或目标时另用新 ID。
- 先单独记录新完成的单元，再换路线。核对预览的 `routeChange`、`nextStep`、`scheduledWeeks` 和 `deadline`。换路线或换周会清空当前任务勾选，保存时用 `--draft` 和版本摘要，正文需同步更新路线图和本周任务，保留旧任务、笔记与历史。脚本可检查进度一致性及正文是否变更，不能判断自述是否属实或自动找齐遗漏的笔记。
- 使用 [学习地图模板](datawhale-learning-navigation/references/roadmap-template.md) 即可在对话和普通 Markdown 中展示任意路线。原有可编辑页面展示固定的六阶段示例，支持临时周预算、预计完成周和跳转到当前阶段。期限可在助手端更新。

本地六阶段示例页可通过「打开计划文件」读取匹配的 Markdown，调整后用「导出计划副本」另存。含复检、多目标等扩展字段时使用独立地图。未打开文件时只能导出进度快照，需要连同原计划一起使用。个人页面、计划和学习记录均不打入安装包。

## 维护与验证

| 文件 | 用途 |
| --- | --- |
| [SKILL.md](datawhale-learning-navigation/SKILL.md) | 触发范围、规划和进度调整流程 |
| [references/](datawhale-learning-navigation/references/) | 19 张知识卡，涵盖能力、教材、示例、模板及异常处理 |
| [evals/questions.csv](evals/questions.csv) | 92 道学习导航模拟题与 8 道不触发模拟题 |
| [评测说明](evals/README.md) | 20 组条件对照、回答质量复核、首周产出与四周迁移的自愿试学记录 |
| [tools/build.py](tools/build.py) | 校验并生成目录、ZIP 和单智能体版 |
| [PLAN.md](PLAN.md) | 本地验证范围、已知限制和客户端验收方案 |

修改技能源文件后重新构建。新增知识卡需在 `SKILL.md` 中用 `references/文件名.md` 引用。构建会替换整个 `dist/`，请将个人计划和笔记放在其他目录。

在仓库根目录运行以下命令，构建与单元测试仅使用 Python 3.8+ 标准库。

```sh
python3 tools/build.py --check
python3 tools/build.py
python3 -B -m unittest discover -s tests -v
```

可选的离线网页测试使用 `python3 -B tests/check_page.py`，需要 Playwright、Chromium 以及本地的 `ai-learning-plan.html`。测试在临时目录使用合成的六阶段计划，无需个人学习记录。

构建后可运行 `python3 -B tests/check_guide.py` 验证可交互导航和反馈，再运行 `python3 -B tests/check_roadmap.py`，用 Chromium 离线检查解压包生成的个性化地图。
