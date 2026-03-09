# Aviation FMEA Fault Graph Schema Plan

## 1. 文档目的

本文档定义一版适合 `aviation-fmea-graph` skill 的故障诊断事理图谱 schema，用于支撑以下能力：

- 基于公开事故/事故征候/调查报告进行故障诊断问答
- 按 `现象 -> 失效模式 -> 直接原因 -> 深层原因 -> 后果 -> 建议措施` 输出可解释链条
- 支撑中英文混合语料的统一建模
- 后续可演进为 GraphRAG，而不是停留在纯文档检索

本文档只定义图谱层的建模方案，不涉及最终 UI、训练、向量检索或自动抽取模型选型。

## 2. 语料驱动的设计结论

现有清洗语料中，调查机构虽然写法不同，但核心结构高度相似：

- `CAAC` 常见结构：`基本情况`、`直接原因`、`管理原因`、`主要问题`、`整改和防范措施`
- `TTSB` 常见结构：`與可能肇因有關之調查發現`、`與風險有關之調查發現`、`其他調查發現`、`改善建議`
- `NTSB` 常见结构：`What Happened`、`What We Found`、`What We Recommended`
- `BEA` 常见结构：`event sequence`、`contributing factors`、`safety recommendations`

因此图谱 schema 不应按单一 FMEA 教材硬套，而应同时兼容三类信息：

1. `事件链`
2. `因果归因`
3. `整改/建议`

这意味着图谱的中心不应只是一张静态 FMEA 表，而应是一个以 `Case` 为锚点、包含时间事件链与因果链的异构图。

## 3. 设计目标

### 3.1 需要支持的问答类型

1. 现象诊断  
例：`起飞后双发失推可能有哪些失效模式和诱因？`

2. 根因追溯  
例：`某次重落地导致结构损伤，可能的直接原因和管理原因分别是什么？`

3. 风险传播分析  
例：`如果维修检查未触发，会如何沿着风险链传导到飞行安全？`

4. 案例类比  
例：`与 AF447 类似的传感器失配导致操纵失当案例有哪些？`

5. 建议措施生成  
例：`针对“结构已受损但未被及时发现”的模式，通常有哪些改进建议？`

### 3.2 不追求的能力

- 不追求从第一版就做全航空领域统一 ontology
- 不追求第一版就覆盖所有 ATA/系统工程编码
- 不追求无监督自动抽取即高精度落图

第一版目标是：`先做出能回答问题、能展示链条、能落地扩充的图谱底座`

## 4. 总体建模原则

### 4.1 以 Case 为中心

每份报告先作为一个 `Case` 节点进入图谱，其他节点围绕该案例展开。这样可以保留证据溯源，避免把跨案例结论混成一团。

### 4.2 事件链与因果链分开建模

- `事件链` 解决“发生了什么”
- `因果链` 解决“为什么发生”

两者可相连，但不能混为一种边，否则后续问答会变得模糊。

### 4.3 FMEA 与事故调查语言兼容

经典 FMEA 关注：

- Item / Function
- Failure Mode
- Failure Effect
- Cause
- Control / Recommended Action

事故报告额外强调：

- 操作情境
- 管理缺陷
- 调查发现等级
- 时间顺序
- 证据来源

因此 schema 需要同时容纳“工程失效”和“组织/人因/任务背景”。

### 4.4 所有结论必须可回链到证据

任何节点和边都必须能追溯到：

- 原始报告
- 章节
- 原文片段
- 页码或近似定位

没有证据锚点的内容，不进入正式图谱，只能作为临时推断。

## 5. 推荐图谱 Schema

## 5.1 节点类型

### A. Case 类

#### `Case`
表示一个事故、事故征候、严重故障或调查事件。

关键属性：

- `case_id`
- `title`
- `agency`
- `language`
- `report_type`
- `event_date`
- `publish_date`
- `aircraft_model`
- `operator`
- `flight_phase`
- `severity`
- `source_url`

#### `Asset`
表示涉事对象，可为飞机、发动机、起落架、飞控计算机、传感器等。

关键属性：

- `asset_id`
- `name`
- `asset_type`
- `system_domain`
- `manufacturer`
- `model`

### B. FMEA 核心类

#### `Function`
表示某部件/系统应实现的功能。

例：

- `保持升力`
- `提供液压压力`
- `输出空速信息`
- `执行重落地后结构检查`

关键属性：

- `function_id`
- `name`
- `system_domain`
- `description`

#### `FailureMode`
表示“功能以何种方式失效”。

例：

- `空速指示失真`
- `双发推力近乎完全丧失`
- `起落架相关结构超载损伤`
- `重落地未被识别`

关键属性：

- `failure_mode_id`
- `name`
- `system_domain`
- `mode_class`
- `description`

建议 `mode_class` 初版枚举：

- `loss`
- `degradation`
- `erroneous_output`
- `structural_damage`
- `inspection_omission`
- `control_error`
- `maintenance_error`

#### `Effect`
表示失效带来的后果，可分局部与系统级。

例：

- `自动驾驶脱开`
- `飞行员态势感知下降`
- `机体结构受损`
- `迫降/坠毁`

关键属性：

- `effect_id`
- `name`
- `effect_level`
- `description`

建议 `effect_level` 初版枚举：

- `local`
- `system`
- `mission`
- `safety`

#### `Cause`
表示导致某失效模式/事件的原因。

为避免把一切原因都塞进同一桶里，建议保留 `cause_type`：

- `technical`
- `human`
- `maintenance`
- `organizational`
- `environmental`
- `regulatory`

例：

- `鸟群吸入发动机`
- `空速探头结冰`
- `机组未正确识别失速`
- `SMS 未促使主动上报重落地`

关键属性：

- `cause_id`
- `name`
- `cause_type`
- `description`

#### `Control`
表示当前已存在但未能阻断风险的控制措施。

例：

- `重落地上报机制`
- `定检流程`
- `失速告警`
- `培训手册`

关键属性：

- `control_id`
- `name`
- `control_type`
- `description`
- `status`

#### `Recommendation`
表示调查结论中的整改措施/安全建议。

例：

- `优化重落地识别与检查机制`
- `补充迫降训练`
- `强化空速不一致情形训练`

关键属性：

- `recommendation_id`
- `text`
- `target_org`
- `priority`
- `recommendation_type`

### C. 事故调查增强类

#### `ObservedEvent`
表示时间链上的已观测事件或状态变化。

例：

- `进入积雨云`
- `雨点撞击机体`
- `高度偏离警告触发`
- `自动驾驶脱开`
- `副驾驶口述“失速了”`

关键属性：

- `event_id`
- `name`
- `timestamp_text`
- `flight_phase`
- `event_type`
- `description`

#### `Finding`
表示报告明确给出的调查发现。

建议保留 `finding_class` 以兼容 TTSB / NTSB / CAAC / BEA：

- `probable_cause_related`
- `risk_related`
- `other`
- `direct_cause`
- `management_cause`
- `key_issue`

关键属性：

- `finding_id`
- `text`
- `finding_class`
- `confidence_level`

#### `Evidence`
表示最小证据单元。

关键属性：

- `evidence_id`
- `quote`
- `section`
- `page_hint`
- `language`
- `source_url`

#### `Scenario`
表示故障发生时的任务/环境/运行背景，用于约束检索。

例：

- `高原作业`
- `进近落地`
- `鸟击后低空返场`
- `仪表失准 + 夜间 + 高空巡航`

关键属性：

- `scenario_id`
- `flight_phase`
- `weather`
- `mission_type`
- `airport_env`
- `description`

## 5.2 边类型

建议第一版控制在 12 条核心边以内，避免过拟合。

| 边类型 | 起点 -> 终点 | 含义 |
| --- | --- | --- |
| `HAS_ASSET` | `Case -> Asset` | 案例涉及的系统/部件 |
| `HAS_SCENARIO` | `Case -> Scenario` | 案例对应的运行场景 |
| `HAS_EVENT` | `Case -> ObservedEvent` | 案例中的观测事件 |
| `HAS_FINDING` | `Case -> Finding` | 案例中的正式调查发现 |
| `AFFECTS_FUNCTION` | `FailureMode -> Function` | 某失效模式对应的功能失效 |
| `LEADS_TO_EFFECT` | `FailureMode -> Effect` | 某失效模式导致的后果 |
| `CAUSED_BY` | `FailureMode -> Cause` | 某失效模式的成因 |
| `TRIGGERS` | `ObservedEvent -> ObservedEvent` | 事件时序/触发关系 |
| `INDICATES` | `ObservedEvent -> FailureMode` | 某事件提示某失效模式 |
| `SUPPORTED_BY` | `Finding/Cause/FailureMode -> Evidence` | 结论对应证据 |
| `MITIGATED_BY` | `FailureMode/Cause -> Control` | 现有控制措施与风险项的关系 |
| `ADDRESSED_BY` | `Finding/FailureMode/Cause -> Recommendation` | 针对某问题给出的建议 |

可选扩展边，先不进 MVP：

- `CONTRIBUTES_TO`：`Cause -> Cause`
- `SIMILAR_TO`：`Case -> Case`
- `LOCATED_IN`：`Asset -> Asset`

## 5.3 为什么不建议第一版直接把“人因/管理因/环境因”拆成不同节点类型

因为报告里的归因层次并不稳定：

- 有些报告把 `培训不足` 写成管理原因
- 有些报告把 `重落地未上报` 写成风险因素
- 有些报告把 `低能见/鸟击/积冰` 作为背景条件

如果第一版把这些全部分裂成不同 node type，会导致抽取规则复杂且脆弱。更稳妥的做法是：

- 统一归入 `Cause`
- 用 `cause_type`、`role`、`finding_class` 做区分

这样更适合后续逐步精化。

## 6. 建议的标准化字段

为了让跨案例查询可用，建议在抽取阶段做有限标准化。

### 6.1 system_domain

建议初版枚举：

- `airframe_structure`
- `flight_control`
- `propulsion`
- `hydraulic`
- `avionics`
- `landing_gear`
- `sensor`
- `maintenance`
- `operation`
- `safety_management`

### 6.2 flight_phase

建议初版枚举：

- `taxi`
- `takeoff`
- `initial_climb`
- `climb`
- `cruise`
- `descent`
- `approach`
- `landing`
- `post_landing`
- `ground_maintenance`

### 6.3 severity

建议初版枚举：

- `incident`
- `serious_incident`
- `accident`
- `major_accident`

### 6.4 finding_class 映射建议

| 报告来源表述 | 映射到图谱 |
| --- | --- |
| `直接原因` | `direct_cause` |
| `管理原因` | `management_cause` |
| `主要问题` | `key_issue` |
| `與可能肇因有關之調查發現` | `probable_cause_related` |
| `與風險有關之調查發現` | `risk_related` |
| `其他調查發現` | `other` |
| `What We Found` 中的 probable cause / contributing factors | `probable_cause_related` |

## 7. 图谱最小落图单元

第一版不要追求一句话抽出十个节点。建议采用“问题卡片”作为中间层。

每个可落图单元至少包含：

- `case_id`
- `problem_statement`
- `failure_mode`
- `one or more causes`
- `one or more effects`
- `evidence`

如果某报告还能抽出：

- `scenario`
- `control`
- `recommendation`
- `event chain`

再继续增强。

这样做的好处是，即使某些报告质量一般，也能稳定生成一批可问答的图谱单元。

## 8. 典型案例映射示例

## 8.1 NTSB US Airways 1549

用户问题可能是：

`双发突然失推后，系统会沿什么链条演化到水上迫降？`

建议映射为：

- `Case`: US Airways 1549
- `Scenario`: `initial_climb`, `bird strike`, `low altitude`
- `ObservedEvent`: `encountered a flock of birds`
- `FailureMode`: `almost total loss of thrust in both engines`
- `Effect`: `forced ditching on Hudson River`
- `Cause`: `large birds ingested into each engine`
- `Finding`: `probable cause ... bird ingestion`
- `Recommendation`: training / certification / passenger safety related recommendations

核心链条：

```mermaid
graph LR
  A["ObservedEvent: flock of birds encountered"] --> B["FailureMode: dual-engine thrust loss"]
  B --> C["Effect: ditching on Hudson River"]
  D["Cause: bird ingestion into each engine"] --> B
  E["Finding: probable cause"] --> D
  B --> F["Recommendation: ditching training and certification improvements"]
```

## 8.2 TTSB B-86002 重落地结构损伤

用户问题可能是：

`重落地后结构损伤为什么可能长期未被发现？`

建议映射为：

- `FailureMode 1`: `landing impact exceeded structural load capacity`
- `Effect 1`: `fuselage frame substantial damage`
- `FailureMode 2`: `suspected hard landing not recognized / not reported`
- `Cause`: `SMS failed to promote proactive reporting`
- `Control`: `hard-landing assessment mechanism`
- `Recommendation`: improve reporting / inspection / training

这类案例很适合展示：

- 技术失效
- 人因操作
- 组织管理
- 维修检查缺口

四层联合归因。

## 9. 面向问答的检索路径设计

图谱不是为了“存很多节点”，而是为了让问答能走稳定路径。建议优先支持以下 4 条查询路径。

### 9.1 现象 -> 失效模式 -> 原因

适用于：

- `起落架区域结构受损可能是什么原因？`
- `自动驾驶脱开且出现失速警告，常见失效模式是什么？`

检索链：

`ObservedEvent / Effect -> FailureMode -> Cause`

### 9.2 失效模式 -> 后果 -> 建议

适用于：

- `空速失真通常会带来哪些后果，应如何防范？`

检索链：

`FailureMode -> Effect -> Recommendation`

### 9.3 管理问题 -> 风险传播

适用于：

- `维修上报机制失效会怎么演变成事故风险？`

检索链：

`Cause(organizational) -> FailureMode -> Effect`

### 9.4 案例相似检索

适用于：

- `还有哪些和本例类似的双发失推/重落地/探头结冰案例？`

检索策略：

- 先按 `system_domain + flight_phase + failure_mode` 召回
- 再按 `cause_type + keywords` 精排

## 10. 输出格式建议

为了在 Discord/NanoBot 中演示效果更好，建议 skill 默认输出固定结构：

### 10.1 简明结论

- 最可能失效模式
- 关键原因
- 主要风险后果

### 10.2 因果链

用项目符号或 Mermaid 输出：

`现象 -> 失效模式 -> 直接原因 -> 深层原因 -> 后果`

### 10.3 FMEA 表格

| 项目 | 内容 |
| --- | --- |
| 功能 | ... |
| 失效模式 | ... |
| 失效影响 | ... |
| 直接原因 | ... |
| 深层原因 | ... |
| 现有控制 | ... |
| 建议措施 | ... |

### 10.4 证据引用

- 列出 2 到 5 条 `来自哪份报告的哪段文字`
- 保持可核验

## 11. 第一版抽取策略建议

不建议第一版直接端到端自动建图。建议采用“两阶段抽取”：

### 阶段一：报告切块与章节识别

按章节标签切分：

- 原因
- 调查发现
- 建议措施
- 事件经过

### 阶段二：结构化抽取

从每个切块中抽：

- `ObservedEvent`
- `FailureMode`
- `Cause`
- `Effect`
- `Finding`
- `Recommendation`
- `Evidence`

抽取结果先落为 JSON，再入图。

这样后续如果 schema 改动，不需要重做全文清洗。

## 12. 推荐的 MVP 边界

第一阶段建议只覆盖以下系统和问题簇：

1. `propulsion`
2. `landing_gear / airframe_structure`
3. `sensor / avionics / flight_control`
4. `maintenance / safety_management`

原因很简单：

- 这些类别在现有 22 份语料里覆盖度较高
- 同时具备“技术原因 + 人因 + 管理原因”的复合链条
- 很适合展示 GraphRAG 的价值

## 13. 不建议的第一版做法

### 13.1 不要先做全图自动推理

先把检索型 GraphRAG 做稳，再做规则推理或路径打分。

### 13.2 不要把 Recommendation 当作 Cause

很多系统容易把“建议做什么”和“为什么出事”混在一起，这会明显降低问答质量。

### 13.3 不要只保留最终 probable cause

如果只抽最终结论，会丢掉：

- 事件演化过程
- 风险相关发现
- 控制失效
- 组织层薄弱环节

这正是此类 skill 的差异化价值所在。

## 14. 建议的后续落地顺序

1. 固化 schema 与字段枚举
2. 先从 6 到 8 份代表性报告手工抽样建第一版 gold set
3. 形成 JSON 中间层
4. 再导入图数据库或轻量 networkx/duckdb 结构
5. 最后封装成 NanoBot skill 的查询与回答模板

## 15. 当前建议结论

我建议采用下面这个最小核心主线：

- 以 `Case` 为锚点
- 以 `FailureMode` 为中心
- 同时保留 `ObservedEvent` 事件链和 `Cause` 归因链
- 用 `Finding` 与 `Evidence` 保证调查报告原文可追溯
- 用 `Recommendation` 与 `Control` 支撑改进建议问答

一句话概括：

`这不是一张“静态故障树”，而是一张“围绕事故案例展开的 FMEA + 事件链 + 调查发现”混合图。`

这套 schema 足够支撑第一版故障诊断问答，也给后续扩展到更完整的 GraphRAG 留出了空间。
