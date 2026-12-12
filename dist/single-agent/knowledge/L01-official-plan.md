# Datawhale 人工智能培养方案（官方）

> 类型：稳定｜来源：[《Datawhale人工智能培养方案》V2.0](https://www.datawhale.cn/learn/summary/40)，最近更新于 2024-12-12，由 Datawhale 开源项目管理委员会（DOPMC）制定｜核对：2026-11-23
>
> 用途：用户想走**传统算法 / 数据方向**（NLP、推荐、CV、大数据、数据分析）时，以本文件为准。
> 课表顺序就是官方推荐的学习顺序。课程性质：**基础**（建议熟练掌握）→ **必修**（方向专属）→ **选修**（按需）→ **实践**（综合运用）。
> 本方案发布于 2024 年底，大模型应用与 Agent 方向的新教程见 `L01-capability-map.md`。

## 各方向共用的基础课

| 课程 | 仓库 / 地址 | 用在哪些方向 |
| --- | --- | --- |
| 聪明办法学 Python | learn-python-the-smart-way-v2 | 全部 |
| 吃瓜教程（西瓜书 + 南瓜书） | https://www.datawhale.cn/learn/summary/2 ；公式详解：pumpkin-book | NLP、推荐、CV、数据分析 |
| 西瓜书代码实战 | machine-learning-toy-code | NLP、推荐、CV、数据分析 |
| 李宏毅深度学习教程 | leedl-tutorial | NLP、推荐、CV |
| 深入浅出 PyTorch | thorough-pytorch | NLP、推荐、CV |
| Pandas 数据处理与分析 | joyful-pandas | NLP（选修）、推荐、大数据、数据分析 |
| 巨硬的 NumPy | powerful-numpy | 推荐、CV、数据分析 |
| 奇妙的 SQL | wonderful-sql | NLP（选修）、推荐（选修）、大数据、数据分析 |

## 自然语言处理（NLP）

| 性质 | 课程 | 仓库 / 地址 |
| --- | --- | --- |
| 基础 | 聪明办法学 Python → 吃瓜教程 → 西瓜书代码实战 → 李宏毅深度学习教程 → 深入浅出 PyTorch | 见上表 |
| 必修 | 大模型（LLM）原理与实践 | self-llm |
| 选修 | 强化学习教程（蘑菇书） | easy-rl |
| 选修 | Pandas 数据处理与分析；奇妙的 SQL；妙趣横生大数据 | joyful-pandas；wonderful-sql；juicy-bigdata |
| 实践 | ChatGPT 原理与实践 | hugging-llm |
| 实践 | 面向开发者的 Prompt 工程 | llm-cookbook |
| 实践 | 零基础入门 NLP - 新闻文本分类 | team-learning-nlp/NewsTextClassification |
| 其他 | 数据竞赛 Baseline & Topline 分享 | competition-baseline |

## 推荐系统（RS）

下表记录原培养方案。新闻推荐是当时的实践主题，旧路径需另行核实。选择当前教材时先看 `L01-repos.md` 中 fun-rec 的目录核对记录，不要把旧课表的项目名称直接作为当前章节标题。

| 性质 | 课程 | 仓库 / 地址 |
| --- | --- | --- |
| 基础 | Python → Pandas → NumPy → 吃瓜教程 → 西瓜书代码实战 → 李宏毅深度学习 → 深入浅出 PyTorch | 见上表 |
| 必修 | 有趣的推荐算法 | fun-rec |
| 选修 | 强化学习教程；奇妙的 SQL；妙趣横生大数据 | easy-rl；wonderful-sql；juicy-bigdata |
| 实践 | 零基础入门推荐系统 - 新闻推荐 | fun-rec/NewsRecommendation |
| 其他 | 数据竞赛 Baseline & Topline 分享 | competition-baseline |

## 计算机视觉（CV）

| 性质 | 课程 | 仓库 / 地址 |
| --- | --- | --- |
| 基础 | Python → NumPy → 吃瓜教程 → 西瓜书代码实战 → 李宏毅深度学习 → 深入浅出 PyTorch | 见上表 |
| 必修 | OpenCV 图像处理基础 | team-learning-cv/ImageProcessingFundamentals |
| 必修 | 动手学 CV | dive-into-cv-pytorch |
| 必修 | Stable Diffusion 教程 | hugging-sd |
| 实践 | 零基础入门语义分割 - 地表建筑物识别 | team-learning-cv/AerialImageSegmentation |
| 实践 | 零基础入门 CV - 街景字符编码识别 | team-learning-cv/CharacterCodingRecognition |
| 其他 | 数据竞赛 Baseline & Topline 分享 | competition-baseline |

## 大数据开发

| 性质 | 课程 | 仓库 / 地址 |
| --- | --- | --- |
| 基础 | 聪明办法学 Python | learn-python-the-smart-way-v2 |
| 基础 | 韩顺平 零基础 30 天学会 Java（外部视频课） | — |
| 基础 | 奇妙的 SQL → Pandas 数据处理与分析 | wonderful-sql → joyful-pandas |
| 必修 | 妙趣横生大数据 | juicy-bigdata |

## 数据分析

| 性质 | 课程 | 仓库 / 地址 |
| --- | --- | --- |
| 基础 | Python → SQL → 自由 Excel → Pandas → NumPy → 吃瓜教程 → 西瓜书代码实战 | free-excel 等，见上表 |
| 必修 | 动手学数据分析 | hands-on-data-analysis |
| 选修 | matplotlib 奇遇记；极好的 Plotly | fantastic-matplotlib；wow-plotly |
| 实践 | 金融风控 - 贷款违约预测；心跳信号分类；二手车价格预测；学术前沿趋势分析 | team-learning-data-mining 下各子目录 |
| 其他 | 数据竞赛 Baseline & Topline 分享 | competition-baseline |

仓库地址统一为 `https://github.com/datawhalechina/<仓库名>`。
