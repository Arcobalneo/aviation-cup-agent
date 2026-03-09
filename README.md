# NanoBot Aviation Cup Fork

这是一个基于 NanoBot 定制的赛事仓库，用于构建面向航空领域的智能问答、图谱检索和多模态辅助能力。当前仓库重点围绕 `aviation-cup/` 目录中的赛题分析、公开事故报告清洗、FMEA 故障诊断图谱，以及可直接给 agent 使用的技能封装。

## 当前重点

- 航空杯赛题资料整理与分析
- 公开航空事故/征候报告清洗语料
- 航空 FMEA 故障诊断图谱构建
- 可复用的 `aviation-fmea-graphrag` 技能
- 本地 NanoBot Gateway / Discord 联调能力

## 目录结构

- `nanobot/`: NanoBot 主体代码
- `aviation-cup/docs/`: 赛事题目与资料整理
- `aviation-cup/fmea-corpus/`: 公开报告原始文件与清洗结果
- `aviation-cup/fmea-graph/`: 图谱抽取、图数据与可视化
- `aviation-cup/skills/`: 面向赛事任务的可移植技能

## 核心技能

当前已实现：

- `aviation-fmea-graphrag`
  - 内置图谱快照
  - 支持中文问答
  - 支持图谱节点/边/案例检索
  - 约束回答使用 ASCII 因果链 + FMEA 表格 + 图谱引用

## 依赖管理

本仓库统一使用 `uv` 管理 Python 依赖。

常用命令：

```bash
uv sync
uv run python aviation-cup/fmea-graph/tools/render_graph.py
uv run python aviation-cup/skills/aviation-fmea-graphrag/scripts/query_graph.py --query "重落地 结构损伤 检查未触发"
```

## 说明

- 根目录保留运行所需配置与代码文件
- 上游展示型说明文件和图片已移除
- 赛事相关主内容集中在 `aviation-cup/`
